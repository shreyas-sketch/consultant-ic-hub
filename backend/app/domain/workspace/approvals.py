"""Approvals: everything an agent or automation prepared that waits for the
consultant's OK. Approve runs the stored action with its idempotency key, so
approving twice (or two people at once) never sends twice."""
from datetime import timedelta
from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.domain import perm
from app.domain.registry import ACTIONS, P, action, call
from app.core.events import log, notify
from app.core.util import AppError, clean, new_id, not_found, now

EXPIRE_DAYS = 7
LIVE_PREVIEW = {"outreach.send_batch", "content.publish", "opportunities.send_pitch", "files.send"}


async def create_approval(ctx, action_name, args, preview, why, project_id=None, source="agent", agent=None,
                          automation_id=None, run_id=None, step_id=None, idem=None, agent_run_id=None, engine=None, replace_waiting=False):
    from app.core.engines import automation_engine, employee_engine, employee_name
    key = idem or f"{ctx.agent_run_id or new_id()}:{action_name}:{new_id()[:6]}"
    agent = agent or (ctx.actor.split(":", 1)[1] if ctx.actor.startswith("agent:") else None)
    if not engine:
        if agent and employee_engine(agent) != "office":
            engine = employee_engine(agent)
        elif automation_id:
            auto = await ctx.data.automations.get(automation_id)
            engine = automation_engine(auto) if auto else ACTIONS[action_name].engine
        else:
            engine = ACTIONS[action_name].engine
    doc = {"action": action_name, "args": args, "preview": preview, "why": why, "project_id": project_id, "source": source,
           "agent": agent, "employee": employee_name(agent) if agent else None, "engine": engine,
           "actor": ctx.actor, "automation_id": automation_id, "run_id": run_id, "step_id": step_id,
           "agent_run_id": agent_run_id or ctx.agent_run_id, "idempotency_key": key, "status": "pending",
           "level": ACTIONS[action_name].level, "expires_at": now() + timedelta(days=EXPIRE_DAYS)}
    try:
        a = await ctx.data.approvals.insert(doc)
    except DuplicateKeyError:
        return await ctx.data.approvals.find_one({"idempotency_key": key})
    if action_name == "files.send" and args.get("id") and not run_id:
        # One waiting send per file: a newer one replaces it, so approving everything never sends the client the same file twice.
        for old in await ctx.data.approvals.find({"action": "files.send", "args.id": args["id"], "status": "pending", "run_id": None, "_id": {"$ne": a["_id"]}}):
            if await ctx.data.approvals.find_one_and_update({"_id": old["_id"], "status": "pending"},
                                                            {"$set": {"status": "skipped", "decided_at": now(), "replaced_by": a["_id"]}}):
                await log(ctx, project_id, "approval", "Replaced by a newer draft: " + (old["preview"].get("subject") or action_name), ref=old["_id"])
    if replace_waiting and project_id:
        # The consultant asked for this one by hand: it replaces the same kind of draft still waiting for this client
        # (an older reply, update or send), so they never have to choose between two versions or get both sent.
        same = {"action": action_name, "project_id": project_id, "status": "pending", "_id": {"$ne": a["_id"]}}
        if args.get("channel"):
            same["args.channel"] = args["channel"]
        if args.get("id"):
            same["args.id"] = args["id"]       # the same file, update or task: a different one is never withdrawn
        a["replaced"] = []
        for old in await ctx.data.approvals.find(same):
            if await ctx.data.approvals.find_one_and_update({"_id": old["_id"], "status": "pending"},
                                                            {"$set": {"status": "skipped", "decided_at": now(), "replaced_by": a["_id"]}}):
                what = (old.get("preview") or {}).get("subject") or action_name
                a["replaced"].append(what)
                await log(ctx, project_id, "approval", "Replaced by the draft you asked for: " + what, ref=old["_id"])
    who = employee_name(agent) if agent else "An automation"
    what = preview.get('subject') or preview.get('summary') or action_name
    await log(ctx, project_id, "approval", (f"Prepared: {what} — waiting for your OK" if agent or automation_id else f"{who} prepared: {what} — waiting for your OK"),
              ref=a["_id"])
    await notify(ctx, f"Needs your OK: {preview.get('subject') or preview.get('summary') or action_name}", "approval", link="/approvals")
    return a


async def record_auto_sent(ctx, action_name, args, preview, why, project_id, agent, idem, result):
    """Something an employee was allowed to do without asking (the first reply to a new enquiry): kept in Approved,
    marked as sent on its own, so every message that went out has a card there. Nothing waits and no one is asked."""
    from app.core.engines import employee_engine, employee_name
    delivered = not (isinstance(result, dict) and result.get("status") == "failed")
    doc = {"action": action_name, "args": args, "preview": preview, "why": why, "project_id": project_id, "source": "agent",
           "agent": agent, "employee": employee_name(agent), "engine": employee_engine(agent), "actor": ctx.actor,
           "agent_run_id": ctx.agent_run_id, "idempotency_key": f"auto:{idem}", "status": "approved", "auto": True,
           "decided_at": now(), "delivered": delivered, "error": None, "level": ACTIONS[action_name].level,
           "result_ref": result.get("id") if isinstance(result, dict) else None}
    try:
        return await ctx.data.approvals.insert(doc)
    except DuplicateKeyError:
        return None


class ListIn(P):
    status: str = "pending"
    project_id: Optional[str] = None


