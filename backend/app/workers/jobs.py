"""Scheduled jobs. One registry, schedules in IST, every run logged, and a
database lease lock so each job runs once even with several workers."""
import asyncio
import logging
import time
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core import settings
from app.core.context import system_ctx
from app.db import get_db
from app.core.util import IST, aware, month_key, new_id, now

log = logging.getLogger("app.jobs")
BATCH = 500             # documents per round trip when a job streams a collection
LEASE_SECONDS = 300     # renewed every 100 s while the job runs


from app.db.locks import acquire as lease, release, renew  # noqa: E402


async def workspaces():
    """Active workspace ids, streamed (never the whole collection in memory)."""
    async for w in get_db().workspaces.find({"read_only": {"$ne": True}}, {"_id": 1}).batch_size(BATCH):
        yield w


async def for_each_workspace(fn, concurrency=None):
    """Run fn(ws_id) for every active workspace, a few at a time.

    One failing workspace is logged and skipped; it never stops the others.
    Returns the sum of what fn returned (items handled).
    """
    sem = asyncio.Semaphore(concurrency or settings.JOB_WS_CONCURRENCY)
    total = 0
    pending = set()

    async def one(ws_id):
        nonlocal total
        async with sem:
            try:
                total += await fn(ws_id) or 0
            except Exception:
                log.exception("job step failed for workspace %s", ws_id)

    async for w in workspaces():
        pending.add(asyncio.create_task(one(w["_id"])))
        if len(pending) >= 4 * (concurrency or settings.JOB_WS_CONCURRENCY):
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
    if pending:
        await asyncio.wait(pending)
    return total


# ---------------- the jobs ----------------

async def j_dispatch():
    from app.automations.engine import dispatch
    return await dispatch()


async def j_tick():
    from app.automations.engine import tick
    return await tick()


async def j_outbound():
    """Send messages whose scheduled time (quiet hours, schedule send) has come."""
    from app.domain.engagement.inbox import _report_failure, deliver
    db = get_db()
    n = 0
    for q in await db.outbound_queue.find({"status": "pending", "send_at": {"$lte": now()}}).to_list(200):
        r = await db.outbound_queue.find_one_and_update({"_id": q["_id"], "status": "pending"}, {"$set": {"status": "sending", "sending_at": now()}})
        if not r:
            continue
        m = await db.messages.find_one({"_id": q["message_id"]})
        if m and m["status"] in ("scheduled", "queued"):
            ctx = system_ctx(q["workspace_id"], actor=m.get("actor") or "system")
            await deliver(ctx, m)
            n += 1
        else:
            await db.outbound_queue.update_one({"_id": q["_id"]}, {"$set": {"status": "done"}})
    # The worker stopped mid-send: it may or may not have gone out, so don't send twice. Say so instead.
    for q in await db.outbound_queue.find({"status": "sending", "$or": [{"sending_at": None}, {"sending_at": {"$lt": now() - timedelta(minutes=10)}}]}).to_list(200):
        got = await db.outbound_queue.update_one({"_id": q["_id"], "status": "sending"}, {"$set": {"status": "done"}})
        m = await db.messages.find_one({"_id": q["message_id"]}) if got.modified_count else None
        if m and m["status"] in ("scheduled", "queued"):
            why = "Sending was interrupted. Check whether it arrived, then send again."
            await db.messages.update_one({"_id": m["_id"]}, {"$set": {"status": "failed", "error": why}})
            await _report_failure(system_ctx(q["workspace_id"], actor="system"), m, why)
            n += 1
    # Client files scheduled to send.
    from app.domain.documents.files import SendIn, do_send
    for f in await db.client_files.find({"scheduled_send.schedule_at": {"$lte": now()}}).to_list(100):
        ctx = system_ctx(f["workspace_id"], actor="user")
        ctx.user_id = f["scheduled_send"].get("user_id")
        sp = dict(f["scheduled_send"])
        # Claim it (conditional), so it is sent once even if the job overlaps itself.
        got = await db.client_files.update_one({"_id": f["_id"], "scheduled_send.schedule_at": sp.get("schedule_at")},
                                               {"$set": {"scheduled_send": None}})
        if not got.modified_count:
            continue
        try:
            await do_send(ctx, f, SendIn(**{k: v for k, v in sp.items() if k in SendIn.model_fields and k != "schedule_at"}))
        except Exception as e:
            # Don't lose it silently: tell the consultant it didn't go out, and why.
            log.exception("scheduled send failed for file %s", f["_id"])
            from app.core.events import notify
            why = getattr(e, "message", None) or "Something went wrong."
            await notify(ctx, f"“{f.get('title', 'A file')}” was scheduled to send but didn't go out: {why} Open it and send again.",
                         "error", link=f"/files/{f['_id']}", user_ids=[sp.get("user_id")] if sp.get("user_id") else None)
        n += 1
    return n


