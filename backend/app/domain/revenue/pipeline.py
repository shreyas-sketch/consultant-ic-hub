"""Revenue Engine additions: outcomes 6, 7, 8 (the end-of-day check) and 10.

- First reply within the hour: how fast enquiries are answered (measured on real
  sends), and an alert when a first reply has waited more than 30 minutes.
- Follow-up until yes or no: after the set number of nudges with no reply, the
  lead is closed with the reason "No reply" (a practice rule the consultant sets;
  0 turns it off). Each quarter, lost leads marked "No budget" or "No reply" get one
  fresh message, for approval ("leads.revive" reopens the lead when it's sent).
- Proposal the same day: an alert if a discovery call ended and no proposal went
  out by the end of that day.
- Forecast by quarter (Indian financial-year quarters), for the dashboard.
"""
import statistics
from datetime import date as Date
from datetime import timedelta
from typing import Optional

from app.core.events import log, notify
from app.core.util import IST, AppError, aware, clean, inr, now
from app.domain import perm
from app.domain.registry import STAFF, P, action

FIRST_REPLY_ALERT_MIN = 30


# ---------------- outcome 6 ----------------

async def first_reply_stats(ctx, days=90):
    since = now() - timedelta(days=days)
    rows = await ctx.data.projects.find({"created_at": {"$gte": since}, "first_reply_minutes": {"$ne": None},
                                         "via": {"$in": ["form", "screenshot", "inbox", "booking"]}},
                                        projection={"first_reply_minutes": 1, "first_reply_how": 1})
    mins = [int(r["first_reply_minutes"]) for r in rows if r.get("first_reply_minutes") is not None]
    waiting = await ctx.data.projects.count({"created_at": {"$gte": since}, "first_reply_at": None, "archived": False,
                                             "via": {"$in": ["form", "screenshot", "inbox", "booking"]}})
    return {"typical_minutes": int(statistics.median(mins)) if mins else None, "answered": len(mins),
            "within_hour": sum(1 for m in mins if m <= 60), "waiting": waiting, "days": days,
            "auto": sum(1 for r in rows if (r.get("first_reply_how") or "").startswith("sent by itself"))}


def minutes_label(m):
    if m is None:
        return "—"
    if m < 60:
        return f"{m} min"
    h, r = divmod(m, 60)
    return f"{h} h {r} min" if r and h < 10 else f"{h} h"


@action("first_reply.stats", "read", roles=STAFF, desc="How fast new enquiries get their first reply (typical time, last 90 days), and how many are waiting.")
async def first_reply_stats_action(ctx, p):
    s = await first_reply_stats(ctx)
    s["typical_label"] = minutes_label(s["typical_minutes"])
    return s


async def first_replies_waiting(ctx):
    """New enquiries whose first reply has been waiting for the consultant more than 30 minutes."""
    out = []
    cutoff = now() - timedelta(minutes=FIRST_REPLY_ALERT_MIN)
    for a in await ctx.data.approvals.find({"status": "pending", "agent": "lead", "action": "messages.send", "created_at": {"$lt": cutoff}}):
        pr = await ctx.data.projects.get(a.get("project_id")) if a.get("project_id") else None
        if pr and not pr.get("first_reply_at") and not pr.get("archived"):
            out.append((pr, a))
    return out


# ---------------- outcome 7 ----------------

async def close_unanswered(ctx):
    """Close leads that got the set number of nudges and never replied (reason: No reply)."""
    from app.core import limits
    from app.domain.journey.alerts import office_settings
    from app.domain.sales.crm import archive
    if not await limits.value(ctx.ws_id, "lead_revival"):
        return 0
    st = office_settings(await ctx.ws())
    if st["followup_max_nudges"] <= 0:
        return 0
    opp = [s["_id"] for s in await ctx.data.stages.find({"group": "opportunity"})]
    cutoff = now() - timedelta(days=st["followup_gap_days"])
    n = 0
    for pr in await ctx.data.projects.find({"stage_id": {"$in": opp}, "archived": False, "booked": {"$ne": True},
                                            "nudges": {"$gte": st["followup_max_nudges"]}, "last_nudge_at": {"$lt": cutoff}}):
        if await ctx.data.messages.find_one({"project_id": pr["_id"], "direction": "in", "created_at": {"$gte": aware(pr["last_nudge_at"])}}):
            continue
        sctx = ctx.child(actor="system:followup_rule")
        await archive(sctx, pr, "No reply")
        await log(sctx, pr["_id"], "lead", f"Closed after {pr['nudges']} nudges with no reply (your follow-up rule)")
        n += 1
    if n:
        await notify(ctx, f"Closed {n} lead{'s' if n != 1 else ''} after {st['followup_max_nudges']} nudges with no reply. "
                          "They'll get one fresh message next quarter.", "info", link="/projects?archived=1")
    return n


