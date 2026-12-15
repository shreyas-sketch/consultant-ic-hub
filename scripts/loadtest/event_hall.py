"""The whole system with a hall of participants: real web server, worker, MongoDB and PDFs; only the AI is simulated.

Run by .github/workflows/event-load.yml (or by hand against a server in QA mode on a throwaway database, never production):

    python scripts/loadtest/event_hall.py --base http://127.0.0.1:8000 --people 60

Everyone signs up within a minute from one network, uploads both Brain documents, then makes documents, with the screens
polling as the real ones do. At the end everyone downloads every PDF at once. Exits 1 when a pass bar is missed.
"""
import argparse
import asyncio
import base64
import collections
import os
import random
import sys
import time

import httpx

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://127.0.0.1:8000")
ap.add_argument("--people", type=int, default=60)
ap.add_argument("--minutes", type=float, default=25)
A = ap.parse_args()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "backend"))
from app.domain.event.sample import INPUTS  # noqa: E402

took = collections.defaultdict(list)
bad = collections.Counter()
waits = collections.defaultdict(list)
asked = collections.Counter()
NICHE = b"%PDF-1.7\n% sample\n" + os.urandom(2_000_000)           # the size of a designed PDF
SCORE = b"Credibility Score: 72/100\n22 years running plants in four companies.\nCut approval time from 19 days to 3 days at a castings company.\n"


def url(data, mime):
    return f"data:{mime};base64," + base64.b64encode(data).decode()


async def call(c, label, method, path, **kw):
    t = time.monotonic()
    try:
        r = await c.request(method, path, **kw)
    except Exception as e:  # noqa: BLE001
        bad[f"{label}: {type(e).__name__}"] += 1
        return None
    took[label].append(time.monotonic() - t)
    if r.status_code >= 400:
        bad[f"{label}: {r.status_code} {r.text[:90]}"] += 1
        return None
    return r


async def act(c, name, body=None):
    r = await call(c, name, "POST", f"/api/a/{name}", json=body or {})
    return r.json() if r is not None else None


async def make(c, key, inputs, until):
    """Press Create and watch it as the page does: the feature every 2.5 s, its steps every 1.2 s, the list every 3 s."""
    if await act(c, "event.create", {"key": key, "inputs": inputs}) is None:
        return False
    t0, n = time.monotonic(), 0
    while time.monotonic() < until:
        g = await act(c, "event.get", {"key": key})
        if g and g["status"] != "writing":
            waits[key].append(time.monotonic() - t0)
            if g["status"] != "ready":
                bad[f"{key} {g['status']}: {(g['error'] or '; '.join(g['questions']))[:110]}"] += 1
            return g["status"] == "ready"
        for _ in range(2):
            if g:
                await act(c, "research.run", {"id": g["run_id"], "after": 0})
            await asyncio.sleep(1.2)
        n += 1
        await act(c, "event.list")
        if n % 12 == 0:
            await act(c, "notifications.list")
            await act(c, "approvals.list", {"status": "pending"})
    bad[f"{key}: not finished in time"] += 1
    return False


async def person(i, until):
    async with httpx.AsyncClient(base_url=A.base, timeout=90) as c:
        await asyncio.sleep(random.uniform(0, 60))
        phone, name = f"+9198{i:08d}", f"Person Number{i}"
        await call(c, "sign up", "POST", "/api/auth/signup/request", json={"phone": phone, "name": name})
        if await call(c, "sign in", "POST", "/api/auth/signup/verify", json={"phone": phone, "name": name, "code": "000000"}) is None:
            return
        for x in ("/api/auth/me",):
            await call(c, "me", "GET", x)
        await act(c, "workspace.get")
        await act(c, "event.list")
        await act(c, "workspace.update", {"profile": {"consultant_name": name, "practice_name": f"Practice {i} Advisory"}})
        t0 = time.monotonic()
        await act(c, "event.brain_upload", {"kind": "niche", "data_url": url(NICHE, "application/pdf"), "name": "niche.pdf"})
        await act(c, "event.brain_upload", {"kind": "credibility", "data_url": url(SCORE, "text/plain"), "name": "score.txt"})

        async def brain():
            while time.monotonic() < until:
                b = await act(c, "event.brain")
                if b and not b["reading"]:
                    waits["Brain, both documents"].append(time.monotonic() - t0)
                    for d in b["docs"]:
                        if d["status"] != "ready":
                            bad[f"brain {d['kind']} {d['status']}: {d['error'][:90]}"] += 1
                    return
                await asyncio.sleep(4)
        watching = asyncio.create_task(brain())
        ready = []
        for key in ("origin_story", "client_brief"):
            if await make(c, key, INPUTS[key], until):
                ready.append(key)
            j = await act(c, "event.journey")                      # the journey moves as each one is finished
            await act(c, "event.journey_seen", {"lit": (j or {}).get("new") or []})
            if j and key in ready and not j["stats"][0]["n"]:
                bad["journey: a finished document isn't on it"] += 1
        await watching
        rest = ["meeting_brief", "diagnostic", "engagement_plan", "outlook"]
        done = await asyncio.gather(*(make(c, key, INPUTS[key], until) for key in rest))
        ready += [k for k, ok in zip(rest, done) if ok]
        people_ready.append(i)
        while len(people_ready) < A.people - skipped[0] and time.monotonic() < until:      # everyone downloads at the same moment
            await asyncio.sleep(0.5)

        async def download(key):
            r = await call(c, "PDF download", "GET", f"/api/event/doc/{key}/pdf")
            if r is not None and not (r.content.startswith(b"%PDF") or r.content.startswith(b"PK")):
                bad[f"{key} PDF isn't a PDF"] += 1
        for key in ready:
            await download(key)
        await call(c, "practice book", "GET", "/api/event/book", timeout=300)      # about 70 pages, made there and then


people_ready, skipped = [], [0]


def line(label, xs):
    xs = sorted(xs)
    return f"{label:28} {len(xs):6}  median {xs[len(xs) // 2]:7.2f} s   95% within {xs[int(len(xs) * .95) - 1]:7.2f}   slowest {xs[-1]:7.2f}"


async def main():
    random.seed(7)
    until = time.monotonic() + A.minutes * 60
    t = time.monotonic()
    got = await asyncio.gather(*(person(i, until) for i in range(A.people)), return_exceptions=True)
    for e in got:
        if isinstance(e, BaseException):
            bad[f"driver: {type(e).__name__} {e}"[:120]] += 1
    print(f"\n{A.people} people, {(time.monotonic() - t) / 60:.1f} minutes\n\nWaiting for work to finish")
    for k, v in waits.items():
        print("  " + line(k, v))
    print("\nThe site's answers")
    for k, v in sorted(took.items(), key=lambda x: -len(x[1])):
        print("  " + line(k, v))
    print("\nProblems: " + ("none" if not bad else ""))
    for k, n in bad.most_common(25):
        print(f"  {n} x {k}")
    quick = sorted(x for k, v in took.items() if k.startswith(("event.", "research.", "workspace.", "notifications", "approvals")) and k != "event.brain_upload" for x in v)
    p95 = quick[int(len(quick) * .95) - 1]
    print(f"\nScreens: 95% within {p95 * 1000:.0f} ms (bar: 800 ms)")
    sys.exit(1 if bad or p95 > 0.8 else 0)


asyncio.run(main())
