"""Load sample history into demo practices.

The call 3 demo (four screens; Screen 1 is a brand-new login and needs nothing):

    python -m app.demo.load --screen 2 --confirm <address of a practice that login owns> --client-email <ours> --client-phone <ours>
    python -m app.demo.load --screen 2 ... --reset        # wipe that screen's practice and load it again
    python -m app.demo.load --add-clients --confirm <practice address>   # steps 15-17: three made-up clients, into a practice in use

  Each screen is its own practice under the same login, labelled "2 · This morning", "3 · Ten weeks in" and "4 · One year in"
  in the practice switcher. Each browser tab keeps the practice it was switched to, so all three can be open side by side.
  Vikram Sharma's email and phone are --client-email and --client-phone (ours), so his replies reach the second phone.

The earlier five-stage guide (one practice per login):

    python -m app.demo.load --stage 2 --phone +91XXXXXXXXXX --confirm <practice address> [--reset]

Safety:
- It only touches the practice owned by that phone, and only with that practice's own address typed as --confirm.
- It refuses a practice that already has contacts or projects, unless this loader filled it (then --reset is needed).
- Every outside service is switched to its stand-in for this process: nothing is sent and no AI is called.
- Events are written as already processed, so the worker does not run automations or employees on the history.
The content is sample content. It is loaded, not produced by the employees; say so to anyone who asks.
"""
import argparse
import asyncio
import os
from datetime import datetime, timedelta

from app.core import settings, util
from app.core.util import IST, inr, now
from app.demo import content as T

KEEP = {"memberships", "stages", "templates", "session_types", "automations", "agent_settings", "services", "rate_cards", "lead_forms",
        "rate_card_lines", "connections", "audit_log", "usage", "uploads", "notifications"}
CREATED = {1: "2026-11-30 10:00", 2: "2026-10-23 10:00", 3: "2026-08-04 10:00", 4: "2025-12-03 10:00",
           "screen2": "2026-12-04 07:40", "screen3": "2026-08-04 10:00", "screen4": "2025-12-03 10:00"}
SHARMA_NUDGES = [
    ("The first ten weeks, in one page", "<p>Dear Vikram,</p><p>You asked what the first ten weeks would look like. In short: two weeks timing trucks at Chakan, "
     "Bhiwandi and Hosur, two weeks finding where they wait, four weeks fixing the first two causes, and two weeks making sure the fix holds.</p>"
     "<p>The proposal has the three options. Is there anything I should explain before you choose?</p><p>Akshat Dani</p>"),
    ("One question on the proposal", "<p>Dear Vikram,</p><p>One question: would you like to start with Level 1 in October, so the first results are in before the busy season?</p>"
     "<p>If the timing is wrong, tell me that and I will write again later.</p><p>Akshat Dani</p>")]
SCREENS = {2: "2 · This morning", 3: "3 · Ten weeks in", 4: "4 · One year in"}
CLIENT = "Vikram Sharma"
TODAY = "2026-12-04"
L1, L2, L3 = 4_00_000_00, 9_00_000_00, 13_00_000_00


def ist(s) -> datetime:
    return datetime.fromisoformat(s if len(s) > 10 else s + " 10:00").replace(tzinfo=IST)


def happened(s) -> datetime:
    """When something that already happened is dated. A time later today than the moment of loading is pulled back to
    just before it, keeping the order, so nothing in the account is dated in the future."""
    d = ist(s) if isinstance(s, str) else s
    util.reset_clock()
    real = now()
    if d <= real:
        return d
    return real - timedelta(minutes=1) - (ist(TODAY + " 23:59") - d) / 20


def at(s):
    """Move this process's clock, so the real actions below write the right dates."""
    d = happened(s)
    util.reset_clock()
    util.advance_clock(seconds=(d - now()).total_seconds())


def slug_mail(name, domain):
    return f"{'.'.join(name.lower().split())}@{domain}"