async def j_sessions():
    """Holds, reminders, session.starting and session.ended events, notetaker transcripts."""
    from app.domain.engagement.inbox import send_message
    from app.domain.engagement.scheduling import cancel_session, whatsapp_reachable
    from app.core.events import emit
    from app.core.util import fmt_dt
    db = get_db()
    n = 0
    for s in await db.sessions.find({"status": "held", "hold_expires_at": {"$lt": now()}}).to_list(500):
        await cancel_session(system_ctx(s["workspace_id"]), s, by="hold expired", tell_client=False)
        n += 1
    async for s in db.sessions.find({"status": "booked", "start": {"$gt": now() - timedelta(hours=2), "$lt": now() + timedelta(days=2)}}).batch_size(BATCH):
        ctx = system_ctx(s["workspace_id"])
        st = await ctx.data.session_types.get(s["type_id"]) or {}
        start = aware(s["start"])
        for off in st.get("reminders", [1440, 60]):
            if off not in s.get("reminders_sent", []) and now() >= start - timedelta(minutes=off) and now() < start:
                if s.get("created_at") and aware(s["created_at"]) > start - timedelta(minutes=off) + timedelta(minutes=30):
                    # Booked inside this reminder's window: the booking confirmation just told them, so no "reminder" a minute later.
                    await db.sessions.update_one({"_id": s["_id"]}, {"$addToSet": {"reminders_sent": off}})
                    continue
                c = await ctx.data.contacts.get(s["contact_id"])
                ws = await ctx.ws()
                if c and await whatsapp_reachable(ctx, c, s["project_id"]):
                    await send_message(ctx, s["project_id"], c, "whatsapp", wa_template="session_reminder",
                                       wa_params=[c.get("first_name") or c["name"], ws["name"], fmt_dt(start), s.get("meet_link") or "-"],
                                       kind="reminder", idem_key=f"rem:{s['_id']}:{off}")
                if c and c.get("email"):
                    await send_message(ctx, s["project_id"], c, "email", f"Reminder: {s['title']} at {fmt_dt(start).split(', ')[-1]}",
                                       f"<p>Hi {c.get('first_name') or c['name']}, a reminder about {s['title']} on {fmt_dt(start)}.</p>"
                                       + (f"<p>Join: {s['meet_link']}</p>" if s.get("meet_link") else ""), kind="reminder",
                                       idem_key=f"rem:{s['_id']}:{off}")
                await db.sessions.update_one({"_id": s["_id"]}, {"$addToSet": {"reminders_sent": off}})
                n += 1
        if not s.get("starting_emitted") and now() >= start - timedelta(minutes=60):
            await db.sessions.update_one({"_id": s["_id"]}, {"$set": {"starting_emitted": True}})
            await emit(ctx, "session.starting", {"session_id": s["_id"], "type_key": s.get("type_key")}, s["project_id"])
    for s in await db.sessions.find({"status": {"$in": ["booked", "no_show", "completed"]}, "end": {"$lt": now()}, "ended_emitted": {"$ne": True}}).to_list(500):
        ctx = system_ctx(s["workspace_id"])
        await db.sessions.update_one({"_id": s["_id"]}, {"$set": {"ended_emitted": True, "status": "completed" if s["status"] == "booked" else s["status"]}})
        await emit(ctx, "session.ended", {"session_id": s["_id"], "type_key": s.get("type_key"), "type_id": s["type_id"]}, s["project_id"])
        n += 1
    return n


async def j_money():
    """Overdue marking (+ payment.overdue once), late fees at 30 days, invoice reminders."""
    """Each change is claimed on the live invoice item, never by saving the copy read here:
    the cursor's copy can be minutes old, and saving it would undo payments confirmed meanwhile."""
    from app.domain.billing.money import REV_BUMP, mutate_invoice, past_due
    from app.domain.registry import call
    from app.core.events import emit
    from app.core.events import log as activity_log   # not `log`: that name is this module's logger
    db = get_db()
    n = 0

    async def claim(ctx, inv_id, item_id, cond, changes, raw=None):
        """Set fields on one schedule item if it is still unpaid and `cond` still holds. True if this call did it."""
        match = {"id": item_id, "status": {"$nin": ["paid", "processing"]}, **cond}
        upd = dict(REV_BUMP, **(raw or {}))
        r = await ctx.data.invoices.update({"_id": inv_id, "schedule": {"$elemMatch": match}},
                                           {f"schedule.$.{k}": v for k, v in changes.items()}, raw=upd)
        return bool(r.modified_count)

    async for inv in db.invoices.find({"status": {"$in": ["sent", "partially_paid"]}, "deleted_at": None}).batch_size(BATCH):
        ctx = system_ctx(inv["workspace_id"])
        ws = await ctx.ws()
        lf = ws["invoice"].get("late_fee", {})
        changed = False
        for s in inv["schedule"]:
            if s["status"] in ("paid", "processing") or not s.get("due_date"):
                continue
            due = aware(s["due_date"])
            if past_due(due) and not s.get("overdue_emitted"):
                if await claim(ctx, inv["_id"], s["id"], {"overdue_emitted": {"$ne": True}}, {"overdue_emitted": True}):
                    changed = True
                    await emit(ctx, "payment.overdue", {"invoice_id": inv["_id"], "item_id": s["id"]}, inv["project_id"])
            if lf.get("enabled") and not s.get("late_fee_added_at") and not s.get("late_fee_cancelled") and now() >= due + timedelta(days=30):
                pct = min(int(lf.get("pct_bp", 0)), 1000)

                def add_fee(fresh, item_id=s["id"], pct=pct):
                    x = next((x for x in fresh["schedule"] if x["id"] == item_id), None)
                    if not x or x["status"] in ("paid", "processing") or x.get("late_fee_added_at") or x.get("late_fee_cancelled"):
                        return False
                    x["late_fee_paise"] = (x["amount_paise"] - x.get("paid_paise", 0)) * pct // 10000
                    x["late_fee_added_at"] = now()

                _, added = await mutate_invoice(ctx, inv["_id"], add_fee)
                if added:
                    changed = True
                    await activity_log(ctx, inv["project_id"], "payment", f"Late fee added on {s['label']} (once, not compounding)",
                                       ref=inv["_id"])
            for off in ws["invoice"].get("reminders", [-3, 0, 3, 7]):
                tag = f"r{off}"
                if tag not in s.get("reminded", []) and now() >= due + timedelta(days=off) and now() < due + timedelta(days=off + 1):
                    if not await claim(ctx, inv["_id"], s["id"], {"reminded": {"$ne": tag}}, {}, raw={"$push": {"schedule.$.reminded": tag}}):
                        continue
                    changed = True
                    try:
                        await call(ctx.child(idem_key=f"invrem:{inv['_id']}:{s['id']}:{off}"), "invoices.remind", {"id": inv["_id"], "item_id": s["id"]})
                    except Exception:
                        log.exception("invoice reminder failed: invoice %s item %s", inv["_id"], s["id"])
        if changed:
            n += 1
    return n


