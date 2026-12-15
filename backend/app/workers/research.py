"""The research runner: claims queued research runs (domain/authority/research_runs.py) and does them, a few at a time.

Runs in the worker (and in a web process that runs jobs, such as local QA mode), never in the production web
process, so a web deploy no longer kills research. A claim is a lease on the run itself (`claimed_until`), renewed while
it works. On SIGTERM the runner stops claiming, gives running work a short grace period, then hands what's left back
at once, so the next worker picks it up without waiting for the lease to run out. A run is attempted at most
MAX_ATTEMPTS times; after that the research_stale job closes it and says so.
"""
import asyncio
import logging
import os
import socket
from datetime import timedelta

from pymongo import ReturnDocument

from app.core import settings
from app.core.context import system_ctx
from app.core.util import new_id, now
from app.db import get_db
from app.domain.authority.research_runs import KINDS, LEASE_SECONDS, MAX_ATTEMPTS, execute

log = logging.getLogger("app.research.runner")
WORKER_ID = f"{socket.gethostname()}:{os.getpid()}:{new_id()[:6]}"
POLL_SECONDS = 2
STOP_GRACE_SECONDS = 20


BRAIN = ["brain_doc"]               # read by its own runner, beside everything else (start_runner)


async def claim(worker=WORKER_ID, kinds=None):
    """The oldest queued run nobody holds (or whose holder stopped renewing), now ours; None if there is none."""
    return await get_db().research_runs.find_one_and_update(
        {"status": "running", "kind": {"$in": list(kinds or KINDS)}, "attempts": {"$lt": MAX_ATTEMPTS},
         "$or": [{"claimed_until": None}, {"claimed_until": {"$lt": now()}}]},
        {"$set": {"claimed_until": now() + timedelta(seconds=LEASE_SECONDS), "claimed_by": worker}, "$inc": {"attempts": 1}},
        sort=[("started_at", 1)], return_document=ReturnDocument.AFTER)


async def run_one(run):
    ctx = system_ctx(run["workspace_id"])
    ctx.user_id = run.get("by")           # who asked for it (None for the kick-off and the weekly job)
    log.info("research run claimed", extra={"fields": {"run": run["_id"], "kind": run["kind"], "attempt": run["attempts"]}})
    from app.integrations.llm import background
    with background():
        await execute(ctx, run)


async def drain(worker=WORKER_ID) -> int:
    """Do every queued run, one after another (tests, and an admin nudge). Returns how many."""
    n = 0
    while (run := await claim(worker)) is not None:
        await run_one(run)
        n += 1
    return n


class Runner:
    """Claims queued runs while it has room (RESEARCH_CONCURRENCY). A run mostly waits on Claude and treg, so one
    worker does many at once; the AI and treg wrappers keep their own process-wide limits under that."""

    def __init__(self, concurrency=None, worker=WORKER_ID, kinds=None):
        self.kinds = kinds
        self.concurrency = max(1, concurrency or settings.RESEARCH_CONCURRENCY)
        self.worker = worker
        self.tasks = set()
        self.stopping = asyncio.Event()
        self.loop_task = None

    def start(self):
        self.loop_task = asyncio.create_task(self._loop())
        return self

    async def _loop(self):
        while not self.stopping.is_set():
            try:
                while len(self.tasks) < self.concurrency and not self.stopping.is_set():
                    run = await claim(self.worker, self.kinds)
                    if run is None:
                        break
                    t = asyncio.create_task(run_one(run))
                    self.tasks.add(t)
                    t.add_done_callback(self.tasks.discard)
            except Exception:
                log.exception("research runner could not claim")
            try:
                await asyncio.wait_for(self.stopping.wait(), POLL_SECONDS)
            except asyncio.TimeoutError:
                pass

    async def stop(self, grace=STOP_GRACE_SECONDS):
        self.stopping.set()
        if self.loop_task:
            await self.loop_task
        pending = set(self.tasks)
        if pending:
            log.info("research runner stopping", extra={"fields": {"running": len(pending)}})
            _, pending = await asyncio.wait(pending, timeout=grace)
        for t in pending:
            t.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        # Hand back what was cut off, so another worker starts it again now rather than when the lease runs out.
        await get_db().research_runs.update_many({"status": "running", "claimed_by": self.worker}, {"$set": {"claimed_until": None}})


class Runners:
    """The worker's two queues: participants' Brain documents, and everything else."""

    def __init__(self):
        rest = [k for k in KINDS if k not in BRAIN]
        self.all = [Runner(worker=f"{WORKER_ID}:main", kinds=rest), Runner(settings.BRAIN_CONCURRENCY, f"{WORKER_ID}:brain", BRAIN)]

    def start(self):
        for r in self.all:
            r.start()
        return self

    async def stop(self, grace=STOP_GRACE_SECONDS):
        await asyncio.gather(*(r.stop(grace) for r in self.all))


def start_runner():
    return Runners().start()
