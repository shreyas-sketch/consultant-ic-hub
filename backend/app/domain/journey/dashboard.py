"""The dashboard (Home) and the three engine pages.

Dashboard: progress to your number, needs your attention, today, active clients,
the three engines, and what your employees did today.

Engine pages: the engine's five outcomes with a status (running, needs attention,
not set up), its employees, their recent work, and one headline number.
Money is hidden for roles that don't see money (the same filter as every action).
"""
from datetime import timedelta
from typing import Optional

from app.core import limits
from app.core.engines import ENGINES, EMPLOYEES, OUTCOMES, UTILITIES, employee_name
from app.core.util import IST, AppError, aware, clean, fy_of, inr, now
from app.domain import perm
from app.domain.registry import STAFF, P, action

RUNNING, ATTENTION, NOT_SET_UP = "running", "needs_attention", "not_set_up"
STATUS_LABEL = {RUNNING: "Running", ATTENTION: "Needs attention", NOT_SET_UP: "Not set up"}


async def employee_on(ctx, key):
    if not await limits.value(ctx.ws_id, f"agent_{key}"):
        return False
    s = await ctx.data.agent_settings.find_one({"agent": key}) or {}
    return s.get("enabled", True) and s.get("autonomy", "draft") != "off"


def _o(n, status, detail, number=None):
    o = next(x for x in OUTCOMES if x["n"] == n)
    return dict(o, status=status, status_label=STATUS_LABEL[status], detail=detail, number=number)


# ---------------- outcome statuses ----------------

async def authority_outcomes(ctx):
    from app.domain.authority.book import outreach_stats
    from app.domain.authority.enquiries import pace
    ws = await ctx.ws()
    out = []
    book = ws.get("book") or {}
    targets = await ctx.data.contacts.count({"is_target": True, "opt_out": {"$ne": True}})
    ob = await outreach_stats(ctx)
    if not book.get("title") or not targets or not await employee_on(ctx, "book_pr"):
        out.append(_o(1, NOT_SET_UP, "Add your book and your target list." if not book.get("title") or not targets else "Switch on the Book and PR Manager."))
    elif ob["pending"]:
        out.append(_o(1, ATTENTION, f"{ob['pending']} book notes are waiting for your OK.", ob["sent"]))
    else:
        out.append(_o(1, RUNNING, f"{ob['sent']} sent in 30 days, {ob['opened']} opened, {ob['replied']} replied.", ob["sent"]))
    since14 = now() - timedelta(days=14)
    posted = await ctx.data.content_pieces.count({"status": "posted", "posted_at": {"$gte": now() - timedelta(days=30)}})
    ready = await ctx.data.content_pieces.count({"status": {"$in": ["ready_to_post", "draft"]}})
    if not await employee_on(ctx, "content_strategist") or not (ws.get("setup") or {}).get("ideal_client"):
        out.append(_o(2, NOT_SET_UP, "Switch on the Content Strategist and finish the setup interview."))
    elif ready and not await ctx.data.content_pieces.count({"status": "posted", "posted_at": {"$gte": since14}}):
        out.append(_o(2, ATTENTION, f"{ready} piece{'s' if ready != 1 else ''} waiting to be approved or posted.", posted))
    else:
        out.append(_o(2, RUNNING, f"{posted} posted in the last 30 days.", posted))
    pub = await ctx.data.case_studies.count({"status": "published"})
    drafts = await ctx.data.case_studies.count({"status": "draft"})
    if not pub and not drafts:
        out.append(_o(3, NOT_SET_UP, "Your first case study is drafted when a project is completed."))
    elif drafts:
        out.append(_o(3, ATTENTION, f"{drafts} case stud{'ies' if drafts != 1 else 'y'} to review and publish.", pub))
    else:
        out.append(_o(3, RUNNING, f"{pub} published on your proof page.", pub))
    opp = await ctx.data.opportunities.count({})
    chase = await ctx.data.opportunities.count({"status": "pitched", "follow_up_on": {"$ne": None, "$lte": now().astimezone(IST).date().isoformat()}})
    inbound = await ctx.data.opportunities.count({"status": "inbound"})
    drafted = await ctx.data.opportunities.count({"status": "pitch_drafted"})
    pitched = await ctx.data.opportunities.count({"status": {"$in": ["pitched", "accepted", "done"]}})
    if not opp:
        out.append(_o(4, NOT_SET_UP, "Add the events, podcasts and publications you'd like to be on."))
    elif inbound or drafted or chase:
        parts = ([f"{inbound} new request{'s' if inbound != 1 else ''}"] if inbound else []) + \
                ([f"{drafted} pitch{'es' if drafted != 1 else ''} to send"] if drafted else []) + \
                ([f"{chase} pitch{'es' if chase != 1 else ''} to follow up"] if chase else [])
        out.append(_o(4, ATTENTION, ", ".join(parts).capitalize() + ".", pitched))
    else:
        accepted = await ctx.data.opportunities.count({"status": {"$in": ["accepted", "done"]}})
        waiting = await ctx.data.opportunities.count({"status": "pitched"})
        out.append(_o(4, RUNNING, f"{accepted} accepted" + (f"; {waiting} pitched, waiting for an answer." if waiting else "."), pitched))
    pc = await pace(ctx)
    if not pc["target"]:
        out.append(_o(5, NOT_SET_UP, f"{pc['count']} enquiries this month. Set a monthly target.", pc["count"]))
    elif pc["behind"]:
        out.append(_o(5, ATTENTION, f"{pc['count']} this month; {pc['expected_by_now']} expected by now.", pc["count"]))
    else:
        out.append(_o(5, RUNNING, f"{pc['count']} of {pc['target']} this month.", pc["count"]))
    headline = {"label": "Enquiries this month", "value": pc["count"], "of": pc["target"] or None,
                "text": f"{pc['count']} of {pc['target']}" if pc["target"] else str(pc["count"])}
    return out, headline


