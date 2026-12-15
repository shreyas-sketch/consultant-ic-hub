"""Load test: every event participant at once, through the real code, with only the AI's answers simulated.

    cd backend && python scripts/load_event.py [--people 60] [--scale 0.1] [--errors 0.05]

What happens, in the worst order we expect in the hall:
1. everyone signs in and uploads both Brain documents within the same minute;
2. everyone presses Create on their Origin Story straight away, most while their documents are still being read;
3. everyone names a client and presses Create on the Client Brief within the same 30 seconds;
4. everyone presses Create on five more documents at once.
One person in five answers in a line or leaves the form empty, so the Brain has to fill it.

Real: sign-in, uploads, the actions, the queue and runner, the AI wrapper (its slots, waits and retries), the checks, saving.
Simulated: Claude, at the HTTP layer: it answers after a delay set by the request's effort, refuses a share of calls
(--errors, as 529 overloaded) and enforces the account's real limits per minute (measured 15 Dec 2026). No PDFs are made.
Every delay is multiplied by --scale; times are printed in real seconds. The database is in memory, so its speed is not
measured here (scripts/loadtest covers the web side).
"""
import argparse
import asyncio
import base64
import collections
import contextvars
import os
import random
import statistics
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--people", type=int, default=60)
ap.add_argument("--scale", type=float, default=0.1)
ap.add_argument("--errors", type=float, default=0.05)
ap.add_argument("--minutes", type=float, default=45, help="give up on a step after this many real minutes")
ARGS = ap.parse_args()

os.environ.update({"QA_MODE": "true", "QA_SEED": "false", "RUN_JOBS": "false", "EVENT_PDF_PRERENDER": "false"})
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..")]

from app.core import settings  # noqa: E402
from app.db import ensure_indexes, get_db  # noqa: E402
from app.domain.event.features import BY_KEY  # noqa: E402
from app.domain.event.sample import INPUTS  # noqa: E402
from app.integrations import llm  # noqa: E402
from tests.conftest import act, login  # noqa: E402

SECONDS = {"low": 15, "medium": 45, "high": 75, None: 60}           # what the live runs took, by effort (None: web research)
LIMITS = {"requests": 13_000, "input": 10_000_000, "output": 2_000_000}        # the account's, per minute
SIZE = {"low": (14_000, 1_500), "medium": (18_000, 4_000), "high": (60_000, 5_000), None: (30_000, 3_000)}   # tokens in and out
stats = collections.Counter()
_fake = contextvars.ContextVar("fake", default=None)
_minute = collections.deque()


class Resp:
    def __init__(self, status, body, headers=None):
        self.status_code, self._b, self.headers, self.text = status, body, headers or {}, str(body)[:200]

    def json(self):
        return self._b


def _over_limit(tin, tout) -> bool:
    t = time.monotonic()
    while _minute and t - _minute[0][0] > 60 * ARGS.scale:
        _minute.popleft()
    if len(_minute) + 1 > LIMITS["requests"] or sum(x[1] for x in _minute) + tin > LIMITS["input"] or sum(x[2] for x in _minute) + tout > LIMITS["output"]:
        return True
    _minute.append((t, tin, tout))
    return False


class Claude:
    async def post(self, url, json=None, headers=None, timeout=None, **k):
        effort = ((json or {}).get("output_config") or {}).get("effort")
        stats["calls"] += 1
        if _over_limit(*SIZE.get(effort, SIZE[None])):
            stats["over the account's limit"] += 1
            return Resp(429, {}, {"retry-after": str(5 * ARGS.scale)})
        if random.random() < ARGS.errors:
            stats["refused (529)"] += 1
            await asyncio.sleep(ARGS.scale)
            return Resp(529, {}, {"retry-after": str(5 * ARGS.scale)})
        stats["now"] += 1
        stats["peak"] = max(stats["peak"], stats["now"])
        try:
            await asyncio.sleep(SECONDS.get(effort, 60) * random.uniform(0.6, 1.6) * ARGS.scale)
        finally:
            stats["now"] -= 1
        fake, msgs = _fake.get()
        tin, tout = SIZE.get(effort, SIZE[None])
        return Resp(200, {"content": fake(msgs) if fake else [{"type": "text", "text": "{}"}], "stop_reason": "end_turn",
                          "usage": {"input_tokens": tin, "output_tokens": tout}})


def simulate():
    real = llm.messages

    async def messages(size, system, msgs, tools=None, max_tokens=2000, fake=None, **kw):
        _fake.set((fake, msgs))
        return await real(size, system, msgs, tools=tools, max_tokens=max_tokens, fake=fake, **kw)
    llm.messages, llm.live, llm._http = messages, lambda: True, lambda: Claude()
    settings.ANTHROPIC_API_KEY = "sim"
    import app.domain.event.brain_docs as bd
    import app.domain.event.engine as engine
    import app.workers.research as research
    from app.domain.workspace import brief
    for mod, names in ((settings, ("LLM_WAIT_SECONDS", "LLM_BACKGROUND_WAIT_SECONDS", "LLM_RETRY_BASE_SECONDS")), (research, ("POLL_SECONDS",)),
                       (engine, ("WRITE_RETRY_SECONDS",)), (brief, ("READ_WAIT_SECONDS",)), (bd, ("WAIT_SECONDS", "WAIT_POLL_SECONDS"))):
        for n in names:
            if hasattr(mod, n):
                setattr(mod, n, getattr(mod, n) * ARGS.scale)

    async def cover(*a, **k):
        await asyncio.sleep(25 * ARGS.scale)
        return None
    engine._cover = cover


