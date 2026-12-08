"""The brain's live activity: which employee is working, who handed work to whom, what finished.

One small log (the `agent_events` collection) that the Brain on Home plays. Every entry is one of:

    started         an employee began a piece of work
    handoff         an employee's work started another employee's (agent -> to)
    finished        the work is done and nothing waits for the consultant
    needs_approval  the work is done and something waits for the consultant's OK
    failed          the work stopped (an error, the AI budget, too long)

run_agent writes these itself (app/agents/runtime.py), so the employees in this codebase show up with no
extra work. A handoff is known two ways:
  - the run is started while another employee's work is being handled: the event dispatcher runs every
    hook inside `caused_by(event.actor)`, and a run started from inside another run inherits it;
  - or the caller says so: run_agent(..., handed_from="lead").

Agents that live outside this codebase report the same entries through the `brain.record` action
(see docs/AGENT_ACTIVITY.md). The screen reads them with `brain.activity`.
"""
import contextvars
import time
from contextlib import contextmanager

from app.core.util import now

KINDS = ("started", "handoff", "finished", "needs_approval", "failed")

# The employee whose work is being handled right now (an agent key such as "lead"), if any.
_cause: contextvars.ContextVar = contextvars.ContextVar("agent_cause", default=None)


_last_seq = 0


def next_seq():
    """A number that only goes up, so the screen can ask for "everything after N" and never miss or repeat an
    entry, even two written in the same millisecond."""
    global _last_seq
    _last_seq = max(time.time_ns() // 1000, _last_seq + 1)
    return _last_seq


def agent_of(actor):
    """'agent:lead' -> 'lead'; anything else (a person, the system, a client) -> None."""
    return actor.split(":", 1)[1] if isinstance(actor, str) and actor.startswith("agent:") else None


def current_cause():
    return _cause.get()


@contextmanager
def caused_by(actor_or_agent):
    """Everything started inside this block was set off by this employee's work."""
    agent = agent_of(actor_or_agent) or (actor_or_agent if actor_or_agent and ":" not in str(actor_or_agent) else None)
    token = _cause.set(agent)
    try:
        yield
    finally:
        _cause.reset(token)


async def record(ctx, kind, agent, summary="", to=None, run_id=None, project_id=None, approvals=0, source="office"):
    """Write one activity entry. Never raises: the brain's log must not break an employee's work."""
    if kind not in KINDS or not agent or getattr(ctx, "dry_run", False):
        return None
    try:
        from app.core.events import LOADING_HISTORY
        if LOADING_HISTORY:
            return None
        name = None
        if project_id:
            pr = await ctx.data.projects.get(project_id)
            name = pr.get("name") if pr else None
        return await ctx.data.agent_events.insert({
            "kind": kind, "agent": agent, "to": to, "summary": " ".join(str(summary or "").split())[:400],
            "run_id": run_id, "project_id": project_id, "project_name": name, "approvals": int(approvals or 0),
            "source": source, "at": now(), "seq": next_seq(),
        })
    except Exception:  # noqa: BLE001 - the log is best effort
        import logging
        logging.getLogger(__name__).exception("could not record agent activity")
        return None