async def revenue_outcomes(ctx):
    from app.domain.revenue.levels import practice_levels
    from app.domain.revenue.pipeline import first_reply_stats, first_replies_waiting, minutes_label
    ws = await ctx.ws()
    out = []
    fr = await first_reply_stats(ctx)
    waiting = await first_replies_waiting(ctx)
    if not await employee_on(ctx, "lead"):
        out.append(_o(6, NOT_SET_UP, "Switch on the Lead Manager."))
    elif waiting or (fr["typical_minutes"] or 0) > 60:
        out.append(_o(6, ATTENTION, f"Typical first reply: {minutes_label(fr['typical_minutes'])}."
                    + (f" {len(waiting)} waiting for your OK." if waiting else ""), fr["typical_minutes"]))
    else:
        out.append(_o(6, RUNNING, f"Typical first reply: {minutes_label(fr['typical_minutes'])}.", fr["typical_minutes"]))
    if not await employee_on(ctx, "followup"):
        out.append(_o(7, NOT_SET_UP, "Switch on the Follow-up Executive."))
    else:
        pend = await ctx.data.approvals.count({"status": "pending", "agent": "followup"})
        out.append(_o(7, ATTENTION if pend else RUNNING, f"{pend} nudge{'s' if pend != 1 else ''} waiting for your OK." if pend
                      else "Every quiet lead gets a nudge, then a yes, a no or a close.", pend))
    levels = practice_levels(ws)
    if len(levels) < 3:
        out.append(_o(8, NOT_SET_UP, "Set your three levels."))
    else:
        from app.domain.revenue.pipeline import calls_without_proposal
        late = await calls_without_proposal(ctx)
        out.append(_o(8, ATTENTION if late else RUNNING, f"{len(late)} call{'s' if len(late) != 1 else ''} today without a proposal." if late
                      else "Proposals go out at three levels.", len(levels)))
    due = await ctx.data.projects.count({"archived": False, "growth.due": True})
    if len(levels) < 3 or not await employee_on(ctx, "client_growth"):
        out.append(_o(9, NOT_SET_UP, "Set your levels and switch on the Client Growth Manager."))
    else:
        out.append(_o(9, ATTENTION if due else RUNNING, f"{due} client{'s' if due != 1 else ''} due for the next level." if due
                      else "Watching for the right moment.", due))
    overdue = await _overdue_money(ctx)
    booked = await ctx.data.projects.count({"booked": True})
    q = None
    if limits and await limits.value(ctx.ws_id, "forecast_reports") and not ctx.hide_money:
        from app.domain.revenue.pipeline import QIn, forecast_by_quarter
        try:
            q = (await forecast_by_quarter(ctx, QIn(quarters=2)))["next"]
        except AppError:
            q = None
    if not booked:
        out.append(_o(10, NOT_SET_UP, "The forecast starts with your first booked client."))
    elif overdue:
        out.append(_o(10, ATTENTION, f"{overdue} payment{'s' if overdue != 1 else ''} overdue.", None if ctx.hide_money else (q or {}).get("confirmed_paise")))
    else:
        out.append(_o(10, RUNNING, (f"Next quarter: {inr(q['confirmed_paise'])} confirmed." if q and not ctx.hide_money else "Fees are on time."),
                      None if ctx.hide_money else (q or {}).get("confirmed_paise")))
    goal = await goal_progress(ctx)
    headline = {"label": "Received this financial year", "value": None if ctx.hide_money else goal["received_paise"],
                "of": None if ctx.hide_money else goal["goal_paise"] or None, "money": True,
                "text": None if ctx.hide_money else inr(goal["received_paise"])}
    return out, headline


