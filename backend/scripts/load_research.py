"""Load test: N practices confirm their Practice Brief at the same moment (the HVC event), and every Research Analyst
builds its target list. Measures how long each consultant waits for their first leads, what fails, and how long an
ordinary event (an enquiry) waits behind the kick-offs.

    cd backend && .venv/bin/python scripts/load_research.py [--practices 50] [--scale 0.1] [--errors 0.05] [--book]

What is real: our code end to end, from the brief.ready event through the dispatcher, the kick-off, the research
queue and runner, the AI and treg wrappers (their concurrency limits, waits and error handling), to the saved list.
What is simulated: the outside services, at the HTTP layer. Claude answers after a delay set by the request's effort,
treg after a few seconds, and a share of calls (--errors) are refused with 429 "rate limited", as a busy provider does.
Every delay is multiplied by --scale so the run is quick; the times printed are scaled back to real seconds.
The database is the in-memory one (mongomock): database speed is not what this measures.
"""
import argparse
import asyncio
import contextvars
import os
import random
import statistics
import sys
import time

os.environ.update({"QA_MODE": "true", "QA_SEED": "false", "RUN_JOBS": "false"})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))

import httpx  # noqa: E402

from app import main as server  # noqa: E402,F401  (loads the actions)
from app.core import settings  # noqa: E402
from app.core.context import Ctx  # noqa: E402
from app.core.util import new_id, now  # noqa: E402
from app.db import ensure_indexes, get_db  # noqa: E402
from app.integrations import llm, treg  # noqa: E402

# Real-world latencies in seconds (estimates: Opus 5.5 with thinking, by effort; treg lookups).
AI_SECONDS = {None: 6, "low": 8, "medium": 20, "high": 40}
TREG_SECONDS = 3.0

_fake = contextvars.ContextVar("fake", default=None)
stats = {"ai_now": 0, "ai_peak": 0, "ai_calls": 0, "ai_429": 0, "treg_now": 0, "treg_peak": 0, "treg_calls": 0, "treg_429": 0}


class Resp:
    def __init__(self, status, body, headers=None):
        self.status_code, self._b, self.headers = status, body, headers or {}
        self.text = str(body)[:200]

    def json(self):
        return self._b


class SimClient:
    """Stands in for httpx.AsyncClient: Anthropic and treg answer after a delay, some with 429."""

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, json=None, headers=None, **k):
        return await self.request("POST", url, json=json, headers=headers)

    async def get(self, url, params=None, headers=None, **k):
        return await self.request("GET", url, json=params, headers=headers)

    async def request(self, method, url, params=None, json=None, headers=None, **k):
        kind = "ai" if "anthropic.com" in url else "treg"
        stats[f"{kind}_calls"] += 1
        if random.random() < ARGS.errors:
            stats[f"{kind}_429"] += 1
            await asyncio.sleep(0.2 * ARGS.scale)
            body = {"error": {"type": "rate_limit_error", "message": "rate limited"}} if kind == "ai" else {"error": "rate_limited"}
            return Resp(429, body, {"retry-after": str(5 * ARGS.scale)})
        stats[f"{kind}_now"] += 1
        stats[f"{kind}_peak"] = max(stats[f"{kind}_peak"], stats[f"{kind}_now"])
        try:
            if kind == "ai":
                effort = ((json or {}).get("output_config") or {}).get("effort")
                await asyncio.sleep(AI_SECONDS.get(effort, 10) * random.uniform(0.7, 1.3) * ARGS.scale)
                fake, msgs = _fake.get()
                return Resp(200, {"content": fake(msgs) if fake else [{"type": "text", "text": "{}"}], "stop_reason": "end_turn",
                                  "usage": {"input_tokens": 3000, "output_tokens": 800}})
            await asyncio.sleep(TREG_SECONDS * random.uniform(0.6, 1.6) * ARGS.scale)
            return Resp(200, {"output": _fake.get(), "_treg": {}}, {"X-Treg-Cost-Micro": "20000", "X-Treg-Served-By": "sim"})
        finally:
            stats[f"{kind}_now"] -= 1