async def j_recurring():
    from app.domain.billing.money import SendInv, invoices_send, new_invoice
    db = get_db()
    t = now().astimezone(IST)
    mk = month_key()
    n = 0
    async for r in db.recurring_invoices.find({"active": True, "deleted_at": None, "last_month": {"$ne": mk}}).batch_size(BATCH):
        if r.get("last_month") == mk or t.day < r["day_of_month"]:
            continue
        if r.get("start_month") and mk < r["start_month"]:
            continue
        if r.get("end_month") and mk > r["end_month"]:
            await db.recurring_invoices.update_one({"_id": r["_id"]}, {"$set": {"active": False}})
            continue
        ctx = system_ctx(r["workspace_id"])
        pr = await ctx.data.projects.get(r["project_id"])
        if not pr or pr.get("archived"):
            continue
        claim = await db.recurring_invoices.find_one_and_update({"_id": r["_id"], "last_month": r.get("last_month")}, {"$set": {"last_month": mk}})
        if not claim:
            continue
        due = t.replace(hour=12) + timedelta(days=7)
        inv = await new_invoice(ctx, pr, r["lines"], [{"id": new_id()[:8], "label": f"Retainer {t:%B %Y}", "pct": 100,
                                                       "due": {"type": "date", "date": due.isoformat()}}], f"Retainer — {t:%B %Y}")
        await ctx.data.invoices.update({"_id": inv["_id"]}, {"recurring_id": r["_id"]})
        try:
            await invoices_send(ctx, SendInv(id=inv["_id"], channel=r.get("channel", "both")))
        except Exception as e:
            log.exception("recurring invoice %s raised but not sent", inv["_id"])
            from app.core.events import notify
            await notify(ctx, f"This month's recurring invoice was made but couldn't be sent: "
                              f"{getattr(e, 'message', None) or 'something went wrong'}. Send it from Payments.", "error",
                         link="/payments")
        n += 1
    return n


async def _agent_all(agent, **kw):
    from app.agents.runtime import AgentOff, run_agent

    async def one(ws_id):
        try:
            await run_agent(ws_id, agent, trigger={"kind": "schedule"}, **kw)
            return 1
        except AgentOff:
            return 0
    return await for_each_workspace(one, concurrency=settings.JOB_AGENT_CONCURRENCY)


async def j_daily_brief():
    return await _agent_all("daily_brief")


async def j_followup():
    return await _agent_all("followup")


async def j_collections():
    return await _agent_all("collections")


async def _each_ws(fn):
    return await for_each_workspace(fn)


async def j_budgets():
    from app.domain.billing.budgets import check_all
    return await _each_ws(check_all)


async def j_retainers():
    from app.domain.billing.retainers import run_all
    return await _each_ws(run_all)


async def j_recurring_tasks():
    from app.domain.billing.retainers import recurring_tasks
    return await _each_ws(recurring_tasks)


async def j_client_tasks():
    from app.domain.engagement.client_tasks import run_due
    return await _each_ws(run_due)


# ---------------- Consultant's Office ----------------

async def j_journey():
    """Every 15 minutes: the client journey's time-based moves and every once-only alert."""
    from app.domain.journey.journey import sweep
    return await _each_ws(lambda ws_id: sweep(system_ctx(ws_id)))


async def _once(ws_id, key):
    """Claim a periodic job for one practice and one period. The job runs on more than one day (so a worker
    restart on the day doesn't skip the week or month), and this makes sure it does its work once."""
    from pymongo.errors import DuplicateKeyError
    try:
        await system_ctx(ws_id).data.alerts.insert({"key": f"{ws_id}:job:{key}", "kind": "job_run", "text": key, "at": now(),
                                                    "seen": True, "silent": True})
        return True
    except DuplicateKeyError:
        return False


async def j_weekly_updates():
    """Fridays (Saturday as a catch-up): the Reporting Analyst drafts each client-in-delivery's weekly update."""
    from app.agents.runtime import AgentOff, run_agent
    from app.domain.success.updates import projects_in_delivery, week_key

    async def one(ws_id):
        ctx = system_ctx(ws_id)
        n = 0
        if not await _once(ws_id, f"updates:{week_key()}"):
            return 0
        for pr in await projects_in_delivery(ctx):
            try:
                await run_agent(ws_id, "reporting", trigger={"kind": "schedule", "week": week_key()}, project_id=pr["_id"],
                                idem_prefix=f"upd:{pr['_id']}:{week_key()}")
                n += 1
            except AgentOff:
                break
        return n
    return await for_each_workspace(one, concurrency=settings.JOB_AGENT_CONCURRENCY)