async def success_outcomes(ctx):
    out = []
    t = now()
    starts = await ctx.data.projects.find({"archived": False, "journey.step": "start"}, projection={"journey": 1, "name": 1})
    planned = {x["project_id"] for x in await ctx.data.plans.find({"project_id": {"$in": [pr["_id"] for pr in starts]}, "status": "approved"},
                                                                  projection={"project_id": 1})}
    late = 0
    for pr in starts:
        since = aware((pr["journey"].get("steps") or {}).get("start", {}).get("started_at") or pr["journey"].get("since") or t)
        if since < t - timedelta(days=7) and pr["_id"] not in planned:
            late += 1
    plans_waiting = await ctx.data.approvals.count({"status": "pending", "action": "plans.publish"})
    if not await employee_on(ctx, "engagement"):
        out.append(_o(11, NOT_SET_UP, "Switch on the Engagement Manager."))
    else:
        out.append(_o(11, ATTENTION if late or plans_waiting else RUNNING,
                      (f"{late} client{'s' if late != 1 else ''} past week one without a plan. " if late else "")
                      + (f"{plans_waiting} plan{'s' if plans_waiting != 1 else ''} waiting for your OK." if plans_waiting else "")
                      or "Every new client gets a plan in week one.", await ctx.data.plans.count({"status": "approved"})))
    upd_wait = await ctx.data.approvals.count({"status": "pending", "action": "updates.send"})
    sent30 = await ctx.data.updates.count({"status": "sent", "sent_at": {"$gte": t - timedelta(days=30)}})
    if not await employee_on(ctx, "reporting"):
        out.append(_o(12, NOT_SET_UP, "Switch on the Reporting Analyst."))
    else:
        out.append(_o(12, ATTENTION if upd_wait else RUNNING, f"{upd_wait} update{'s' if upd_wait != 1 else ''} waiting for your OK." if upd_wait
                      else f"{sent30} updates sent in 30 days.", sent30))
    from app.domain.success.promises import ListIn as PL, promises_list
    pl = await promises_list(ctx, PL(side="you"))
    over = pl["counts"]["overdue"]
    out.append(_o(13, ATTENTION if over else RUNNING, f"{over} of your promises overdue." if over
                  else f"{pl['you']} open, none overdue.", pl["you"]))
    ms = await ctx.data.measures.count({})
    delivery = [x["_id"] for x in await ctx.data.projects.find({"archived": False, "journey.step": {"$in": ["delivery", "results"]}}, projection={"_id": 1})]
    measured = {x["project_id"] for x in await ctx.data.measures.find({"project_id": {"$in": delivery}}, projection={"project_id": 1})}
    without = sum(1 for pid in delivery if pid not in measured)
    if not ms:
        out.append(_o(14, NOT_SET_UP, "Measures of success are set in each client's plan."))
    else:
        hit = await ctx.data.measures.count({"achieved": True})
        out.append(_o(14, ATTENTION if without else RUNNING, f"{without} client{'s' if without != 1 else ''} in delivery without a measure." if without
                      else f"{hit} of {ms} measures have reached their target.", hit))
    review = await ctx.data.findings.count({"status": "to_review"})
    if not await employee_on(ctx, "research"):
        out.append(_o(15, NOT_SET_UP, "Switch on the Research Analyst."))
    else:
        found = await ctx.data.findings.count({})
        out.append(_o(15, ATTENTION if review else RUNNING, f"{review} list{'s' if review != 1 else ''} of further problems to review." if review
                      else f"{found} reviews done so far.", review))
    health = await client_health(ctx)
    on_track = sum(1 for h in health.values() if h == "on_track")
    headline = {"label": "Active clients on track", "value": on_track, "of": len(health) or None,
                "text": f"{on_track} of {len(health)}" if health else "0"}
    return out, headline


