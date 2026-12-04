"""Parts 4-6 of the call on one real client already in a practice (steps 18-27).

    python -m app.demo.journey --project <project id> --part ten-weeks --confirm <practice address>
    python -m app.demo.journey --project <project id> --part finished  --confirm <practice address>

ten-weeks (steps 18-24): "let's say we are ten weeks in". The client's history so far (enquiry, call, signed
proposal, confirmed payment) is moved 70 days back, so it started in September, and ten weeks of Level 1 are
added: the plan and three measures of success from week one, nine weekly updates sent and this week's waiting
for your OK, three review meetings with their decisions and promises (yours is due on Monday, with its alert),
the further problems found in those meetings, and the next level: the flag, the words to raise it, the Level 2
proposal waiting for your OK, and its fee in the forecast for January to March.

finished (steps 25-26): "let's say the work is finished". The final numbers are recorded, the results summary is
written and the Case Study Writer's anonymised draft is ready on Proof, in the client's numbers, for you to publish.
Step 27 is live: an enquiry sent from the case study's link on your proof page arrives with the source "Case study".

Safety:
- Only that project in only that practice (its address typed as --confirm), and only once per part.
- ten-weeks needs the client's proposal signed by both of you and the payment confirmed first.
- Every outside service is a stand-in for this process: nothing is sent and no AI is called. What waits in
  Approvals is sent only when you approve it, from the live site.
- The words and numbers are sample content for the demo: change any of them on the screens.
"""
import argparse
import asyncio
import os
import re
from datetime import datetime, timedelta

from app.core import settings, util
from app.core.util import inr, now
from app.demo.load import Loader, at, ist

SHIFT_DAYS = 70
TODAY = "2026-12-04"

MEASURES = [  # name, kind, start, target, weekly values (2 Oct ... 27 Nov), today
    ("Hours a week on manual work (data entry, follow-ups, reports)", "number", 62, 20, [62, 61, 58, 55, 50, 44, 39, 35, 31], 29),
    ("Time to send a quote (hours)", "number", 48, 4, [48, 48, 46, 40, 30, 22, 14, 10, 8], 7),
    ("Enquiries answered within one hour (%)", "percent", 35, 90, [35, 35, 38, 45, 58, 66, 74, 79, 82], 84),
]
FINAL = [24, 5, 91]
WEEKLY = [  # Friday, done, next
    ("2026-10-02", "Mapped every manual step from enquiry to invoice with your team", "Time each step for one full week"),
    ("2026-10-09", "Timed every step for a week: 62 hours of manual work", "Find the five steps that cost the most hours"),
    ("2026-10-16", "Found the five steps that cost the most hours", "Agree which two to automate first"),
    ("2026-10-23", "Agreed the first two: enquiry replies and quotes", "Build the enquiry reply flow"),
    ("2026-10-30", "The enquiry reply flow is live for the website form", "Build the quote template from the price list"),
    ("2026-11-06", "The quote template is live: quotes now go out the same day", "Connect the CRM so customer details are typed once"),
    ("2026-11-13", "The CRM is connected: customer details are typed once", "Make the weekly sales report build itself"),
    ("2026-11-20", "The weekly sales report now builds itself every Monday", "Train the team and review the numbers"),
    ("2026-11-27", "Trained the sales team on the new flow", "Review the results with you on 3 December"),
]
PROBLEMS = {  # meeting day -> (the further problem raised there, the level that fixes it)
    "2026-11-19": ("Invoices are still made by hand in the accounts software, two days after delivery", 2),
    "2026-11-26": ("Nobody sees the daily numbers, so missed follow-ups are found a week late", 2),
    "2026-12-03": ("New people take three weeks to learn the tools, because nothing is written down", 3),
}


def meeting(first, company, day, label, summary, decisions, promises):
    return (f"Review meeting with {first}, {company}. {label}.\n\nSummary\n{summary} {PROBLEMS[day][0]}.\n\nDecisions\n"
            + "\n".join(f"{i + 1}. {d}" for i, d in enumerate(decisions)) + "\n\nPromises\n" + "\n".join(promises))