async def j_content_weekly():
    """Mondays (to Wednesday as a catch-up): the Content Strategist drafts the week's piece, once a week."""
    from app.agents.runtime import AgentOff, run_agent
    from app.domain.authority.content import week_of

    async def one(ws_id):
        if not await _once(ws_id, f"content:{week_of()}"):
            return 0
        if await get_db().content_pieces.find_one({"workspace_id": ws_id, "week": week_of(), "deleted_at": None}):
            return 0        # this week's posts already exist (made at kickoff, or by hand): never a second set for the same week
        ws = await get_db().workspaces.find_one({"_id": ws_id}, {"setup.brief": 1})
        if ((ws or {}).get("setup") or {}).get("brief"):       # practices with a brief get the researched week with pictures (queued)
            from app.domain.authority import content_studio
            await content_studio.start(system_ctx(ws_id))
            return 1
        try:
            await run_agent(ws_id, "content_strategist", trigger={"kind": "schedule"})
            return 1
        except AgentOff:
            return 0
    return await for_each_workspace(one, concurrency=settings.JOB_AGENT_CONCURRENCY)


async def j_book_monthly():
    """The 1st of the month (to the 7th as a catch-up): the Book and PR Manager prepares the month's batch, once a month."""

    async def one(ws_id):
        from app.core.context import system_ctx
        from app.domain.authority.prospecting import book_ready
        from app.domain.authority.research_runs import start
        ctx = system_ctx(ws_id)
        if not book_ready(await ctx.ws()) or not await _once(ws_id, f"book:{month_key()}"):
            return 0
        await start(ctx, "book_pr", "Drafting this month's book notes", "book_notes", join="queued")   # in the worker
        return 1
    return await for_each_workspace(one, concurrency=settings.JOB_AGENT_CONCURRENCY)


async def j_book_sweep():
    """Every 15 minutes: any practice whose book flow has something left to do (people on its target lists not yet on
    the Book and PR list, or people due a note this month with the book in) gets it done, with no button to press:
    accounts made before the flow was automatic, a book added later, a lookup that failed, a new month. Only practices
    with target lists or a book are looked at, and only queries until one has work."""
    from app.domain.authority.book import notes_due
    from app.domain.authority.research_runs import start
    db = get_db()
    ids = set(await db.prospect_lists.distinct("workspace_id", {"deleted_at": None}))
    ids |= set(await db.workspaces.distinct("_id", {"book.title": {"$nin": [None, ""]}, "read_only": {"$ne": True}}))
    sem = asyncio.Semaphore(settings.JOB_WS_CONCURRENCY)

    async def one(ws_id):
        async with sem:
            try:
                ctx = system_ctx(ws_id)
                if await _book_stuck(ws_id):
                    return 0
                why = await notes_due(ctx)
                if not why:
                    return 0
                await start(ctx, "book_pr", "Adding people to your Book and PR list" if why == "people to add" else "Drafting book notes",
                            "book_notes", join="queued")
                return 1
            except Exception:
                log.exception("book sweep failed for workspace %s", ws_id)
                return 0
    return sum(await asyncio.gather(*(one(w) for w in ids)))


async def _book_stuck(ws_id) -> bool:
    """Three book runs in a row failed: stop retrying every 15 minutes (each try pays for lookups) and tell the
    consultant once. It tries again 6 hours after the last failure, or as soon as a run succeeds (the button still works)."""
    db = get_db()
    last = await db.research_runs.find({"workspace_id": ws_id, "kind": "book_notes", "status": {"$in": ["done", "failed"]}},
                                       {"status": 1, "finished_at": 1}).sort("started_at", -1).limit(3).to_list(3)
    if len(last) < 3 or any(r["status"] != "failed" for r in last):
        return False
    if aware(last[0].get("finished_at") or now()) < now() - timedelta(hours=6):
        return False
    if await _once(ws_id, f"book_stuck:{last[0]['_id']}"):      # told once per stuck spell
        from app.core.events import notify
        await notify(system_ctx(ws_id), "Your Book and PR Manager couldn't finish its last three runs, so it has paused for a few hours. "
                                        "Nothing went out. You can still start it from Book.", "alert", link="/book")
    return True


async def j_revive_quarterly():
    """In the first week of each quarter: one fresh message to lost leads (No budget / No reply), once per quarter."""
    from pymongo.errors import DuplicateKeyError

    from app.agents.runtime import AgentOff, run_agent
    from app.core import limits
    from app.domain.revenue.pipeline import quarter_of
    t = now().astimezone(IST)
    if t.month not in (1, 4, 7, 10) or t.day > 7:
        return 0

    async def one(ws_id):
        ctx = system_ctx(ws_id)
        if not await limits.value(ws_id, "lead_revival"):
            return 0
        try:
            await ctx.data.alerts.insert({"key": f"{ws_id}:revive:{quarter_of()}", "kind": "revival", "text": "Quarterly revival",
                                          "at": now(), "seen": True, "silent": True})
        except DuplicateKeyError:
            return 0
        try:
            await run_agent(ws_id, "followup", trigger={"kind": "revival"}, instruction="Bring back lost leads.",
                            idem_prefix=f"revive:{quarter_of()}")
            return 1
        except AgentOff:
            return 0
    return await for_each_workspace(one, concurrency=settings.JOB_AGENT_CONCURRENCY)


