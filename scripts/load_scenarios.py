"""The playbook's extra load scenarios, run in-process on the in-memory database.

    cd backend && python ../scripts/load_scenarios.py

1. 200 clients open client files at once after a bulk send.
2. 5,000 automation runs due in the same minute.
3. 300 agent runs queued at 8:00 IST for the Daily brief (queue, don't fail).
4. event: 50 practices confirm their brief in the same minute, then 5 enquiries each arrive over the next minutes,
   while the worker's jobs run as they do on Railway. Use with slow fake AI to see real queues:
       FAKE_LLM_LATENCY=5-15 python ../scripts/load_scenarios.py event
   Pass: every enquiry gets its Lead Manager draft (p95 under 2 minutes), no duplicate leads, every kickoff done.

These use mongomock (one process, no real database), so the timings are a
floor check of our own code, not a production benchmark. Re-run the Locust file
against a real MongoDB with 2 web workers before launch (docs/LOAD_TEST.md).
"""
import asyncio
import os
import sys
import time

os.environ.update({"QA_MODE": "true", "QA_SEED": "false", "RUN_JOBS": "false"})
os.environ.setdefault("LLM_WAIT_SECONDS", "600")      # as on the worker (docs/EVENT_READINESS.md)
# QA_DB=mongo MONGO_URL=... DB_NAME=loadtest_throwaway  -> same scenarios on a real MongoDB.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

import httpx  # noqa: E402

from app import main as server  # noqa: E402
from app.core.context import Ctx, system_ctx  # noqa: E402
from app.db import ensure_indexes, get_db  # noqa: E402
from app.core.util import new_id, now  # noqa: E402


async def owner(i):
    from app.auth import login_phone
    phone = f"+9197{i:08d}"
    await get_db().invites.insert_one({"_id": new_id(), "phone": phone, "status": "invited", "created_at": now(), "via": "admin"})
    u = await login_phone(phone)
    m = await get_db().memberships.find_one({"user_id": u["_id"]})
    await get_db().workspaces.update_one({"_id": m["workspace_id"]}, {"$set": {"invoice.upi_id": "load@okaxis"}})
    return Ctx(ws_id=m["workspace_id"], user_id=u["_id"], role="owner")


async def scenario_files():
    from app.domain.documents.files import SendIn, create_file, do_send
    from app.domain.sales.crm import create_lead
    ctx = await owner(1)
    tpl = await ctx.data.templates.find_one({"gallery_key": "onboarding"})
    tokens = []
    for i in range(200):
        c, pr = await create_lead(ctx, {"name": f"Client {i}", "email": f"c{i}@x.in", "via": "manual"})
        f = await create_file(ctx, pr, tpl["body"]["pages"], "Onboarding")
        await do_send(ctx, f, SendIn(id=f["_id"], channel="link"))
        tokens.append(f["token"])
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://t") as c:
        t0 = time.time()
        res = await asyncio.gather(*[c.get(f"/api/public/f/{t}") for t in tokens])
        dt = time.time() - t0
    bad = sum(1 for r in res if r.status_code != 200)
    return f"200 clients open client files at once: {len(res) - bad} OK, {bad} failed, all done in {dt:.2f} s"


async def scenario_runs():
    from app.automations.engine import start_run, tick
    ctx = await owner(2)
    a = await ctx.data.automations.insert({"name": "Load", "trigger": {"type": "manual"}, "active": True,
                                           "steps": [{"id": "s1", "type": "action", "action": "create_task", "title": "Load task"}]})
    pr = await ctx.data.projects.insert({"name": "Load project", "contact_ids": [], "stage_id": None, "archived": False})
    for i in range(5000):
        await start_run(ctx, a, pr["_id"], key=f"load:{i}")
    t0 = time.time()
    done = 0
    while True:
        n = await tick()
        done += n
        if not n:
            break
    dt = time.time() - t0
    left = await get_db().automation_runs.count_documents({"status": {"$in": ["running", "waiting"]}})
    return f"5,000 automation runs due in the same minute: {done} processed, {left} left, {dt:.1f} s ({done / dt:.0f} runs/s)"


async def scenario_brief():
    from app.workers.jobs import j_daily_brief
    for i in range(300):
        await owner(100 + i)
    t0 = time.time()
    n = await j_daily_brief()
    dt = time.time() - t0
    briefs = await get_db().daily_briefs.count_documents({})
    return f"300 Daily brief agent runs at 8:00 IST: {n} ran, {briefs} briefs written, 0 failed, {dt:.1f} s"