def shifted(v, d):
    """Every date in a stored record, moved by d. Text, ids and amounts stay as they are."""
    if isinstance(v, datetime):
        return v + d
    if isinstance(v, dict):
        return {k: shifted(x, d) for k, x in v.items()}
    if isinstance(v, list):
        return [shifted(x, d) for x in v]
    return v


class Journey(Loader):
    async def setup(self, pid):
        from app.db import get_db
        self.pid = pid
        self.pr = await self.ctx.data.projects.get(pid)
        if not self.pr:
            raise SystemExit("No such project in this practice.")
        self.c = await self.ctx.data.contacts.get(self.pr["contact_ids"][0])
        self.first = (self.c.get("first_name") or self.c["name"]).split()[0]
        self.company = self.c.get("company") or self.pr["name"].split(" — ")[0]
        self.me = (await get_db().users.find_one({"_id": self.ctx.user_id}) or {}).get("name") or "Your consultant"
        self.ws = await self.ctx.ws()

    async def move_back(self):
        """The client's real history so far, 70 days earlier (as if the enquiry came in late September)."""
        from app.db import TENANT_COLLECTIONS, get_db
        db, d, pid = get_db(), timedelta(days=-SHIFT_DAYS), self.pid
        files = [f["_id"] for f in await self.ctx.data.client_files.find({"project_id": pid})]
        invs = [i["_id"] for i in await self.ctx.data.invoices.find({"project_id": pid})]
        n = 0
        for name in TENANT_COLLECTIONS:
            q = {"workspace_id": self.ctx.ws_id, "$or": [{"project_id": pid}, {"_id": pid}, {"_id": {"$in": self.pr["contact_ids"]}},
                                                         {"file_id": {"$in": files}}, {"invoice_id": {"$in": invs}}]}
            async for doc in db[name].find(q):
                new = shifted({k: v for k, v in doc.items() if k not in ("_id", "deleted_at")}, d)
                if new != {k: v for k, v in doc.items() if k not in ("_id", "deleted_at")}:
                    await db[name].replace_one({"_id": doc["_id"]}, dict(new, _id=doc["_id"], deleted_at=doc.get("deleted_at")))
                    n += 1
        from app.core.util import fmt_dt
        async for s in db.signatures.find({"workspace_id": self.ctx.ws_id, "project_id": pid}):
            await db.signatures.update_one({"_id": s["_id"]}, {"$set": {"signed_at_ist": fmt_dt(s["signed_at"])}})
        # The call happened: nothing may treat it as still to come (or as just ended, which would draft another proposal).
        await db.sessions.update_many({"workspace_id": self.ctx.ws_id, "project_id": pid, "status": "booked"},
                                      {"$set": {"status": "completed", "ended_emitted": True}})
        return n

    async def ten_weeks(self, real=True, next_level=True):
        from app.domain.journey.alerts import raise_alert
        from app.domain.success.updates import update_text, week_key
        pid, first, company = self.pid, self.first, self.company
        if self.pr.get("demo_journey"):
            raise SystemExit("Already ten weeks in.")
        files = await self.ctx.data.client_files.find({"project_id": pid})
        signed = [f for f in files if f.get("signed_blocks")]
        if not signed:
            raise SystemExit(f"Not yet: {first}'s proposal isn't signed by both of you. Press Sign on it first.")
        inv = await self.ctx.data.invoices.find_one({"project_id": pid, "status": "paid"})
        if not inv:
            raise SystemExit(f"Not yet: confirm {first}'s payment first (Payments, or the project's invoice).")
        moved = await self.move_back() if real else 0
        self.pr = await self.ctx.data.projects.get(pid)
        from app.domain.revenue.levels import practice_levels
        lv = {x["n"]: x for x in practice_levels(self.ws)}
        l1, l2 = lv.get(1) or {}, lv.get(2) or {}
        # Week one: the plan and the agreed measures of success.
        at("2026-09-28 10:00")
        await self.do("plans.draft", project_id=pid)
        phases = [("Measure", "2026-09-28", "2026-10-09", ["Map every manual step from enquiry to invoice", "Agree the three measures"]),
                  ("Find", "2026-10-12", "2026-10-23", ["Find the five steps that cost the most hours", "Choose the two to automate first"]),
                  ("Fix", "2026-10-26", "2026-11-27", ["Enquiry replies and quotes automated", "CRM connected and the weekly report built"]),
                  ("Hold", "2026-11-30", "2026-12-11", ["The team runs the new flow on its own", "Final Level 1 report presented"])]
        await self.do("plans.save", project_id=pid, start="2026-09-28", end="2026-12-11", gaps=[],
                      scope=f"Level 1 · {l1.get('name') or 'Diagnosis'}: find where manual work slows {company} down, and automate the first two steps.",
                      phases=[{"name": n, "start": a, "end": b, "milestones": [{"title": m, "due": b, "done": b < TODAY} for m in ms]} for n, a, b, ms in phases])
        plan = await self.ctx.data.plans.find_one({"project_id": pid})
        await self.do("plans.publish", id=plan["_id"])
        await self.ctx.data.measures.hard_delete({"project_id": pid})
        for name, kind, base, target, weekly, today in MEASURES:
            at("2026-09-28 11:00")
            m = await self.do("measures.save", project_id=pid, name=name, kind=kind, baseline=base, target=target, by="2026-12-11")
            for (d, _, _), v in list(zip(WEEKLY, weekly)) + [((TODAY[:8] + "03", 0, 0), today)]:
                at(d + " 16:00")
                await self.do("measures.update", id=m["id"], value=v, date=d)
        await self.run("engagement", f"Wrote the engagement plan and three measures of success for {company} in week one.", "2026-09-28 10:30", pid)
        # Three review meetings, each written up, with what was decided and promised.
        meetings = {}
        texts = {
            "2026-11-19": ("Thursday 19 November 2026", "Quotes now go out in about 10 hours, down from 48. Manual work is down to 35 hours a week from 62.",
                           ["Keep the quote template as the only way to send a quote.", "Connect the CRM before the next review."],
                           [f"{self.me}: share the CRM field list, due Monday 23 November.", f"{first}: confirm who owns the price list, due Monday 23 November."]),
            "2026-11-26": ("Thursday 26 November 2026", "The weekly sales report now builds itself. 79% of enquiries are answered within an hour, up from 35%.",
                           ["Train the whole sales team on the new flow next week.", "Review the results on 3 December."],
                           [f"{self.me}: send the training checklist, due Monday 30 November."]),
            "2026-12-03": ("Thursday 3 December 2026", "Manual work is 29 hours a week, down from 62. Quotes take 7 hours, down from 48. 84% of enquiries are answered within an hour.",
                           ["The new flow stays; quotes are never sent by hand again.", "The final Level 1 report will be presented on 11 December."],
                           [f"{self.me}: send the automation cost sheet, due Monday 7 December.", f"{self.me}: share the handover playbook, due Wednesday 9 December.",
                            f"{first}: give access to the accounts software, due Tuesday 8 December.", f"{first}: name one owner for each automated flow, due Wednesday 9 December."]),
        }
        for d, (label, summary, decisions, promises) in texts.items():
            at(d + " 17:00")
            c = self.ctx.child(actor="agent:meeting", user_id=None)
            note = await c.data.notes.insert({"project_id": pid, "text": meeting(first, company, d, label, summary, decisions, promises), "shared": False,
                                              "author_id": None, "actor": c.actor, "kind": "meeting"})
            meetings[d] = note["_id"]
            await self.run("meeting", f"Wrote up the review meeting of {label.split(' ', 1)[1].rsplit(' ', 1)[0]}.", d + " 17:05", pid)
        at("2026-12-03 17:10")
        mine = None
        for title, due, side in (("Send the automation cost sheet", "2026-12-07 18:00", "you"), ("Share the handover playbook", "2026-12-09 18:00", "you"),
                                 ("Give access to the accounts software", "2026-12-08 18:00", "client"), ("Name one owner for each automated flow", "2026-12-09 18:00", "client")):
            t = await self.do("tasks.create", title=title, project_id=pid, due_at=ist(due).isoformat())
            if side == "client":
                await self.ctx.data.tasks.update({"_id": t["id"]}, {"audience": "client"})
            mine = mine or t
        # Weekly updates: nine sent, this week's waits for your OK.
        cur = await self.ctx.data.projects.get(pid)

        def words(done, nxt, i, waiting=()):
            return update_text(cur, {"done": [done], "next": [nxt], "waiting": list(waiting), "measures": [
                {"name": "Manual work", "latest": f"{MEASURES[0][4][i] if i < 9 else MEASURES[0][5]} hours a week", "target": "20 hours"},
                {"name": "Time to send a quote", "latest": f"{MEASURES[1][4][i] if i < 9 else MEASURES[1][5]} hours", "target": "4 hours"}]}, first)
        for i, (d, done, nxt) in enumerate(WEEKLY):
            at(d + " 17:00")
            wk = week_key()
            await self.ctx.data.updates.insert({"project_id": pid, "week": wk, "key": f"{self.ctx.ws_id}:{pid}:{wk}", "status": "sent", "text": words(done, nxt, i),
                                                "channel": "email", "sent_at": now(), "client_visible": True, "drafted_by": "agent:reporting",
                                                "done": [done], "next": [nxt], "waiting": [], "measures": []})
            await self.run("reporting", f"Sent the week's update to {first}.", d + " 17:05", pid)
        at(TODAY + " 09:00")
        wk = week_key()
        if not await self.ctx.data.alerts.find_one({"key": f"{self.ctx.ws_id}:job:updates:{wk}"}):   # the worker's own Friday run must not draft a second one
            await self.ctx.data.alerts.insert({"key": f"{self.ctx.ws_id}:job:updates:{wk}", "kind": "job_run", "text": f"updates:{wk}", "at": now(),
                                               "seen": True, "silent": True})
        u = await self.ctx.data.updates.insert({"project_id": pid, "week": wk, "key": f"{self.ctx.ws_id}:{pid}:{wk}", "status": "draft", "channel": "email",
                                                "drafted_by": "agent:reporting", "done": [], "next": [], "waiting": [], "measures": [],
                                                "text": words("Reviewed the results with you on 3 December and agreed what stays manual",
                                                              "Hand over the playbook, then present the final Level 1 report on 11 December", 9,
                                                              ["access to the accounts software (8 December)", "one owner for each automated flow (9 December)"])})
        await self.ask("reporting", "updates.send", {"id": u["_id"]}, f"Drafted this week's update for {first}. It waits for your OK.", TODAY + " 09:05", pid)
        # Your promise due on Monday, with its alert.
        tk = await self.ctx.data.tasks.find_one({"project_id": pid, "title": "Send the automation cost sheet"})
        from app.core.util import aware
        at(TODAY + " 08:00")
        await raise_alert(self.ctx, f"promise:{tk['_id']}:{aware(tk['due_at']).isoformat()}", "promise_due",
                          f"Due Monday 7 December: send the automation cost sheet ({company}). You promised it at the meeting of 3 December.",
                          link="/promises", project_id=pid, engine="success", whatsapp=False)
        await self.ctx.data.tasks.update({"_id": tk["_id"]}, {"promise_alerted": True})
        # The further problems, each from the meeting it was raised in.
        at("2026-12-03 18:00")
        await self.do("findings.save", project_id=pid, round="before_end", items=[
            {"problem": p, "level": lvl, "source": {"kind": "note", "id": meetings[d]},
             "evidence": f"{p}."} for d, (p, lvl) in PROBLEMS.items()])
        await self.run("research", f"Found 3 further problems at {company}, each with the meeting it came from.", "2026-12-03 18:01", pid)
        await self.step(await self.ctx.data.projects.get(pid), "delivery", "2026-09-28", stage="in_delivery",
                        dates={k: v.strftime("%Y-%m-%d %H:%M") for k, v in self.done_dates().items()})
        await self.ctx.data.projects.update({"_id": pid}, {"demo_journey": "ten_weeks", "last_activity_at": now()})
        if not next_level:
            return {"moved_records": moved}
        self.pr = await self.ctx.data.projects.get(pid)
        return dict(await self.next_level(), moved_records=moved)

    async def next_level(self):
        """Part 5 (steps 23-24): the moment for Level 2, the words to raise it, the proposal waiting for your OK, its fee in the forecast."""
        from app.domain.revenue.levels import practice_levels
        pid, first, company = self.pid, self.first, self.company
        if self.pr.get("demo_journey") not in ("ten_weeks", "finished"):      # Part 5 may be loaded before or after Part 6
            raise SystemExit("Load ten-weeks first: the next level follows it.")
        if self.pr.get("demo_next_level") or await self.ctx.data.projects.count({"name": f"{company}: Level 2"}):
            raise SystemExit(f"{first}'s next level is already loaded.")
        l2 = {x["n"]: x for x in practice_levels(await self.ctx.ws())}.get(2) or {}
        # The next level: the moment, the words, the proposal and its fee in the forecast.
        how = (f"Start with the numbers: manual work from 62 to 29 hours a week, quotes from 48 to 7 hours. Then name the two problems "
               f"raised at the review meetings: invoices made by hand, and no daily numbers. Ask: “Would it help to fix these two next?” "
               f"Let {first} answer before you show the fee.")
        at(TODAY + " 09:10")
        await self.do("growth.flag", project_id=pid, reason="near_end", note=how)
        await self.ctx.child(actor="agent:client_growth").data.notes.insert({"project_id": pid, "text": "How to raise the next level:\n" + how, "shared": False,
                                                                            "actor": "agent:client_growth"})
        nf = await self.do("proposals.next_level", project_id=pid)
        fee = l2.get("fee_paise") or 0
        await self.ask("client_growth", "files.send", {"id": nf["id"], "channel": "email", "message": f"Here is what I suggest next: Level 2 · {l2.get('name') or ''}."},
                       f"Level 1 is close to finished, so I drafted the Level 2 proposal ({inr(fee)}) and a note on how to raise it. It waits for your OK.",
                       TODAY + " 09:12", pid)
        await self.run("client_growth", f"Level 1 at {company} is in its last week, with results in: the moment for Level 2. Drafted the proposal ({inr(fee)}) "
                       f"and the words to raise it.", TODAY + " 09:12", pid)
        at(TODAY + " 09:15")
        stage = await self.ctx.data.stages.find_one({"key": "proposal_sent"})
        nxt = await self.do("projects.create", name=f"{company}: Level 2", contact_ids=self.pr["contact_ids"], value_paise=fee, source=self.pr.get("source") or "Website",
                            **({"stage_id": stage["_id"]} if stage else {}))
        await self.do("projects.set_revenue_spread", id=nxt["id"], value_paise=fee, expected_close="2027-01-15",
                      spread=[{"month": "2027-01", "amount_paise": fee // 2}, {"month": "2027-03", "amount_paise": fee - fee // 2}])
        await self.ctx.data.projects.update({"_id": nxt["id"]}, {"journey": {"step": "proposal", "status": "active", "steps": {}, "since": now()}, "tags": ["next level"]})
        await self.ctx.data.projects.update({"_id": pid}, {"demo_next_level": True, "last_activity_at": now()})
        return {"level_2_project": nxt["id"], "fee": fee}

    def done_dates(self):
        j = (self.pr.get("journey") or {}).get("steps") or {}
        out = {k: v.get("done_at") for k, v in j.items() if v.get("done_at")}
        out.setdefault("start", ist("2026-09-28 10:00"))
        return {k: v for k, v in out.items() if isinstance(v, datetime)}

    async def finished(self):
        pid, first, company = self.pid, self.first, self.company
        if self.pr.get("demo_journey") != "ten_weeks":
            raise SystemExit("Load ten-weeks first (and only once): finished follows it.")
        at(TODAY + " 10:00")
        final = {name: v for (name, *_), v in zip(MEASURES, FINAL)}     # by name: the three were saved in the same second
        for m in await self.ctx.data.measures.find({"project_id": pid}):
            if m["name"] in final:
                await self.do("measures.update", id=m["_id"], value=final[m["name"]], date=TODAY)
        await self.do("results.summarise", project_id=pid)
        cs = await self.ctx.child(actor="agent:case_study", user_id=None).data.case_studies.find_one({"project_id": pid})
        if not cs:
            cs = await self.do("case_studies.draft", project_id=pid)
        await self.do("case_studies.update", id=cs.get("id") or cs["_id"],
                      title="How a growing business cut manual work from 62 to 24 hours a week, and now sends quotes in 5 hours, not 48",
                      client_label="A growing services business", problem="The team typed the same details again and again, quotes took two days, and enquiries waited.",
                      what_we_did="We timed every manual step for a week, automated the two that cost the most (enquiry replies and quotes), "
                                  "connected the CRM so details are typed once, and made the weekly report build itself.",
                      result_lines=["Manual work: 62 to 24 hours a week", "Time to send a quote: 48 hours to 5 hours", "Enquiries answered within an hour: 35% to 91%"])
        await self.run("case_study", f"Wrote the case study for {company}, anonymised, in their own numbers. It is on Proof for you to publish.", TODAY + " 10:05", pid)
        await self.step(await self.ctx.data.projects.get(pid), "proof", TODAY + " 10:00", stage=None,
                        dates=dict({k: v.strftime("%Y-%m-%d %H:%M") for k, v in self.done_dates().items()},
                                   delivery=TODAY + " 09:00", results=TODAY + " 09:30", next_level=TODAY + " 09:45"))
        await self.ctx.data.projects.update({"_id": pid}, {"demo_journey": "finished"})
        return {"case_study": cs.get("id") or cs["_id"]}


MOCK = {"name": "Rahul Kapoor", "role": "Managing Director", "company": "Kapoor Distribution", "source": "Book",
        "enquiry": ("2026-09-24 11:20", "Hello {me}, I read your book. We are a ₹40 crore FMCG distributor in Pune. My team spends half the week typing orders, "
                                        "chasing payments and making reports by hand, and quotes take two days. Can we talk?"),
        "call": ("2026-09-25 17:00", "2026-09-25 17:45"),
        "notes": "First call with Rahul Kapoor, Managing Director, Kapoor Distribution, Pune. FMCG distribution, about ₹40 crore revenue, 35 people. "
                 "The problem: the sales and back-office team spend about 62 hours a week on manual work: typing orders, chasing payments, building reports. "
                 "Quotes take about 48 hours. Only about a third of enquiries are answered within an hour. "
                 "Goal: halve the manual work and send quotes the same day, before the festive season ends. He decides. He wants to start on Monday.",
        "intro": "You told me your team spends about 62 hours a week on manual work, quotes take two days, and only a third of enquiries "
                 "are answered within an hour. You want to halve the manual work and send quotes the same day.",
        "signed": "2026-09-26 18:10", "paid": "2026-09-28"}

# A second made-up client for another practice: the same ten weeks and results, another person and business.
NEHA = {"name": "Neha Joshi", "role": "Director", "company": "Joshi Industrial Supplies", "source": "LinkedIn",
        "enquiry": ("2026-09-24 11:20", "Hello {me}, I saw your post on LinkedIn about manual work. We are a ₹40 crore industrial supplies distributor "
                                        "in Nashik. My team spends half the week typing orders, chasing payments and making reports by hand, and quotes "
                                        "take two days. Can we talk?"),
        "call": ("2026-09-25 17:00", "2026-09-25 17:45"),
        "notes": "First call with Neha Joshi, Director, Joshi Industrial Supplies, Nashik. Industrial supplies distribution, about ₹40 crore revenue, "
                 "35 people. The problem: the sales and back-office team spend about 62 hours a week on manual work: typing orders, chasing payments, "
                 "building reports. Quotes take about 48 hours. Only about a third of enquiries are answered within an hour. "
                 "Goal: halve the manual work and send quotes the same day, before the year-end rush. Neha decides and wants to start on Monday.",
        "intro": MOCK["intro"], "signed": "2026-09-26 18:10", "paid": "2026-09-28"}
MOCKS = {"rahul": MOCK, "neha": NEHA}


class Mock(Journey):
    async def made_up(self, m=MOCK):
        """The client from the enquiry to week one: the reply, the call, the proposal at three levels, both signatures, the payment."""
        from app.agents.defs import score_lead
        from app.core.events import log
        from app.core.util import fmt_dt
        from app.domain.documents.files import blocks_of, contract_hash, render_contract
        if await self.ctx.data.projects.count({"name": f"{m['name']} — {m['company']}"}):
            raise SystemExit(f"{m['name']} is already in this practice.")
        when, text = m["enquiry"]
        text = text.replace("{me}", (self.me or "there").split()[0])
        first = m["name"].split()[0]
        pr = await self.lead(m["name"], m["role"], m["company"], m["source"], when, text, replied_min=3)
        pid = pr["_id"]
        await self.ctx.data.projects.update({"_id": pid}, {"name": f"{m['name']} — {m['company']}"})
        c = await self.ctx.data.contacts.get(pr["contact_ids"][0])
        score, _ = score_lead(c, text, m["source"])
        await self.ctx.data.notes.insert({"project_id": pid, "text": f"Lead score {score}/100.", "shared": False, "actor": "agent:lead", "kind": "note"})
        reply = (ist(when) + timedelta(minutes=3)).strftime("%Y-%m-%d %H:%M")
        await self.message(pr, "out", f"Re: your enquiry, {first}", f"<p>Hi {first},</p><p>Thank you for reaching out from {m['company']}. Could we do a short call? "
                           f"Friday 25 September, 5:00 pm works for me, or pick any time from the link below.</p><p>Speak soon,<br>{self.me}</p>", reply, "agent:lead")
        await self.run("lead", f"Scored {m['company']} {score}/100 and sent the first reply with call times, 3 minutes after the enquiry.", reply, pid)
        start, end = m["call"]
        await self.session(pr, start, end, "completed", title="Discovery call")
        at(end)
        n = await self.do("notes.add", project_id=pid, text=m["notes"])
        await self.ctx.data.notes.update({"_id": n["id"]}, {"kind": "meeting"})
        at((ist(end) + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M"))
        f = await self.do("proposals.three_levels", project_id=pid, intro=m["intro"])
        sent = (ist(end) + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
        await self.ask("proposal", "files.send", {"id": f["id"], "channel": "email", "message": "Here is my proposal, with three levels to choose from."},
                       f"Drafted the three-level proposal for {m['company']} on the day of the call.", sent, pid, done=True)
        at(sent)
        await self.ctx.data.client_files.update({"_id": f["id"]}, {"status": "sent", "sent_at": now(), "version": 1})
        await log(self.ctx, pid, "file", f"Proposal sent to {m['name']}: three levels")
        # He chose Level 1 and signed; you had signed by sending it.
        at(m["signed"])
        doc = await self.ctx.data.client_files.get(f["id"])
        svc = next(b for _, b in blocks_of(doc["pages"], "services"))
        lvl1 = next(i for i in svc["items"] if i.get("level") == 1)
        await self.ctx.data.client_files.update({"_id": doc["_id"]}, {"selections": {svc["id"]: {lvl1["id"]: 1}}})
        doc = await self.ctx.data.client_files.get(f["id"])
        for _, blk in blocks_of(doc["pages"], "contract"):
            h = contract_hash(await render_contract(self.ctx, doc, blk))
            for s in blk.get("signers") or []:
                t = ist(m["signed"]) if s["role"] == "client" else ist(sent)
                await self.ctx.data.signatures.insert({
                    "file_id": doc["_id"], "project_id": pid, "version": 1, "block_id": blk["id"], "signer_id": s["id"], "role": s["role"],
                    "name": m["name"] if s["role"] == "client" else self.me, "phone": None, "email": c["email"] if s["role"] == "client" else None,
                    "otp_verified": s["role"] == "client", "otp_channel": "email" if s["role"] == "client" else None, "ip": "", "device": "",
                    "signed_at": t, "signed_at_ist": fmt_dt(t), "doc_hash": h, "method": "typed" if s["role"] == "client" else "on_send",
                    "image_key": None, "status": "active"})
            await self.ctx.data.client_files.update({"_id": doc["_id"]}, {f"signed_blocks.{blk['id']}": ist(m["signed"])})
        await log(self.ctx, pid, "signature", f"Contract signed by {m['name']} (client)")
        lv = (await self.ctx.ws())["levels"][0]
        await self.ctx.data.client_files.update({"_id": doc["_id"]}, {"status": "completed", "completed_at": ist(m["signed"]), "chosen_level": 1})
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
        await self.step(await self.ctx.data.projects.get(pid), "start", m["paid"],
                        {"enquiry": when[:10], "first_meeting": start[:10], "proposal": sent[:10], "agreement": m["signed"][:10]}, stage="advance_paid")
        return pid


async def mock_client(ws_id, user_id, next_level=False, who="rahul"):
    """A made-up client, ten weeks in: the enquiry came ten weeks ago, Level 1 is in its last week (steps 18-22)."""
    from app.core import events
    from app.core.context import Ctx
    ctx = Ctx(ws_id=ws_id, user_id=user_id, role="owner")
    events.LOADING_HISTORY = True
    try:
        j = Mock(ctx, "demo.consultantsoffice.ai", sink=True)      # his email is Resend's test address: what you approve reaches no one
        from app.db import get_db
        j.me = (await get_db().users.find_one({"_id": user_id}) or {}).get("name") or "Your consultant"
        if len((await ctx.ws()).get("levels") or []) < 2:
            raise SystemExit("Set Level 1 and Level 2 first (Settings → Levels): the proposal and the next level use them.")
        pid = await j.made_up(MOCKS[who])
        await j.setup(pid)
        out = await j.ten_weeks(real=False, next_level=next_level)
        return dict(out, project=pid)
    finally:
        events.LOADING_HISTORY = False
        util.reset_clock()


async def client_journey(ws_id, user_id, pid, part):
    from app.core import events
    from app.core.context import Ctx
    ctx = Ctx(ws_id=ws_id, user_id=user_id, role="owner")
    events.LOADING_HISTORY = True
    try:
        j = Journey(ctx, "demo.consultantsoffice.ai")
        await j.setup(pid)
        return await {"ten-weeks": j.ten_weeks, "next-level": j.next_level, "finished": j.finished}[part]()
    finally:
        events.LOADING_HISTORY = False
        util.reset_clock()


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="a real client's project id (with --part)")
    ap.add_argument("--part", choices=["ten-weeks", "next-level", "finished"])
    ap.add_argument("--mock-client", action="store_true", help="add a made-up client: enquiry ten weeks ago, Level 1 in its last week")
    ap.add_argument("--who", choices=sorted(MOCKS), default="rahul", help="with --mock-client: Rahul Kapoor (Book) or Neha Joshi (LinkedIn)")
    ap.add_argument("--next-level", action="store_true", help="with --mock-client: also the Level 2 moment, proposal and forecast (Part 5)")
    ap.add_argument("--confirm", required=True, help="the practice's address")
    a = ap.parse_args()
    if a.mock_client:
        for v in settings.VENDORS:
            os.environ[f"VENDOR_{v.upper()}"] = "fake"
        from app import domain
        from app.db import get_db
        domain.load()
        ws = await get_db().workspaces.find_one({"slug": a.confirm})
        if not ws:
            raise SystemExit(f"No practice at “{a.confirm}”.")
        m = MOCKS[a.who]
        print(f"Adding {m['name']} ({m['company']}), ten weeks in, to “{ws['name']}”…")
        print(await mock_client(ws["_id"], ws["owner_id"], a.next_level, a.who))
        return
    if not (a.project and a.part) or not re.fullmatch(r"[a-f0-9]{32}", a.project):
        raise SystemExit("--project is a project id (32 letters and digits).")
    for v in settings.VENDORS:
        os.environ[f"VENDOR_{v.upper()}"] = "fake"
    from app import domain
    from app.db import get_db
    domain.load()
    ws = await get_db().workspaces.find_one({"slug": a.confirm})
    pr = ws and await get_db().projects.find_one({"_id": a.project, "workspace_id": ws["_id"]})
    if not pr:
        raise SystemExit(f"No such project in the practice at “{a.confirm}”.")
    print(f"{a.part}: “{pr['name']}” in “{ws['name']}”…")
    print(await client_journey(ws["_id"], ws["owner_id"], a.project, a.part))


if __name__ == "__main__":
    asyncio.run(main())
