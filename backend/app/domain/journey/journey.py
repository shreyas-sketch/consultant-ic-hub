"""The client journey, running in the background.

Ten steps, from Enquiry to Retained. Once a prospect is in the system the Office
does the next piece of work without being asked, tells the consultant what is
ready, and waits only where a person must decide. Real events move a client
forward (never backwards); "Mark step complete" does it by hand. Each step that
starts is an event, and the dispatcher does that step's work in the background.
"""
from datetime import timedelta
from typing import Optional

from app.core import limits
from app.core.events import emit, log
from app.core.util import IST, AppError, aware, clean, fmt_date, now
from app.domain import perm
from app.domain.registry import STAFF, P, action

STEPS = [
    ("enquiry", "Enquiry", "revenue", "A lead arrives by any route", "Fit score, first reply, call times"),
    ("first_meeting", "First meeting", "revenue", "A call is booked, or you add a prospect after a meeting",
     "Prep notes before; summary, decisions and tasks after"),
    ("proposal", "Proposal", "revenue", "The first meeting is done", "A proposal at three levels, the same day"),
    ("agreement", "Agreement", "revenue", "The proposal is sent", "Nudges, signing, the countersign task"),
    ("start", "Start", "success", "The advance is confirmed", "Onboarding, the engagement plan, measures of success"),
    ("delivery", "Delivery", "success", "The plan is approved", "Problem-solving drafts, weekly updates, promise tracking, budget watch"),
    ("results", "Results", "success", "The work nears its end", "Results summary, further problems found"),
    ("next_level", "Next level", "revenue", "A result, or a moment to grow", "The next-level proposal"),
    ("proof", "Proof", "authority", "The project is completed", "Case study, testimonial request, referral request"),
    ("retained", "Retained", "revenue", "A retainer is active", "Period close, invoice, renewal reminder"),
]
KEYS = [s[0] for s in STEPS]
INFO = {s[0]: {"key": s[0], "label": s[1], "engine": s[2], "starts_when": s[3], "prepares": s[4]} for s in STEPS}
NO_STUCK = {"delivery", "retained"}       # long by nature: no "stuck" alert


def idx(step):
    return KEYS.index(step) if step in KEYS else -1


def current(pr):
    return (pr.get("journey") or {}).get("step")


async def advance(ctx, pr, target, why, by="office"):
    """Move a project forward to `target` (never backwards). Returns True if it moved."""
    if target not in INFO or pr.get("archived") and target not in ("proof", "retained"):
        return False
    if not await limits.value(ctx.ws_id, "client_journey"):
        return False
    j = pr.get("journey") or {}
    cur = j.get("step")
    if cur and (idx(target) <= idx(cur) or j.get("status") == "finished"):
        return False
    steps = dict(j.get("steps") or {})
    t = now()
    for k in KEYS[: idx(target)]:
        st = dict(steps.get(k) or {})
        if st.get("state") != "done":
            st.update({"state": "done" if st.get("state") == "active" else "skipped", "done_at": t, "done_by": why})
            steps[k] = st
    steps[target] = {"state": "active", "started_at": t, "by": why}
    flt = {"_id": pr["_id"], "journey.step": cur} if cur else {"_id": pr["_id"], "journey.step": None}
    r = await ctx.data.projects.update(flt, {"journey": {"step": target, "status": "active", "steps": steps, "since": t}})
    if not r.modified_count:
        return False
    await log(ctx, pr["_id"], "journey", f"Journey: {INFO[target]['label']} ({why})", engine=INFO[target]["engine"])
    if cur:
        await emit(ctx, "journey.step_completed", {"step": cur, "next": target}, pr["_id"])
    await emit(ctx, "journey.step_started", {"step": target, "why": why, "by": by, "started_at": t.isoformat()}, pr["_id"])
    return True


async def finish(ctx, pr, why):
    j = dict(pr.get("journey") or {})
    steps = dict(j.get("steps") or {})
    cur = j.get("step")
    if cur:
        steps[cur] = dict(steps.get(cur) or {}, state="done", done_at=now(), done_by=why)
    await ctx.data.projects.update({"_id": pr["_id"]}, {"journey.status": "finished", "journey.steps": steps, "journey.finished_at": now()})
    await log(ctx, pr["_id"], "journey", f"Journey complete ({why})")