async def build_export(ex):
    """Job: build one queued ZIP (claimed once, so two workers don't both build it)."""
    import zipfile

    from app.integrations import vendors
    from app.core.context import system_ctx
    from app.db import get_db
    from app.services.pdf import invoice_pdf
    from app.core.events import notify
    from app.domain.billing.timebill import io, now, timedelta
    db = get_db()
    got = await db.exports.find_one_and_update({"_id": ex["_id"], "status": "queued"}, {"$set": {"status": "building", "started_at": now()}})
    if not got:
        return False
    ctx = system_ctx(ex["workspace_id"])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for iid in ex["invoice_ids"]:
            inv = await ctx.data.invoices.get(iid)
            if inv:
                z.writestr(f"{(inv.get('number') or iid).replace('/', '-')}.pdf", await invoice_pdf(ctx, inv))
    key = await vendors.storage_put(ex["workspace_id"], f"invoices-{now():%Y%m%d-%H%M}.zip", buf.getvalue(), "application/zip", count=False)
    await db.exports.update_one({"_id": ex["_id"]}, {"$set": {"status": "ready", "key": key, "ready_at": now(),
                                                              "expires_at": now() + timedelta(days=7)}})
    await notify(ctx, f"Your ZIP of {ex['count']} invoice{'s' if ex['count'] != 1 else ''} is ready.", "export",
                 link=f"/api/exports/{ex['_id']}", user_ids=[ex.get("requested_by")] if ex.get("requested_by") else None)
    return True



async def j_blueprint_ads():
    from app.domain.event import blueprint_ads
    return await blueprint_ads.run_queued()


async def j_exports():
    n = 0
    for ex in await get_db().exports.find({"status": "queued", "deleted_at": None}).to_list(50):
        try:
            n += 1 if await build_export(ex) else 0
        except Exception:
            log.exception("export %s failed", ex["_id"])
            await get_db().exports.update_one({"_id": ex["_id"]}, {"$set": {"status": "failed"}})
    return n


async def j_housekeeping():
    db = get_db()
    # Approvals expire after 7 days (across all workspaces: a housekeeping job, not an action).
    n = (await db.approvals.update_many({"status": "pending", "expires_at": {"$lt": now()}}, {"$set": {"status": "expired"}})).modified_count
    await db.otp_codes.delete_many({"expires_at": {"$lt": now() - timedelta(days=1)}})
    return n


async def j_project_dates():
    """Start runs for project start/end date triggers (with offset)."""
    from app.automations.engine import start_run
    db = get_db()
    today = now().astimezone(IST).date()
    n = 0
    async for a in db.automations.find({"active": True, "deleted_at": None, "trigger.type": {"$in": ["project.start_date", "project.end_date"]}}).batch_size(BATCH):
        ctx = system_ctx(a["workspace_id"])
        field = "start_date" if a["trigger"]["type"] == "project.start_date" else "end_date"
        target = (today - timedelta(days=int(a["trigger"].get("offset_days", 0)))).isoformat()
        for pr in await ctx.data.projects.find({field: {"$regex": f"^{target}"}, "archived": False}):
            if await start_run(ctx, a, pr["_id"], key=f"{a['_id']}:{pr['_id']}:{field}:{target}"):
                n += 1
    return n