async def _overdue_money(ctx):
    from app.domain.billing.money import item_state
    n = 0
    for inv in await ctx.data.invoices.find({"status": {"$in": ["sent", "partially_paid"]}}):
        n += sum(1 for s in inv["schedule"] if item_state(s, inv) == "overdue")
    return n


ENGINE_FN = {"authority": authority_outcomes, "revenue": revenue_outcomes, "success": success_outcomes}


def engine_status(outcomes):
    if any(o["status"] == ATTENTION for o in outcomes):
        return ATTENTION
    if all(o["status"] == NOT_SET_UP for o in outcomes):
        return NOT_SET_UP
    return RUNNING


async def employees_of(ctx, engine):
    from app.agents.defs import AGENTS
    week = now() - timedelta(days=7)
    out = []
    for key, (name, eng, role) in EMPLOYEES.items():
        if eng != engine or key in UTILITIES or key not in AGENTS:
            continue
        s = await ctx.data.agent_settings.find_one({"agent": key}) or {}
        last = await ctx.data.agent_runs.find_one({"agent": key}, sort=[("created_at", -1)])
        out.append({"key": key, "name": name, "role": role, "on": await employee_on(ctx, key),
                    "autonomy": s.get("autonomy", AGENTS[key].default_mode),
                    "runs_week": await ctx.data.agent_runs.count({"agent": key, "created_at": {"$gte": week}}),
                    "last": {"summary": last["summary"], "at": clean(last)["created_at"]} if last else None})
    return out


async def recent_work(ctx, engine=None, since=None, limit=20):
    f = {"status": {"$ne": "failed"}}
    if engine:
        keys = [k for k, (_, e, _) in EMPLOYEES.items() if e == engine and k not in UTILITIES]
        f["agent"] = {"$in": keys}
    else:
        f["agent"] = {"$nin": list(UTILITIES)}
    if since:
        f["created_at"] = {"$gte": since}
    vis = None if ctx.role in perm.SEE_ALL else {x["_id"] for x in await ctx.data.projects.find(perm.visible_filter(ctx), projection={"_id": 1})}
    out = []
    names = {}
    seen = set()
    for r in await ctx.data.agent_runs.find(f, sort=[("created_at", -1)], limit=limit * 2):
        if not (r.get("summary") or "").strip() or r["summary"].startswith(("Nothing", "No ")):
            continue
        # The same employee saying the same thing again is listed once: the newest. The Chief of Staff's brief is listed once whatever it says.
        same = ("daily_brief",) if r["agent"] == "daily_brief" else (r["agent"], r.get("project_id"), r["summary"].strip())
        if same in seen:
            continue
        seen.add(same)
        if vis is not None and r.get("project_id") not in vis:
            continue
        if r.get("project_id") and r["project_id"] not in names:
            pr = await ctx.data.projects.get(r["project_id"])
            names[r["project_id"]] = (pr or {}).get("name")
        out.append({"id": r["_id"], "employee": employee_name(r["agent"]), "key": r["agent"], "engine": EMPLOYEES.get(r["agent"], (0, "office"))[1],
                    "text": r["summary"], "at": clean(r)["created_at"], "project_id": r.get("project_id"),
                    "project": names.get(r.get("project_id")), "waiting": len(r.get("approvals") or [])})
        if len(out) >= limit:
            break
    return out


class EngineIn(P):
    engine: str


@action("engines.get", "read", EngineIn, roles=STAFF, desc="One engine: its five outcomes with a status, its employees, their recent work and its headline number.")
async def engines_get(ctx, p: EngineIn):
    if p.engine not in ENGINE_FN:
        raise AppError("not_found", "That engine was not found.", 404)
    outcomes, headline = await ENGINE_FN[p.engine](ctx)
    out = {"engine": ENGINES[p.engine], "outcomes": outcomes, "headline": headline, "status": engine_status(outcomes),
           "employees": await employees_of(ctx, p.engine), "recent": await recent_work(ctx, p.engine, limit=15)}
    if p.engine == "authority" and await limits.value(ctx.ws_id, "enquiry_target"):
        from app.domain.authority.enquiries import MonthlyIn, enquiries_monthly
        out["enquiries"] = await enquiries_monthly(ctx, MonthlyIn(months=6))
    if p.engine == "revenue":
        from app.domain.revenue.pipeline import first_reply_stats, minutes_label
        fr = await first_reply_stats(ctx)
        out["first_reply"] = dict(fr, typical_label=minutes_label(fr["typical_minutes"]))
    out["status_label"] = STATUS_LABEL[out["status"]]
    return perm.strip_money(ctx, out)