async def start_if_missing(ctx, pr, step="enquiry", why="a new lead"):
    if (pr.get("journey") or {}).get("step"):
        return False
    return await advance(ctx, pr, step, why)


def next_step(pr, from_step=None):
    cur = from_step or current(pr)
    if cur == "proof":
        return "retained"
    i = idx(cur)
    return KEYS[i + 1] if 0 <= i < len(KEYS) - 1 else None


# ---------------- events move clients forward ----------------

def is_proposal(f) -> bool:
    from app.domain.documents.files import blocks_of
    types = {b["type"] for _, b in blocks_of(f.get("pages", []))}
    return bool(types & {"services", "contract", "invoice"}) or f.get("kind") == "quote"


async def on_event(ctx, ev, pr):
    """Called by the dispatcher for every event on a project."""
    et = ev["type"]
    pl = ev.get("payload") or {}
    if not pr:
        return
    if et == "project.created":
        await start_if_missing(ctx, pr)
        return
    if et in ("journey.step_started",):
        await on_step_started(ctx, ev, pr)
        return
    if pr.get("archived"):
        return
    cur = current(pr)
    if not cur:
        await start_if_missing(ctx, pr)
        pr = await ctx.data.projects.get(pr["_id"])
        cur = current(pr)
    if et == "session.scheduled" and idx(cur) < idx("first_meeting"):
        await advance(ctx, pr, "first_meeting", "a call is booked")
    elif et == "session.ended":
        s = await ctx.data.sessions.get(pl.get("session_id") or "")
        if s and s.get("status") != "no_show" and cur == "first_meeting":
            await advance(ctx, pr, "proposal", "the first meeting is done")
    elif et == "file.sent" and idx(cur) < idx("agreement"):
        f = await ctx.data.client_files.get(pl.get("file_id") or "")
        if f and is_proposal(f) and not f.get("next_level"):
            await advance(ctx, pr, "agreement", "the proposal is sent")
    elif et == "payment.first_paid" and idx(cur) < idx("start"):
        await advance(ctx, pr, "start", "the advance is confirmed")
    elif et == "plan.approved" and idx(cur) < idx("delivery"):
        await advance(ctx, pr, "delivery", "the plan is approved")
    elif et == "growth.next_level_due" and cur == "results":
        # (During delivery the flag and the proposal are prepared, but the work carries on: the step moves at Results.)
        await advance(ctx, pr, "next_level", "a moment to grow")
    elif et == "project.stage_changed" and pl.get("stage_key") == "completed":
        await advance(ctx, pr, "proof", "the project is completed")
    elif et in ("retainer.period_started",) and cur in ("proof", "next_level", "results"):
        await advance(ctx, pr, "retained", "a retainer is active")