async def j_inbox_finder():
    """Watch the consultants' connected inboxes and Instagram DMs; every new message goes to the enquiry hub
    (a client's reply lands on their thread, a new enquiry becomes a lead the Lead Manager answers)."""
    from app.domain.sales.hub import intake
    from app.domain.workspace.connections import mark
    from app.integrations import composio_channels, unipile, vendors
    db = get_db()
    n = 0
    sem = asyncio.Semaphore(settings.JOB_WS_CONCURRENCY)

    async def one(conn):
        nonlocal n
        if conn["provider"] != "whatsapp_own" and conn.get("last_scan") and aware(conn["last_scan"]) > now() - timedelta(seconds=170):
            return          # WhatsApp is checked every minute; email and Instagram stay at every 3 (their APIs count each look)
        async with sem:
            from app.domain.event.mode import office_live
            if not await office_live(conn["workspace_id"]):
                return      # an event practice in practice mode: its inboxes aren't turned into leads and replies
            ctx = system_ctx(conn["workspace_id"])
            # WhatsApp starts a quarter of an hour before it was linked: a message sent while linking is still answered.
            # Email starts when the inbox was linked: yesterday's real mail never turns into leads and drafts on day one.
            first = aware(conn.get("created_at") or now()) - timedelta(minutes=15 if conn["provider"] == "whatsapp_own" else 0)
            since = aware(conn.get("last_scan") or first)
            try:
                if conn["provider"] == "whatsapp_own":
                    msgs = await unipile.recent_messages(conn, since - timedelta(minutes=2))
                elif conn["provider"] == "instagram":
                    msgs = await composio_channels.instagram_threads(conn) if vendors.mode("instagram") == "composio" else []
                else:
                    msgs = await vendors.inbox_new_messages(conn, since)
            except Exception as e:
                log.warning("inbox could not read connection %s", conn["_id"], exc_info=True)
                if conn.get("via") == "composio" and getattr(e, "code", "") == "reconnect":
                    await mark(ctx, conn, False)       # revoked or expired: Settings says so, and the consultant is told once
                return
            if conn.get("via") == "composio":
                await mark(ctx, conn, True)            # working again (linked again, or a passing fault)
            await db.connections.update_one({"_id": conn["_id"]}, {"$set": {"last_scan": now()}})
            if conn["provider"] == "instagram" and not conn.get("last_scan"):
                # Instagram has no "since": the first look only notes what is already there, so old DMs aren't answered.
                from pymongo.errors import DuplicateKeyError
                for m in msgs:
                    try:
                        await ctx.data.inbound_seen.insert({"key": f"instagram:{m['id']}", "at": now()})
                    except DuplicateKeyError:
                        pass
                return
            for m in msgs:
                if conn["provider"] == "whatsapp_own":
                    q = {"channel": "whatsapp", "ref": m["id"], "text": m["text"], "name": m["name"],
                         "phone": unipile.sender_phone(m["sender_id"] or m["chat_id"]), "route": {"chat_id": m["chat_id"]}}
                elif conn["provider"] == "instagram":
                    q = {"channel": "instagram", "ref": m["id"], "text": m["text"], "name": m.get("from_name") or "", "ig_id": m.get("from_id") or "",
                         "route": {"conversation_id": m.get("conversation_id")}}
                else:
                    frm = m.get("from", "")
                    q = {"channel": "email", "ref": m["id"], "text": m.get("snippet", ""), "name": m.get("from_name") or frm.split("<")[0].strip().strip('"'),
                         "email": (frm.split("<")[-1].rstrip(">") if "<" in frm else frm).strip().lower(), "subject": m.get("subject", ""),
                         "route": {"thread_id": m.get("thread_id")}}
                    if q["email"] and q["email"] == (conn.get("account") or "").strip().lower():
                        continue        # mail from the consultant's own address (our booking or reminder email to them, say): not a client writing in
                try:
                    out = await intake(ctx, q["channel"], q["ref"], q["text"], name=q.get("name") or "", phone=q.get("phone") or "",
                                       email=q.get("email") or "", ig_id=q.get("ig_id") or "", subject=q.get("subject") or "", route=q.get("route"))
                    n += 1 if out.get("lead") else 0
                except Exception:
                    # This inbox won't show the message again (we read from last_scan on): queue it, so it is tried again.
                    log.warning("inbox message not handled yet; queued to try again", exc_info=True)
                    await ctx.data.inbound_pending.insert(dict(q, at=now(), tries=1))
    conns = await db.connections.find({"provider": {"$in": ["gmail", "outlook", "instagram", "whatsapp_own"]}, "lead_finder": True, "deleted_at": None}).to_list(None)
    await asyncio.gather(*(one(c) for c in conns))
    return n


async def j_inbound():
    """Messages the webhooks queued (inbound_pending): sorted here, where the AI can wait its turn. One that fails is tried
    again on the next run (up to 5 times), then left for the consultant with a note: never dropped silently."""
    from app.domain.sales.hub import intake
    db = get_db()
    n = 0
    sem = asyncio.Semaphore(settings.JOB_WS_CONCURRENCY)

    async def one(q):
        nonlocal n
        async with sem:
            ctx = system_ctx(q["workspace_id"])
            try:
                await intake(ctx, q["channel"], q["ref"], q["text"], name=q.get("name") or "", phone=q.get("phone") or "",
                             email=q.get("email") or "", ig_id=q.get("ig_id") or "", subject=q.get("subject") or "", route=q.get("route"))
                await db.inbound_pending.delete_one({"_id": q["_id"]})
                n += 1
            except Exception:
                log.warning("queued message not handled yet", exc_info=True)
                tries = int(q.get("tries") or 0) + 1
                if tries >= 5:
                    await db.inbound_pending.delete_one({"_id": q["_id"]})
                    await ctx.data.suggested_leads.insert({"msg_id": f"{q['channel']}:{q['ref']}", "status": "new", "via": q["channel"],
                                                           "why": "Couldn't be sorted automatically: please look",
                                                           "lead": {"name": q.get("name") or q.get("phone") or "", "phone": q.get("phone") or "",
                                                                    "message": (q.get("text") or "")[:2000], "source": q["channel"].capitalize()}})
                else:
                    await db.inbound_pending.update_one({"_id": q["_id"]}, {"$set": {"tries": tries}})
    rows = await db.inbound_pending.find({}).sort("at", 1).to_list(300)
    await asyncio.gather(*(one(q) for q in rows))
    return n


async def j_connection_health():
    """Accounts connected through Composio (Gmail, Outlook, Instagram, LinkedIn) that stopped working (expired, revoked
    in Google or Meta, removed) show as Disconnected in Settings, and the consultant is told once; one that works again
    shows as connected. WhatsApp needs no check: Unipile tells us itself (its account.status webhook)."""
    from app.domain.workspace.connections import mark
    from app.integrations import composio
    if not composio.configured():
        return 0
    db = get_db()
    n = 0
    sem = asyncio.Semaphore(settings.JOB_WS_CONCURRENCY)

    async def one(c):
        nonlocal n
        async with sem:
            ok = await composio.health(c["composio_account_id"])
            if ok is not None and await mark(system_ctx(c["workspace_id"]), c, ok):
                n += 1
    conns = await db.connections.find({"via": "composio", "deleted_at": None, "composio_account_id": {"$nin": [None, ""]}}).to_list(None)
    await asyncio.gather(*(one(c) for c in conns))
    return n