@action("engines.summary", "read", roles=STAFF, desc="The three engines at a glance: headline number and status.")
async def engines_summary(ctx, p):
    rows = []
    for k, fn in ENGINE_FN.items():
        outcomes, headline = await fn(ctx)
        st = engine_status(outcomes)
        rows.append({"key": k, "name": ENGINES[k]["name"], "tagline": ENGINES[k]["tagline"], "headline": headline, "status": st,
                     "status_label": STATUS_LABEL[st], "attention": sum(1 for o in outcomes if o["status"] == ATTENTION),
                     "not_set_up": sum(1 for o in outcomes if o["status"] == NOT_SET_UP),
                     # Why it isn't Running, in the outcomes' own words, so the tile can be explained in a sentence.
                     "reason": " ".join(o["detail"] for o in outcomes if o["status"] != RUNNING and o.get("detail")) or None})
    return perm.strip_money(ctx, rows)


# ---------------- the dashboard ----------------

def story_if_matches(ws, received):
    """The practice's list of the clients this year's money came from (settings.revenue_story), only when it adds up to
    exactly what was received: then the dashboard and the levels screens use it, and never say something different."""
    clients = ((ws.get("settings") or {}).get("revenue_story") or {}).get("clients") or []
    total = sum(int(st.get("paise") or 0) for c in clients for st in (c.get("steps") or []))
    return clients if clients and total == received else None


async def received_this_fy(ctx):
    """Payments less refunds since 1 April on the projects this person can see: goal_progress's "received"."""
    from datetime import datetime
    t = now().astimezone(IST)
    fy_start = datetime(t.year if t.month >= 4 else t.year - 1, 4, 1, tzinfo=IST)
    vis = [x["_id"] for x in await ctx.data.projects.find(perm.visible_filter(ctx), projection={"_id": 1})]
    f = {"project_id": {"$in": vis}, "created_at": {"$gte": fy_start}}
    return (sum(r["amount_paise"] for r in await ctx.data.ledger.find(dict(f, type="payment")))
            - sum(r["amount_paise"] for r in await ctx.data.ledger.find(dict(f, type="refund"))))


async def paying_clients(ctx):
    """story_if_matches for this practice and this financial year's received figure."""
    return story_if_matches(await ctx.ws(), await received_this_fy(ctx))


async def goal_progress(ctx):
    """Progress to your yearly number (Indian financial year): received, confirmed, forecast."""
    from datetime import datetime
    ws = await ctx.ws()
    goal = int((ws.get("settings") or {}).get("revenue_goal_paise") or 0)
    t = now().astimezone(IST)
    fy_start = datetime(t.year if t.month >= 4 else t.year - 1, 4, 1, tzinfo=IST)
    fy_end = datetime(fy_start.year + 1, 4, 1, tzinfo=IST)
    vis = [x["_id"] for x in await ctx.data.projects.find(perm.visible_filter(ctx), projection={"_id": 1})]
    received = sum(r["amount_paise"] for r in await ctx.data.ledger.find({"type": "payment", "project_id": {"$in": vis}, "created_at": {"$gte": fy_start}}))
    refunds = sum(r["amount_paise"] for r in await ctx.data.ledger.find({"type": "refund", "project_id": {"$in": vis}, "created_at": {"$gte": fy_start}}))
    received -= refunds
    # Also the last 12 months, shown under the year's figure and labelled as such ("Received in the last 12 months").
    y_ago = now() - timedelta(days=365)
    received_12m = sum(r["amount_paise"] for r in await ctx.data.ledger.find({"type": "payment", "project_id": {"$in": vis}, "created_at": {"$gte": y_ago}}))         - sum(r["amount_paise"] for r in await ctx.data.ledger.find({"type": "refund", "project_id": {"$in": vis}, "created_at": {"$gte": y_ago}}))
    confirmed = forecast = 0
    if await limits.value(ctx.ws_id, "forecast_reports"):
        from app.domain.analytics.insight import FcIn, forecast_get
        try:
            fc = await forecast_get(ctx, FcIn(months=12))
            last = f"{fy_end.year}-03"
            for r in fc["months"]:
                if r["month"] <= last:
                    confirmed += r["confirmed_paise"]
                    forecast += r["pipeline_paise"]
        except AppError:
            pass
    pct = lambda v: round(100 * v / goal) if goal else None   # noqa: E731
    # Where this year's money came from, client by client with each level they took, when the practice keeps that list
    # (Settings: revenue_story). Shown on the dashboard only when it adds up to exactly the year's received figure, so it can
    # never say something different from the number beside it.
    clients = story_if_matches(ws, received)
    earned_from = {"clients": clients, "total_paise": received} if clients else None
    return {"goal_paise": goal, "fy": fy_of(t), "received_paise": received, "received_12m_paise": received_12m, "confirmed_paise": confirmed, "forecast_paise": forecast,
            "earned_from": earned_from,
            "received_pct": pct(received), "confirmed_pct": pct(received + confirmed), "forecast_pct": pct(received + confirmed + forecast)}


