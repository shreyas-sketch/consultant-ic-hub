"""QA mode helpers: persona login, the fake outbox, moving the clock, running jobs now.

Only mounted when QA_MODE=true. Never available in production.
"""
from fastapi import APIRouter, Request, Response

from app.core.util import AppError, advance_clock, clean, now
from app.db import get_db

router = APIRouter(prefix="/api/qa", tags=["qa"])


@router.post("/login")
async def qa_login(body: dict, response: Response):
    from app.auth import default_workspace, login_phone, start_session
    from app.qa.seed import PERSONAS
    phone = PERSONAS.get(body.get("persona", "owner"))
    if not phone:
        raise AppError("invalid", "Unknown persona.", 400)
    user = await login_phone(phone)
    await start_session(response, user, await default_workspace(user))
    return {"ok": True, "persona": body.get("persona", "owner")}


@router.get("/outbox")
async def qa_outbox(limit: int = 30):
    rows = await get_db().vendor_log.find({}).sort("at", -1).to_list(min(limit, 200))
    return clean(rows)


@router.post("/clock")
async def qa_clock(body: dict):
    advance_clock(minutes=int(body.get("minutes", 0)))
    return {"now": now().isoformat()}


@router.post("/run_jobs")
async def qa_jobs():
    from app.workers.jobs import JOBS, run_job
    out = {}
    for _ in range(2):
        for n in JOBS:
            out[n] = await run_job(n, force=True)
    return out


# A short, realistic chain of employee work, written to the brain's activity log a step at a time, the same
# way an outside agent system reports through brain.record. For trying the live brain on a laptop.
CHAIN = [
    (1.0, "started", "lead", None, "Reading the new enquiry and scoring the fit"),
    (2.5, "needs_approval", "lead", None, "Scored the lead 72/100 and drafted a reply offering three call times"),
    (1.5, "handoff", "lead", "meeting", "The call is booked: prepare the call brief"),
    (0.8, "started", "meeting", None, "Preparing the call brief"),
    (2.5, "finished", "meeting", None, "Call brief ready: five questions and what they've told us so far"),
    (1.5, "handoff", "meeting", "proposal", "Draft the three-level proposal from the call notes"),
    (0.8, "started", "proposal", None, "Drafting the proposal at all three levels"),
    (3.0, "needs_approval", "proposal", None, "Drafted the proposal at all three levels. It waits for your OK"),
    (1.5, "handoff", "proposal", "followup", "Follow up if there's no reply in three days"),
    (0.8, "started", "followup", None, "Setting the follow-up"),
    (2.0, "finished", "followup", None, "Follow-up set for Friday morning"),
]


@router.post("/simulate_activity")
async def qa_simulate_activity(body: dict | None = None):
    import asyncio
    from app.agents.activity import record
    from app.core.context import system_ctx
    db = get_db()
    ws = await db.workspaces.find_one({"slug": (body or {}).get("slug", "mehta-growth")}) or await db.workspaces.find_one({})
    if not ws:
        raise AppError("not_found", "No practice to show activity for.", 404)
    ctx = system_ctx(ws["_id"])
    pr = await db.projects.find_one({"workspace_id": ws["_id"], "archived": False, "name": {"$regex": "enquiry", "$options": "i"}}) \
        or await db.projects.find_one({"workspace_id": ws["_id"], "archived": False})

    async def play():
        for wait, kind, agent, to, text in CHAIN:
            await asyncio.sleep(wait)
            await record(ctx, kind, agent, summary=text, to=to, project_id=pr["_id"] if pr else None,
                         approvals=1 if kind == "needs_approval" else 0, source="simulated")

    asyncio.get_running_loop().create_task(play())
    return {"ok": True, "steps": len(CHAIN), "seconds": sum(c[0] for c in CHAIN)}


@router.post("/event_demo")
async def qa_event_demo(body: dict, request: Request, response: Response):
    """Make the signed-in practice an event practice with the sample participant's profile, and its documents: written now
    (test AI), or loaded from a folder event_visual_check.py wrote (body.from_dir, with its cover pictures). The person also
    gets the Event room as a host."""
    import json
    import os
    from app.auth import current
    from app.core.context import system_ctx
    from app.domain.event.sample import INPUTS, seed
    from app.integrations import vendors
    user, sess = await current(request, response)
    ws_id = sess.get("ws_id")
    db = get_db()
    await seed(ws_id)
    await db.workspaces.update_one({"_id": ws_id}, {"$set": {"event": {"on": True, "group": "A", "office_unlocked": False}, "onboarded": True}})
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"event_role": "host"}})
    ctx = system_ctx(ws_id)
    await ctx.data.event_docs.hard_delete({})
    src = body.get("from_dir")
    if src and os.path.exists(os.path.join(src, "versions.json")):
        data = json.load(open(os.path.join(src, "versions.json"), encoding="utf-8"))
        for k, d in data.items():
            if body.get("only") and k not in body["only"]:
                continue
            pic = os.path.join(src, f"cover-{k}.png")
            if d["version"].get("cover") and os.path.exists(pic):
                key = await vendors.storage_put(ws_id, f"cover-{k}.png", open(pic, "rb").read(), "image/png")
                await ctx.data.uploads.insert({"_id": d["version"]["cover"], "key": key, "name": f"{k} cover", "kind": "event_cover"})
            await ctx.data.event_docs.insert({"feature": k, "inputs": d["inputs"], "versions": [d["version"]], "current": d["version"]["n"],
                                              "status": "ready", "ready_at": now()})
        return {"ok": True, "loaded": len(data)}
    for k in body.get("only") or []:
        await ctx.data.event_docs.insert({"feature": k, "inputs": INPUTS[k], "versions": [], "current": None, "status": "draft"})
    return {"ok": True, "loaded": 0}
