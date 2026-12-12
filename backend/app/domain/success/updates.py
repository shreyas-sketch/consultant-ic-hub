"""Outcome 12: every client in delivery gets a short weekly update without asking.

The Reporting Analyst drafts it (done, next, waiting on the client, where each
measure stands). After approval it goes by email or WhatsApp and stays in the portal.
One update per project per week (unique key), so a rerun never drafts two.
"""
from datetime import timedelta
from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.core import limits
from app.core.events import emit, log
from app.core.util import IST, AppError, aware, clean, fmt_date, not_found, now
from app.domain import perm
from app.domain.registry import STAFF, P, action


def week_key(t=None):
    d = aware(t or now()).astimezone(IST)
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


async def build_update(ctx, pr):
    from app.domain.success.plans import measure_out
    since = now() - timedelta(days=7)

    def ours(rows, n):      # to-dos an AI employee wrote for the consultant (budgets, reminders) never go to the client
        return [t["title"] for t in rows if not str(t.get("created_by") or "").startswith("agent:")][:n]
    done = ours(await ctx.data.tasks.find({"project_id": pr["_id"], "audience": {"$ne": "client"}, "done": True,
                                           "done_at": {"$gte": since}}, sort=[("done_at", 1)], limit=100), 8)
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]})
    for ph in (plan or {}).get("phases", []):
        for m in ph.get("milestones", []):
            if m.get("done") and m.get("done_at") and aware(m["done_at"]) >= since:
                done.append(f"Milestone: {m['title']}")
    nxt = ours(await ctx.data.tasks.find({"project_id": pr["_id"], "audience": {"$ne": "client"}, "done": False},
                                         sort=[("due_at", 1)], limit=100), 5)
    for ph in (plan or {}).get("phases", []):
        open_ms = [m for m in ph.get("milestones", []) if not m.get("done")]
        if open_ms:
            nxt.append(f"Milestone: {open_ms[0]['title']}" + (f" (by {fmt_date(open_ms[0]['due'])})" if open_ms[0].get("due") else ""))
            break
    waiting = [t["title"] + (f" (due {fmt_date(t['due_at'])})" if t.get("due_at") else "")
               for t in await ctx.data.tasks.find({"project_id": pr["_id"], "audience": "client", "done": False}, sort=[("due_at", 1)], limit=5)]
    ms = []
    for m in await ctx.data.measures.find({"project_id": pr["_id"]}, sort=[("created_at", 1)]):
        o = measure_out(m)
        ms.append({"name": o["name"], "latest": o["latest_label"], "target": o["target_label"], "progress_pct": o["progress_pct"]})
    return {"done": done, "next": nxt, "waiting": waiting, "measures": ms}


def update_text(pr, u, first_name="") -> str:
    parts = [f"Hi {first_name}," if first_name else "Hi,", "Here is this week's update on our work together."]
    if u["done"]:
        parts.append("Done this week: " + "; ".join(u["done"]) + ".")
    if u["next"]:
        parts.append("Next: " + "; ".join(u["next"]) + ".")
    if u["waiting"]:
        parts.append("Waiting on you: " + "; ".join(u["waiting"]) + ".")
    if u["measures"]:
        parts.append("Where we stand: " + "; ".join(f"{m['name']} {m['latest']} (target {m['target']})" for m in u["measures"]) + ".")
    if not (u["done"] or u["next"] or u["waiting"]):
        parts.append("A quiet week on our side; nothing is waiting on you.")
    return "\n".join(parts)


def update_html(text) -> str:
    import html
    return "".join(f"<p>{html.escape(line)}</p>" for line in text.split("\n") if line.strip())


class PidIn(P):
    project_id: str


@action("updates.draft", "internal", PidIn, roles=STAFF, desc="Draft this week's client update: done, next, waiting on the client, measures.")
async def updates_draft(ctx, p: PidIn):
    await limits.require(ctx, "weekly_updates")
    pr = await perm.project(ctx, p.project_id, act=True)
    wk = week_key()
    key = f"{ctx.ws_id}:{pr['_id']}:{wk}"
    old = await ctx.data.updates.find_one({"key": key})
    if old:
        return clean(old)
    u = await build_update(ctx, pr)
    c = await ctx.data.contacts.get(pr["contact_ids"][0]) if pr.get("contact_ids") else None
    text = update_text(pr, u, (c or {}).get("first_name") or "")
    if u["done"] or u["next"] or u["measures"]:
        # The opening is the consultant's own words about the week (from the facts below it); the lists stay exact.
        from app.agents import compose
        w = await compose.write(ctx, "Write the opening of this week's client update: two short sentences on how the work is going "
                                     "and the one thing that matters most next. If something is waiting on the client, ask for it kindly. "
                                     "Use only these facts; never add a number.", facts=u, max_words=60,
                                fallback={"subject": "", "paragraphs": ["Here is this week's update on our work together."]})
        if w["by"] == "ai":
            text = text.replace("Here is this week's update on our work together.", " ".join(w["paragraphs"]), 1)
    try:
        doc = await ctx.data.updates.insert(dict(u, project_id=pr["_id"], week=wk, key=key, status="draft", text=text,
                                                 channel="email" if (c or {}).get("email") else "whatsapp", drafted_by=ctx.actor))
    except DuplicateKeyError:
        return clean(await ctx.data.updates.find_one({"key": key}))
    await log(ctx, pr["_id"], "update", f"Weekly update drafted for week {int(wk.split('-W')[1])}", ref=doc["_id"])
    return clean(doc)