async def _open_invoices(ctx, pids):
    """Sent and part-paid invoices for these projects, by project (one query)."""
    by = {}
    for inv in await ctx.data.invoices.find({"project_id": {"$in": list(pids)}, "status": {"$in": ["sent", "partially_paid"]}}):
        by.setdefault(inv["project_id"], []).append(inv)
    return by


async def client_health(ctx, rows=None, invoices=None):
    """on_track | waiting_on_client | at_risk, for every active client (booked, not finished).
    A handful of queries for all clients together, not several per client."""
    from app.domain.billing.money import item_state
    vis = perm.visible_filter(ctx)
    rows = rows if rows is not None else await ctx.data.projects.find(dict(vis, archived=False, booked=True, **{"journey.status": {"$ne": "finished"}}))
    pids = [pr["_id"] for pr in rows]
    invoices = invoices if invoices is not None else await _open_invoices(ctx, pids)
    late_tasks = {t["project_id"] for t in await ctx.data.tasks.find({"project_id": {"$in": pids}, "done": False, "audience": {"$ne": "client"},
                                                                       "due_at": {"$lt": now() - timedelta(days=2)}}, projection={"project_id": 1})}
    client_open = {t["project_id"] for t in await ctx.data.tasks.find({"project_id": {"$in": pids}, "done": False, "audience": "client"},
                                                                        projection={"project_id": 1})}
    out = {}
    for pr in rows:
        risk = any(item_state(sc, inv) == "overdue" for inv in invoices.get(pr["_id"], []) for sc in inv["schedule"])
        if float(((pr.get("budget") or {}).get("pct")) or 0) >= 90 or pr["_id"] in late_tasks:
            risk = True
        j = pr.get("journey") or {}
        if j.get("step") == "start" and aware(j.get("since") or pr["created_at"]) < now() - timedelta(days=7):
            risk = True
        out[pr["_id"]] = "at_risk" if risk else "waiting_on_client" if pr["_id"] in client_open else "on_track"
    return out


HEALTH_LABEL = {"on_track": "On track", "waiting_on_client": "Waiting on client", "at_risk": "At risk"}