NICHE = "# Niche Recommendation for Person {i}\nI help second-generation owners build plants that run without the founder in every meeting.\n" \
        "- \"Every decision still waits for my father and the plants stand still\"\n"
SCORE = "Credibility Score: 72/100\n22 years running plants in four companies.\nCut approval time from 19 days to 3 days at a castings company with six plant heads.\n"


def url(text):
    return "data:text/markdown;base64," + base64.b64encode(text.encode()).decode()


async def person(i):
    phone = f"+9197{i:08d}"
    await get_db().invites.insert_one({"_id": f"inv{i}", "phone": phone, "name": f"Person Number{i}", "status": "invited", "via": "event",
                                       "event": {"role": "participant", "group": "A"}})
    c = await login(phone, f"Person Number{i}", invited=False)
    ws = await get_db().workspaces.find_one({"owner_id": (await get_db().users.find_one({"phone": phone}))["_id"]})
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"profile.practice_name": f"Practice {i} Advisory", "levels": [
        {"n": n, "name": f"Level {n}", "gets": "Work", "fee_paise": n * 300000_00, "monthly": n == 3} for n in (1, 2, 3)]}})
    return c, ws["_id"], i


async def later(seconds):
    await asyncio.sleep(random.uniform(0, seconds) * ARGS.scale)


async def settle(what, query, since):
    """Wait for a step's runs, then say how long each person waited."""
    db, t0 = get_db(), time.monotonic()
    while time.monotonic() - t0 < ARGS.minutes * 60 * ARGS.scale and await db.research_runs.count_documents({**query, "status": "running", "started_at": {"$gte": since}}):
        await asyncio.sleep(0.3)
    rows = [r for r in await db.research_runs.find({**query, "started_at": {"$gte": since}}).to_list(None) if r.get("summary") != "Replaced by a newer upload"]
    waits = sorted((r["finished_at"] - r["started_at"]).total_seconds() / ARGS.scale for r in rows if r["status"] == "done")
    bad = [r for r in rows if r["status"] == "failed"]
    left = sum(1 for r in rows if r["status"] == "running")
    say = f"median {statistics.median(waits) / 60:4.1f} min, 19 in 20 within {waits[int(len(waits) * .95) - 1] / 60:4.1f}, slowest {waits[-1] / 60:4.1f}" if waits else "none finished"
    print(f"{what:34} {len(rows):4} asked  {len(waits):4} done  {len(bad):3} failed  {left:3} unfinished   {say}")
    for why, n in collections.Counter(f"{r.get('summary')} {r.get('error') or ''}".strip() for r in bad).most_common(4):
        print(f"{'':34} {n} x {why}")


async def main():
    from app.core.util import now
    from app.workers.research import start_runner
    random.seed(7)
    await ensure_indexes()
    people = [await person(i) for i in range(ARGS.people)]
    simulate()
    runner = start_runner()
    lag = []

    async def watch():                                  # how long the worker's own loop is held up (its heartbeat)
        while True:
            t = time.monotonic()
            await asyncio.sleep(0.05)
            lag.append(time.monotonic() - t - 0.05)
    w = asyncio.create_task(watch())
    print(f"\n{ARGS.people} people, {ARGS.errors:.0%} of AI calls refused, times in real minutes\n")
    t0 = now()

    async def upload(p):
        c, _, i = p
        await later(60)
        await act(c, "event.brain_upload", {"kind": "niche", "data_url": url(NICHE.format(i=i)), "name": "niche.md"})
        await act(c, "event.brain_upload", {"kind": "credibility", "data_url": url(SCORE), "name": "score.md"})
        await later(90)
        thin = i % 5 == 0
        await act(c, "event.create", {"key": "origin_story", "inputs": {"problem": "Plants waited for one man."} if thin else INPUTS["origin_story"]})
    await asyncio.gather(*(upload(p) for p in people))
    await settle("1. Brain documents read", {"kind": "brain_doc"}, t0)
    await settle("2. Origin Story", {"kind": "event_doc", "key": "origin_story"}, t0)

    async def press(p, keys, within):
        c, _, i = p
        await later(within)
        for key in keys:
            inputs = dict(INPUTS[key])
            if i % 5 == 0:
                keep = {"client_brief": ("company", "website")}.get(key, ())
                inputs = {a: b for a, b in inputs.items() if a in keep}
            await act(c, "event.create", {"key": key, "inputs": inputs})
    t1 = now()
    await asyncio.gather(*(press(p, ["client_brief"], 30) for p in people))
    await settle("3. Client Brief", {"kind": "event_doc", "key": "client_brief"}, t1)
    t2 = now()
    five = ["meeting_brief", "diagnostic", "proposal", "fee_sheet", "engagement_plan"]
    await asyncio.gather(*(press(p, five, 30) for p in people))
    await settle("4. Five documents each, at once", {"kind": "event_doc", "key": {"$in": five}}, t2)
    w.cancel()
    await runner.stop(grace=0)
    docs = await get_db().event_docs.find({}).to_list(None)
    print(f"\nDocuments: {dict(collections.Counter(d['status'] for d in docs))}")
    for q, n in collections.Counter(f"{BY_KEY[d['feature']]['name']}: {q}" for d in docs if d["status"] == "needs_more" for q in d.get("questions") or []).most_common(5):
        print(f"   asked {n} x {q}")
    print(f"Claude: {stats['calls']} calls, at most {stats['peak']} at once, {stats['refused (529)']} refused, {stats['over the account' + chr(39) + 's limit']} over the account's limit")
    print(f"Worker's loop held up: at most {max(lag):.2f} s\n")


if __name__ == "__main__":
    import logging
    logging.disable(logging.WARNING)
    asyncio.run(main())