class SendIn(P):
    id: str
    channel: Optional[str] = None
    text: Optional[str] = None
    body: Optional[str] = None      # edited in Approvals (HTML or plain text)


@action("updates.send", "external", SendIn, roles=STAFF, desc="Send the weekly update to the client (email or WhatsApp); it stays in their portal.")
async def updates_send(ctx, p: SendIn):
    from app.domain.engagement.inbox import contact_for, send_message
    u = await ctx.data.updates.get(p.id)
    if not u:
        raise not_found("That update")
    pr = await perm.project(ctx, u["project_id"], act=True)
    if u["status"] == "sent":
        return clean(u)
    # A send that failed can go again: each attempt gets its own key, so a retry is never swallowed as a duplicate.
    attempt = int(u.get("attempts") or 0)
    idem = f"upd:{u['_id']}" + (f":{attempt}" if attempt else "")
    if attempt and ctx.idem_key:
        idem = f"{ctx.idem_key}:{attempt}"
    import re as _re
    edited = _re.sub(r"<br\s*/?>|</p>", "\n", p.body or "") if p.body else None
    text = ((_re.sub(r"<[^>]+>", "", edited).strip() if edited else None) or p.text or u["text"]).strip()      # the consultant's edit wins
    if not text:
        raise AppError("invalid", "The update is empty.", 400)
    c = await contact_for(ctx, pr)
    ch = p.channel or u.get("channel") or "email"
    if ch == "email" and not c.get("email"):
        ch = "whatsapp"
    subject = f"Weekly update: {pr['name']}"
    if ch == "email":
        m = await send_message(ctx, pr["_id"], c, "email", subject, update_html(text), idem_key=idem if attempt else (ctx.idem_key or idem), kind="update")
    else:
        m = await send_message(ctx, pr["_id"], c, "whatsapp", wa_template="general_update",
                               wa_params=[c.get("first_name") or c["name"], text.split("\n", 1)[-1][:900]],
                               idem_key=idem if attempt else (ctx.idem_key or idem), kind="update")
    ok = (m or {}).get("status") != "failed"
    await ctx.data.updates.update({"_id": u["_id"]}, {"status": "sent" if ok else "failed", "text": text, "channel": ch,
                                                      "sent_at": now() if ok else None, "client_visible": ok, "message_id": (m or {}).get("_id"),
                                                      "attempts": attempt + (0 if ok else 1)})
    if ok:
        await log(ctx, pr["_id"], "update", f"Weekly update sent by {'email' if ch == 'email' else 'WhatsApp'}", ref=u["_id"], client_visible=True)
        await emit(ctx, "update.sent", {"update_id": u["_id"]}, pr["_id"])
    return clean(await ctx.data.updates.get(u["_id"]))


class ListIn(P):
    project_id: Optional[str] = None
    status: Optional[str] = None


@action("updates.list", "read", ListIn, desc="Weekly client updates, newest first.")
async def updates_list(ctx, p: ListIn):
    f = {}
    if p.project_id:
        await perm.project(ctx, p.project_id)
        f["project_id"] = p.project_id
    if p.status:
        f["status"] = p.status
    rows = await ctx.data.updates.find(f, sort=[("created_at", -1)], limit=100)
    out = []
    for r in rows:
        if not p.project_id:
            pr = await ctx.data.projects.get(r["project_id"])
            if not pr or not perm.can_see(ctx, pr):
                continue
        out.append(clean(r))
    return out


class FeedIn(P):
    project_id: Optional[str] = None
    status: Optional[str] = None        # sent | draft | failed
    since: Optional[str] = None         # ISO date or datetime
    until: Optional[str] = None
    skip: int = 0
    limit: int = 30


def _preview(m, n=320):
    import re as _re
    t = m.get("body_text") or _re.sub(r"<[^>]+>", " ", m.get("body_html") or "") or " ".join(map(str, m.get("wa_params") or []))
    t = _re.sub(r"\s+", " ", t).strip()
    return t[:n] + ("…" if len(t) > n else "")