def simulate_outside_services():
    real_messages, real_treg = llm.messages, treg._call

    async def messages(size, system, msgs, tools=None, max_tokens=2000, fake=None, **kw):
        _fake.set((fake, msgs))
        return await real_messages(size, system, msgs, tools=tools, max_tokens=max_tokens, fake=fake, **kw)

    async def treg_call(ws_id, endpoint, body=None, *, fake=None, **kw):
        _fake.set(fake if fake is not None else {})
        return await real_treg(ws_id, endpoint, body, fake=fake, **kw)
    llm.messages, treg._call = messages, treg_call
    llm.live = lambda: True
    treg.live = lambda: True
    settings.ANTHROPIC_API_KEY = settings.ANTHROPIC_API_KEY or "sim"
    settings.TREG_TOKEN = "sim"
    httpx.AsyncClient = SimClient
    # Waits and pauses inside our own code are scaled like the services, so they keep their real proportions.
    settings.LLM_WAIT_SECONDS *= ARGS.scale
    for name in ("LLM_RETRY_BASE_SECONDS", "TREG_RETRY_BASE_SECONDS"):
        if hasattr(settings, name):
            setattr(settings, name, getattr(settings, name) * ARGS.scale)


async def practice(i, brief):
    from app.auth import login_phone
    from app.core.events import emit
    phone = f"+9196{i:08d}"
    await get_db().invites.insert_one({"_id": new_id(), "phone": phone, "status": "invited", "created_at": now(), "via": "admin"})
    u = await login_phone(phone)
    m = await get_db().memberships.find_one({"user_id": u["_id"]})
    b = dict(brief, consultant_name=f"Consultant {i}")
    extra = {"book": {"title": "The Delivery Playbook", "link": "https://example.com/book"}} if ARGS.book else {}
    await get_db().workspaces.update_one({"_id": m["workspace_id"]}, {"$set": {"setup.brief": b, "setup.brief_version": 1, **extra}})
    ctx = Ctx(ws_id=m["workspace_id"], user_id=u["_id"], role="owner")
    return ctx, emit