async def on_step_started(ctx, ev, pr):
    """The Office's work for a step, done in the background, then one 'ready for you' alert."""
    from app.agents.runtime import AgentOff, run_agent
    pl = ev.get("payload") or {}
    step = pl.get("step")
    if current(pr) != step:
        return            # moved on already
    key = f"ev:{ev['_id']}"
    jobs = {
        "proposal": [("proposal", "Draft the three-level proposal from the meeting notes, the same day.")],
        "start": [("engagement", "Draft the engagement plan and measures of success.")],
        "delivery": [("engagement", "Draft the problem-solving stages for delivery."), ("reporting", "Draft this week's update.")],
        "results": [("reporting", "Write the results summary."), ("research", "before_end"), ("client_growth", "near_end")],
        "next_level": [("client_growth", "near_end")],
        "proof": [("case_study", "Draft the case study and the testimonial request.")],
    }.get(step, [])
    if step == "proposal":
        last = await ctx.data.sessions.find_one({"project_id": pr["_id"], "start": {"$lte": now()}, "status": {"$ne": "cancelled"}}, sort=[("start", -1)])
        if ((last or {}).get("notetaker") or {}).get("bot_id"):
            # The notetaker was on the call: its write-up starts the proposal (or a follow-up), never this step as well.
            jobs = []
    ran = []
    for agent, instr in jobs:
        try:
            if agent == "client_growth":
                from app.domain.revenue.levels import signal
                fresh = await ctx.data.projects.get(pr["_id"])
                if not (fresh.get("growth") or {}).get("due"):
                    await signal(ctx, fresh, instr)
                continue
            r = await run_agent(ctx.ws_id, agent, trigger={"kind": "journey", "step": step, "event": "journey.step_started"},
                                project_id=pr["_id"], instruction=instr, idem_prefix=f"{key}:{agent}")
            ran.append(agent)
            if agent == "proposal" and not (r or {}).get("approvals"):
                # Nothing was drafted: say why on the project and to the consultant, instead of leaving the step silent.
                from app.core.engines import employee_name
                from app.domain.journey.alerts import raise_alert
                why = " ".join(((r or {}).get("summary") or "No proposal was drafted.").split())[:600]
                await log(ctx, pr["_id"], "journey", f"{employee_name('agent:proposal')}: no proposal yet. {why}", engine="revenue")
                await raise_alert(ctx, f"no_proposal:{pr['_id']}:{pl.get('started_at')}", "proposal_eod",
                                  f"{pr['name']}: no proposal was drafted. {why[:300]}", link=f"/projects/{pr['_id']}", project_id=pr["_id"], engine="revenue")
        except AgentOff:
            continue
    if step == "results":
        fresh = await ctx.data.projects.get(pr["_id"])
        if (fresh.get("growth") or {}).get("due"):
            await advance(ctx, fresh, "next_level", "a moment to grow")
    waiting = await ctx.data.approvals.count({"project_id": pr["_id"], "status": "pending"})
    if waiting:
        from app.domain.journey.alerts import raise_alert
        await raise_alert(ctx, f"ready:{pr['_id']}:{step}:{pl.get('started_at')}", "step_ready",
                          f"{pr['name']}: {INFO[step]['label'].lower()} work is ready for your OK ({waiting} item{'s' if waiting != 1 else ''}).",
                          link=f"/projects/{pr['_id']}", project_id=pr["_id"], engine=INFO[step]["engine"])
    return ran


# ---------------- the journey panel ----------------

async def panel(ctx, pr):
    j = pr.get("journey") or {}
    steps = j.get("steps") or {}
    cur = j.get("step")
    since = aware(steps.get(cur, {}).get("started_at") or pr["created_at"]) if cur else aware(pr["created_at"])
    out_steps = []
    for k in KEYS:
        st = steps.get(k) or {}
        out_steps.append(dict(INFO[k], state=st.get("state") or "pending", started_at=clean(st).get("started_at") if st else None,
                              done_at=clean(st).get("done_at") if st else None, by=st.get("by") or st.get("done_by")))
    done = []
    for a in await ctx.data.activity.find({"project_id": pr["_id"], "at": {"$gte": since},
                                           "$or": [{"actor": {"$regex": "^(agent:|automation:|system)"}}, {"kind": "journey"}]},
                                          sort=[("at", -1)], limit=10):
        from app.core.engines import who
        w = who(a.get("actor"))
        # "Email sent by Reporting Analyst: …" already says who: don't say it twice.
        done.append({"text": a["text"], "who": None if w and w in a["text"] else w, "at": clean(a)["at"], "kind": a["kind"]})
    waiting = []
    for a in await ctx.data.approvals.find({"project_id": pr["_id"], "status": "pending"}, sort=[("created_at", 1)]):
        from app.core.engines import employee_name
        waiting.append({"kind": "approval", "id": a["_id"], "text": (a.get("preview") or {}).get("subject") or a["action"],
                        "who": a.get("employee") or (employee_name(a["agent"]) if a.get("agent") else "An automation"),
                        "agent": a.get("agent"), "since": clean(a)["created_at"], "link": "/approvals"})
    for f in await ctx.data.client_files.find({"project_id": pr["_id"]}):
        if any(v for v in (f.get("awaiting_countersign") or {}).values()):
            waiting.append({"kind": "countersign", "id": f["_id"], "text": f"Countersign “{f['title']}”", "link": f"/files/{f['_id']}"})
    q = {"project_id": pr["_id"], "done": False, "audience": {"$ne": "client"}, "due_at": {"$lt": now() + timedelta(days=1)}}
    for t in await ctx.data.tasks.find(q, sort=[("due_at", 1)], limit=5):
        waiting.append({"kind": "task", "id": t["_id"], "text": t["title"], "due": clean(t).get("due_at"),
                        "overdue": bool(t.get("due_at") and aware(t["due_at"]) < now())})
    fnd = await ctx.data.findings.find_one({"project_id": pr["_id"], "status": "to_review"})
    if fnd:
        waiting.append({"kind": "findings", "id": fnd["_id"], "text": f"Review {len(fnd['items'])} further problem{'s' if len(fnd['items']) != 1 else ''}"})
    nxt = next_step(pr)
    return {"steps": out_steps, "current": cur, "status": j.get("status") or ("active" if cur else "not_started"),
            "current_info": INFO.get(cur), "since": since.isoformat(), "done": done, "waiting": waiting,
            "next": INFO.get(nxt), "can_complete": bool(cur) and j.get("status") != "finished"}


