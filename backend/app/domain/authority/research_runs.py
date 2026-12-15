"""Research the consultant can watch: every lookup an employee makes, shown as it happens, with what it found.

A research run is one piece of work (say, the target list). Each step is saved the moment it starts and updated when
it ends, so the screen (ResearchRun.jsx) can poll and play it live, and replay it later:
- think: Claude deciding something ("Writing searches from your brief"), with what it decided as chips;
- call:  one treg.to lookup: the tool, the provider that answered, how long it took, what it cost;
- found: what came back, as cards (title, line under it, image or logo, link, a badge).
The run also tells the Brain (agent_events) that the employee started and finished.

Runs are a queue, not tasks in the web process (a deploy used to kill them): `start` saves the run with the name of its
work (`kind`, see KINDS), and the worker claims it with a lease it renews while it works (app/workers/research.py).
If that worker dies, the lease runs out and another worker starts the run again, once (MAX_ATTEMPTS).
"""
import importlib
import logging
import time
from datetime import timedelta

from app.core.util import AppError, clean, now
from app.domain.registry import STAFF, P, action

log = logging.getLogger("app.research")

LEASE_SECONDS = 60      # how long a claimed run stays its worker's; renewed every 20 s while it works
MAX_ATTEMPTS = 2        # a run cut off by a restart is started again once, then closed

# The work a run can do: kind -> (module, work(ctx, trace) -> out, summary(out) -> str). Names, not functions, so a
# run can be saved by the web and done by the worker.
KINDS = {"prospects": ("app.domain.authority.prospecting", "build", "_summary"),
         "event_doc": ("app.domain.event.engine", "generate", "_summary"),
         "brain_doc": ("app.domain.event.brain_docs", "work", "_summary"),
         "content_week": ("app.domain.authority.content_studio", "weekly_pack", "_summary"),
         "book_notes": ("app.domain.authority.book", "notes_run", "_notes_summary"),
         "opportunities": ("app.domain.authority.speaking", "find_run", "_find_summary")}

# Plain names for the tools a step uses (the screen shows these, with the raw id in small type).
TOOL_LABELS = {"treg.companies.search": "Company search", "treg.people.search": "People search",
               "treg.people.email.find": "Work email finder", "treg.people.email.verify": "Email check", "treg.companies.news": "Company news",
               "treg.youtube.search.videos": "YouTube search", "harvestapi.linkedin.post.search": "LinkedIn post search",
               "reapi.image-gen.gpt-image-2-5": "Image generation (GPT Image)", "google-ai.image-gen.gemini-nano-banana-2-1": "Image generation (Nano Banana)", "apollo.people.search": "People search",
               "apollo.people.bulk_enrich": "Verified email finder", "findymail.search.name": "Verified email finder",
               "web_search": "Web search"}


def favicon(domain: str) -> str:
    return f"https://www.google.com/s2/favicons?domain={domain}&sz=64" if domain else ""


class Trace:
    """Writes one run's steps. Never raises: research must not fail because the screen couldn't be told."""

    def __init__(self, ctx, run_id, seq=0):
        self.ctx, self.run_id, self.seq, self.cost_micro = ctx, run_id, seq, 0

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


# Who hands research work on, and why (the runs queue for the worker, so the event that set them off is gone by then).
_HANDED = {"daily_brief": "your brief came in", "research": "new people were added to your Book list"}


async def start(ctx, agent: str, title: str, kind: str, wait=False, join: str = "running", key: str = None, extra: dict = None) -> str:
    """Queue `kind`'s work (KINDS) and return the run id at once, so the screen can watch it while a worker does it.
    wait=True claims it and does it here, to the end (tests, and callers that need the result).
    join: a run of this kind already "running" for the practice is returned instead of starting another; with
    join="queued", only one no worker has started yet (work that arrived after a run began needs a run of its own).
    key: for work that comes in several kinds of one (an event feature), only a run with the same key is joined; it and
    `extra` are saved on the run for the work to read."""
    from app.agents.activity import current_cause, record
    if kind not in KINDS:
        raise ValueError(f"unknown research kind {kind}")
    cause = current_cause() if current_cause() != agent else None
    if kind not in ("event_doc", "brain_doc"):
        # An event practice in practice mode spends nothing on lookups and starts nothing that reaches out (domain/event/mode.py).
        from app.domain.event.mode import LOCKED_LINE, office_locked
        if await office_locked(await ctx.ws()):
            if ctx.by_hand():
                raise AppError("practice_mode", LOCKED_LINE, 409)
            return ""
    if not wait:
        # Already running for this practice (pressed twice, or pressed while the kick-off's run goes): watch that one.
        # Two at once found the same companies twice and paid twice (staging, 8 Dec).
        busy = await ctx.data.research_runs.find_one({"kind": kind, "status": "running", **({"key": key} if key else {}),
                                                      **({"claimed_by": None} if join == "queued" else {})},
                                                     sort=[("started_at", -1)])
        if busy:
            return busy["_id"]
    run = await ctx.data.research_runs.insert({"agent": agent, "title": title[:200], "status": "running", "started_at": now(),
                                               "by": getattr(ctx, "user_id", None), "kind": kind, "attempts": 0,
                                               "claimed_until": None, "claimed_by": None,
                                               "caused_by": cause, "reason": _HANDED.get(cause, "") if cause else "",
                                               **({"key": key} if key else {}), **(extra or {})})
    if cause:
        await record(ctx, "handoff", cause, to=agent, summary=title)
    await record(ctx, "started", agent, summary=title)
    if wait:
        run = await ctx.data.research_runs.find_one_and_update(
            {"_id": run["_id"]}, {"$set": {"claimed_until": now() + timedelta(seconds=LEASE_SECONDS), "claimed_by": "inline", "attempts": 1}})
        await execute(ctx, run)
    return run["_id"]


