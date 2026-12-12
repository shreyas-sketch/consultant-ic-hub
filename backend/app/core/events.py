"""Domain events (the outbox), the activity feed, audit log and notifications."""
from app.core.util import now

EVENT_TYPES = [
    "lead_form.submitted", "project.created", "project.stage_changed", "project.archived",
    "tag.added", "questionnaire.submitted", "file.sent", "file.viewed", "file.completed",
    "contract.signed", "contract.fully_signed", "invoice.sent", "payment.claimed",
    "payment.first_paid", "invoice.paid_in_full", "payment.overdue", "session.scheduled",
    "session.starting", "session.ended", "session.cancelled", "meeting.written_up", "message.received",
    "message.sent_by_hand", "task.completed", "approval.decided",
    # add-ons
    "rate.changed", "time.logged", "time.billed", "budget.threshold_reached", "budget.exceeded",
    "retainer.period_started", "retainer.usage_threshold", "retainer.period_closed", "retainer.renewal_due",
    "estimate.finalised", "quote.accepted", "estimate.converted",
    "client_task.assigned", "client_task.completed", "client_task.overdue",
    # Consultant's Office: the client journey and the fifteen outcomes
    "journey.step_started", "journey.step_completed", "plan.approved", "measure.updated", "result.recorded",
    "research.findings_ready", "update.sent", "case_study.published", "outreach.replied", "growth.next_level_due",
    "client.level_changed", "promise.due_soon", "enquiry.first_replied", "opportunity.received",
    # The Research Analyst found podcasts, events and exhibitions: the Book and PR Manager pitches them
    "opportunities.found",
    # HVC event: the Practice Brief is in place, so the team starts its first work
    "brief.ready",
    # New people on the book target list (from the Research Analyst) and a book to send them
    "outreach.due",
]


# Set only by app/demo/load.py, in its own process: history being loaded must not set off automations or employees.
LOADING_HISTORY = False


async def emit(ctx, etype: str, payload: dict = None, project_id: str = None):
    """Write a domain event. The dispatcher job picks it up (stage rules,
    automations, agent triggers, event waits)."""
    assert etype in EVENT_TYPES, etype
    if ctx.dry_run:
        return None
    from app.core.context import agent_cause
    from app.core.engines import event_engine
    actor = ctx.actor
    if actor == "system" and agent_cause.get():      # raised while an employee's work is handled: the chain stays visible
        actor = f"agent:{agent_cause.get()}"
    return await ctx.data.events.insert({
        "type": etype, "payload": payload or {}, "project_id": project_id,
        "processed": LOADING_HISTORY, "actor": actor, "engine": event_engine(etype),
    })


async def log(ctx, project_id, kind, text, ref=None, client_visible=False, meta=None, engine=None):
    """Activity feed entry on a project. Employee work is labelled by actor; every entry carries an engine."""
    if not project_id or ctx.dry_run:
        return None
    from app.core.engines import activity_engine
    return await ctx.data.activity.insert({
        "project_id": project_id, "kind": kind, "text": text, "ref": ref,
        "actor": ctx.actor, "user_id": ctx.user_id, "client_visible": client_visible,
        "agent_run_id": ctx.agent_run_id, "meta": meta or {}, "at": now(),
        "engine": engine or activity_engine(kind, ctx.actor),
    })


async def audit(ctx, action, target=None, detail=None):
    await ctx.data.audit_log.insert({"actor": ctx.actor, "user_id": ctx.user_id, "action": action,
                                     "target": target, "detail": detail or {}})


async def notify(ctx, body, kind="info", link=None, user_ids=None, roles=("owner", "admin")):
    """In-app notification to named users, or to everyone with the given roles."""
    if ctx.dry_run:
        return
    if user_ids is None:
        ms = await ctx.data.memberships.find({"role": {"$in": list(roles)}, "active": True})
        user_ids = [m["user_id"] for m in ms]
    for uid in set(u for u in user_ids if u):
        await ctx.data.notifications.insert({"user_id": uid, "kind": kind, "body": body,
                                             "link": link, "read": False})