class PidIn(P):
    project_id: str


@action("journey.get", "read", PidIn, desc="A project's client journey: every step, the current one, what the Office did, what waits on you, what's next.")
async def journey_get(ctx, p: PidIn):
    pr = await perm.project(ctx, p.project_id)
    return await panel(ctx, pr)


class CompleteIn(P):
    project_id: str
    step: Optional[str] = None


@action("journey.complete_step", "internal", CompleteIn, roles=STAFF, agent_ok=False,
        desc="Mark the current journey step complete; the next step starts and the Office does its work.")
async def journey_complete(ctx, p: CompleteIn):
    await limits.require(ctx, "client_journey")
    pr = await perm.project(ctx, p.project_id, act=True)
    cur = current(pr)
    if not cur:
        await start_if_missing(ctx, pr, "enquiry", "started by you")
        return await panel(ctx, await ctx.data.projects.get(pr["_id"]))
    if p.step and p.step != cur:
        raise AppError("moved", f"This client is now at the {INFO[cur]['label']} step. Refresh and try again.", 409)
    nxt = next_step(pr)
    if cur == "proof" and not await ctx.data.retainers.find_one({"project_ids": pr["_id"], "status": {"$in": ["active", "paused"]}}):
        nxt = None
    if nxt:
        await advance(ctx, pr, nxt, f"{INFO[cur]['label'].lower()} marked complete by you", by="you")
    else:
        await finish(ctx, pr, "marked complete by you")
    return await panel(ctx, await ctx.data.projects.get(pr["_id"]))


class BoardIn(P):
    step: Optional[str] = None


@action("journey.board", "read", BoardIn, desc="How many clients are at each journey step, and who.")
async def journey_board(ctx, p: BoardIn):
    vis = perm.visible_filter(ctx)
    rows = await ctx.data.projects.find(dict(vis, archived=False, **{"journey.step": {"$ne": None}}),
                                        projection={"name": 1, "journey": 1, "level": 1}, limit=2000)
    by = {k: [] for k in KEYS}
    for r in rows:
        k = (r.get("journey") or {}).get("step")
        if k in by and (r.get("journey") or {}).get("status") != "finished":
            by[k].append({"id": r["_id"], "name": r["name"], "since": clean(r["journey"]).get("since"), "level": r.get("level")})
    if p.step:
        return {"step": INFO.get(p.step), "clients": by.get(p.step, [])}
    return {"steps": [dict(INFO[k], count=len(by[k]), clients=by[k][:6]) for k in KEYS]}


# ---------------- adding a prospect after a first meeting ----------------

class AfterMeetingIn(P):
    name: str
    phone: str = ""
    email: str = ""
    company: str = ""
    source: str = ""
    project_type: str = ""
    notes: str
    met_on: Optional[str] = None


@action("prospects.add_after_meeting", "internal", AfterMeetingIn, roles=STAFF,
        desc="Add a prospect you've already met, with your meeting notes. The journey starts at the Proposal step straight away.")