async def j_research_stale():
    """Research that can't finish would show 'working' forever. Closed, and the consultant told to start it again:
    - a run whose worker died twice (the runner starts a cut-off run again once; research_runs.MAX_ATTEMPTS);
    - a run nobody is working on that has shown nothing new for 10 minutes (no worker running, or an old in-process run).
    A run a worker still holds (its lease is current) is left alone, however long it takes."""
    from app.domain.authority.research_runs import MAX_ATTEMPTS
    db = get_db()
    n = 0
    cut = now() - timedelta(minutes=10)
    async for r in db.research_runs.find({"status": "running", "$or": [{"claimed_until": None}, {"claimed_until": {"$lt": now()}}]}):
        if (r.get("attempts") or 0) < MAX_ATTEMPTS or not r.get("kind"):
            last = await db.research_steps.find_one({"run_id": r["_id"]}, sort=[("seq", -1)])
            if aware((last or {}).get("at") or r["started_at"]) >= cut:
                continue
        msg = "This was interrupted before it finished. Nothing was lost; please start it again."
        await db.research_runs.update_one({"_id": r["_id"], "status": "running"}, {"$set": {"status": "failed", "finished_at": now(), "summary": msg,
                                                                                             "claimed_until": None}})
        await db.research_steps.update_many({"run_id": r["_id"], "status": "running"}, {"$set": {"status": "failed", "error": "Interrupted"}})
        n += 1
    return n


async def j_notetaker():
    """Calls the notetaker is in or was in (started in the last 6 hours). Each one is asked where it is, every 2 minutes:
    - done with a recording: the call is written up at once, even when it ended before its booked end;
    - waiting to be let in: the consultant is told once to click Admit;
    - left with no recording: the consultant is told why in plain words, and asked for their notes straight away.
    (Recall's webhook writes a call up sooner when it's set up; this works without it.)"""
    from app.core.events import notify
    from app.domain.engagement.scheduling import notetaker_gave_up, notetaker_write_up
    from app.integrations import vendors
    db = get_db()
    n = 0
    sem = asyncio.Semaphore(max(1, settings.NOTETAKER_CONCURRENCY))

    async def one(s):
        nonlocal n
        nt = s.get("notetaker") or {}
        async with sem:
            st = await vendors.meetbot_state(nt["bot_id"])
            try:
                if st["code"] in ("done", "call_ended", "recording_done", "analysis_done") and st["recorded"] and await notetaker_write_up(s):
                    n += 1
                    return
            except Exception:
                log.warning("notetaker write-up failed for session %s", s["_id"], exc_info=True)
                return
            ctx = system_ctx(s["workspace_id"])
            if st["code"] == "in_waiting_room" and not nt.get("admit_nudged"):
                since = aware(datetime.fromisoformat(st["since"].replace("Z", "+00:00"))) if st.get("since") else now()
                if now() - since >= timedelta(seconds=60):
                    got = await db.sessions.update_one({"_id": s["_id"], "notetaker.admit_nudged": {"$ne": True}}, {"$set": {"notetaker.admit_nudged": True}})
                    if got.modified_count:
                        await notify(ctx, f"Your notetaker is waiting to be let into \u201c{s.get('title') or 'your call'}\u201d. "
                                          "In Google Meet, click Admit so it can record the call.", "notetaker", link=f"/projects/{s['project_id']}")
                return
            if (st["code"] in ("done", "fatal") and not st["recorded"]) or (
                    st["code"] in ("done", "fatal", "unknown") and aware(s["end"]) < now() - timedelta(minutes=60)):
                why = vendors.BOT_WHY.get(st.get("sub_code") or "", "The notetaker couldn't record this call.")
                if await notetaker_gave_up(s, why):
                    n += 1

    rows = await db.sessions.find({"notetaker.bot_id": {"$exists": True, "$ne": None}, "notetaker.written": {"$ne": True}, "status": {"$ne": "cancelled"},
                                   "start": {"$gte": now() - timedelta(hours=6), "$lte": now()}}).to_list(500)
    await asyncio.gather(*(one(s) for s in rows))
    return n