async def execute(ctx, run):
    """Do a claimed run's work and close it (done or failed). A run started again after a restart carries on numbering
    its steps, and the steps the cut-off attempt left 'running' are marked as interrupted."""
    import asyncio
    from app.agents.activity import record
    agent = run["agent"]

    async def keep_lease():         # renewed while the work goes on, so no other worker takes the run over
        while True:
            await asyncio.sleep(LEASE_SECONDS / 3)
            try:
                await ctx.data.research_runs.update({"_id": run["_id"], "status": "running", "claimed_by": run.get("claimed_by")},
                                                    {"claimed_until": now() + timedelta(seconds=LEASE_SECONDS)})
            except Exception:
                log.warning("research lease not renewed", exc_info=True)
    keeper = asyncio.create_task(keep_lease())
    try:
        await _execute(ctx, run, agent, record)
    finally:
        keeper.cancel()


async def _execute(ctx, run, agent, record):
    last = await ctx.data.research_steps.find_one({"run_id": run["_id"]}, sort=[("seq", -1)])
    tr = Trace(ctx, run["_id"], seq=(last or {}).get("seq", 0))
    if last:
        await ctx.data.research_steps.update_many({"run_id": run["_id"], "status": "running"}, {"status": "failed", "error": "Interrupted"})
        await tr.step("think", "Picking this up again after an interruption", status="done")

    def closed(**f):
        return dict(f, finished_at=now(), claimed_until=None)
    try:
        mod, fn, summ = KINDS[run["kind"]]
        m = importlib.import_module(mod)
        from app.agents.activity import caused_by
        with caused_by(agent):         # what this work sets off (the Book notes after a target list) is handed on from this employee
            out = await getattr(m, fn)(ctx, tr)
        summary = getattr(m, summ)(out) or "Done."
        await ctx.data.research_runs.update({"_id": run["_id"]}, closed(status="done", summary=summary, cost_micro=tr.cost_micro))
        await record(ctx, "finished", agent, summary=summary)
        if isinstance(out, dict) and out.get("agent_run_id"):     # the employee's own run is the line in the feed: one line, the whole story
            await ctx.data.agent_runs.update({"_id": out["agent_run_id"]}, {"summary": summary, "research_run_id": run["_id"]})
        else:
            await ctx.data.agent_runs.insert({"agent": agent, "trigger": {"kind": "research", "run_id": run["_id"]}, "caused_by": run.get("caused_by"), "reason": run.get("reason", ""), "status": "done",
                                              "tool_calls": [], "cost_paise": 0, "summary": summary, "user_id": getattr(ctx, "user_id", None)})
    except AppError as e:
        await ctx.data.research_runs.update({"_id": run["_id"]}, closed(status="failed", summary=e.message, cost_micro=tr.cost_micro))
        await record(ctx, "failed", agent, summary=e.message)
        await ctx.data.agent_runs.insert({"agent": agent, "trigger": {"kind": "research", "run_id": run["_id"]}, "caused_by": run.get("caused_by"), "reason": run.get("reason", ""), "status": "failed",
                                          "tool_calls": [], "cost_paise": 0, "summary": f"Couldn't finish \u201c{run['title']}\u201d: {e.message}",
                                          "user_id": getattr(ctx, "user_id", None)})
    except Exception as e:
        log.exception("research run failed")
        import traceback
        where = traceback.extract_tb(e.__traceback__)[-1] if e.__traceback__ else None
        # Kept for us (never shown to the consultant): what broke and where, so a failure can be traced after the logs roll over.
        diag = f"{type(e).__name__} at {where.filename.rsplit('app', 1)[-1]}:{where.lineno}" if where else type(e).__name__
        await ctx.data.research_runs.update({"_id": run["_id"]}, closed(status="failed", summary="Something went wrong. Try again in a minute.",
                                                                        error=diag[:300]))
        await record(ctx, "failed", agent, summary="Research stopped")
        await ctx.data.agent_runs.insert({"agent": agent, "trigger": {"kind": "research", "run_id": run["_id"]}, "caused_by": run.get("caused_by"), "reason": run.get("reason", ""), "status": "failed",
                                          "tool_calls": [], "cost_paise": 0, "user_id": getattr(ctx, "user_id", None),
                                          "summary": f"Couldn't finish “{run['title']}”: something went wrong on our side. Try again in a minute."})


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
