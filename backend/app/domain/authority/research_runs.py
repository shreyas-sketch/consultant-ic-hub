"""Research the consultant can watch: every lookup an employee makes, shown as it happens, with what it found.

A research run is one piece of work (say, the target list). Each step is saved the moment it starts and updated when
it ends, so the screen (ResearchRun.jsx) can poll and play it live, and replay it later:
- think: Claude deciding something ("Writing searches from your brief"), with what it decided as chips;
- call:  one treg.to lookup: the tool, the provider that answered, how long it took, what it cost;
- found: what came back, as cards (title, line under it, image or logo, link, a badge).
The run also tells the Brain (agent_events) that the employee started and finished.
"""
import asyncio
import logging
import time

from app.core.util import AppError, clean, now
from app.domain.registry import STAFF, P, action

log = logging.getLogger("app.research")
_tasks = set()      # background runs in this process (kept so they aren't garbage-collected mid-run)

# Plain names for the tools a step uses (the screen shows these, with the raw id in small type).
TOOL_LABELS = {"treg.companies.search": "Company search", "treg.people.search": "People search",
               "treg.people.email.find": "Work email finder", "treg.companies.news": "Company news",
               "treg.youtube.search.videos": "YouTube search", "harvestapi.linkedin.post.search": "LinkedIn post search",
               "reapi.image-gen.gpt-image-2-5": "Image generation (GPT Image)"}


def favicon(domain: str) -> str:
    return f"https://www.google.com/s2/favicons?domain={domain}&sz=64" if domain else ""


class Trace:
    """Writes one run's steps. Never raises: research must not fail because the screen couldn't be told."""

    def __init__(self, ctx, run_id):
        self.ctx, self.run_id, self.seq, self.cost_micro = ctx, run_id, 0, 0

    async def step(self, kind, label, **fields) -> str:
        self.seq += 1
        try:
            s = await self.ctx.data.research_steps.insert(dict(fields, run_id=self.run_id, seq=self.seq, kind=kind, label=label[:200],
                                                               status=fields.get("status", "running"), t0=time.monotonic(), at=now()))
            return s["_id"]
        except Exception:
            log.exception("research step not saved")
            return ""

    async def end(self, step_id, **fields):
        if not step_id:
            return
        try:
            s = await self.ctx.data.research_steps.get(step_id)
            ms = round((time.monotonic() - (s or {}).get("t0", time.monotonic())) * 1000)
            self.cost_micro += int(fields.get("cost_micro") or 0)
            await self.ctx.data.research_steps.update({"_id": step_id}, dict(fields, status=fields.get("status", "done"), ms=ms))
        except Exception:
            log.exception("research step not updated")

    async def found(self, label, items, badge="", lane=""):
        """lane: which column of the research view the cards go into (scanned, shortlist, people, result)."""
        await self.step("found", label, items=items[:30], status="done", badge=badge, lane=lane)


async def start(ctx, agent: str, title: str, work, summary_of=lambda out: "", wait=False) -> str:
    """Start `work(trace)` in the background and return the run id at once, so the screen can watch it
    (wait=True runs it to the end first: the worker's kick-off, and tests)."""
    from app.agents.activity import record
    run = await ctx.data.research_runs.insert({"agent": agent, "title": title[:200], "status": "running", "started_at": now(),
                                               "by": getattr(ctx, "user_id", None)})
    tr = Trace(ctx, run["_id"])
    await record(ctx, "started", agent, summary=title)

    async def _history(msg):
        """A run that didn't finish shows in the employee's history too, not only the ones that did."""
        await ctx.data.agent_runs.insert({"agent": agent, "trigger": {"kind": "research", "run_id": run["_id"]}, "status": "failed",
                                          "tool_calls": [], "cost_paise": 0, "summary": f"{title}: {msg}", "user_id": getattr(ctx, "user_id", None)})

    async def go():
        try:
            out = await work(tr)
            summary = summary_of(out) or "Done."
            await ctx.data.research_runs.update({"_id": run["_id"]}, {"status": "done", "finished_at": now(), "summary": summary,
                                                                     "cost_micro": tr.cost_micro})
            await record(ctx, "finished", agent, summary=summary)
            await ctx.data.agent_runs.insert({"agent": agent, "trigger": {"kind": "research", "run_id": run["_id"]}, "status": "done",
                                              "tool_calls": [], "cost_paise": 0, "summary": summary, "user_id": getattr(ctx, "user_id", None)})
        except AppError as e:
            await ctx.data.research_runs.update({"_id": run["_id"]}, {"status": "failed", "finished_at": now(), "summary": e.message,
                                                                     "cost_micro": tr.cost_micro})
            await record(ctx, "failed", agent, summary=e.message)
            await _history(e.message)
        except Exception:
            log.exception("research run failed")
            msg = "Something went wrong. Try again in a minute."
            await ctx.data.research_runs.update({"_id": run["_id"]}, {"status": "failed", "finished_at": now(), "summary": msg})
            await record(ctx, "failed", agent, summary="Research stopped")
            await _history(msg)
    if wait:
        await go()
        return run["_id"]
    t = asyncio.create_task(go())
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return run["_id"]


def _step_out(s):
    # What the consultant may see: what was done and found. Providers, tool ids, timings and costs stay on the server
    # (Admin > research cost has the money).
    return {k: s.get(k) for k in ("seq", "kind", "label", "status", "tool", "query", "items", "badge", "chips", "error", "lane")}


class RunIn(P):
    id: str
    after: int = 0


@action("research.run", "read", RunIn, roles=STAFF, desc="One research run and its steps after `after` (for watching it live).")
async def research_run(ctx, p: RunIn):
    run = await ctx.data.research_runs.get(p.id)
    if not run:
        raise AppError("not_found", "That research run isn't here any more.", 404)
    steps = await ctx.data.research_steps.find({"run_id": run["_id"], "seq": {"$gt": p.after}}, sort=[("seq", 1)], limit=200)
    # A step still running is sent again on the next poll, so the screen sees it finish.
    upto = min([s["seq"] - 1 for s in steps if s.get("status") == "running"] or [max([s["seq"] for s in steps] or [p.after])])
    r = clean({k: run.get(k) for k in ("agent", "title", "status", "started_at", "finished_at", "summary")})
    return {"run": r | {"id": run["_id"]},
            "steps": [_step_out(s) for s in steps], "cursor": upto}


@action("research.runs", "read", roles=STAFF, desc="Recent research runs.")
async def research_runs(ctx, p):
    rows = await ctx.data.research_runs.find({}, sort=[("started_at", -1)], limit=30)
    return {"runs": [clean({k: r.get(k) for k in ("agent", "title", "status", "started_at", "finished_at", "summary")}) | {"id": r["_id"]}
                     for r in rows]}