async def active_clients(ctx):
    from collections import Counter

    from app.domain.billing.money import item_state
    from app.domain.journey.journey import INFO
    from app.domain.revenue.levels import level_label
    ws = await ctx.ws()
    vis = perm.visible_filter(ctx)
    rows = await ctx.data.projects.find(dict(vis, archived=False, booked=True, **{"journey.status": {"$ne": "finished"}}),
                                        sort=[("last_activity_at", -1)], limit=60)
    pids = [pr["_id"] for pr in rows]
    invoices = await _open_invoices(ctx, pids)
    health = await client_health(ctx, rows, invoices)
    nxt = {}
    for se in await ctx.data.sessions.find({"project_id": {"$in": pids}, "status": "booked", "start": {"$gte": now()}}, sort=[("start", 1)],
                                           projection={"project_id": 1, "start": 1}):
        nxt.setdefault(se["project_id"], se)
    open_tasks = Counter(t["project_id"] for t in await ctx.data.tasks.find({"project_id": {"$in": pids}, "done": False}, projection={"project_id": 1}))
    retainer_of = {}
    for r in await ctx.data.retainers.find({"project_ids": {"$in": pids}, "status": {"$in": ["active", "paused"]}}):
        for pid in r.get("project_ids") or []:
            retainer_of.setdefault(pid, r)
    periods = {p["retainer_id"]: p for p in await ctx.data.retainer_periods.find(
        {"retainer_id": {"$in": [r["_id"] for r in retainer_of.values()]}, "status": "open"})}
    out = []
    for pr in rows:
        step = (pr.get("journey") or {}).get("step")
        due = 0
        for inv in invoices.get(pr["_id"], []):
            for sc in inv["schedule"]:
                if item_state(sc, inv) in ("overdue", "upcoming", "processing"):
                    due += sc["amount_paise"] + sc.get("late_fee_paise", 0) - sc.get("paid_paise", 0)
        used = None
        b = pr.get("budget") or {}
        if b.get("pct") is not None:
            used = {"kind": "budget", "pct": round(float(b["pct"]))}
        r = retainer_of.get(pr["_id"])
        per = periods.get(r["_id"]) if r else None
        if per:
            from app.domain.billing.retainers import period_numbers
            nums = await period_numbers(ctx, r, per)
            if nums.get("available"):
                used = {"kind": "retainer", "pct": round(100 * nums["used"] / nums["available"])}
        se = nxt.get(pr["_id"])
        out.append({"id": pr["_id"], "name": pr["name"], "level": pr.get("level"), "level_label": level_label(ws, pr.get("level")),
                    "step": step, "step_label": (INFO.get(step) or {}).get("label"), "health": health.get(pr["_id"], "on_track"),
                    "health_label": HEALTH_LABEL[health.get(pr["_id"], "on_track")],
                    "next_session": aware(se["start"]).isoformat() if se else None,
                    "open_tasks": open_tasks.get(pr["_id"], 0),
                    "money_due_paise": due, "used": used, "next_level_due": bool((pr.get("growth") or {}).get("due"))})
    return out