@action("leads.followups", "read", roles=STAFF, desc="Open leads being followed up: follow-ups sent, when the last went, when the next is due, or the booked call.")
async def leads_followups(ctx, p):
    from app.domain.journey.alerts import office_settings
    st = office_settings(await ctx.ws())
    opp = [s["_id"] for s in await ctx.data.stages.find({"group": "opportunity"})]
    out = []
    for pr in await ctx.data.projects.find(dict(perm.visible_filter(ctx), stage_id={"$in": opp}, archived=False, booked={"$ne": True}),
                                           sort=[("last_activity_at", -1)], limit=100):
        call_ = await ctx.data.sessions.find_one({"project_id": pr["_id"], "status": "booked", "start": {"$gte": now()}}, sort=[("start", 1)])
        sent, last = int(pr.get("nudges") or 0), pr.get("last_nudge_at")
        nxt = None
        if not call_ and sent and last and not (st["followup_max_nudges"] and sent >= st["followup_max_nudges"]):
            nxt = aware(last) + timedelta(days=st["followup_gap_days"])
        out.append(clean({"_id": pr["_id"], "name": pr["name"], "source": pr.get("source"), "sent": sent, "last_at": last,
                          "next_at": nxt, "call_at": (call_ or {}).get("start")}))
    return out


def quarter_of(d=None):
    d = d or now().astimezone(IST).date()
    q = (d.month - 1) // 3 + 1
    return f"{d.year}-Q{q}"


async def revival_candidates(ctx, limit=10):
    q = quarter_of()
    cutoff = now() - timedelta(days=60)
    out = []
    for pr in await ctx.data.projects.find({"archived": True, "archived_reason": {"$in": ["No budget", "No reply"]},
                                            "archived_at": {"$lt": cutoff}, "revived_quarter": {"$ne": q}}, sort=[("archived_at", -1)], limit=200):
        if not pr.get("contact_ids"):
            continue
        c = await ctx.data.contacts.get(pr["contact_ids"][0])
        if not c or not (c.get("email") or c.get("phone")) or c.get("opt_out"):
            continue
        if await ctx.data.approvals.find_one({"project_id": pr["_id"], "status": "pending", "action": "leads.revive"}):
            continue
        out.append((pr, c))
        if len(out) >= limit:
            break
    return out


class ReviveIn(P):
    project_id: str
    channel: str = "email"
    subject: str = ""
    body: str = ""


@action("leads.revive", "external", ReviveIn, roles=STAFF,
        desc="Bring back a lost lead with one fresh message: reopens the lead and sends the message.")
async def leads_revive(ctx, p: ReviveIn):
    from app.domain.registry import call
    pr = await perm.project(ctx, p.project_id, act=True)
    q = quarter_of()
    if pr.get("revived_quarter") == q and not pr.get("archived"):
        return {"ok": True, "already": True}
    if not p.body.strip():
        raise AppError("invalid", "The message is empty.", 400)
    # Reopen and claim this quarter's revival in one step: two clicks (or two approvals) at once send one message.
    got = await ctx.data.projects.update({"_id": pr["_id"], "$or": [{"revived_quarter": {"$ne": q}}, {"archived": True}]},
                                         {"archived": False, "archived_reason": None, "revived_quarter": q, "revived_at": now(),
                                          "nudges": 0, "last_activity_at": now()})
    if not got.modified_count:
        return {"ok": True, "already": True}
    await log(ctx, pr["_id"], "lead", f"Lead brought back ({pr.get('archived_reason') or 'lost'} last time)")
    args = {"project_id": pr["_id"], "channel": p.channel}
    if p.channel == "email":
        args.update(subject=p.subject or "Checking in", body=p.body)
    else:
        args.update(wa_template="general_update", wa_params=[(await ctx.data.contacts.get(pr["contact_ids"][0]) or {}).get("first_name") or "",
                                                             p.body[:900]])
    m = await call(ctx, "messages.send", args)
    return {"ok": True, "message": m}


async def revive_message(ctx, pr, c):
    ws = await ctx.ws()
    import html
    first = html.escape(c.get("first_name") or (c.get("name") or "").split(" ")[0])
    who = html.escape(ws.get("profile", {}).get("consultant_name") or ws["name"])
    why = "budget was tight" if pr.get("archived_reason") == "No budget" else "the timing wasn't right"
    body = (f"<p>Hi {first},</p><p>When we last spoke, {why}. A new quarter has started, so I wanted to check in once: "
            "is the problem we discussed still on your list?</p><p>If it helps, I can share what's worked for similar businesses "
            f"in a short call. If not, no reply is needed.</p><p>{who}</p>")
    if c.get("email"):
        return {"project_id": pr["_id"], "channel": "email", "subject": "A quick check-in", "body": body}
    return {"project_id": pr["_id"], "channel": "whatsapp",
            "body": f"When we last spoke, {why}. A new quarter has started: is the problem we discussed still on your list? Happy to help."}