async def main():
    from test_brief import SMITA
    from app.workers.jobs import run_job
    import app.workers.research as research
    random.seed(7)
    await ensure_indexes()
    simulate_outside_services()
    ctxs = []
    for i in range(ARGS.practices):
        ctxs.append(await practice(i, SMITA))
    t0 = time.monotonic()
    for ctx, emit in ctxs:                                  # everyone confirms their brief in the same minute
        await emit(ctx, "brief.ready", {"version": 1})
    for ctx, emit in ctxs:                                  # ...and then an ordinary event each (stands for an enquiry)
        await emit(ctx, "task.completed", {"marker": True})
    research.POLL_SECONDS *= ARGS.scale
    runner = research.Runner().start()
    done = asyncio.Event()

    async def dispatcher():                                 # the worker's dispatch job: every 10 s, one at a time
        while not done.is_set():
            await run_job("dispatch")
            try:
                await asyncio.wait_for(done.wait(), 10 * ARGS.scale)
            except asyncio.TimeoutError:
                pass
    disp = asyncio.create_task(dispatcher())
    db = get_db()
    n = ARGS.practices
    limit = ARGS.timeout_real * ARGS.scale
    while time.monotonic() - t0 < limit:
        open_ = await db.research_runs.count_documents({"status": "running"})
        started = await db.research_runs.count_documents({})
        due = await db.events.count_documents({"type": "outreach.due", "processed": False})
        if started >= 2 * n and not open_ and not due:
            break
        await asyncio.sleep(0.5)
    done.set()
    await disp
    await runner.stop(grace=0)
    real = lambda secs: secs / ARGS.scale                 # noqa: E731
    out = {}
    t_brief = {e["workspace_id"]: e["created_at"].replace(tzinfo=None) for e in await db.events.find({"type": "brief.ready"}).to_list(None)}
    for kind, label in (("prospects", "Target list"), ("content_week", "Content week")):
        rows = await db.research_runs.find({"kind": kind}).to_list(None)
        ok = [r for r in rows if r["status"] == "done"]
        waits = sorted(real((r["finished_at"].replace(tzinfo=None) - t_brief[r["workspace_id"]]).total_seconds()) for r in ok)
        out[label] = {"started": len(rows), "done": len(ok), "failed": sum(1 for r in rows if r["status"] == "failed"),
                      "still running": sum(1 for r in rows if r["status"] == "running"),
                      "reasons": sorted({r.get("summary") for r in rows if r["status"] == "failed"}),
                      "wait p50 (min)": round(statistics.median(waits) / 60, 1) if waits else None,
                      "wait max (min)": round(waits[-1] / 60, 1) if waits else None}
    marks = [e for e in await db.events.find({"type": "task.completed"}).to_list(None)]
    delays = sorted(real((e["processed_at"].replace(tzinfo=None) - e["created_at"].replace(tzinfo=None)).total_seconds())
                    for e in marks if e.get("processed_at"))
    lists = await db.prospect_lists.find({}).to_list(None)
    named = [sum(1 for r in lst["rows"] if r["people"]) for lst in lists]
    print(f"\n{n} practices confirm their brief at once (scale {ARGS.scale}, {ARGS.errors:.0%} of outside calls refused with 429)\n")
    for label, o in out.items():
        print(f"{label:13} started {o['started']:3}  done {o['done']:3}  failed {o['failed']:3}  still running {o['still running']:3}   "
              f"wait for it: median {o['wait p50 (min)']} min, slowest {o['wait max (min)']} min")
        for r in o["reasons"]:
            print(f"{'':13} failed because: {r}")
    print(f"Target lists saved: {len(lists)}; companies with a named decision-maker per list: "
          f"median {statistics.median(named) if named else 0}")
    if delays:
        print(f"An ordinary event (an enquiry) waited: median {delays[len(delays) // 2] / 60:.1f} min, slowest {delays[-1] / 60:.1f} min "
              f"({len(delays)}/{len(marks)} handled)")
    else:
        print(f"An ordinary event (an enquiry): none of {len(marks)} handled in the time allowed")
    posts = await db.content_pieces.find({"drafted_by": "agent:content_strategist"}).to_list(None)
    asks = await db.approvals.find({"action": "content.publish", "status": "pending"}).to_list(None)
    per = {}
    for a in asks:
        per[a["workspace_id"]] = per.get(a["workspace_id"], 0) + 1
    print(f"Posts written: {len(posts)}; waiting for an OK: {len(asks)} ({sum(1 for v in per.values() if v == 3)}/{n} practices with all 3, "
          f"{len(asks) - len({a['args']['id'] for a in asks})} asked twice)")
    if ARGS.book:
        notes = await db.outreach.find({}).to_list(None)
        ready = {}
        for o in notes:
            ready[o["workspace_id"]] = max(ready.get(o["workspace_id"], o["created_at"]), o["created_at"])
        w = sorted(real((t.replace(tzinfo=None) - t_brief[ws].replace(tzinfo=None)).total_seconds()) / 60 for ws, t in ready.items())
        print(f"Book notes ready for {len(ready)}/{n} practices ({len(notes)} notes); from brief to notes: "
              f"median {statistics.median(w):.1f} min, slowest {w[-1]:.1f} min" if w else "Book notes: none prepared")
    print(f"Claude: {stats['ai_calls']} calls, {stats['ai_429']} refused, at most {stats['ai_peak']} at once. "
          f"treg: {stats['treg_calls']} calls, {stats['treg_429']} refused, at most {stats['treg_peak']} at once.")
    print(f"Simulated real time: {real(time.monotonic() - t0) / 60:.1f} min\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--practices", type=int, default=50)
    ap.add_argument("--scale", type=float, default=0.05)
    ap.add_argument("--errors", type=float, default=0.05)
    ap.add_argument("--book", action="store_true", help="each practice has its book in, so the people found get book notes")
    ap.add_argument("--timeout-real", dest="timeout_real", type=float, default=3 * 3600, help="give up after this many real seconds")
    ARGS = ap.parse_args()
    import logging
    logging.disable(logging.WARNING)
    asyncio.run(main())