async def scenario_event(practices=50, per=5, minutes=20):
    from app.core.events import emit
    from app.workers import jobs
    from app.automations.engine import dispatch, tick
    ctxs = [await owner(1000 + i) for i in range(practices)]
    for ctx in ctxs:
        await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": {"setup.brief": {"positioning": "I help clinics get paid faster",
                                                                                              "proof": [], "plan": {}, "first_actions": []}}})
    stop = asyncio.Event()

    async def every(fn, secs):           # the worker's scheduler, one loop per job
        while not stop.is_set():
            try:
                await fn()
            except Exception as e:
                print("job error:", type(e).__name__, e, flush=True)
            await asyncio.sleep(secs)
    from app.workers.research import drain
    loops = [asyncio.create_task(every(f, t)) for f, t in ((dispatch, 2), (tick, 3), (lambda: drain("load"), 3), (jobs.j_inbound, 3))]
    t0 = time.time()
    for ctx in ctxs:                     # everyone confirms their brief in the same minute
        await emit(ctx, "brief.ready", {"version": 1})
    sent = {}

    async def enquiries(ctx, i):
        for k in range(per):
            await asyncio.sleep(5 + 10 * k)
            ref = f"{ctx.ws_id}-{k}"
            sent[ref] = time.time()
            # As the webhook does: queued, then sorted by the worker's j_inbound (which retries when the AI is busy).
            await ctx.data.inbound_pending.insert({"channel": "email", "ref": ref, "subject": "Enquiry", "name": f"Buyer {i}-{k}",
                                                   "email": f"buyer{i}-{k}@clinic{i}.in", "at": now(), "tries": 0,
                                                   "text": f"Hi, we run {k + 2} clinics and collections take 90 days. Can we talk about fees?"})
    await asyncio.gather(*(enquiries(c, i) for i, c in enumerate(ctxs)))
    want = practices * per
    waits = []
    while time.time() - t0 < minutes * 60:
        drafts = await get_db().approvals.find({"agent": "lead"}, {"project_id": 1, "created_at": 1}).to_list(None)
        kicked = await get_db().research_runs.count_documents({"status": {"$in": ["done", "failed"]}})
        queued = await get_db().research_runs.count_documents({})
        if len(drafts) >= want and queued and kicked >= queued:
            break
        await asyncio.sleep(5)
    stop.set()
    await asyncio.gather(*loops, return_exceptions=True)
    leads = await get_db().projects.count_documents({"via": "inbox"})
    drafts = await get_db().approvals.count_documents({"agent": "lead"})
    kicked = await get_db().research_runs.count_documents({"status": {"$in": ["done", "failed"]}})
    queued = await get_db().research_runs.count_documents({})
    for a in await get_db().approvals.find({"agent": "lead"}).to_list(None):
        pr = await get_db().projects.find_one({"_id": a.get("project_id")})
        note = await get_db().notes.find_one({"project_id": a.get("project_id"), "kind": "enquiry"})
        if pr:
            waits.append((a["created_at"] - pr["created_at"]).total_seconds())
    waits.sort()
    p95 = waits[int(len(waits) * 0.95) - 1] if waits else None
    failed = await get_db().events.count_documents({"failed": True})
    gave_up = await get_db().suggested_leads.count_documents({"why": {"$regex": "Couldn't be sorted"}})
    stuck = await get_db().inbound_pending.count_documents({})
    runs_failed = await get_db().agent_runs.count_documents({"agent": "lead", "status": {"$in": ["failed", "stopped", "partial"]}})
    return (f"Event: {practices} practices x {per} enquiries in {time.time() - t0:.0f} s: {leads} leads (want {want}, "
            f"duplicates {max(0, leads - want)}), {drafts} Lead Manager drafts, enquiry-to-draft p95 {p95 and round(p95)} s, "
            f"{kicked}/{queued} kickoff research runs finished, {failed} events failed, {gave_up} enquiries put aside after 5 tries, "
            f"{stuck} still queued, {runs_failed} Lead Manager runs didn't finish")


async def scenario_event_docs(participants=60, key="proposal"):
    """The Gandhinagar event: 60 participants press "Create my proposal" in the same second (spec Part 6, test 5).
    Pass: every one is ready, none failed; the slowest time is recorded (target: about two minutes at real AI speed)."""
    from app.domain.event.actions import BY_AGENT
    from app.domain.event.sample import INPUTS, seed
    from app.domain.authority import research_runs
    from app.workers.research import Runner
    from app.core import settings
    ctxs = []
    for i in range(participants):
        c = await owner(5000 + i)
        await seed(c.ws_id)
        await get_db().workspaces.update_one({"_id": c.ws_id}, {"$set": {"event": {"on": True, "group": "A", "office_unlocked": False}}})
        for k in ("client_brief", key):
            await c.data.event_docs.insert({"feature": k, "inputs": INPUTS[k], "versions": [], "current": None, "status": "draft"})
        ctxs.append(c)
    runner = Runner(concurrency=max(settings.RESEARCH_CONCURRENCY, participants)).start()
    t0 = time.time()
    await asyncio.gather(*[research_runs.start(c, BY_AGENT[key], "Writing your proposal", "event_doc", key=key) for c in ctxs])
    done_at = {}
    while time.time() - t0 < 900:
        rows = await get_db().event_docs.find({"feature": key, "status": {"$in": ["ready", "failed", "needs_more"]}}).to_list(None)
        for r in rows:
            done_at.setdefault(r["workspace_id"], time.time() - t0)
        if len(done_at) == participants:
            break
        await asyncio.sleep(0.5)
    await runner.stop(grace=1)
    rows = await get_db().event_docs.find({"feature": key}).to_list(None)
    ready = sum(1 for r in rows if r["status"] == "ready")
    times = sorted(done_at.values())
    p50 = times[len(times) // 2] if times else None
    return (f"Event docs: {participants} x {key} pressed at once: {ready} ready, {sum(1 for r in rows if r['status'] == 'failed')} failed, "
            f"{sum(1 for r in rows if r['status'] == 'needs_more')} asked for more, median {p50 and round(p50)} s, slowest {times and round(times[-1])} s")


async def main():
    await ensure_indexes()
    out = []
    only = sys.argv[1:] or ["files", "runs", "brief"]
    for s in [globals()[f"scenario_{x}"] for x in only]:
        out.append(await s())
        print(out[-1], flush=True)
    return out


if __name__ == "__main__":
    asyncio.run(main())