# ---------------- outcome 8: proposal by end of day ----------------

async def calls_without_proposal(ctx):
    """Discovery calls that ended today with no proposal sent since (checked from 6 pm IST)."""
    t = now().astimezone(IST)
    if t.hour < 18:
        return []
    t0 = t.replace(hour=0, minute=0, second=0, microsecond=0)
    out = []
    for s in await ctx.data.sessions.find({"type_key": "discovery", "status": "completed", "end": {"$gte": t0, "$lt": now()}}):
        pr = await ctx.data.projects.get(s["project_id"])
        if not pr or pr.get("archived") or pr.get("booked"):
            continue
        sent = await ctx.data.client_files.find_one({"project_id": pr["_id"], "sent_at": {"$gte": aware(s["end"])}})
        if not sent:
            out.append((pr, s))
    return out


# ---------------- outcome 10: forecast by quarter ----------------

def fy_quarter(mk: str):
    y, m = int(mk[:4]), int(mk[5:7])
    q = (m - 4) % 12 // 3 + 1
    fy = y if m >= 4 else y - 1
    return f"FY{str(fy)[-2:]}-{str(fy + 1)[-2:]} Q{q}", q, fy


QMONTHS = {1: "Apr–Jun", 2: "Jul–Sep", 3: "Oct–Dec", 4: "Jan–Mar"}


class QIn(P):
    quarters: int = 4


@action("forecast.by_quarter", "read", QIn,
        desc="Income by quarter (Indian financial year): confirmed and pipeline kept apart, with what's already been received this quarter.")
async def forecast_by_quarter(ctx, p: QIn):
    from app.domain.analytics.insight import FcIn, forecast_get
    fc = await forecast_get(ctx, FcIn(months=12))
    qs = {}
    for r in fc["months"]:
        label, q, fy = fy_quarter(r["month"])
        row = qs.setdefault(label, {"label": label, "months": QMONTHS[q], "q": q, "fy": fy, "confirmed_paise": 0, "pipeline_paise": 0,
                                    "received_paise": 0, "month_count": 0})
        row["confirmed_paise"] += r["confirmed_paise"]
        row["pipeline_paise"] += r["pipeline_paise"]
        row["month_count"] += 1
    rows = list(qs.values())
    if rows:
        cur = rows[0]
        t = now().astimezone(IST).date()
        qstart = Date(t.year, {1: 1, 2: 1, 3: 1, 4: 4, 5: 4, 6: 4, 7: 7, 8: 7, 9: 7, 10: 10, 11: 10, 12: 10}[t.month], 1)
        from datetime import datetime
        a = datetime(qstart.year, qstart.month, 1, tzinfo=IST)
        vis = [x["_id"] for x in await ctx.data.projects.find(perm.visible_filter(ctx), projection={"_id": 1})]
        got = sum(x["amount_paise"] for x in await ctx.data.ledger.find({"type": "payment", "project_id": {"$in": vis}, "created_at": {"$gte": a}}))
        cur["received_paise"] = got
        cur["current"] = True
    for r in rows:
        r["total_paise"] = r["confirmed_paise"] + r["pipeline_paise"] + r["received_paise"]
        r["partial"] = r["month_count"] < 3
    rows = rows[: max(1, min(p.quarters, 5))]
    # What came in since 1 April (the dashboard's "Received this financial year"), so the quarters add up to the year.
    from app.domain.journey.dashboard import goal_progress
    fy_got = (await goal_progress(ctx))["received_paise"]
    this_q = rows[0]["received_paise"] if rows else 0
    nxt = next((r for r in rows if not r.get("current")), rows[0] if rows else None)
    if not nxt:
        summary = "No forecast yet."
    elif ctx.hide_money:
        summary = f"Next quarter: {nxt['label']}, {nxt['months']}."
    else:
        summary = (f"Next quarter ({nxt['label']}, {nxt['months']}): {inr(nxt['confirmed_paise'])} confirmed, "
                   f"plus an estimated {inr(nxt['pipeline_paise'])} from the pipeline.")
    return perm.strip_money(ctx, {"quarters": rows, "next": nxt, "summary": summary,
                                  "received_fy_paise": fy_got, "received_earlier_paise": max(fy_got - this_q, 0)})


_ = (Optional, clean)