def _waited(since):
    mins = max(0, int((now() - since).total_seconds() // 60))
    if mins < 60:
        return f"{mins} minutes"
    if mins < 48 * 60:
        h = mins // 60
        return f"over {h} hour{'s' if h != 1 else ''}"
    return f"over {mins // 1440} days"


async def attention(ctx):
    items = []
    outsider = ctx.role == "collaborator"
    vis = perm.visible_filter(ctx)
    pids = [x["_id"] for x in await ctx.data.projects.find(dict(vis, archived=False), projection={"_id": 1})]
    every = ctx.role in perm.SEE_ALL
    if not outsider:
        # The same rows Approvals shows this person: their projects, plus practice-wide items for roles that see everything.
        f = {"status": "pending"}
        if not every:
            f["project_id"] = {"$in": pids}
        n = await ctx.data.approvals.count(f)
        if n:
            items.append({"kind": "approvals", "text": f"{n} thing{'s' if n != 1 else ''} waiting for your OK", "count": n, "link": "/approvals"})
    if not ctx.hide_money and not outsider:
        f = {"status": "pending"}
        if not every:
            f["project_id"] = {"$in": pids}
        claims = await ctx.data.payment_claims.count(f)
        if claims:
            items.append({"kind": "payments", "text": f"Confirm {claims} payment{'s' if claims != 1 else ''} clients say they've made", "count": claims,
                          "link": "/payments?tab=processing"})
    cs = [f for f in await ctx.data.client_files.find({"project_id": {"$in": pids}, "awaiting_countersign": {"$exists": True}})
          if any(v for v in (f.get("awaiting_countersign") or {}).values())]
    if cs:
        items.append({"kind": "countersign", "text": f"Countersign {len(cs)} contract{'s' if len(cs) != 1 else ''}", "count": len(cs),
                      "link": f"/files/{cs[0]['_id']}"})
    rev = await ctx.data.findings.count({"status": "to_review", "project_id": {"$in": pids}})
    if rev:
        items.append({"kind": "findings", "text": f"Review further problems found on {rev} client{'s' if rev != 1 else ''}", "count": rev,
                      "link": "/growth"})
    due = await ctx.data.projects.count(dict(vis, archived=False, **{"growth.due": True}))
    if due:
        items.append({"kind": "next_level", "text": f"{due} client{'s' if due != 1 else ''} due for the next level", "count": due, "link": "/growth"})
    overdue_tasks = await ctx.data.tasks.count({"project_id": {"$in": pids}, "done": False, "audience": {"$ne": "client"}, "due_at": {"$lt": now()}})
    if overdue_tasks:
        items.append({"kind": "overdue", "text": f"{overdue_tasks} promise{'s' if overdue_tasks != 1 else ''} of yours overdue", "count": overdue_tasks,
                      "link": "/promises", "alert": True})
    if not ctx.hide_money:
        od = await _overdue_money(ctx)
        if od:
            items.append({"kind": "overdue", "text": f"{od} payment{'s' if od != 1 else ''} overdue", "count": od, "link": "/payments?tab=overdue", "alert": True})
    from app.domain.journey.alerts import recent_alerts
    for a in await recent_alerts(ctx, hours=24, limit=5):
        if a["kind"] in ("stuck", "waited", "plan_missing", "first_reply", "proposal_eod", "promise_due"):
            if a.get("project_id") and a["project_id"] not in pids:
                continue
            text = a["text"]
            if a["kind"] == "first_reply":
                # Written when the wait passed 30 minutes; shown later it says how long it has waited by now, so text and time agree.
                text = text.replace("waited over 30 minutes", f"waited {_waited(aware(a['at']) - timedelta(minutes=30))}")
            at = clean(a)["at"]
            if a["kind"] == "waited":
                # "Waiting on you since 5 Dec": dated by the approval itself, not by when the alert was raised, and gone once it's handled.
                ap = await ctx.data.approvals.get(str(a.get("key") or "").rsplit(":", 1)[-1])
                if ap and ap.get("status") != "pending":
                    continue
                if ap:
                    at = clean(ap)["created_at"]
            items.append({"kind": "alert", "text": text, "link": a.get("link") or "/", "at": at})
    return items


@action("dashboard.get", "read", agent_ok=False, desc="The dashboard: progress to your number, needs your attention, today, active clients, the engines, your employees' work.")
async def dashboard_get(ctx, p):
    from app.domain.automation.agent_actions import briefs_today
    from app.domain.revenue.levels import levels_get
    t0 = now().astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    vis = perm.visible_filter(ctx)
    pids = [x["_id"] for x in await ctx.data.projects.find(dict(vis, archived=False), projection={"_id": 1})]
    sessions = [clean(s) for s in await ctx.data.sessions.find({"project_id": {"$in": pids}, "status": "booked",
                                                                 "start": {"$gte": t0, "$lt": t0 + timedelta(days=1)}}, sort=[("start", 1)])]
    brief = None if ctx.role == "collaborator" or ctx.hide_money else await briefs_today(ctx, None)
    lv = await levels_get(ctx, None)
    goal = None if ctx.hide_money or ctx.role not in ("owner", "admin", "manager") else await goal_progress(ctx)
    from app.domain.journey.journey import journey_board, BoardIn
    att = await attention(ctx)
    week = await recent_work(ctx, since=now() - timedelta(days=7), limit=500)
    if brief:       # the brief was written this morning: its approvals line follows the live count
        n = await ctx.data.approvals.count({"status": "pending"})
        brief["items"] = [dict(i, text=f"{n} thing{'s' if n != 1 else ''} waiting for your OK") if i.get("kind") == "approval" else i
                          for i in brief.get("items", []) if i.get("kind") != "approval" or n]
    out = {"goal": goal, "levels": lv, "attention": att,
           "today": {"sessions": sessions, "brief": brief,
                     # The brief covers the whole practice; anyone else gets their own top three from "needs your attention".
                     "priorities": (brief or {}).get("items", [])[:3] if brief else
                     [{"text": a["text"], "link": a.get("link") or "/", "kind": a["kind"]} for a in att[:3]]},
           "clients": await active_clients(ctx),
           # The engines are practice-wide numbers: for the practice's own team, not outside collaborators.
           "engines": await engines_summary(ctx, None) if ctx.role != "collaborator" else [],
           "feed": week[:60],
           # Counted from the same work the feed lists: what the employees did in 7 days, and how much of it needed the consultant.
           "work_week": {"done": len(week), "needed_you": sum(1 for w in week if w["waiting"])},
           "journey": await journey_board(ctx, BoardIn()),
           "budget": await limits.ai_budget(ctx.ws_id) if ctx.role in ("owner", "admin") else None}
    if not out["feed"]:
        out["feed"] = await recent_work(ctx, limit=10)
    if goal is not None and await limits.value(ctx.ws_id, "forecast_reports"):
        from app.domain.revenue.pipeline import QIn, forecast_by_quarter
        try:
            out["quarter"] = await forecast_by_quarter(ctx, QIn(quarters=4))
        except AppError:
            out["quarter"] = None
    return perm.strip_money(ctx, out)


_ = Optional