JOBS = {
    "dispatch": (j_dispatch, "every 10 s", "Process events (stage rules, automations, employee triggers, the client journey)"),
    "tick": (j_tick, "every 30 s", "Run due automation steps"),
    "outbound": (j_outbound, "every 30 s", "Send scheduled messages and files"),
    "sessions": (j_sessions, "every 1 min", "Holds, reminders, session start/end"),
    "money": (j_money, "hourly", "Overdue, late fees, invoice reminders"),
    "recurring": (j_recurring, "daily 09:05 IST", "Monthly retainer invoices"),
    "project_dates": (j_project_dates, "daily 07:30 IST", "Project start/end date automations"),
    "daily_brief": (j_daily_brief, "daily 07:45 IST", "Daily brief for every practice"),
    "followup": (j_followup, "daily 08:00 IST", "Follow-up Executive"),
    "collections": (j_collections, "daily 10:00 IST", "Accounts Manager"),
    "inbox_finder": (j_inbox_finder, "every 1 min (WhatsApp; email and Instagram every 3)", "New messages in connected inboxes and Instagram, into the enquiry hub"),
    "inbound": (j_inbound, "every 15 s", "Sort messages the webhooks queued (WhatsApp), retrying when the AI is busy"),
    "connection_health": (j_connection_health, "every 15 min", "Show connected accounts that stopped working as Disconnected, and say so once"),
    "book_sweep": (j_book_sweep, "every 15 min", "Finish any practice's book flow left undone: people onto the Book and PR list, then this month's notes"),
    "research_stale": (j_research_stale, "every 2 min", "Close research a restart cut off, so it never shows 'working' forever"),
    "notetaker": (j_notetaker, "every 2 min", "Write up calls once the notetaker's transcript is ready"),
    "housekeeping": (j_housekeeping, "hourly", "Expire approvals, clean codes"),
    "budgets": (j_budgets, "hourly", "Budget cycles, resets and alerts"),
    "retainers": (j_retainers, "hourly", "Close retainer periods, invoices, renewals"),
    "recurring_tasks": (j_recurring_tasks, "hourly", "Next occurrence of repeating tasks"),
    "client_tasks": (j_client_tasks, "hourly", "Client task reminders and overdue"),
    "exports": (j_exports, "every 1 min", "Build invoice ZIPs"),
    "blueprint_ads": (j_blueprint_ads, "every 1 min", "Build the LinkedIn Ads view of newly added LinkedIn Client Blueprints"),
    "journey": (j_journey, "every 15 min", "Client journey moves and once-only alerts"),
    "weekly_updates": (j_weekly_updates, "Fridays 16:00 IST (Saturday catch-up), once a week", "Reporting Analyst: weekly client updates"),
    "content_weekly": (j_content_weekly, "Mondays 09:30 IST (to Wednesday as catch-up), once a week", "Content Strategist: this week's piece"),
    "book_monthly": (j_book_monthly, "1st of the month 10:30 IST (to the 7th as catch-up), once a month", "Book and PR Manager: the monthly book batch"),
    "revive_quarterly": (j_revive_quarterly, "daily 09:40 IST (acts in a quarter's first week)", "Follow-up Executive: bring back lost leads"),
}


async def _keep_lease(name, seconds):
    """Renew the job's lease while it runs, so a long job is never picked up twice."""
    while True:
        await asyncio.sleep(seconds / 3)
        await renew(name, seconds)


async def run_job(name, force=False):
    fn, sched, label = JOBS[name]
    lock = f"job:{name}"
    if not await lease(lock, LEASE_SECONDS):
        return {"ok": False, "skipped": "running elsewhere"}
    db = get_db()
    rid = new_id()
    t0 = time.time()
    keeper = asyncio.create_task(_keep_lease(lock, LEASE_SECONDS))
    await db.job_runs.insert_one({"_id": rid, "job": name, "started_at": now(), "status": "running"})
    try:
        from app.integrations.llm import background
        with background():                      # nobody waits on a screen: queue for the AI, and retry, rather than fail
            n = await fn()
        secs = round(time.time() - t0, 2)
        await db.job_runs.update_one({"_id": rid}, {"$set": {"status": "ok", "items": n, "seconds": secs}})
        if n:
            log.info("job done", extra={"fields": {"job": name, "items": n, "seconds": secs}})
        return {"ok": True, "items": n}
    except Exception as e:
        await db.job_runs.update_one({"_id": rid}, {"$set": {"status": "error", "error": str(e)[:500], "seconds": round(time.time() - t0, 2)}})
        log.exception("job failed: %s", name)
        return {"ok": False, "error": str(e)}
    finally:
        keeper.cancel()
        await release(lock)


def start_scheduler():
    s = AsyncIOScheduler(timezone="Asia/Kolkata")
    trig = {"dispatch": IntervalTrigger(seconds=10), "tick": IntervalTrigger(seconds=30), "outbound": IntervalTrigger(seconds=30),
            "sessions": IntervalTrigger(minutes=1), "money": IntervalTrigger(hours=1), "recurring": CronTrigger(hour=9, minute=5),
            "project_dates": CronTrigger(hour=7, minute=30), "daily_brief": CronTrigger(hour=7, minute=45),
            "followup": CronTrigger(hour=8, minute=0), "collections": CronTrigger(hour=10, minute=0),
            "inbox_finder": IntervalTrigger(minutes=1), "notetaker": IntervalTrigger(minutes=2), "inbound": IntervalTrigger(seconds=15), "research_stale": IntervalTrigger(minutes=2), "connection_health": IntervalTrigger(minutes=15), "book_sweep": IntervalTrigger(minutes=15), "housekeeping": IntervalTrigger(hours=1),
            "budgets": IntervalTrigger(hours=1), "retainers": IntervalTrigger(hours=1), "recurring_tasks": IntervalTrigger(hours=1),
            "client_tasks": IntervalTrigger(hours=1), "exports": IntervalTrigger(minutes=1), "blueprint_ads": IntervalTrigger(minutes=1),
            "journey": IntervalTrigger(minutes=15), "weekly_updates": CronTrigger(day_of_week="fri,sat", hour=16, minute=0),
            "content_weekly": CronTrigger(day_of_week="mon-wed", hour=9, minute=30), "book_monthly": CronTrigger(day="1-7", hour=10, minute=30),
            "revive_quarterly": CronTrigger(hour=9, minute=40)}
    for name, t in trig.items():
        s.add_job(run_job, t, args=[name], id=name, max_instances=1, coalesce=True)
    s.start()
    return s