@action("approvals.list", "read", ListIn, agent_ok=False, desc="Things waiting for your OK.")
async def approvals_list(ctx, p: ListIn):
    f = {"status": p.status}
    if p.project_id:
        await perm.project(ctx, p.project_id)
        f["project_id"] = p.project_id
    rows = await ctx.data.approvals.find(f, sort=[("created_at", -1)], limit=200)
    out = []
    names = {x["_id"]: x["name"] for x in await ctx.data.projects.find({"_id": {"$in": [r["project_id"] for r in rows if r.get("project_id")]}})}
    for r in rows:
        if r.get("project_id"):
            pr = await ctx.data.projects.get(r["project_id"])
            if not pr or not perm.can_see(ctx, pr):
                continue
        elif ctx.role not in perm.SEE_ALL:
            continue      # practice-wide items (book batch, content, pitches) are decided by Owners, Admins and Managers
        o = clean(r)
        if r["status"] == "pending" and r["action"] in LIVE_PREVIEW:
            # The thing itself may have been edited since it was prepared (a book note, the article, a pitch): show it as it is now.
            from app.agents.employees import rich_preview
            fresh = await rich_preview(ctx, r["action"], r.get("args"))
            if fresh:
                o["preview"] = {**(o.get("preview") or {}), **fresh}
        o["project_name"] = names.get(r.get("project_id"), "")
        out.append(o)
    return out


async def _may_decide(ctx, approval_id):
    """Deciding needs the right to act on the approval's project (checked before anything changes).
    Approvals with no project (practice-wide) are for Owners, Admins and Managers."""
    a = await ctx.data.approvals.get(approval_id)
    if not a:
        raise not_found("That item")
    if a.get("project_id"):
        await perm.project(ctx, a["project_id"], act=True)
    elif ctx.role not in perm.SEE_ALL:
        raise not_found("That item")
    return a


class DecideIn(P):
    id: str
    edits: Optional[dict] = None   # changed args, e.g. {"subject": ..., "body": ...}


@action("approvals.approve", "internal", DecideIn, agent_ok=False, desc="Approve and run a prepared action (optionally after editing it).")
async def approvals_approve(ctx, p: DecideIn):
    pending = await _may_decide(ctx, p.id)
    if p.edits and ctx.hide_money and perm.has_money_text([pending.get("preview"), pending.get("args")]):
        # They saw this draft with its amounts masked: an edit would send the mask instead of the amount.
        raise AppError("forbidden", "Money amounts are hidden for your role, so you can approve or skip this as it is, "
                                    "but not edit it. Ask the practice owner to edit it.", 403)
    # A failed item can be tried again (usually after editing it).
    a = await ctx.data.approvals.find_one_and_update({"_id": p.id, "status": {"$in": ["pending", "failed"]}},
                                                     {"$set": {"status": "executing", "decided_by": ctx.user_id}})
    if not a:
        raise AppError("gone", "This item was already handled or has expired.", 409)
    args = dict(a["args"])
    if p.edits:
        args.update({k: v for k, v in p.edits.items() if k in ("subject", "body", "channel", "message", "start", "amount_paise", "wa_params")})
    # Approving is the consultant sending it by hand (so quiet hours don't hold it back).
    actx = ctx.child(actor=a["actor"], idem_key=a["idempotency_key"], agent_run_id=a.get("agent_run_id"), via="approval")
    try:
        result = await call(actx, a["action"], args)
    except AppError as e:
        await ctx.data.approvals.update({"_id": a["_id"]}, {"status": "failed", "error": e.message, "decided_at": now(),
                                                            "args": args})
        await log(ctx, a.get("project_id"), "approval", f"Approved but failed: {a['preview'].get('subject') or a['action']} ({e.message})",
                  ref=a["_id"])
        if a.get("run_id"):
            from app.automations.engine import resume_after_approval
            await resume_after_approval(a["run_id"], True, error=e.message)
        raise
    # A message that the provider refused comes back as status "failed" (it doesn't raise).
    delivered = not (isinstance(result, dict) and result.get("status") == "failed")
    await ctx.data.approvals.update({"_id": a["_id"]}, {"status": "approved", "decided_at": now(), "edited": bool(p.edits), "error": None,
                                                        "delivered": delivered,
                                                        "result_ref": (result or {}).get("id") if isinstance(result, dict) else None})
    if a.get("run_id"):
        from app.automations.engine import resume_after_approval
        note = ", ".join(x for x in ["edited first" if p.edits else "", "" if delivered else "but the send failed"] if x)
        await resume_after_approval(a["run_id"], True, note)
    return {"ok": True, "delivered": delivered}


@action("approvals.skip", "internal", DecideIn, agent_ok=False, desc="Skip a prepared action. Nothing is sent.")
async def approvals_skip(ctx, p: DecideIn):
    await _may_decide(ctx, p.id)
    a = await ctx.data.approvals.find_one_and_update({"_id": p.id, "status": {"$in": ["pending", "failed"]}}, {"$set": {"status": "skipped", "decided_by": ctx.user_id,
                                                                                                  "decided_at": now()}})
    if not a:
        raise AppError("gone", "This item was already handled or has expired.", 409)
    await log(ctx, a.get("project_id"), "approval", "Skipped: " + (a["preview"].get("subject") or a["action"]), ref=a["_id"])
    if a.get("run_id"):
        from app.automations.engine import resume_after_approval
        await resume_after_approval(a["run_id"], False)
    if a.get("on_skip"):
        # e.g. retainer overage with "ask first": skipping means "absorb it".
        from app.domain.registry import call
        try:
            await call(ctx.child(via="approval"), a["on_skip"]["action"], a["on_skip"].get("args") or {})
        except AppError:
            pass
    return {"ok": True}

