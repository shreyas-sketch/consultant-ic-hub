"""0004: the Consultant's Office.

1. The starter "Testimonial and referral after completion" automation becomes
   "Referral request after completion": the Case Study Writer now prepares the
   testimonial request the day a project completes, so it isn't asked for twice.
   Only automations still exactly as we shipped them are changed.
2. Agent settings for the seven new employees ("draft for approval", on).
3. Existing open projects get a client journey step from their pipeline stage.
"""
from app.core.util import new_id, now

ID = "0004_consultants_office"
NEW = ["content_strategist", "book_pr", "case_study", "client_growth", "engagement", "research", "reporting"]
STAGE_TO_STEP = {"enquiry": "enquiry", "call_booked": "first_meeting", "proposal_sent": "agreement", "contract_signed": "agreement",
                 "advance_paid": "start", "in_delivery": "delivery", "completed": "proof"}


async def up(db):
    n = 0
    async for a in db.automations.find({"key": "after_completion", "starter": True, "deleted_at": None}):
        steps = a.get("steps") or []
        kinds = [(s.get("type"), s.get("action")) for s in steps]
        if kinds == [("wait", None), ("action", "send_email"), ("wait", None), ("action", "send_email")]:
            await db.automations.update_one({"_id": a["_id"]}, {"$set": {
                "name": "Referral request after completion",
                "steps": [{"id": new_id()[:10], "type": "wait", "wait": {"kind": "time", "minutes": 10 * 1440}}, steps[3]],
                "updated_at": now()}})
            n += 1
    async for w in db.workspaces.find({}, {"_id": 1}):
        for ag in NEW:
            if not await db.agent_settings.find_one({"workspace_id": w["_id"], "agent": ag}):
                await db.agent_settings.insert_one({"_id": new_id(), "workspace_id": w["_id"], "agent": ag, "autonomy": "draft",
                                                    "instructions": "", "enabled": True, "created_at": now(), "updated_at": now(),
                                                    "deleted_at": None})
                n += 1
    stages = {}
    async for s in db.stages.find({}):
        stages[s["_id"]] = s.get("key")
    async for pr in db.projects.find({"archived": False, "journey": None, "deleted_at": None}):
        step = STAGE_TO_STEP.get(stages.get(pr.get("stage_id")))
        if step:
            await db.projects.update_one({"_id": pr["_id"]}, {"$set": {"journey": {
                "step": step, "status": "active", "since": now(), "steps": {step: {"state": "active", "started_at": now(), "by": "set from the pipeline stage"}}}}})
            n += 1
    return n