async def prospects_add(ctx, p: AfterMeetingIn):
    from app.agents.runtime import AgentOff, run_agent
    from app.domain.sales.crm import create_lead
    if len(p.notes.strip()) < 20:
        raise AppError("invalid", "Paste or type a few lines from the meeting, so the proposal can be built from them.", 400)
    if not (p.phone.strip() or p.email.strip()):
        raise AppError("invalid", "Add a mobile number or email, so the proposal can reach them.", 400)
    c, pr = await create_lead(ctx, {"name": p.name, "phone": p.phone, "email": p.email, "company": p.company, "source": p.source or "Referral",
                                    "project_type": p.project_type, "via": "after_meeting",
                                    "project_name": f"{p.company or p.name} — {p.project_type or 'proposal'}"})
    met = p.met_on or now().astimezone(IST).date().isoformat()
    n = await ctx.data.notes.insert({"project_id": pr["_id"], "text": p.notes.strip()[:20000], "shared": False, "author_id": ctx.user_id,
                                     "actor": ctx.actor, "kind": "meeting", "met_on": met})
    await log(ctx, pr["_id"], "note", f"Meeting notes added (met on {fmt_date(met + 'T12:00:00+05:30') if len(met) == 10 else met})", ref=n["_id"])
    # The journey starts at Proposal: the first meeting already happened.
    pr = await ctx.data.projects.get(pr["_id"])
    t = now()
    steps = {"enquiry": {"state": "skipped", "done_at": t, "done_by": "added after a meeting"},
             "first_meeting": {"state": "done", "done_at": t, "done_by": "you met them already"}}
    await ctx.data.projects.update({"_id": pr["_id"]}, {"journey": {"step": "first_meeting", "status": "active", "steps": steps, "since": t}})
    pr = await ctx.data.projects.get(pr["_id"])
    # The Project Coordinator writes up the notes (summary, decisions, tasks) before the proposal is drafted.
    try:
        await run_agent(ctx.ws_id, "meeting", trigger={"kind": "upload", "event": "session.ended", "payload": {"transcript": p.notes[:60000]}},
                        project_id=pr["_id"], idem_prefix=f"after_meeting:{pr['_id']}")
    except AgentOff:
        pass
    pr = await ctx.data.projects.get(pr["_id"])
    if idx(current(pr)) < idx("proposal"):
        await advance(ctx, pr, "proposal", "you added them after a first meeting")
    return {"contact": clean(c), "project": clean(await ctx.data.projects.get(pr["_id"]))}


# ---------------- the sweep: alerts and time-based moves ----------------

