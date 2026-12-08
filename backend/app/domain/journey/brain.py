"""The practice's brain: what the office knows, which every employee is briefed from.

One read for the Brain screen. It counts what is stored in each area (services, the three levels, clients,
the consultant's voice, the calendar, meeting notes, money, results) and when each last grew, so the screen
can say what the brain holds and what it learned most recently. Counts only: no client names, no amounts.
"""
from datetime import timedelta

from app.core.util import aware, now
from app.domain.registry import action

SEE_PRACTICE = {"owner", "admin", "manager", "system"}


async def _latest(coll, flt=None):
    row = await coll.find_one(flt or {}, sort=[("created_at", -1)])
    return aware(row["created_at"]).isoformat() if row and row.get("created_at") else None


@action("brain.get", "read", roles=SEE_PRACTICE, agent_ok=False,
        desc="What the practice's brain knows: how much is stored in each area and when it last learned something.")
async def brain_get(ctx, p):
    from app.agents.setup import QUESTIONS
    from app.domain.revenue.levels import practice_levels
    d = ctx.data
    ws = await ctx.ws()
    answers = (ws.get("setup") or {}).get("answers", {}) or {}
    levels = practice_levels(ws)
    live = {"archived": False}

    areas = [
        {"key": "services", "label": "Your services and fees", "count": await d.services.count(),
         "unit": "service", "latest": await _latest(d.services), "link": "/settings/rates"},
        {"key": "packages", "label": "Your three levels", "count": len(levels), "unit": "level",
         "detail": [lv["name"] for lv in levels], "latest": None, "link": "/growth"},
        {"key": "clients", "label": "Your clients and their history", "count": await d.projects.count(live),
         "unit": "project", "extra": {"contacts": await d.contacts.count()}, "latest": await _latest(d.projects), "link": "/projects"},
        {"key": "tone", "label": "Your tone of voice", "count": min(len(QUESTIONS), len([v for v in answers.values() if v])), "unit": "setup answer",
         "of": len(QUESTIONS), "extra": {"pieces": await d.content_pieces.count()}, "latest": await _latest(d.content_pieces),
         "link": "/onboarding" if ctx.role in ("owner", "admin") else "/content"},
        {"key": "calendar", "label": "Your calendar and free times", "count": await d.session_types.count(), "unit": "meeting type",
         "extra": {"upcoming": await d.sessions.count({"status": "booked", "start": {"$gte": now()}})},
         "latest": await _latest(d.sessions), "link": "/calendar"},
        {"key": "notes", "label": "Meeting notes and promises", "count": await d.meeting_notes.count(), "unit": "meeting",
         "latest": await _latest(d.meeting_notes), "link": "/promises"},
        {"key": "results", "label": "Your results and your book", "count": await d.results.count() + await d.case_studies.count(),
         "unit": "result", "extra": {"case_studies": await d.case_studies.count()}, "latest": await _latest(d.case_studies), "link": "/proof"},
    ]
    if not ctx.hide_money:
        areas.insert(7, {"key": "money", "label": "Invoices and payments", "count": await d.invoices.count(), "unit": "invoice",
                         "extra": {"payments": await d.payments.count()}, "latest": await _latest(d.payments), "link": "/payments"})
    stamps = [a["latest"] for a in areas if a.get("latest")]
    return {"practice": ws.get("name"), "areas": areas, "learned_at": max(stamps) if stamps else None,
            "total": sum(a["count"] for a in areas)}


# ---------- the brain's live activity ----------
from typing import Optional  # noqa: E402

from app.domain import perm  # noqa: E402
from app.domain.registry import ADMINS, STAFF, P  # noqa: E402

WORKING_FOR = 20 * 60   # a "started" with no end after this long no longer shows as working (seconds)


class ActivityIn(P):
    after: Optional[int] = None   # the cursor from the last answer: only entries written since
    limit: int = 40


def _event_out(e):
    return {"id": e["_id"], "at": aware(e.get("at") or e["created_at"]).isoformat(), "kind": e["kind"], "agent": e["agent"],
            "to": e.get("to"), "summary": e.get("summary") or "", "project_id": e.get("project_id"),
            "project_name": e.get("project_name"), "run_id": e.get("run_id"), "approvals": e.get("approvals", 0),
            "source": e.get("source", "office"), "seq": e.get("seq", 0)}


@action("brain.activity", "read", ActivityIn, roles=STAFF, agent_ok=False,
        desc="The brain's live activity: which employees are working, handoffs between them, and what finished.")
async def brain_activity(ctx, p: ActivityIn):
    flt = {"seq": {"$gt": p.after}} if p.after else {}
    if ctx.role not in perm.SEE_ALL:
        # Entries name clients: someone who can't see every client only sees entries about projects they can.
        mine = [x["_id"] for x in await ctx.data.projects.find(perm.visible_filter(ctx), projection={"_id": 1}, limit=5000)]
        flt["project_id"] = {"$in": mine}
    rows = await ctx.data.agent_events.find(flt, sort=[("seq", -1)], limit=max(1, min(p.limit, 100)))
    # Who is working now: their latest entry is a start (or a handoff to them) from the last few minutes.
    recent = await ctx.data.agent_events.find({"created_at": {"$gte": now() - timedelta(seconds=WORKING_FOR)}},
                                              sort=[("seq", 1)], limit=500)
    state = {}
    for e in recent:
        if e["kind"] == "started":
            state[e["agent"]] = True
        elif e["kind"] in ("finished", "needs_approval", "failed"):
            state[e["agent"]] = False
    cursor = max([e.get("seq", 0) for e in rows] + [p.after or 0])
    return {"events": [_event_out(e) for e in rows], "working": sorted(a for a, on in state.items() if on), "cursor": cursor,
            "now": now().isoformat()}


class RecordIn(P):
    kind: str                          # started | handoff | finished | needs_approval | failed
    agent: str                         # the employee's key, e.g. "lead" (see app/agents/defs.py)
    to: Optional[str] = None           # for a handoff: the employee who takes the work on
    summary: str = ""
    project_id: Optional[str] = None
    run_id: Optional[str] = None
    approvals: int = 0


@action("brain.record", "internal", RecordIn, roles=ADMINS, agent_ok=False,
        desc="Report an employee's activity from an agent running outside the office, so it shows on the brain.")
async def brain_record(ctx, p: RecordIn):
    from app.agents.activity import KINDS, record
    from app.agents.defs import AGENTS
    from app.core.util import AppError
    if p.kind not in KINDS:
        raise AppError("invalid", f"kind must be one of: {', '.join(KINDS)}.", 400)
    for k in (p.agent, p.to) if p.kind == "handoff" else (p.agent,):
        if k not in AGENTS:
            raise AppError("invalid", f"There is no employee called '{k}'.", 400)
    if p.kind == "handoff" and not p.to:
        raise AppError("invalid", "A handoff needs 'to': the employee who takes the work on.", 400)
    if p.project_id:
        await perm.project(ctx, p.project_id)
    e = await record(ctx, p.kind, p.agent, summary=p.summary, to=p.to, run_id=p.run_id, project_id=p.project_id,
                     approvals=p.approvals, source="external")
    return {"id": e["_id"] if e else None}