@action("updates.feed", "read", FeedIn, desc="Weekly updates across all clients: who received which update, when, and the conversation after it.")
async def updates_feed(ctx, p: FeedIn):
    # Only clients this person can see; the filter carries them so the count and the pages agree.
    visible = {pr["_id"]: pr for pr in await ctx.data.projects.find(perm.visible_filter(ctx), projection={"name": 1, "contact_ids": 1})}
    if p.project_id:
        await perm.project(ctx, p.project_id)
        ids = [p.project_id]
    else:
        ids = list(visible)
    f = {"project_id": {"$in": ids}}
    if p.status:
        f["status"] = p.status
    rng = {}
    if p.since:
        rng["$gte"] = aware(p.since)
    if p.until:
        u = aware(p.until)
        rng["$lt"] = u + timedelta(days=1) if len(p.until) <= 10 else u      # a bare date includes that whole day
    if rng:     # a sent update counts on the day it went; one not sent yet on the day it was drafted
        f["$or"] = [{"sent_at": rng}, {"sent_at": None, "created_at": rng}]
    limit = max(1, min(int(p.limit or 30), 100))
    skip = max(0, int(p.skip or 0))
    total = await ctx.data.updates.count(f)
    rows = await ctx.data.updates.find(f, sort=[("sent_at", -1), ("created_at", -1)], skip=skip, limit=limit)

    # Per-client totals, for the filter and the summary (all of the person's clients, not just this page).
    per = {}
    for r in await ctx.data.updates.find({"project_id": {"$in": list(visible)}}, projection={"project_id": 1, "status": 1, "sent_at": 1}):
        c = per.setdefault(r["project_id"], {"project_id": r["project_id"], "sent": 0, "waiting": 0, "last_sent_at": None})
        if r.get("status") == "sent":
            c["sent"] += 1
            if r.get("sent_at") and (not c["last_sent_at"] or aware(r["sent_at"]) > aware(c["last_sent_at"])):
                c["last_sent_at"] = r["sent_at"]
        elif r.get("status") == "draft":
            c["waiting"] += 1
    clients = sorted(({**c, "name": (visible.get(c["project_id"]) or {}).get("name", "")} for c in per.values()), key=lambda c: c["name"].lower())

    # Contacts, and the conversation after each update: every message on that client's thread from the
    # update until the client's next update (at most 14 days), the update's own email left out.
    cids = {((visible.get(r["project_id"]) or {}).get("contact_ids") or [None])[0] for r in rows} - {None}
    contacts = {c["_id"]: c for c in await ctx.data.contacts.find({"_id": {"$in": list(cids)}})} if cids else {}
    nxt = {}
    if rows:
        times = {}
        for u in await ctx.data.updates.find({"project_id": {"$in": list({r["project_id"] for r in rows})}, "status": "sent"},
                                             projection={"project_id": 1, "sent_at": 1}):
            if u.get("sent_at"):
                times.setdefault(u["project_id"], []).append(aware(u["sent_at"]))
        for r in rows:
            later = [t for t in times.get(r["project_id"], []) if t > aware(r.get("sent_at") or r["created_at"])]
            nxt[r["_id"]] = min(later) if later else None
    convo = {}
    if rows:
        lo = min(aware(r.get("sent_at") or r["created_at"]) for r in rows) - timedelta(minutes=5)
        hi = max(aware(r.get("sent_at") or r["created_at"]) for r in rows) + timedelta(days=14)
        msgs = await ctx.data.messages.find({"project_id": {"$in": list({r["project_id"] for r in rows})},
                                             "created_at": {"$gte": lo, "$lt": hi}, "status": {"$nin": ["draft"]}},
                                            sort=[("created_at", 1)], limit=2000)
        by_pr = {}
        for m in msgs:
            by_pr.setdefault(m["project_id"], []).append(m)
        for r in rows:
            start = aware(r.get("sent_at") or r["created_at"])
            end = min(start + timedelta(days=14), nxt[r["_id"]] or start + timedelta(days=14))
            own = r.get("message_id")
            out = []
            for m in by_pr.get(r["project_id"], []):
                at = aware(m["created_at"])
                if at < start - timedelta(minutes=5) or at >= end:
                    continue
                if m["_id"] == own or m.get("update_id") == r["_id"] or (m.get("kind") == "update" and m.get("direction") == "out"):
                    continue
                out.append({"id": m["_id"], "direction": m.get("direction"), "channel": m.get("channel"), "subject": m.get("subject") or "",
                            "preview": _preview(m), "at": m["created_at"], "actor": m.get("actor") or ""})
            convo[r["_id"]] = out
    items = []
    for r in rows:
        pr = visible.get(r["project_id"]) or {}
        c = contacts.get((pr.get("contact_ids") or [None])[0]) or {}
        conv = convo.get(r["_id"], [])
        items.append(clean({**r, "project": pr.get("name", ""), "contact": c.get("name") or "", "contact_first": c.get("first_name") or "",
                            "conversation": conv[:8], "more_messages": max(0, len(conv) - 8),
                            "replies": sum(1 for m in conv if m["direction"] == "in")}))
    return {"items": items, "total": total, "skip": skip, "limit": limit, "clients": clean(clients),
            "counts": {"sent": sum(c["sent"] for c in per.values()), "waiting": sum(c["waiting"] for c in per.values()),
                       "clients": sum(1 for c in per.values() if c["sent"])}}


async def projects_in_delivery(ctx):
    rows = []
    for pr in await ctx.data.projects.find({"archived": False, "journey.step": {"$in": ["delivery", "results", "next_level"]}}):
        rows.append(pr)
    return rows