async def sweep(ctx):
    """Every 15 minutes, per practice: time-based journey moves and every once-only alert."""
    from app.domain.journey.alerts import office_settings, raise_alert
    if not await limits.value(ctx.ws_id, "client_journey"):
        return 0
    ws = await ctx.ws()
    st = office_settings(ws)
    n = 0
    t = now()
    # 1. Waited too long: anything waiting for your OK longer than the set hours.
    for a in await ctx.data.approvals.find({"status": "pending", "created_at": {"$lt": t - timedelta(hours=st["journey_wait_hours"])}}, limit=200):
        pr = await ctx.data.projects.get(a.get("project_id")) if a.get("project_id") else None
        what = (a.get("preview") or {}).get("subject") or a["action"]
        if await raise_alert(ctx, f"waited:{a['_id']}", "waited", f"Waiting on you since {fmt_date(a['created_at'])}: {what}"
                             + (f" ({pr['name']})" if pr else ""), link="/approvals", project_id=(pr or {}).get("_id"),
                             engine=a.get("engine") or "office"):
            n += 1
    # 2. Stuck steps, and the Results step when the work nears its end.
    for pr in await ctx.data.projects.find({"archived": False, "journey.status": "active"}, limit=2000):
        j = pr["journey"]
        cur = j.get("step")
        since = aware(j.get("since") or pr["created_at"])
        if cur not in NO_STUCK and since < t - timedelta(days=st["journey_stuck_days"]):
            if await raise_alert(ctx, f"stuck:{pr['_id']}:{cur}:{since.isoformat()}", "stuck",
                                 f"{pr['name']} has been at the {INFO[cur]['label']} step for {(t - since).days} days.",
                                 link=f"/projects/{pr['_id']}", project_id=pr["_id"], engine=INFO[cur]["engine"]):
                n += 1
        if cur == "delivery":
            n += await _delivery_checks(ctx, pr)
        if cur == "start":
            paid = aware((j.get("steps") or {}).get("start", {}).get("started_at") or since)
            plan = await ctx.data.plans.find_one({"project_id": pr["_id"], "status": "approved"})
            if not plan and paid < t - timedelta(days=7):
                if await raise_alert(ctx, f"plan_missing:{pr['_id']}", "plan_missing",
                                     f"{pr['name']}: the advance came in {(t - paid).days} days ago and there's no approved engagement plan yet.",
                                     link=f"/projects/{pr['_id']}?tab=plan", project_id=pr["_id"], engine="success"):
                    n += 1
    # 3. First replies waiting more than 30 minutes (outcome 6).
    from app.domain.revenue.pipeline import calls_without_proposal, close_unanswered, first_replies_waiting
    for pr, a in await first_replies_waiting(ctx):
        if await raise_alert(ctx, f"first_reply:{pr['_id']}", "first_reply",
                             f"New enquiry from {pr['name'].split(' — ')[0]}: the first reply has waited over 30 minutes for your OK.",
                             link="/approvals", project_id=pr["_id"], engine="revenue"):
            n += 1
    # 4. Discovery call ended, no proposal by the end of the day (outcome 8).
    for pr, s in await calls_without_proposal(ctx):
        if await raise_alert(ctx, f"proposal_eod:{s['_id']}", "proposal_eod",
                             f"{pr['name']}: your call ended today and no proposal has gone out yet.",
                             link=f"/projects/{pr['_id']}", project_id=pr["_id"], engine="revenue"):
            n += 1
    # 5. Your promises due within a day (outcome 13).
    if await limits.value(ctx.ws_id, "promise_alerts"):
        from app.domain.success.promises import due_soon_promises
        for tk in await due_soon_promises(ctx):
            pr = await ctx.data.projects.get(tk["project_id"])
            if await raise_alert(ctx, f"promise:{tk['_id']}:{aware(tk['due_at']).isoformat()}", "promise_due",
                                 f"Due {fmt_date(tk['due_at'])}: {tk['title']} ({(pr or {}).get('name', '')}).",
                                 link="/promises", project_id=tk["project_id"], engine="success"):
                await ctx.data.tasks.update({"_id": tk["_id"]}, {"promise_alerted": True})
                n += 1
    # 6. Leads closed after the set nudges (outcome 7).
    n += await close_unanswered(ctx)
    # 7. Content day reminders for copy-and-post (outcome 2).
    from app.domain.authority.content import due_to_post
    for c in await due_to_post(ctx):
        if await raise_alert(ctx, f"post:{c['_id']}", "content_post", f"Today's post is ready: “{c['title']}”. Copy it to LinkedIn, then mark it posted.",
                             link="/content", engine="authority"):
            n += 1
    # 8. Enquiries below target (outcome 5), checked once a day from the 10th.
    if t.astimezone(IST).hour >= 18 and await limits.value(ctx.ws_id, "enquiry_target"):
        from app.domain.authority.enquiries import pace, quiet_outcomes
        pc = await pace(ctx)
        if pc["behind"]:
            quiet = await quiet_outcomes(ctx)
            if await raise_alert(ctx, f"enq_low:{pc['month']}", "enquiries_low",
                                 f"Enquiries are behind this month: {pc['count']} so far against {pc['expected_by_now']} expected by now "
                                 f"(target {pc['target']})." + (" Gone quiet: " + "; ".join(quiet) + "." if quiet else ""),
                                 link="/engines/authority", engine="authority"):
                n += 1
    return n


async def _delivery_checks(ctx, pr):
    """Midway research, and the move to Results when the work nears its end."""
    from app.domain.success.plans import parse_day, plan_progress
    from app.agents.runtime import AgentOff, run_agent
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]}) or {}
    start = parse_day(plan.get("start") or pr.get("start_date"))
    end = parse_day(plan.get("end") or pr.get("end_date"))
    today = now().astimezone(IST).date()
    prog = plan_progress(plan)
    n = 0
    midway = (start and end and end > start and today >= start + (end - start) / 2) or prog >= 0.5
    if midway and await limits.value(ctx.ws_id, "research_findings") and not await ctx.data.findings.find_one({"project_id": pr["_id"], "round": "midway"}):
        try:
            await run_agent(ctx.ws_id, "research", trigger={"kind": "journey", "step": "delivery", "round": "midway"}, project_id=pr["_id"],
                            instruction="midway", idem_prefix=f"research:{pr['_id']}:midway")
            n += 1
        except AgentOff:
            pass
    near_end = (end and today >= end - timedelta(days=14)) or prog >= 0.8
    if near_end:
        if await advance(ctx, pr, "results", "the work nears its end"):
            n += 1
    return n


_ = STAFF