class Loader:
    def __init__(self, ctx, domain, client=None, sink=False):
        self.ctx, self.domain = ctx, domain
        self.client = client or {}      # Vikram Sharma's email and phone: ours, so what is sent to him reaches our second phone
        self.sink = sink                # everyone else's notes go to Resend's test address, which accepts and drops them

    def mail(self, name):
        if name == CLIENT and self.client.get("email"):
            return self.client["email"].strip().lower()
        if self.sink:
            return f"delivered+{'.'.join(name.lower().split())}@resend.dev"
        return slug_mail(name, self.domain)

    async def client_phone(self, contact_id, name):
        if name == CLIENT and self.client.get("phone"):
            from app.domain.sales.crm import norm_phone_soft
            await self.ctx.data.contacts.update({"_id": contact_id}, {"phone": norm_phone_soft(self.client["phone"]) or self.client["phone"]})

    async def do(self, action, **args):
        from app.domain.registry import call
        return await call(self.ctx, action, args)

    async def base(self, stage, first_reply_auto=False, whatsapp_alerts=True):
        """The example profile and the demo-day settings."""
        from app.db import get_db
        ctx = self.ctx
        ws = await ctx.ws()
        if not ws.get("onboarded"):
            from app.agents.setup import build_account
            await build_account(ctx, T.PROFILE)
        await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": {
            "created_at": happened(CREATED[stage]), "demo_stage": stage, "settings.quiet_hours": {"start": 21, "end": 21},
            "settings.first_reply_auto": first_reply_auto, "settings.first_reply_quiet_hours": False, "settings.whatsapp_alerts": whatsapp_alerts, "settings.enquiry_target_month": 6, "settings.revenue_goal_paise": 1_50_00_000_00,
            "settings.level_targets": {"1": 12, "2": 7, "3": 3}, "settings.followup_max_nudges": 5, "settings.followup_gap_days": 3}})
        ctx._ws = None
        ws = await ctx.ws()
        fees = (("Operations Diagnosis", "About 10 weeks with the Capacity Map: Measure, Find, Fix, Hold", L1, True),
                ("Core Consulting", "About 4 months fixing the problems that matter most", L2, False),
                ("Implementation Support", "About 6 months on the shop floor until the new way of working holds", L3, False))
        await self.do("levels.save", levels=[{"name": n, "gets": g, "fee_paise": f, "pay_full": full} for n, g, f, full in fees],
                      targets={"1": 12, "2": 7, "3": 3})
        await ctx.data.agent_settings.update_many({}, {"enabled": True})
        book = ws.get("book") or {}
        await self.do("book.save", title=T.BOOK["title"], blurb=T.BOOK["blurb"],
                      **({} if book.get("upload_id") or book.get("link") else {"link": settings.APP_URL}))
        if not await ctx.data.lead_forms.count({}):      # where the live enquiry arrives; kept on --reset, so its link never changes
            await self.do("lead_forms.save", name="Enquiry", kind="enquiry")
        # The worker's weekly and monthly jobs would add their own drafts on top of what is loaded here.
        for key in ("updates:2026-W49", "content:2026-W49", "book:2026-12"):
            await ctx.data.alerts.insert({"key": f"{ctx.ws_id}:job:{key}", "kind": "job_run", "text": key, "at": now(), "seen": True, "silent": True})

    # ---- building blocks ----

    async def run(self, agent, summary, when, project_id=None, approvals=()):
        """One piece of employee work in the feed. Marked `loaded`, so it can always be told apart from a real run."""
        from app.core.engines import employee_engine
        return await self.ctx.data.agent_runs.insert({
            "agent": agent, "engine": employee_engine(agent), "trigger": {"kind": "loaded"}, "loaded": True, "project_id": project_id,
            "instruction": "", "tool_calls": [], "summary": summary, "tokens_in": 0, "tokens_out": 0, "cost_paise": 0, "status": "done",
            "autonomy": "draft", "approvals": list(approvals), "suggestions": [], "user_id": None, "model_size": None, "created_at": happened(when)})

    async def ask(self, agent, action, args, summary, when, project_id=None, why="", done=False):
        """Work that waits for the consultant (or, with done=True, that they approved back then)."""
        from app.agents.employees import rich_preview
        from app.agents.runtime import preview_for
        from app.domain.workspace.approvals import create_approval
        at(when)
        c = self.ctx.child(actor=f"agent:{agent}", user_id=None)
        pv = await rich_preview(c, action, args) or preview_for(action, args)
        ap = await create_approval(c, action, args, pv, why or summary, project_id=project_id)
        if done:
            await self.ctx.data.approvals.update({"_id": ap["_id"]}, {"status": "approved", "decided_at": happened(ist(when) + timedelta(hours=1)), "delivered": True})
        await self.run(agent, summary, when, project_id, [ap["_id"]])
        return ap

    async def message(self, pr, direction, subject, body, when, actor="user"):
        from app.core.util import new_id
        from app.domain.engagement.inbox import thread_for
        at(when)
        c = await self.ctx.data.contacts.get(pr["contact_ids"][0])
        th = await thread_for(self.ctx, pr["_id"])
        await self.ctx.data.messages.insert({"thread_id": th["_id"], "project_id": pr["_id"], "contact_id": c["_id"], "channel": "email", "direction": direction,
                                             "subject": subject, "body_html": body, "body_text": None, "to": c["email"] if direction == "out" else None,
                                             "from": c["email"] if direction == "in" else None, "status": "received" if direction == "in" else "sent",
                                             "actor": actor, "kind": "message", "idempotency_key": new_id(), "sent_at": now()})
        await self.ctx.data.threads.update({"_id": th["_id"]}, {"last_message_at": now()})
        await self.ctx.data.projects.update({"_id": pr["_id"]}, {"last_activity_at": now()})

    async def lead(self, name, role, company, source, when, message, replied_min=24, via="form"):
        from app.domain.sales.crm import create_lead
        at(when)
        c, pr = await create_lead(self.ctx, {"name": name, "company": company, "email": self.mail(name), "source": source,
                                             "message": message, "via": via, "project_name": company})
        await self.ctx.data.contacts.update({"_id": c["_id"]}, {"role": role})
        await self.client_phone(c["_id"], name)
        await self.step(pr, "enquiry", when)
        if replied_min:
            await self.ctx.data.projects.update({"_id": pr["_id"]}, {"first_reply_at": now() + timedelta(minutes=replied_min), "first_reply_minutes": replied_min,
                                                                     "first_reply_how": "approved by you"})
        return await self.ctx.data.projects.get(pr["_id"])

    async def step(self, pr, step, when, dates=None, stage=None):
        """Put a client at a journey step. `dates` gives the day each earlier step was done."""
        from app.domain.journey.journey import KEYS
        steps, prev = {}, aware_created(pr)
        for k in KEYS[:KEYS.index(step)]:
            d = ist((dates or {}).get(k, when))
            steps[k] = {"state": "done", "started_at": prev, "done_at": d, "done_by": "marked complete by you"}
            prev = d
        steps[step] = {"state": "active", "started_at": prev if steps else ist(when), "by": "moved forward"}
        ch = {"journey": {"step": step, "status": "active", "steps": steps, "since": prev if steps else ist(when)}}
        if stage:
            s = await self.ctx.data.stages.find_one({"key": stage})
            if s:
                ch["stage_id"] = s["_id"]
        await self.ctx.data.projects.update({"_id": pr["_id"]}, ch)

    async def paid_level(self, pr, level, parts):
        """One level's invoice. parts: [(date, paid?)]: one part is the full fee, two parts are 50/50."""
        from app.domain.billing import money as M
        from app.domain.revenue.levels import practice_levels, set_client_level
        lv = next(x for x in practice_levels(await self.ctx.ws()) if x["n"] == level)
        first = parts[0][0]
        at(first + " 11:00")
        pr = await set_client_level(self.ctx, await self.ctx.data.projects.get(pr["_id"]), level, "chose it in the proposal")
        labels = ["Full payment"] if len(parts) == 1 else ["Advance", "On completion"]
        sched = [{"id": f"p{i + 1}", "label": labels[i], "pct": 100 // len(parts), "due": {"type": "date", "date": ist(d)}} for i, (d, _) in enumerate(parts)]
        inv = await M.new_invoice(self.ctx, pr, [{"name": f"Level {level} · {lv['name']}", "qty": 1, "price_paise": lv["fee_paise"]}], sched, f"Level {level} · {lv['name']}")
        await M.assign_number(self.ctx, inv)
        inv.update({"status": "sent", "sent_at": now()})
        await M.save_invoice(self.ctx, inv)
        for i, (d, paid) in enumerate(parts):
            if paid:
                at(d + " 15:00")
                await M.confirm_payment(self.ctx, await self.ctx.data.invoices.get(inv["_id"]), f"p{i + 1}", method="bank")
        await self.ctx.data.projects.update({"_id": pr["_id"]}, {"booked": True})
        return await self.ctx.data.invoices.get(inv["_id"])

    async def session(self, pr, start, end, status, title="First call"):
        from app.core.util import new_id
        st = await self.ctx.data.session_types.find_one({"key": "discovery"})
        await self.ctx.data.sessions.insert({"_id": new_id(), "type_id": st["_id"], "type_key": "discovery", "title": title, "host_ids": st["host_ids"],
                                             "contact_id": pr["contact_ids"][0], "project_id": pr["_id"], "start": ist(start), "end": ist(end), "status": status,
                                             "buffer_before": 0, "buffer_after": 0, "lock_keys": [], "reminders_sent": [1440, 60], "meet_link": None,
                                             "calendar_event_ids": {}, "notetaker": {"status": "off"}, "format": "video", "price_paise": 0,
                                             "attendee_count": 1, "answers": {},
                                             # A finished call is history: without this the worker would draft the proposal before anyone presses a button.
                                             "ended_emitted": status == "completed"})

    async def articles(self, items, last_tuesday):
        """Posted articles, one each Tuesday, the last on `last_tuesday`."""
        from app.domain.authority.content import week_of
        for i, (title, body) in enumerate(items):
            d = ist(last_tuesday) - timedelta(weeks=len(items) - 1 - i)
            wk = week_of(d.date())
            await self.ctx.data.content_pieces.insert({"week": wk, "key": f"{self.ctx.ws_id}:{wk}", "title": title, "body": body, "channel": "linkedin",
                                                       "status": "posted", "planned_for": d.date().isoformat(), "sources": ["Your positioning", "Your book"],
                                                       "drafted_by": "agent:content_strategist", "posted_at": d, "posted_how": "by you", "post_url": None,
                                                       "created_at": d - timedelta(days=3)})

    async def targets(self, when, batch=T.TARGETS):
        at(when)
        for t in batch:
            c = await self.do("targets.add", name=t[0], email=self.mail(t[0]), company=t[2], role=t[1], why=t[4])
            await self.client_phone(c["id"], t[0])

    async def book_batch(self, when, batch=T.TARGETS):
        """One personal note per target, in draft."""
        at(when)
        notes = []
        for t in batch:
            c = await self.ctx.data.contacts.find_one({"email": self.mail(t[0])})
            s, b = T.note_for(t)
            notes.append({"contact_id": c["_id"], "subject": s, "body": b})
        return await self.do("outreach.prepare_batch", notes=notes)

    async def sent_batch(self, when, opened, replied):
        rows = await self.ctx.data.outreach.find({"status": "draft"}, sort=[("created_at", 1)])
        for i, o in enumerate(rows):
            ch = {"status": "sent", "sent_at": ist(when) + timedelta(minutes=i)}
            if i < replied:
                ch.update({"status": "replied", "opened_at": ist(when) + timedelta(days=2), "replied_at": ist(when) + timedelta(days=4 + i)})
            elif i < opened:
                ch.update({"status": "opened", "opened_at": ist(when) + timedelta(days=1 + i % 5)})
            await self.ctx.data.outreach.update({"_id": o["_id"]}, ch)

    async def finish(self):
        """Nothing may be dated after the moment of loading, and today's plan is worked out from the account."""
        util.reset_clock()
        await self.ctx.data.notifications.hard_delete({"created_at": {"$gt": now()}})
        from app.agents.runtime import run_agent
        await self.ctx.data.daily_briefs.hard_delete({})
        await run_agent(self.ctx.ws_id, "daily_brief", trigger={"kind": "loaded"})

    # ---- the stages ----

    async def stage1(self):
        await self.targets("2026-11-30 11:00")
        await self.book_batch("2026-12-01 10:30")
        await self.ask("book_pr", "outreach.send_batch", {"month": "2026-12"}, "Wrote 25 personal book notes for December. The batch waits for your OK.", "2026-12-01 10:40")
        at("2026-12-03 09:30")
        art = await self.do("content.draft", week="2026-W50", title="Hidden capacity: three numbers before a third shift", body=T.HIDDEN_CAPACITY)
        await self.ask("content_strategist", "content.publish", {"id": art["id"]}, "Drafted this week's article on hidden capacity. It waits for your OK.", "2026-12-03 09:35")
        await self.calendar()
        for kind, name, org, who, follow, subj, body in T.PITCHES:
            at("2026-12-02 11:00")
            o = await self.do("opportunities.save", kind=kind, name=name, organiser=org, contact_name=who, contact_email=self.mail(who))
            await self.do("opportunities.draft_pitch", id=o["id"])
            await self.do("opportunities.edit_pitch", id=o["id"], subject=subj, body=body)
            await self.do("opportunities.set_follow_up", id=o["id"], date=follow)
            await self.ask("book_pr", "opportunities.send_pitch", {"id": o["id"]}, f"Drafted a pitch to {name}. It waits for your OK.", "2026-12-02 11:10")

    async def calendar(self):
        """Topics for the next four weeks: ideas in the calendar, not written yet."""
        from app.domain.authority.content import week_of
        from datetime import date
        for d, title in T.CALENDAR:
            wk = week_of(date.fromisoformat(d))
            await self.ctx.data.content_pieces.insert({"week": wk, "key": f"{self.ctx.ws_id}:{wk}", "title": title, "body": "", "channel": "linkedin", "status": "draft",
                                                       "planned_for": d, "sources": ["Your topics"], "drafted_by": "agent:content_strategist",
                                                       "posted_at": None, "posted_how": None, "post_url": None})

    async def stage2(self):
        await self.targets("2026-10-26 11:00")
        await self.book_batch("2026-10-27 11:00")
        await self.sent_batch("2026-10-28 10:00", opened=14, replied=5)
        await self.articles(T.ARTICLES, "2026-12-01")
        # Vikram's reply is the fifth; it became the Sharma lead on 30 November.
        vik = await self.ctx.data.outreach.find_one({"name": "Vikram Sharma"})
        sharma = await self.lead("Vikram Sharma", "Managing Director", "Sharma Logistics", "Book", "2026-12-01 08:30", "Read the chapter on waiting time. Can we talk?", via="inbox")
        await self.ctx.data.outreach.update({"_id": vik["_id"]}, {"replied_at": ist("2026-11-30 18:20"), "lead_project_id": sharma["_id"]})
        await self.message(sharma, "in", "Re: Trucks that wait are capacity you already own", "<p>Read the chapter on waiting time. Can we talk?</p><p>Vikram</p>", "2026-11-30 18:20")
        await self.message(sharma, "out", "Re: Trucks that wait are capacity you already own", "<p>Dear Vikram,</p><p>Yes. Friday 4 December, 5:00 pm, 45 minutes. I will ask for three numbers: on-time delivery, waiting time and detention charges.</p><p>Akshat Dani</p>", "2026-12-01 08:55", "agent:lead")
        await self.session(sharma, "2026-12-04 17:00", "2026-12-04 17:45", "completed")
        at("2026-12-04 10:00")
        n = await self.do("notes.add", project_id=sharma["_id"], text=T.SHARMA_CALL)
        await self.ctx.data.notes.update({"_id": n["id"]}, {"kind": "meeting"})
        await self.step(await self.ctx.data.projects.get(sharma["_id"]), "first_meeting", "2026-12-01 09:00", stage="call_booked")
        kav = await self.lead("Ketaki Kulkarni", "Head of Operations", "Kaveri Castings", "LinkedIn", "2026-12-01 12:05", "Your article on changeovers matches what we see after the furnace. I would like to talk.")
        await self.session(kav, "2026-12-08 18:30", "2026-12-08 19:15", "booked")
        await self.step(await self.ctx.data.projects.get(kav["_id"]), "first_meeting", "2026-12-02", stage="call_booked")
        # Two more December enquiries, so this month reads Book 1, LinkedIn 2, Website 1 (Vikram's reply of 30 November became a lead on 1 December).
        await self.lead("Farida Contractor", "Plant Head", "Vindhya Wire Works", "LinkedIn", "2026-12-02 09:40", "Do you work with plants of about ₹90 crore? Our drawing line is the bottleneck.")
        await self.lead("Mohan Bhosale", "Managing Director", "Panchganga Foods", "Website", "2026-12-03 16:15", "We miss dispatch dates in the season. Please tell me how you work.")
        dec = await self.lead("Rohit Bhandari", "Chief Operating Officer", "Deccan Auto Components", "LinkedIn", "2026-11-20 11:30", "We lose time on changeovers. How would you start?")
        for (s, b), when in zip(T.NUDGES, ("2026-11-27 10:00", "2026-12-01 10:00", "2026-12-04 09:00")):
            await self.message(dec, "out", s, b, when, "agent:followup")
            await self.run("followup", f"Followed up with Deccan Auto Components: “{s}”.", when, dec["_id"])
        await self.ctx.data.projects.update({"_id": dec["_id"]}, {"nudges": 3, "last_nudge_at": ist("2026-12-04 09:00"), "last_activity_at": ist("2026-12-04 09:00")})
        await self.run("book_pr", "Sent book batch 1 to 25 people after your OK.", "2026-10-28 10:30")
        await self.run("content_strategist", "Drafted “Adding a shift is the last step, not the first”, posted on 1 December.", "2026-12-01 10:00")
        await self.run("lead", "Read Vikram Sharma's reply to the book and drafted the answer with a call time.", "2026-12-01 08:32", sharma["_id"])

    async def sharma_start(self):
        """Sharma Logistics from the book reply to the paid Level 1 invoice (the earlier guide's dates)."""
        pr = await self.lead("Vikram Sharma", "Managing Director", "Sharma Logistics", "Book", "2026-09-14 17:10", "Read your chapter on waiting time. We keep adding trucks and people, and deliveries are still late.", via="inbox")
        pid = pr["_id"]
        await self.session(pr, "2026-09-22 18:30", "2026-09-22 19:15", "completed")
        at("2026-09-22 20:00")
        await self.do("notes.add", project_id=pid, text=T.SHARMA_CALL.replace("4 December 2026, 5:00 pm to 5:45 pm", "22 September 2026, 6:30 pm to 7:15 pm").replace("He wants to start in December", "He wants to start in October"))
        f = await self.do("proposals.three_levels", project_id=pid, intro="Trucks wait 6.5 hours at the warehouse and on-time delivery is 78%.")
        await self.ctx.data.client_files.update({"_id": f["id"]}, {"status": "completed", "sent_at": ist("2026-09-22 20:30"), "completed_at": ist("2026-09-25 12:00")})
        inv = await self.paid_level(pr, 1, [("2026-09-28", True)])
        # The signed proposal points at the invoice that was paid, not at its own unused draft.
        doc = await self.ctx.data.client_files.get(f["id"])
        for pg in doc["pages"]:
            for b in pg["blocks"]:
                if b["type"] == "invoice":
                    await self.ctx.data.invoices.hard_delete({"_id": b.get("invoice_id"), "status": "draft"})
                    b["invoice_id"] = inv["_id"]
        await self.ctx.data.client_files.update({"_id": doc["_id"]}, {"pages": doc["pages"]})
        await self.ctx.data.invoices.update({"_id": inv["_id"]}, {"file_id": doc["_id"]})
        await self.run("collections", "₹4,00,000 from Sharma Logistics is marked as received.", "2026-09-28 15:05", pid)
        await self.run("proposal", "Drafted the three-level proposal for Sharma Logistics on the day of the first call.", "2026-09-22 20:05", pid)
        return await self.ctx.data.projects.get(pid), inv

    SIGNED = "2026-09-28"

    async def sharma_delivery(self):
        """Sharma Logistics from the book reply to the last week of Level 1 (Stage 3)."""
        pr, inv = await self.sharma_start()
        pid = pr["_id"]
        at("2026-10-01 10:00")
        await self.do("plans.draft", project_id=pid)
        phases = [("Measure", "2026-10-01", "2026-10-16", ["Time trucks at all three warehouses", "Agree the three measures"]),
                  ("Find", "2026-10-19", "2026-10-30", ["Capacity Map for Chakan, Bhiwandi and Hosur", "Choose the two causes to fix first"]),
                  ("Fix", "2026-11-02", "2026-11-27", ["Dock slots at Chakan", "Paperwork ready before the truck arrives"]),
                  ("Hold", "2026-11-30", "2026-12-11", ["New dock schedule live at Chakan", "Final Level 1 report presented"])]
        await self.do("plans.save", project_id=pid, scope="Level 1 · Operations Diagnosis: find why trucks wait and orders are late, and fix the first two causes.",
                      start="2026-10-01", end="2026-12-11", gaps=[],
                      phases=[{"name": n, "start": a, "end": b, "milestones": [{"title": m, "due": b, "done": b < TODAY} for m in ms]} for n, a, b, ms in phases])
        plan = await self.ctx.data.plans.find_one({"project_id": pid})
        await self.do("plans.publish", id=plan["_id"])
        await self.ctx.data.measures.hard_delete({"project_id": pid})
        for name, kind, base, target, col, last in (("On-time delivery", "percent", 78, 92, 3, 86), ("Truck waiting time at the warehouse (hours)", "number", 6.5, 4, 4, 4.8),
                                                    ("Detention charges per month", "money", 11_00_000_00, 5_00_000_00, None, 7_20_000_00)):
            at("2026-10-01 11:00")
            m = await self.do("measures.save", project_id=pid, name=name, kind=kind, baseline=base, target=target, by="2026-12-11")
            ups = [(w[0], w[col]) for w in T.WEEKLY] if col else [("2026-10-31", 9_80_000_00), ("2026-11-30", 7_20_000_00)]
            for d, v in ups + [("2026-12-03", last)]:
                at(d + " 16:00")
                await self.do("measures.update", id=m["id"], value=v, date=d)
        meetings = {}
        for d, text in (("2026-11-19", T.MEETING_19_NOV), ("2026-11-26", T.MEETING_26_NOV), ("2026-12-03", T.MEETING_3_DEC)):
            at(d + " 17:00")
            c = self.ctx.child(actor="agent:meeting", user_id=None)
            note = await self.ctx.data.notes.insert({"project_id": pid, "text": text, "shared": False, "author_id": None, "actor": c.actor, "kind": "meeting"})
            meetings[d] = note["_id"]
            await self.run("meeting", f"Wrote up the review meeting of {int(d[8:])} {'November' if d[5:7] == '11' else 'December'}.", d + " 17:05", pid)
        at("2026-12-03 17:10")
        for title, due, side in (("Send the cost sheet for the Chakan warehouse", "2026-12-07 18:00", "you"), ("Share the revised dock schedule", "2026-12-09 18:00", "you"),
                                 ("Share three months of detention invoices", "2026-12-08 18:00", "client"), ("Name one warehouse lead for each site", "2026-12-09 18:00", "client")):
            t = await self.do("tasks.create", title=title, project_id=pid, due_at=ist(due).isoformat())
            if side == "client":
                await self.ctx.data.tasks.update({"_id": t["id"]}, {"audience": "client"})
        # Weekly updates: eight sent, the ninth waits.
        from app.domain.success.updates import update_text, week_key
        cur = await self.ctx.data.projects.get(pid)

        def words(done, nxt, otd, wait, waiting=()):
            return update_text(cur, {"done": [done], "next": [nxt], "waiting": list(waiting), "measures": [
                {"name": "On-time delivery", "latest": f"{otd}%", "target": "92%"}, {"name": "Truck waiting time", "latest": f"{wait} hours", "target": "4 hours"}]}, "Vikram")
        for d, done, nxt, otd, wait in T.WEEKLY:
            at(d + " 17:00")
            wk = week_key()
            await self.ctx.data.updates.insert({"project_id": pid, "week": wk, "key": f"{self.ctx.ws_id}:{pid}:{wk}", "status": "sent", "text": words(done, nxt, otd, wait),
                                                "channel": "email", "sent_at": now(), "client_visible": True, "drafted_by": "agent:reporting",
                                                "done": [done], "next": [nxt], "waiting": [], "measures": []})
        at("2026-12-04 09:00")
        wk = week_key()
        u = await self.ctx.data.updates.insert({"project_id": pid, "week": wk, "key": f"{self.ctx.ws_id}:{pid}:{wk}", "status": "draft", "channel": "email", "drafted_by": "agent:reporting",
                                                "text": words("Reviewed results with you on 3 December and agreed the new dock schedule", "Go live at Chakan, then present the final report on 11 December", 86, 4.8,
                                                              ["three months of detention invoices (8 December)", "one warehouse lead for each site (9 December)"]),
                                                "done": [], "next": [], "waiting": [], "measures": []})
        await self.ask("reporting", "updates.send", {"id": u["_id"]}, "Drafted this week's update for Sharma Logistics. It waits for your OK.", "2026-12-04 09:05", pid)
        # Further problems: each points at the meeting it came from.
        at("2026-12-03 18:00")
        src = lambda d: {"kind": "note", "id": meetings[d]}   # noqa: E731
        await self.do("findings.save", project_id=pid, round="before_end", items=[
            {"problem": "Routes are planned by hand each morning, so trucks leave half full", "evidence": "Meeting of 19 November: “Routes are planned by hand each morning, so trucks leave half full.”", "source": src("2026-11-19"), "level": 2},
            {"problem": "Warehouse managers have no daily numbers and find out about delays a day late", "evidence": "Meeting of 26 November: “Warehouse managers have no daily numbers and find out about delays a day late.”", "source": src("2026-11-26"), "level": 2},
            {"problem": "Experienced drivers are leaving, and new drivers take longer on every route", "evidence": "Meeting of 3 December: “Experienced drivers are leaving, and new drivers take longer on every route.”", "source": src("2026-12-03"), "level": 3}])
        await self.run("research", "Found 3 further problems at Sharma Logistics, each with the meeting it came from.", "2026-12-03 18:01", pid)
        await self.step(await self.ctx.data.projects.get(pid), "delivery", "2026-10-01", {"enquiry": "2026-09-14", "first_meeting": "2026-09-22", "proposal": "2026-09-22",
                                                                                        "agreement": self.SIGNED, "start": "2026-10-01"}, stage="in_delivery")
        # The next level.
        how = ("Start with the numbers: on-time delivery from 78% to 86%, waiting time from 6.5 to 4.8 hours. Then name the two problems found at the review meetings: "
               "routes planned by hand, and no daily numbers. Ask: “Would it help to fix these two next?” Let Vikram answer before showing the fee.")
        at("2026-12-04 09:10")
        await self.do("growth.flag", project_id=pid, reason="near_end", note=how)
        await self.ctx.child(actor="agent:client_growth").data.notes.insert({"project_id": pid, "text": "How to raise the next level:\n" + how, "shared": False, "actor": "agent:client_growth"})
        nf = await self.do("proposals.next_level", project_id=pid)
        await self.ask("client_growth", "files.send", {"id": nf["id"], "channel": "email", "message": "Here is what I suggest next: Level 2 · Core Consulting."},
                       "Level 1 is close to finished, so I drafted the Level 2 proposal (₹9,00,000) and a note on how to raise it. It waits for your OK.", "2026-12-04 09:12", pid)
        await self.run("engagement", "Wrote the engagement plan and three measures of success for Sharma Logistics.", "2026-10-01 10:30", pid)
        return pid, inv

    async def stage3(self):
        await self.targets("2026-08-10 11:00", T.TARGETS[:10])
        await self.articles(T.OLDER + T.ARTICLES, "2026-12-01")
        pid, _ = await self.sharma_delivery()
        # The expected Level 2 fee: its own open opportunity, so the forecast shows it as pipeline in January to March.
        at("2026-12-04 09:15")
        lvl2 = await self.do("projects.create", name="Sharma Logistics: Level 2", contact_ids=(await self.ctx.data.projects.get(pid))["contact_ids"], value_paise=L2, source="Referral",
                             stage_id=(await self.ctx.data.stages.find_one({"key": "proposal_sent"}))["_id"])
        await self.do("projects.set_revenue_spread", id=lvl2["id"], value_paise=L2, expected_close="2027-01-15",
                      spread=[{"month": "2027-01", "amount_paise": L2 // 2}, {"month": "2027-03", "amount_paise": L2 // 2}])
        # Malwa Packaging: closed in September, brought back on 1 December.
        mal = await self.lead("Farah Siddiqui", "Plant Head", "Malwa Packaging", "LinkedIn", "2026-08-25 12:00", "Short runs are hurting us. How would you approach it?")
        at("2026-09-18 10:00")
        await self.do("projects.archive", id=mal["_id"], reason="No reply")
        at("2026-12-01 10:00")
        await self.ctx.data.projects.update({"_id": mal["_id"]}, {"archived": False, "archived_reason": None, "revived_at": now(), "revived_quarter": "2026-Q4", "nudges": 0, "last_activity_at": now()})
        from app.core.events import log
        await log(self.ctx, mal["_id"], "lead", "Lead brought back (No reply last time)")
        await self.message(mal, "out", "One question about your short runs", "<p>Dear Farah,</p><p>In August you wrote that short runs were hurting Malwa Packaging. Is that still the problem on your list?</p>"
                           "<p>If yes, I can show you in one call how to measure the real changeover time. If not, no reply is needed.</p><p>Akshat Dani</p>", "2026-12-01 10:00", "agent:followup")
        await self.message(mal, "in", "Re: One question about your short runs", "<p>Yes, let us talk in January.</p><p>Farah</p>", "2026-12-02 11:40")
        await self.run("followup", "Brought back Malwa Packaging with one fresh message. They replied: “Yes, let us talk in January.”", "2026-12-02 11:45", mal["_id"])
        rao = await self.lead("Ananya Rao", "Head of Operations", "Rao Pharma", "Website", "2026-11-10 12:00", "We added a second shift and still miss dispatch dates.")
        await self.paid_level(rao, 1, [("2026-12-01", True)])
        await self.step(await self.ctx.data.projects.get(rao["_id"]), "start", "2026-12-01", stage="advance_paid")
        kav = await self.lead("Ketaki Kulkarni", "Head of Operations", "Kaveri Castings", "Book", "2026-11-17 12:00", "The chapter on the hours after the furnace is our plant.")
        at("2026-12-02 12:00")
        kf = await self.do("proposals.three_levels", project_id=kav["_id"], intro="Castings wait after the furnace, and that queue sets your dispatch dates.")
        await self.ctx.data.client_files.update({"_id": kf["id"]}, {"status": "sent", "sent_at": now()})
        await self.step(await self.ctx.data.projects.get(kav["_id"]), "agreement", "2026-12-02", stage="proposal_sent")
        await self.run("lead", "Scored Kaveri Castings and drafted the first reply with call times.", "2026-11-17 12:02", kav["_id"])

    async def stage4(self):
        from app.db import get_db
        Y, N = True, False
        clients = [  # name, role, company, source, step, {level: parts}
            ("Vikram Sharma", "Managing Director", "Sharma Logistics", "Book", "proof", {1: [("2026-04-02", Y)], 2: [("2026-06-15", Y), ("2026-08-31", Y)], 3: [("2026-09-01", Y), ("2026-11-30", Y)]}),
            ("Ketaki Kulkarni", "Head of Operations", "Kaveri Castings", "Book", "delivery", {1: [("2026-04-06", Y)], 2: [("2026-06-18", Y), ("2026-10-12", Y)], 3: [("2026-10-14", Y), ("2027-03-15", N)]}),
            ("Rohit Bhandari", "Chief Operating Officer", "Deccan Auto Components", "LinkedIn", "delivery", {1: [("2026-04-10", Y)], 2: [("2026-06-22", Y), ("2026-10-20", Y)], 3: [("2026-10-22", Y), ("2027-03-22", N)]}),
            ("Ananya Rao", "Head of Operations", "Rao Pharma", "Website", "results", {1: [("2026-05-04", Y)], 2: [("2026-07-20", Y), ("2026-11-20", Y)]}),
            ("Farah Siddiqui", "Plant Head", "Malwa Packaging", "LinkedIn", "results", {1: [("2026-05-11", Y)], 2: [("2026-07-27", Y), ("2026-11-24", Y)]}),
            ("Suresh Nair", "Director, Operations", "Nilgiri Foods", "Referral", "results", {1: [("2026-05-18", Y)], 2: [("2026-08-03", Y), ("2026-11-27", Y)]}),
            ("Tanvi Desai", "Chief Executive Officer", "Konkan Polymers", "Book", "delivery", {1: [("2026-07-06", Y)], 2: [("2026-09-21", Y), ("2027-01-22", N)]}),
            ("Harpreet Gill", "Vice President, Supply Chain", "Doaba Agri Equipment", "Book", "results", {1: [("2026-08-10", Y)]}),
            ("Arvind Menon", "Head of Manufacturing", "Sahyadri Forgings", "Referral", "results", {1: [("2026-08-17", Y)]}),
            ("Lakshmi Iyer", "Chief Operating Officer", "Tapi Textiles", "Website", "results", {1: [("2026-08-24", Y)]}),
            ("Gaurav Jain", "Managing Director", "Aravali Pumps", "LinkedIn", "results", {1: [("2026-09-07", Y)]}),
            ("Meenal Patwardhan", "Plant Head", "Godavari Agro Foods", "Referral", "delivery", {1: [("2026-10-26", Y)]}),
        ]
        P = {}
        for i, (name, role, company, src, step, levels) in enumerate(clients):
            first = ist(levels[1][0][0]) - timedelta(days=21)
            pr = await self.lead(name, role, company, src, first.strftime("%Y-%m-%d 11:00"), "We would like to understand how you work.", replied_min=12 + 3 * i)
            for n, parts in levels.items():
                await self.paid_level(pr, n, parts)
            pr = await self.ctx.data.projects.get(pr["_id"])
            since = levels[max(levels)][0][0]
            await self.step(pr, step, "2026-12-01" if step in ("results", "proof") else since, stage="in_delivery")
            at(since + " 12:00")
            kind = [("On-time delivery", "percent", 74 + i % 5, 92), ("Changeover time (minutes)", "number", 85 - i, 45)][i % 2]
            if company != "Sharma Logistics":
                m = await self.do("measures.save", project_id=pr["_id"], name=kind[0], kind=kind[1], baseline=kind[2], target=kind[3], by="2027-03-31")
                at("2026-12-01 12:00")
                await self.do("measures.update", id=m["id"], value=round(kind[2] + (kind[3] - kind[2]) * (0.6 if step == "delivery" else 0.9), 1), date="2026-12-01")
            await get_db().projects.update_one({"_id": pr["_id"], "workspace_id": self.ctx.ws_id}, {"$set": {"last_activity_at": ist("2026-12-03 12:00") - timedelta(hours=i)}})
            P[company] = pr["_id"]
        await self.targets("2026-12-01 10:00", T.TARGETS[12:])
        await self.book_batch("2026-12-01 10:20", T.TARGETS[12:])
        await self.articles(T.OLDER + T.ARTICLES, "2026-12-01")
        for kind, name, org, who, follow, subj, body in T.PITCHES:
            at("2026-11-12 11:00")
            o = await self.do("opportunities.save", kind=kind, name=name, organiser=org, contact_name=who, contact_email=self.mail(who))
            await self.do("opportunities.draft_pitch", id=o["id"])
            await self.do("opportunities.edit_pitch", id=o["id"], subject=subj, body=body)
            await self.ctx.data.opportunities.update({"_id": o["id"]}, {"status": "accepted" if kind == "podcast" else "pitched", "pitched_at": now(), "follow_up_on": follow})
        # The Sharma case study: anonymised (no permission is on record), in the client's numbers.
        sid = P["Sharma Logistics"]
        for name, kind, base, target, last in (("On-time delivery", "percent", 78, 92, 93), ("Truck waiting time at the warehouse (hours)", "number", 6.5, 4, 3.9),
                                               ("Detention charges per month", "money", 11_00_000_00, 5_00_000_00, 4_60_000_00)):
            at("2026-04-06 11:00")
            m = await self.do("measures.save", project_id=sid, name=name, kind=kind, baseline=base, target=target, by="2026-11-30")
            at("2026-11-30 11:00")
            await self.do("measures.update", id=m["id"], value=last, date="2026-11-30")
        at("2026-12-01 11:00")
        await self.do("results.summarise", project_id=sid)
        cs = await self.do("case_studies.draft", project_id=sid)
        await self.do("case_studies.update", id=cs["id"], title="How a Pune logistics company took on-time delivery from 78% to 93% without adding a single truck",
                      client_label="A logistics company in Pune", problem="The company kept adding trucks and people, and deliveries were still late.",
                      what_we_did="We measured where trucks waited, fixed dock slots and paperwork first, and reviewed one number every Monday.",
                      result_lines=["On-time delivery: 78% to 93%", "Waiting time at the warehouse: 6.5 hours to 3.9 hours", "Detention charges: ₹11 lakh to ₹4.6 lakh a month"])
        await self.do("case_studies.publish", id=cs["id"])
        for name, role, company, src, d in (("Farida Contractor", "Plant Head", "Vindhya Wire Works", "LinkedIn", "2026-12-01 12:10"), ("Mohan Bhosale", "Managing Director", "Panchganga Foods", "Website", "2026-12-02 15:30"),
                                            ("Nitin Wagle", "Head of Operations", "Koyna Switchgear", "Book", "2026-12-03 09:50")):
            await self.lead(name, role, company, src, d, "Please tell me how you work with plants like ours.", replied_min=20)
        await self.week(P)

    async def week(self, P):
        """Work from the last seven days that has something behind it (a draft, a proposal, a note).

        There are no filler rows: the dashboard's two counts come from real activity, so the rest of the week's
        work has to come from the employees actually running in the account."""
        from app.domain.success.updates import update_text, week_key
        # Work that needed the consultant; all but the published case study still wait.
        at("2026-12-04 09:00")
        wk = week_key()
        for j, c in enumerate(("Kaveri Castings", "Deccan Auto Components", "Konkan Polymers", "Godavari Agro Foods")):
            u = await self.ctx.data.updates.insert({"project_id": P[c], "week": wk, "key": f"{self.ctx.ws_id}:{P[c]}:{wk}", "status": "draft", "channel": "email", "drafted_by": "agent:reporting",
                                                    "text": update_text(None, {"done": ["Weekly review with the site team"], "next": ["Next week's line plan"], "waiting": [], "measures": []}),
                                                    "done": [], "next": [], "waiting": [], "measures": []})
            await self.ask("reporting", "updates.send", {"id": u["_id"]}, f"Drafted this week's update for {c}.", f"2026-12-04 09:{10 + j}", P[c])
        for c, n in (("Rao Pharma", 3), ("Doaba Agri Equipment", 2)):
            at("2026-12-03 10:00")
            await self.do("growth.flag", project_id=P[c], reason="near_end", note="Start with the numbers, then ask what they want to fix next.")
            f = await self.do("proposals.next_level", project_id=P[c])
            await self.ask("client_growth", "files.send", {"id": f["id"], "channel": "email", "message": f"Here is what I suggest next: Level {n}."},
                           f"{c} is ready for the next level. Drafted the Level {n} proposal and a note on how to raise it.", "2026-12-03 10:05", P[c])
        await self.ask("book_pr", "outreach.send_batch", {"month": "2026-12"}, f"Wrote {len(T.TARGETS[12:])} personal book notes for December.", "2026-12-01 10:30")
        at("2026-12-03 09:30")
        art = await self.do("content.draft", week="2026-W50", title="Hidden capacity: three numbers before a third shift", body=T.HIDDEN_CAPACITY)
        await self.ask("content_strategist", "content.publish", {"id": art["id"]}, "Drafted next Tuesday's article on hidden capacity.", "2026-12-03 09:35")
        cs = await self.ctx.data.case_studies.find_one({"project_id": P["Sharma Logistics"]})
        await self.ask("case_study", "case_studies.publish", {"id": cs["_id"]}, "Wrote the Sharma Logistics case study in the client's own numbers.", "2026-12-01 11:05", P["Sharma Logistics"], done=True)


class Screens(Loader):
    """The call 3 demo: one client, Vikram Sharma of Sharma Logistics, at three points in time."""

    async def pitches(self, when):
        for kind, name, org, who, follow, subj, body in T.PITCHES:
            at(when)
            o = await self.do("opportunities.save", kind=kind, name=name, organiser=org, contact_name=who, contact_email=self.mail(who))
            await self.do("opportunities.draft_pitch", id=o["id"])
            await self.do("opportunities.edit_pitch", id=o["id"], subject=subj, body=body)
            await self.do("opportunities.set_follow_up", id=o["id"], date=follow)
            await self.ask("book_pr", "opportunities.send_pitch", {"id": o["id"]}, f"Drafted a pitch to {name}, with a follow-up date. It waits for your OK.",
                           when.replace(":00", ":05", 1) if when.endswith(":00") else when)

    # ---- Screen 2: this morning's sign-up, with the book and the contact list loaded. No leads. ----

    async def screen2(self):
        await self.targets("2026-12-04 08:05")                    # 25 decision-makers, Vikram Sharma first
        await self.book_batch("2026-12-04 08:12")
        await self.ask("book_pr", "outreach.send_batch", {"month": "2026-12"},
                       f"Wrote {len(T.TARGETS)} personal book notes for December, one for each decision-maker. They wait for your OK.", "2026-12-04 08:14")
        at("2026-12-04 08:20")
        art = await self.do("content.draft", week="2026-W50", title="Hidden capacity: three numbers before a third shift", body=T.HIDDEN_CAPACITY)
        await self.ask("content_strategist", "content.publish", {"id": art["id"]}, "Wrote this week's article, “Hidden capacity”, in your words. It waits for your OK.",
                       "2026-12-04 08:22")
        await self.calendar()
        await self.pitches("2026-12-04 08:30")
        st = await self.ctx.data.session_types.find_one({"key": "discovery"})
        if st:     # a call booked tonight can be on Saturday morning
            await self.ctx.data.session_types.update({"_id": st["_id"]}, {"min_notice_minutes": 60})

    # ---- Screen 3: ten weeks in. Level 1 is in its last week. ----

    SIGNED = "2026-09-30"

    async def sharma_start(self):
        from app.core.events import log
        pr = await self.lead(CLIENT, "Managing Director", "Sharma Logistics", "Book", "2026-09-14 17:10",
                             "Hello Akshat, I read your book, and the chapter on waiting time describes us exactly. We keep adding trucks and people, "
                             "and our deliveries are still late. Can we talk this week?", replied_min=4)
        pid = pr["_id"]
        vik = await self.ctx.data.outreach.find_one({"name": CLIENT})
        if vik:
            await self.ctx.data.outreach.update({"_id": vik["_id"]}, {"status": "replied", "replied_at": happened("2026-09-14 17:10"), "lead_project_id": pid})
        await self.message(pr, "out", "Re: your enquiry, Vikram", "<p>Hi Vikram,</p><p>Thank you for reaching out from Sharma Logistics. Could we do a short call? "
                           "Tuesday 22 September, 6:30 pm works for me, or pick any time from the link below.</p><p>Speak soon,<br>Akshat Dani</p>", "2026-09-14 17:14", "agent:lead")
        await self.run("lead", "Scored Sharma Logistics 85/100 and sent the first reply with call times, 4 minutes after the enquiry.", "2026-09-14 17:14", pid)
        await self.session(pr, "2026-09-22 18:30", "2026-09-22 19:15", "completed")
        at("2026-09-22 19:30")
        n = await self.do("notes.add", project_id=pid, text=T.SHARMA_CALL.replace("4 December 2026, 5:00 pm to 5:45 pm", "22 September 2026, 6:30 pm to 7:15 pm")
                          .replace("He wants to start in December", "He wants to start in October"))
        await self.ctx.data.notes.update({"_id": n["id"]}, {"kind": "meeting"})
        at("2026-09-22 20:00")
        f = await self.do("proposals.three_levels", project_id=pid,
                          intro="You told me trucks wait about 6.5 hours at your warehouses, on-time delivery is 78%, and detention charges are about ₹11 lakh a month. "
                                "You want on-time delivery above 90% within six months, without buying more trucks.")
        await self.ask("proposal", "files.send", {"id": f["id"], "channel": "email", "message": "Here is my proposal, with three levels to choose from."},
                       "Drafted the three-level proposal for Sharma Logistics (₹4,00,000, ₹9,00,000, ₹13,00,000) on the day of the call.", "2026-09-22 20:05", pid,
                       done=True)
        at("2026-09-22 20:30")
        await self.ctx.data.client_files.update({"_id": f["id"]}, {"status": "sent", "sent_at": now()})
        await log(self.ctx, pid, "file", "Proposal sent to Vikram Sharma: three levels, ₹4,00,000 to ₹13,00,000")
        for (subj, body), when in zip(SHARMA_NUDGES, ("2026-09-24 10:00", "2026-09-28 10:00")):
            await self.message(pr, "out", subj, body, when, "agent:followup")
            await log(self.ctx, pid, "followup", f"Follow-up sent to Vikram Sharma: “{subj}”")
            await self.run("followup", f"Followed up with Sharma Logistics on the proposal: “{subj}”.", when, pid)
        at("2026-09-29 12:00")
        await self.ctx.data.client_files.update({"_id": f["id"]}, {"status": "completed", "completed_at": now(), "chosen_level": 1})
        await log(self.ctx, pid, "file", "Vikram Sharma signed the proposal and chose Level 1 · Operations Diagnosis (₹4,00,000)")
        inv = await self.paid_level(pr, 1, [("2026-09-30", True)])
        doc = await self.ctx.data.client_files.get(f["id"])
        for pg in doc["pages"]:
            for b in pg["blocks"]:
                if b["type"] == "invoice":
                    await self.ctx.data.invoices.hard_delete({"_id": b.get("invoice_id"), "status": "draft"})
                    b["invoice_id"] = inv["_id"]
        await self.ctx.data.client_files.update({"_id": doc["_id"]}, {"pages": doc["pages"]})
        await self.ctx.data.invoices.update({"_id": inv["_id"]}, {"file_id": doc["_id"]})
        await self.run("collections", "₹4,00,000 from Sharma Logistics is marked as received.", "2026-09-30 15:05", pid)
        return pr, inv

    async def screen3(self):
        await self.targets("2026-08-10 11:00", T.TARGETS[:10])
        await self.book_batch("2026-08-31 10:00", T.TARGETS[:10])
        await self.sent_batch("2026-09-01 10:00", opened=6, replied=0)
        await self.articles(T.OLDER + T.ARTICLES, "2026-12-01")
        pid, _ = await self.sharma_delivery()
        await self.promise_alert(pid)
        for kind, name, org, who, follow, subj, body in T.PITCHES:     # pitched in November: one podcast said yes
            at("2026-11-12 11:00")
            o = await self.do("opportunities.save", kind=kind, name=name, organiser=org, contact_name=who, contact_email=self.mail(who))
            await self.do("opportunities.draft_pitch", id=o["id"])
            await self.do("opportunities.edit_pitch", id=o["id"], subject=subj, body=body)
            await self.ctx.data.opportunities.update({"_id": o["id"]}, {"status": "accepted" if kind == "podcast" else "pitched", "pitched_at": now(), "follow_up_on": follow})
        # The expected Level 2 fee: its own opportunity, so the forecast shows ₹9 lakh in January to March 2027.
        at("2026-12-04 09:15")
        lvl2 = await self.do("projects.create", name="Sharma Logistics: Level 2", contact_ids=(await self.ctx.data.projects.get(pid))["contact_ids"], value_paise=L2,
                             source="Book", stage_id=(await self.ctx.data.stages.find_one({"key": "proposal_sent"}))["_id"])
        await self.do("projects.set_revenue_spread", id=lvl2["id"], value_paise=L2, expected_close="2027-01-15",
                      spread=[{"month": "2027-01", "amount_paise": L2 // 2}, {"month": "2027-03", "amount_paise": L2 // 2}])
        await self.ctx.data.projects.update({"_id": lvl2["id"]}, {"journey": {"step": "proposal", "status": "active", "steps": {}, "since": now()},
                                                                   "tags": ["next level"]})

    async def promise_alert(self, pid):
        """The alert for the consultant's promise due on Monday 7 December (the same key the worker uses, so it is not sent twice)."""
        from app.core.util import aware
        from app.domain.journey.alerts import raise_alert
        tk = await self.ctx.data.tasks.find_one({"project_id": pid, "title": "Send the cost sheet for the Chakan warehouse"})
        if tk:
            at("2026-12-04 08:00")
            await raise_alert(self.ctx, f"promise:{tk['_id']}:{aware(tk['due_at']).isoformat()}", "promise_due",
                              f"Due Monday 7 December: send the cost sheet for the Chakan warehouse (Sharma Logistics). You promised it at the meeting of 3 December.",
                              link="/promises", project_id=pid, engine="success", whatsapp=False)
            await self.ctx.data.tasks.update({"_id": tk["_id"]}, {"promise_alerted": True})

    # ---- Screen 4: one year in. His work is finished; twelve clients across the three levels. ----

    async def screen4(self):
        await self.stage4()
        from app.core.events import log
        # Panchganga Foods found us through the case study as well, so the sources page shows it.
        pan = await self.ctx.data.projects.find_one({"name": "Panchganga Foods"})
        if pan:
            await self.ctx.data.projects.update({"_id": pan["_id"]}, {"source": "Case study"})
        # Today's new enquiry: nobody started it, it came from the case study.
        at("2026-12-04 18:40")
        from app.domain.sales.crm import create_lead
        c, pr = await create_lead(self.ctx, {"name": "Rajesh Kulkarni", "company": "Indrayani Cold Chain", "email": self.mail("Rajesh Kulkarni"), "source": "Case study",
                                             "message": "I read how a Pune logistics company took on-time delivery from 78% to 93% without adding a truck. "
                                                        "Our cold chain has the same problem. Can we talk?", "via": "form", "project_name": "Indrayani Cold Chain"})
        await self.ctx.data.contacts.update({"_id": c["_id"]}, {"role": "Chief Operating Officer"})
        await self.step(pr, "enquiry", "2026-12-04 18:40")
        at("2026-12-04 18:41")
        await self.message(await self.ctx.data.projects.get(pr["_id"]), "out", "Re: your enquiry, Rajesh",
                           "<p>Hi Rajesh,</p><p>Thank you for reaching out from Indrayani Cold Chain. Could we do a short call? Pick any time from the link below.</p>"
                           "<p>Speak soon,<br>Akshat Dani</p>", "2026-12-04 18:41", "agent:lead")
        await self.ctx.data.projects.update({"_id": pr["_id"]}, {"first_reply_at": now(), "first_reply_minutes": 1, "first_reply_how": "sent on its own"})
        await self.run("lead", "New enquiry from Indrayani Cold Chain, from your case study. Scored it 80/100 and sent the reply with call times in 1 minute.",
                       "2026-12-04 18:41", pr["_id"])
        await log(self.ctx, pr["_id"], "lead", "Source: your case study on Sharma Logistics")


class _Week:
    """Screen 4's last seven days: every row in the feed has something real behind it (a note, a session, an update, a proposal)."""

    REVIEWS = [  # client, review start, what was decided, your promise, their promise
        ("Kaveri Castings", "2026-11-30 18:30", "Move the second furnace's tapping time 30 minutes earlier", "Send the revised furnace schedule", "Share last month's scrap log"),
        ("Deccan Auto Components", "2026-12-01 18:30", "Run quick changeovers on presses 4 and 7 first", "Send the changeover checklist", "Film two changeovers on press 4"),
        ("Konkan Polymers", "2026-12-01 19:30", "Cut safety stock on the top 20 grades by a week", "Send the new stock levels", "Confirm the monsoon transport plan"),
        ("Godavari Agro Foods", "2026-12-02 18:30", "Start the morning line 40 minutes after produce arrives, not 2 hours", "Share the arrival-to-line chart", "Name a shift lead for the trial"),
        ("Rao Pharma", "2026-12-02 19:30", "Plan dispatch from the packing line, not from the warehouse", "Send the dispatch plan template", "Share three months of dispatch dates"),
        ("Malwa Packaging", "2026-12-03 18:30", "Group short runs by cylinder size", "Send the grouping rules", "Share the changeover logs"),
        ("Nilgiri Foods", "2026-12-03 19:30", "Clean between batches only on flavour changes", "Send the batch sequence", "Agree the trial week with QA"),
        ("Doaba Agri Equipment", "2026-12-04 10:00", "Build season stock in two waves, not one", "Send the two-wave stock plan", "Confirm yard space for January"),
    ]


class Screens(Screens):  # noqa: F811 (the week of Screen 4 is added to the same class)
    async def week(self, P):
        from app.domain.authority.content import week_of  # noqa: F401
        from app.domain.success.updates import update_text, week_key
        # One year in, the consultant lets the Reporting Analyst send the weekly updates without asking.
        await self.ctx.data.agent_settings.update_many({"agent": "reporting"}, {"autonomy": "auto"})
        n_notes = len(T.TARGETS[12:])
        await self.ask("book_pr", "outreach.send_batch", {"month": "2026-12"}, f"Wrote {n_notes} personal book notes for December.", "2026-11-26 10:30", done=True)
        await self.sent_batch("2026-12-01 10:00", opened=6, replied=1)
        await self.run("book_pr", f"Sent {n_notes} book notes for December after your OK. 6 opened so far, 1 reply.", "2026-12-03 18:00")
        # The weekly reviews: notes before, the write-up after, a promise on each side.
        noticed = {"Kaveri Castings": ["Moulds wait for the crane in the second shift", "Scrap is counted at the end of the month, not each day"],
                   "Deccan Auto Components": ["Dies are sharpened only when they fail", "Night shift has no one to approve a changeover"]}
        written = {}
        for i, (c, start, decided, mine, theirs) in enumerate(_Week.REVIEWS):
            pr = await self.ctx.data.projects.get(P[c])
            end = (ist(start) + timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M")
            await self.session(pr, start, end, "completed", title="Weekly review")
            prep = (ist(start) - timedelta(hours=26)).strftime("%Y-%m-%d %H:%M")
            at(prep)
            await self.ctx.data.notes.insert({"project_id": pr["_id"], "text": f"Notes for the weekly review with {c}: last week's numbers, the open promises on both sides, "
                                                                             "and one decision to ask for.", "shared": False, "actor": "agent:meeting", "kind": "prep"})
            await self.run("meeting", f"Prepared the notes for the weekly review with {c}.", prep, pr["_id"])
            at(end)
            extra = ("\n\nAlso noticed\n" + "\n".join(f"- {x}." for x in noticed[c])) if c in noticed else ""
            wn = await self.ctx.data.notes.insert({"project_id": pr["_id"], "text": f"Weekly review with {c}.\n\nDecision: {decided}.\n\nPromises\nAkshat: {mine.lower()}, "
                                                                                  f"due next week.\n{c}: {theirs.lower()}, due next week.{extra}", "shared": False,
                                                   "actor": "agent:meeting", "kind": "meeting"})
            written[c] = wn["_id"]
            t = await self.do("tasks.create", title=mine, project_id=pr["_id"], due_at=(ist(start) + timedelta(days=6)).isoformat())
            t2 = await self.do("tasks.create", title=theirs, project_id=pr["_id"], due_at=(ist(start) + timedelta(days=7)).isoformat())
            await self.ctx.data.tasks.update({"_id": t2["id"]}, {"audience": "client"})
            _ = t
            await self.run("meeting", f"Wrote up the weekly review with {c}: 1 decision and 2 promises, one on each side.", end, pr["_id"])
        # Two of the write-ups go to the client after a look; two clients are asked for data.
        for c, when in (("Kaveri Castings", "2026-11-30 19:30"), ("Deccan Auto Components", "2026-12-01 19:30")):
            await self.ask("meeting", "messages.send", {"project_id": P[c], "channel": "email", "subject": "Notes from our weekly review",
                                                        "body": "<p>Here are the decision and the promises from today's review.</p>"},
                           f"Drafted the notes from the weekly review for {c}. They wait for your OK.", when, P[c])
        for c, title, when in (("Konkan Polymers", "Share the monthly dispatch data for November", "2026-12-01 20:30"),
                               ("Malwa Packaging", "Share the changeover logs for the last four weeks", "2026-12-03 19:30")):
            await self.ask("meeting", "client_tasks.assign", {"project_id": P[c], "title": title, "channel": "both"},
                           f"Drafted a request to {c}: “{title}”. It waits for your OK.", when, P[c])
        # Weekly updates, sent by the Reporting Analyst on its own; the numbers moved first.
        for j, (c, measure_val) in enumerate((("Kaveri Castings", None), ("Deccan Auto Components", None), ("Konkan Polymers", None), ("Godavari Agro Foods", None))):
            at(f"2026-12-04 09:{10 + j}")
            wk = week_key()
            await self.ctx.data.updates.insert({"project_id": P[c], "week": wk, "key": f"{self.ctx.ws_id}:{P[c]}:{wk}", "status": "sent", "channel": "email",
                                                "drafted_by": "agent:reporting", "sent_at": now(), "client_visible": True,
                                                "text": update_text(None, {"done": ["Weekly review with the site team"], "next": ["Next week's line plan"], "waiting": [], "measures": []}),
                                                "done": ["Weekly review with the site team"], "next": ["Next week's line plan"], "waiting": [], "measures": []})
            await self.run("reporting", f"Sent this week's progress update to {c}.", f"2026-12-04 09:{10 + j}", P[c])
        for c in ("Kaveri Castings", "Deccan Auto Components", "Rao Pharma", "Nilgiri Foods"):
            m = await self.ctx.data.measures.find_one({"project_id": P[c]})
            if m:
                at("2026-12-03 16:00")
                v = round(m["baseline"] + (m["target"] - m["baseline"]) * 0.8, 1)
                await self.do("measures.update", id=m["_id"], value=v, date="2026-12-03")
                await self.run("reporting", f"Updated {c}'s numbers: {m['name'].split(' (')[0].lower()} is now {v:g}{'%' if m['kind'] == 'percent' else ''}.", "2026-12-03 16:05", P[c])
        # December's enquiries: each answered within minutes, on its own.
        for c, d in (("Vindhya Wire Works", "2026-12-01 12:12"), ("Panchganga Foods", "2026-12-02 15:32"), ("Koyna Switchgear", "2026-12-03 09:52")):
            pr = await self.ctx.data.projects.find_one({"name": c})
            await self.ctx.data.projects.update({"_id": pr["_id"]}, {"first_reply_minutes": 2, "first_reply_at": happened(d), "first_reply_how": "sent on its own"})
            await self.run("lead", f"Scored {c} and sent the reply with call times, 2 minutes after the enquiry.", d, pr["_id"])
        # Two of them have had their first call: the proposals wait for his OK. The third call is on Monday.
        for c, call in (("Vindhya Wire Works", "2026-12-02 18:30"), ("Panchganga Foods", "2026-12-03 18:30")):
            pr = await self.ctx.data.projects.find_one({"name": c})
            end = (ist(call) + timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M")
            await self.session(pr, call, end, "completed")
            at(end)
            await self.do("notes.add", project_id=pr["_id"], text=f"First call with {c}. Orders go out late in the season; they want dispatch on time without another shift.")
            f = await self.do("proposals.three_levels", project_id=pr["_id"], intro="You told me orders go out late in the season, and you want them on time without adding a shift.")
            await self.step(await self.ctx.data.projects.get(pr["_id"]), "proposal", end)
            await self.ask("proposal", "files.send", {"id": f["id"], "channel": "email", "message": "Here is my proposal, with three levels to choose from."},
                           f"Drafted the three-level proposal for {c} after the call. It waits for your OK.",
                           (ist(end) + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M"), pr["_id"])
        koy = await self.ctx.data.projects.find_one({"name": "Koyna Switchgear"})
        await self.session(koy, "2026-12-07 18:30", "2026-12-07 19:15", "booked")
        await self.ctx.data.notes.insert({"project_id": koy["_id"], "text": "Notes for the first call with Koyna Switchgear: they read your book; ask for on-time delivery, "
                                                                              "changeover time and overtime hours.", "shared": False, "actor": "agent:meeting", "kind": "prep"})
        await self.run("meeting", "Koyna Switchgear booked a first call for Monday 7 December. Prepared the notes for it.", "2026-12-03 10:20", koy["_id"])
        # Next level: two clients were ready, and both proposals have gone after his OK.
        for c, lv in (("Rao Pharma", 3), ("Doaba Agri Equipment", 2)):
            at("2026-12-02 10:00")
            await self.do("growth.flag", project_id=P[c], reason="near_end", note="Start with the numbers, then ask what they want to fix next.")
            f = await self.do("proposals.next_level", project_id=P[c])
            await self.ask("client_growth", "files.send", {"id": f["id"], "channel": "email", "message": f"Here is what I suggest next: Level {lv}."},
                           f"{c} is ready for Level {lv}. Drafted the proposal and a note on how to raise it.", "2026-12-02 10:05", P[c], done=True)
            await self.ctx.data.client_files.update({"_id": f["id"]}, {"status": "sent", "sent_at": happened("2026-12-02 11:10")})
            await self.ctx.data.projects.update({"_id": P[c]}, {"growth.due": False, "growth.proposed_at": happened("2026-12-02 11:10")})
        await self.run("client_growth", "Reviewed all 12 clients for the next level. Rao Pharma and Doaba Agri Equipment were ready; both proposals have gone.", "2026-12-02 11:15")
        # Further problems, found before the work ends and already reviewed.
        for c, items in noticed.items():
            at("2026-12-02 12:00")
            fd = await self.do("findings.save", project_id=P[c], round="before_end",
                               items=[{"problem": x, "evidence": f"Weekly review: “{x}.”", "source": {"kind": "note", "id": written[c]}, "level": 3} for x in items])
            await self.do("findings.review", id=fd.get("id") or fd.get("_id"), decisions={"0": "accepted", "1": "accepted"})
            await self.run("research", f"Found 2 further problems at {c}; you kept both for the Level 3 plan.", "2026-12-02 12:05", P[c])
        # This week's writing, and the case study.
        await self.calendar()
        await self.run("content_strategist", "Planned the topics for the next four weeks.", "2026-11-30 09:00")
        at("2026-12-03 09:30")
        art = await self.do("content.draft", week="2026-W50", title="Hidden capacity: three numbers before a third shift", body=T.HIDDEN_CAPACITY)
        await self.ask("content_strategist", "content.publish", {"id": art["id"]}, "Drafted next Tuesday's article on hidden capacity. It waits for your OK.", "2026-12-03 09:35")
        cs = await self.ctx.data.case_studies.find_one({"project_id": P["Sharma Logistics"]})
        await self.ask("case_study", "case_studies.publish", {"id": cs["_id"]}, "Wrote the Sharma Logistics case study in the client's own numbers.", "2026-11-30 11:05",
                       P["Sharma Logistics"], done=True)
        await self.ask("case_study", "messages.send", {"project_id": P["Sharma Logistics"], "channel": "email", "subject": "Two lines from you?",
                                                       "body": "<p>Dear Vikram,</p><p>Would you write two lines about the work for my proof page?</p><p>Akshat Dani</p>"},
                       "Drafted a short request to Vikram Sharma for a testimonial. It waits for your OK.", "2026-12-01 11:20", P["Sharma Logistics"])


MOCK_NUDGES = [
    ("The first weeks, in one page", "<p>Dear {first},</p><p>You asked what the first weeks would look like. In short: two weeks measuring where {thing} waits, "
     "two weeks finding the causes, then fixing the first two and making sure the fix holds.</p><p>The proposal has the three options. "
     "Is there anything I should explain before you choose?</p><p>{me}</p>"),
    ("One question on the proposal", "<p>Dear {first},</p><p>One question: would you like to start with Level 1 now, so the first results are in before {season}?</p>"
     "<p>If the timing is wrong, tell me that and I will write again later.</p><p>{me}</p>"),
    ("Shall I close this for now?", "<p>Dear {first},</p><p>I haven't heard back, so perhaps the timing isn't right. Shall I close this for now? "
     "A one-word reply is enough either way.</p><p>{me}</p>")]

# Made-up clients for steps 15-17 (--add-clients). Emails go to Resend's test address; no phone numbers.
MOCK_CLIENTS = [
    {"name": "Kavita Rao", "role": "Director", "company": "Rao Agro Exports", "source": "Book", "thing": "an order", "season": "the grape season",
     "enquiry": ("2026-10-06 11:20", "Hello Akshat, I read your book. Our packhouse runs two shifts and orders still wait a day before dispatch. Can we talk?"),
     "call": ("2026-10-09 17:00", "2026-10-09 17:45"),
     "notes": "First call with Kavita Rao, Director, Rao Agro Exports, Nashik. Grape and pomegranate packhouse, about ₹60 crore revenue. "
              "Orders wait about a day between packing and dispatch; 18% of export containers leave late; demurrage about ₹4 lakh a month. "
              "Goal: same-day dispatch for 90% of orders by March. She decides. She wants to start before the grape season.",
     "intro": "You told me orders wait about a day between packing and dispatch, 18% of export containers leave late, and demurrage runs about ₹4 lakh a month. "
              "You want same-day dispatch for 90% of orders by March.",
     "nudges": ["2026-10-12 10:00", "2026-10-15 10:00"], "signed": "2026-10-19 16:30", "paid": "2026-10-21"},
    {"name": "Imran Shaikh", "role": "Founder", "company": "Shaikh Cargo Movers", "source": "Referral", "thing": "a container", "season": "the year-end rush",
     "enquiry": ("2026-10-27 16:05", "Hi Akshat, Kabir from the Logistics Leaders Summit suggested I speak to you. Our containers sit at the yard for days and "
                                     "customers keep chasing us. Budget is there if the fix is real."),
     "call": ("2026-10-30 12:00", "2026-10-30 12:45"),
     "notes": "First call with Imran Shaikh, Founder, Shaikh Cargo Movers, Navi Mumbai. 35 trailers, container yard at Uran, about ₹28 crore revenue. "
              "Containers wait 2.5 days in the yard on average; 30% of customer calls are 'where is my container'. "
              "Goal: under one day in the yard by February. He decides with his brother. Wants to start in November.",
     "intro": "You told me containers wait about 2.5 days in the yard and almost a third of customer calls ask where a container is. "
              "You want them out in under a day by February.",
     "nudges": ["2026-11-02 10:00", "2026-11-05 10:00", "2026-11-09 10:00"], "signed": "2026-11-11 18:10", "paid": "2026-11-13"},
    {"name": "Sunil Patil", "role": "CEO", "company": "Patil Cold Storage", "source": "LinkedIn", "thing": "a pallet", "season": "the summer peak",
     "enquiry": ("2026-11-23 10:40", "Saw your post about waiting time. Our cold rooms are full but trucks still queue outside for hours. Worth a chat?"),
     "call": ("2026-11-26 15:00", "2026-11-26 15:45"),
     "notes": "First call with Sunil Patil, CEO, Patil Cold Storage, Pune. Four cold-storage sites, about ₹35 crore revenue. "
              "Reefer trucks queue 3 to 4 hours to unload; pallets are put away by memory, so picking takes twice as long as it should. "
              "Goal: unloading inside an hour by April. He decides with his CFO. Wants to start in January.",
     "intro": "You told me reefer trucks queue three to four hours to unload, and picking takes about twice as long as it should. "
              "You want every truck unloaded inside an hour by April.",
     "nudges": ["2026-11-29 10:00", "2026-12-02 10:00"], "signed": None, "paid": None},
]


class Clients(Loader):
    """Adds the made-up clients above to a practice that is already in use. Touches nothing else in it."""

    async def add(self, m):
        from app.agents.defs import score_lead
        from app.core.events import log
        first = m["name"].split()[0]
        from app.db import get_db
        me = (await get_db().users.find_one({"_id": self.ctx.user_id}) or {}).get("name") or "Your consultant"
        when, text = m["enquiry"]
        pr = await self.lead(m["name"], m["role"], m["company"], m["source"], when, text, replied_min=3)
        pid = pr["_id"]
        await self.ctx.data.projects.update({"_id": pid}, {"name": f"{m['name']} — {m['company']}"})
        c = await self.ctx.data.contacts.get(pr["contact_ids"][0])
        score, _ = score_lead(c, text, m["source"])
        await self.ctx.data.notes.insert({"project_id": pid, "text": f"Lead score {score}/100.", "shared": False, "actor": "agent:lead", "kind": "note"})
        await self.message(pr, "out", f"Re: your enquiry, {first}", f"<p>Hi {first},</p><p>Thank you for reaching out from {m['company']}. Could we do a short call? "
                           f"Here are a few times that work for me, or pick any time from the link below.</p><p>Speak soon,<br>{me}</p>",
                           (ist(when) + timedelta(minutes=3)).strftime("%Y-%m-%d %H:%M"), "agent:lead")
        await self.run("lead", f"Scored {m['company']} {score}/100 and sent the first reply with call times, 3 minutes after the enquiry.",
                       (ist(when) + timedelta(minutes=3)).strftime("%Y-%m-%d %H:%M"), pid)
        start, end = m["call"]
        await self.session(pr, start, end, "completed")
        at(end)
        n = await self.do("notes.add", project_id=pid, text=m["notes"])
        await self.ctx.data.notes.update({"_id": n["id"]}, {"kind": "meeting"})
        at((ist(end) + timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M"))
        f = await self.do("proposals.three_levels", project_id=pid, intro=m["intro"])
        sent = (ist(end) + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
        await self.ask("proposal", "files.send", {"id": f["id"], "channel": "email", "message": "Here is my proposal, with three levels to choose from."},
                       f"Drafted the three-level proposal for {m['company']} on the day of the call.", sent, pid, done=True)
        at(sent)
        await self.ctx.data.client_files.update({"_id": f["id"]}, {"status": "sent", "sent_at": now()})
        await log(self.ctx, pid, "file", f"Proposal sent to {m['name']}: three levels")
        for (subj, body), w in zip(MOCK_NUDGES, m["nudges"]):
            await self.message(pr, "out", subj, body.format(first=first, me=me, thing=m["thing"], season=m["season"]), w, "agent:followup")
            await log(self.ctx, pid, "followup", f"Follow-up sent to {m['name']}: “{subj}”")
            await self.run("followup", f"Followed up with {m['company']} on the proposal: “{subj}”.", w, pid)
        await self.ctx.data.projects.update({"_id": pid}, {"nudges": len(m["nudges"]), "last_nudge_at": ist(m["nudges"][-1]), "last_activity_at": ist(m["nudges"][-1])})
        dates = {"enquiry": when[:10], "first_meeting": start[:10], "proposal": sent[:10]}
        if not m["signed"]:
            await self.step(await self.ctx.data.projects.get(pid), "agreement", m["nudges"][-1][:10], dates, stage="proposal_sent")
            return pid
        at(m["signed"])
        lv = (await self.ctx.ws())["levels"][0]
        await self.ctx.data.client_files.update({"_id": f["id"]}, {"status": "completed", "completed_at": now(), "chosen_level": 1})
        await log(self.ctx, pid, "file", f"{m['name']} signed the proposal and chose Level 1 · {lv['name']} ({inr(lv['fee_paise'])})")
        inv = await self.paid_level(await self.ctx.data.projects.get(pid), 1, [(m["paid"], True)])
        doc = await self.ctx.data.client_files.get(f["id"])
        for pg in doc["pages"]:
            for b in pg["blocks"]:
                if b["type"] == "invoice":
                    await self.ctx.data.invoices.hard_delete({"_id": b.get("invoice_id"), "status": "draft"})
                    b["invoice_id"] = inv["_id"]
        await self.ctx.data.client_files.update({"_id": doc["_id"]}, {"pages": doc["pages"]})
        await self.ctx.data.invoices.update({"_id": inv["_id"]}, {"file_id": doc["_id"]})
        await self.run("collections", f"{inr(lv['fee_paise'])} from {m['company']} is marked as received.", m["paid"] + " 15:05", pid)
        await self.step(await self.ctx.data.projects.get(pid), "start", m["paid"], dict(dates, agreement=m["signed"][:10]), stage="advance_paid")
        return pid


async def add_clients(ws_id, user_id):
    """Steps 15-17 for a practice in use: three made-up clients with their history. Refuses to add them twice."""
    from app.core import events
    from app.core.context import Ctx
    from app.db import get_db
    ctx = Ctx(ws_id=ws_id, user_id=user_id, role="owner")
    ws = await ctx.ws()
    if ws.get("demo_clients_at") or await ctx.data.projects.count({"name": {"$in": [f"{m['name']} — {m['company']}" for m in MOCK_CLIENTS]}}):
        raise SystemExit("These clients are already in this practice.")
    if [lv.get("fee_paise") for lv in ws.get("levels") or []][:1] != [L1]:
        raise SystemExit("Level 1 must be ₹4,00,000 in this practice first (Settings → Levels).")
    events.LOADING_HISTORY = True
    try:
        ldr = Clients(ctx, "demo.consultantsoffice.ai", sink=True)
        pids = [await ldr.add(m) for m in MOCK_CLIENTS]
    finally:
        events.LOADING_HISTORY = False
        util.reset_clock()
    await get_db().workspaces.update_one({"_id": ws_id}, {"$set": {"demo_clients_at": now()}})
    return pids


def aware_created(pr):
    from app.core.util import aware
    return aware(pr["created_at"])


async def load(stage, ws_id, user_id, domain, reset=False, client=None):
    """Fill one practice (stage 1-4, or "screen2"-"screen4"). Returns what it now holds."""
    from app.core import events
    from app.core.context import Ctx
    from app.db import TENANT_COLLECTIONS, get_db
    ctx = Ctx(ws_id=ws_id, user_id=user_id, role="owner")
    ws = await ctx.ws()
    used = await ctx.data.projects.count({}) + await ctx.data.contacts.count({})
    if used and not (reset and ws.get("demo_stage") == stage):
        raise SystemExit("This practice already has contacts or projects. Use --reset, and only on an account this loader filled at the same stage.")
    if reset and ws.get("demo_stage") == stage:
        for name in TENANT_COLLECTIONS:
            if name not in KEEP:
                await getattr(ctx.data, name).hard_delete({})
    events.LOADING_HISTORY = True
    try:
        if str(stage).startswith("screen"):
            n = int(str(stage)[-1])
            ldr = Screens(ctx, domain, client, sink=(n == 2))
            # The first reply goes out on its own on every screen; alerts reach the consultant's WhatsApp only on the live screen.
            await ldr.base(stage, first_reply_auto=True, whatsapp_alerts=(n == 2))
            await getattr(ldr, str(stage))()
        else:
            ldr = Loader(ctx, domain)
            await ldr.base(stage)
            await getattr(ldr, f"stage{stage}")()
        await ldr.finish()
    finally:
        events.LOADING_HISTORY = False
        util.reset_clock()
    await get_db().workspaces.update_one({"_id": ws_id}, {"$set": {"demo_loaded_at": now()}})
    return {c: await getattr(ctx.data, c).count({}) for c in ("contacts", "projects", "approvals", "agent_runs", "outreach", "content_pieces", "invoices")}


async def screen_practice(owner, n, name):
    """The practice for one screen under this login: found by its screen number, or made once. Never any other practice."""
    from app.db import get_db
    from app.domain.workspace.workspace import create_workspace
    db = get_db()
    ws = await db.workspaces.find_one({"owner_id": owner["_id"], "demo_screen": n})
    if ws:
        return ws, False
    ws = await create_workspace(owner, name)
    ws_id = ws["_id"] if isinstance(ws, dict) else ws
    await db.workspaces.update_one({"_id": ws_id}, {"$set": {"demo_screen": n, "demo_label": SCREENS[n]}})
    return await db.workspaces.find_one({"_id": ws_id}), True


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--screen", type=int, choices=[2, 3, 4], help="call 3 demo: the screen to load (a practice of its own under the login)")
    ap.add_argument("--stage", type=int, choices=[1, 2, 3, 4], help="the earlier guide: the stage to load into the login's only practice")
    ap.add_argument("--phone", help="with --stage: the demo account's login, e.g. +919812345678")
    ap.add_argument("--confirm", required=True, help="with --stage: that practice's address. With --screen: the address of any practice the login owns")
    ap.add_argument("--client-email", help="with --screen: Vikram Sharma's email (ours: what is sent to him reaches our second phone)")
    ap.add_argument("--client-phone", help="with --screen: Vikram Sharma's mobile (ours)")
    ap.add_argument("--domain", default="demo.consultantsoffice.ai", help="email domain for the made-up people; must be ours")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--add-clients", action="store_true", help="steps 15-17: add three made-up clients to the practice at --confirm (it may be in use)")
    a = ap.parse_args()
    if a.add_clients:
        for v in settings.VENDORS:
            os.environ[f"VENDOR_{v.upper()}"] = "fake"
        from app import domain
        from app.db import get_db
        domain.load()
        ws = await get_db().workspaces.find_one({"slug": a.confirm})
        if not ws:
            raise SystemExit(f"No practice at “{a.confirm}”.")
        print(f"Adding {', '.join(m['name'] for m in MOCK_CLIENTS)} to “{ws['name']}” at “{ws['slug']}”…")
        await add_clients(ws["_id"], ws["owner_id"])
        print("Done. They are under Projects; Kavita Rao and Imran Shaikh paid Level 1, Sunil Patil is waiting after two follow-ups.")
        return
    if bool(a.screen) == bool(a.stage):
        raise SystemExit("Give either --screen or --stage.")
    for v in settings.VENDORS:
        os.environ[f"VENDOR_{v.upper()}"] = "fake"
    from app import domain
    from app.db import get_db
    domain.load()
    if a.screen:
        if not (a.client_email and a.client_phone):
            raise SystemExit("Give --client-email and --client-phone: Vikram Sharma's replies must reach our own second phone.")
        known = await get_db().workspaces.find_one({"slug": a.confirm})
        owner = known and await get_db().users.find_one({"_id": known["owner_id"]})
        if not owner:
            raise SystemExit(f"No practice at “{a.confirm}”.")
        ws, made = await screen_practice(owner, a.screen, T.PROFILE["name"].split(" — ")[0] + " Consulting")
        print(f"{'Made' if made else 'Using'} “{SCREENS[a.screen]}” for the login {owner['phone'][:-4]}XXXX: practice “{ws['name']}” at “{ws['slug']}”…")
        print(await load(f"screen{a.screen}", ws["_id"], owner["_id"], a.domain, a.reset, client={"email": a.client_email, "phone": a.client_phone}))
        print(f"Open it from the practice switcher: “{SCREENS[a.screen]} · {ws['name']}”. Its enquiry form: /c/{ws['slug']}/form/"
              f"{(await get_db().lead_forms.find_one({'workspace_id': ws['_id']}))['slug']}")
        return
    if not a.phone:
        raise SystemExit("Give --phone with --stage.")
    user = await get_db().users.find_one({"phone": a.phone})
    ws = user and await get_db().workspaces.find_one({"owner_id": user["_id"]})
    if not ws:
        raise SystemExit("No account with that phone. Sign up with it first.")
    if await get_db().workspaces.count_documents({"owner_id": user["_id"]}) > 1 or ws["slug"] != a.confirm:
        raise SystemExit(f"Not loaded: that phone's practice is “{ws['name']}” at “{ws['slug']}”, and --confirm says “{a.confirm}” (or there is more than one).")
    print(f"Loading stage {a.stage} into “{ws['name']}” ({ws['slug']})…")
    print(await load(a.stage, ws["_id"], user["_id"], a.domain, a.reset))


if __name__ == "__main__":
    asyncio.run(main())
