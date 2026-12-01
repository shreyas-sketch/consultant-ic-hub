"""The demo practice for the Consultant's Office: a client at every journey step, all three
engines populated, a busy employee feed and a full dashboard.

Built through the real actions and the real employees (fake AI mode plays their work), so
what a viewer sees is what the software does. A few dates are moved back so the story reads
naturally (a case study published last month, a book note opened last week).
"""
from datetime import timedelta

from app.core.util import IST, now
from app.db import get_db
from app.domain.registry import call

HISTORY = [  # (name, company, source, days ago, outcome, minutes to first reply)
    ("Sameer Kulkarni", "Kulkarni Precision", "Webinar", 160, "Won elsewhere", 22), ("Ritu Agarwal", "Agarwal Sarees", "Referral", 152, "Not a fit", 35),
    ("Imran Sheikh", "Sheikh Logistics", "LinkedIn", 146, "No reply", 48), ("Pooja Iyer", "Iyer Bakers", "Website", 139, "No budget", 15),
    ("Manish Jain", "Jain Plastics", "Webinar", 131, "Won elsewhere", 55), ("Neha Kapoor", "Kapoor Furnishings", "Book", 124, "Not a fit", 30),
    ("Rahul Bhatia", "Bhatia Motors", "Referral", 118, "No reply", 12), ("Swati Joshi", "Joshi Electricals", "Event", 109, "No budget", 40),
    ("Arvind Menon", "Menon Seafoods", "LinkedIn", 101, "Won elsewhere", 26), ("Kavya Reddy", "Reddy Pharma", "Webinar", 95, "Not a fit", 18),
    ("Gaurav Sethi", "Sethi Paints", "Website", 88, "No reply", 70), ("Anjali Pillai", "Pillai Ayurveda", "Book", 81, "No budget", 21),
    ("Harish Rao", "Rao Granites", "Referral", 74, "Won elsewhere", 9), ("Divya Malhotra", "Malhotra Fabrics", "Webinar", 66, "Not a fit", 33),
    ("Vivek Chauhan", "Chauhan Agro", "LinkedIn", 58, "No reply", 45), ("Shreya Banerjee", "Banerjee Prints", "Event", 51, "No budget", 16),
    ("Tarun Ahuja", "Ahuja Hardware", "Webinar", 44, "Won elsewhere", 28), ("Megha Saxena", "Saxena Diagnostics", "Book", 37, "Not a fit", 11),
    ("Kunal Shetty", "Shetty Caterers", "Referral", 29, "No reply", 38), ("Ishita Ghosh", "Ghosh Jewellers", "Website", 23, "Won elsewhere", 24),
    ("Prakash Yadav", "Yadav Dairy", "Webinar", 17, "Not a fit", 52), ("Nisha Verma", "Verma Exports", "LinkedIn", 11, "No budget", 19),
]

TARGETS = [("Rajiv Mehra", "MD", "Mehra Forgings"), ("Sunil Bhandari", "Founder", "Bhandari Foods"), ("Lata Krishnan", "CEO", "Krishnan Textiles"),
           ("Ashok Goenka", "Director", "Goenka Steel"), ("Farah Khan", "Founder", "Khan Leather Works"), ("Dinesh Patil", "MD", "Patil Engineering"),
           ("Rekha Murthy", "CEO", "Murthy Pharma"), ("Ajay Thakkar", "Founder", "Thakkar Ceramics"), ("Gita Sharma", "Director", "Sharma Auto Parts"),
           ("Mohan Das", "MD", "Das Packaging"), ("Uma Nair", "CEO", "Nair Hospitals"), ("Vinod Agarwal", "Founder", "Agarwal Paper"),
           ("Kiran Shah", "MD", "Shah Polymers"), ("Bhavna Desai", "Director", "Desai Logistics"), ("Ramesh Iyer", "Founder", "Iyer Electricals"),
           ("Sanjana Kapur", "CEO", "Kapur Interiors"), ("Mahesh Joshi", "MD", "Joshi Bearings"), ("Leela Menon", "Founder", "Menon Spices")]

POSTS = [("The one number", "Most founders of ₹5–50 Cr family businesses track revenue every day and almost nothing else. Pick one number that drives it, "
          "and look at it every Monday.\n\nThree questions to ask yourself this week:\n1. What would break if you took two weeks off?\n2. Which decision did you "
          "make today that someone else could have made?\n3. What is the one report you'd want on your phone every Monday?"),
         ("Before you hire", "Before founders hire their next salesperson, write the sales process on one page. Then hire someone to run it.\n\n"
          "A client of mine hired three salespeople in a year. Two left. The third is now the best on the team, because by then the process was written down."),
         ("What stalls growth", "When growth stalls for family businesses, the cause is rarely the market. It's usually that sales depend on the founder and "
          "there's no repeatable process.\n\nI wrote more about this in The Founder's Exit.")]


async def jobs():
    from app.automations.engine import dispatch, tick
    for _ in range(4):
        await dispatch()
        await tick()


async def approve_all(ctx, project_id=None, action=None):
    f = {"status": "pending"}
    if project_id:
        f["project_id"] = project_id
    if action:
        f["action"] = action
    for a in await ctx.data.approvals.find(f, sort=[("created_at", 1)]):
        try:
            await call(ctx, "approvals.approve", {"id": a["_id"]})
        except Exception:
            pass


async def put_at(ctx, pr, step, days_ago, why="moved forward"):
    """Place a client at a journey step as of `days_ago` (for demo history), without re-running the step's work."""
    from app.domain.journey.journey import KEYS
    t = now() - timedelta(days=days_ago)
    steps = {}
    for i, k in enumerate(KEYS[: KEYS.index(step)]):
        steps[k] = {"state": "done", "started_at": t - timedelta(days=2 * (KEYS.index(step) - i)), "done_at": t, "done_by": why}
    steps[step] = {"state": "active", "started_at": t, "by": why}
    await ctx.data.projects.update({"_id": pr["_id"]}, {"journey": {"step": step, "status": "active", "steps": steps, "since": t}})
    return await ctx.data.projects.get(pr["_id"])


async def signed_client(ctx, name, company, email, phone, source, notes, level, days_ago, pay=True):
    """A client who chose a level in a three-level proposal, signed, and paid the advance."""
    from app.api.routes import public
    from app.domain.documents import files as F
    from app.domain.sales.crm import create_lead
    db = get_db()
    c, pr = await create_lead(ctx, {"name": name, "company": company, "email": email, "phone": phone, "source": source,
                                    "message": notes, "via": "manual", "project_name": f"{company} — engagement"})
    f = await call(ctx, "proposals.three_levels", {"project_id": pr["_id"], "intro": notes[:200]})
    await call(ctx, "files.send", {"id": f["id"], "channel": "email"})
    f = await ctx.data.client_files.get(f["id"])
    svc = next(b for _, b in F.blocks_of(f["pages"], "services"))
    item = next(i for i in svc["items"] if i.get("level") == level)
    await public.file_select(f["token"], {"block_id": svc["id"], "picks": {item["id"]: 1}})
    blk = next(b for _, b in F.blocks_of(f["pages"], "contract"))
    rendered = await F.render_contract(ctx, f, blk, pr=await ctx.data.projects.get(pr["_id"]))
    cl = next(s for s in blk["signers"] if s["role"] == "client")
    await F.record_signature(ctx.child(actor="client", user_id=None), f, blk, cl, name, "typed", None, "49.36.112.20",
                             "Mozilla/5.0 (Linux; Android 14)", True, rendered, "whatsapp")
    await call(ctx, "files.consultant_sign", {"id": f["_id"], "block_id": blk["id"], "name": "Priya Mehta"})
    inv_b = next(b for _, b in F.blocks_of(f["pages"], "invoice"))
    inv = await ctx.data.invoices.get(inv_b["invoice_id"])
    if pay:
        await call(ctx, "payments.confirm", {"invoice_id": inv["_id"], "item_id": inv["schedule"][0]["id"], "method": "upi", "reference": "UTR 2026112188"})
        await db.ledger.update_many({"invoice_id": inv["_id"]}, {"$set": {"created_at": now() - timedelta(days=days_ago)}})
    back = now() - timedelta(days=days_ago + 12)
    await db.projects.update_one({"_id": pr["_id"]}, {"$set": {"created_at": back, "last_activity_at": now() - timedelta(days=1)}})
    return c, await ctx.data.projects.get(pr["_id"])


async def delivery_ready(ctx, pr, start_days_ago, weeks, measures):
    """An approved plan (with dates) and measures with a few dated updates."""
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]})
    if not plan:
        await call(ctx, "plans.draft", {"project_id": pr["_id"]})
        plan = await ctx.data.plans.find_one({"project_id": pr["_id"]})
    start = (now() - timedelta(days=start_days_ago)).astimezone(IST).date()
    end = start + timedelta(weeks=weeks)
    phases = list(plan["phases"])
    span = (end - start).days
    for i, (a, b) in enumerate(((0, .2), (.2, .45), (.45, .9), (.9, 1))):
        phases[i]["start"] = (start + timedelta(days=int(span * a))).isoformat()
        phases[i]["end"] = (start + timedelta(days=int(span * b))).isoformat()
        for m in phases[i]["milestones"]:
            m["due"] = phases[i]["end"]
            m["done"] = phases[i]["end"] < now().astimezone(IST).date().isoformat()
    await ctx.data.plans.update({"_id": plan["_id"]}, {"phases": phases, "start": start.isoformat(), "end": end.isoformat(), "gaps": [],
                                                       "status": "approved", "client_visible": True, "approved_at": now() - timedelta(days=start_days_ago)})
    await ctx.data.measures.hard_delete({"project_id": pr["_id"]})
    for name, kind, base, target, ups in measures:
        m = await call(ctx, "measures.save", {"project_id": pr["_id"], "name": name, "kind": kind, "baseline": base, "target": target, "by": end.isoformat()})
        await ctx.data.measures.update({"_id": m["id"]}, {"client_visible": True})
        for d, v in ups:
            await ctx.data.measures.update({"_id": m["id"]}, {}, raw={"$push": {"updates": {"date": (now() - timedelta(days=d)).astimezone(IST).date().isoformat(),
                                                                                             "value": v, "note": "", "by": "user", "at": now()}}})
    return await ctx.data.plans.get(plan["_id"])


async def seed_office(ctx, owner, team, stages, P, C):
    from app.agents.runtime import run_agent
    from app.domain.journey.journey import advance
    from app.domain.revenue.levels import set_client_level
    db = get_db()
    ws_id = ctx.ws_id
    D = lambda n: now() - timedelta(days=n)   # noqa: E731

    # ---------- Authority: enquiry history by source (outcome 5), first-reply times (outcome 6) ----------
    from app.domain.sales.crm import archive, create_lead
    for i, (name, company, src, days, outcome, mins) in enumerate(HISTORY):
        c, pr = await create_lead(ctx, {"name": name, "company": company, "phone": f"98{20 + i:02d}0{40000 + i * 37:05d}"[:10],
                                        "email": f"{name.split()[0].lower()}@{company.split()[0].lower()}.in", "source": src,
                                        "message": "Looking for help growing the business.", "via": "form" if src in ("Website", "Webinar") else "manual",
                                        "project_name": f"{company} — enquiry"})
        await archive(ctx.child(actor="user"), pr, outcome)
        await db.projects.update_one({"_id": pr["_id"]}, {"$set": {"created_at": D(days), "archived_at": D(max(1, days - 9)), "last_activity_at": D(days - 9),
                                                                    "first_reply_at": D(days) + timedelta(minutes=mins), "first_reply_minutes": mins,
                                                                    "first_reply_how": "approved by you", "journey": None}})
        await db.activity.update_many({"project_id": pr["_id"]}, {"$set": {"at": D(days)}})
    # The enquiry that came in this morning (from the existing form lead) and how fast it was answered.
    rohit = await ctx.data.projects.find_one({"name": {"$regex": "^Rohit Sharma"}})
    if rohit:
        await db.projects.update_one({"_id": rohit["_id"]}, {"$set": {"created_at": now() - timedelta(minutes=50)}})

    # ---------- Authority: the book (outcome 1) ----------
    await call(ctx, "book.save", {"title": "The Founder's Exit", "link": "https://mehtagrowth.in/the-founders-exit",
                                  "blurb": "how founders of family businesses step out of daily sales without losing growth"})
    for name, role, company in TARGETS:
        await call(ctx, "targets.add", {"name": name, "email": f"{name.split()[0].lower()}@{company.split()[0].lower()}.co.in", "company": company,
                                        "role": role, "why": f"{company} has grown past the founder-led stage"})
    await db.account_overrides.insert_one({"_id": f"{ws_id}:book_cap", "workspace_id": ws_id, "key": "book_outreach_per_month", "value": 15, "ends_at": None})
    await run_agent(ws_id, "book_pr", trigger={"kind": "monthly"}, instruction="Prepare this month's book batch.")
    await approve_all(ctx, action="outreach.send_batch")
    sent = await ctx.data.outreach.find({"status": "sent"}, sort=[("created_at", 1)])
    for k, o in enumerate(sent):
        await ctx.data.outreach.update({"_id": o["_id"]}, {"sent_at": D(1 + k % 2)})
        if k in (0, 2, 4, 6, 9):
            await ctx.data.outreach.update({"_id": o["_id"]}, {"status": "opened", "opened_at": D(k % 2)})
    if sent:
        from app.domain.authority.book import mark_replied
        await mark_replied(ctx.child(actor="client"), await ctx.data.outreach.get(sent[2]["_id"]),
                           "Thank you for the book, Priya. Chapter 4 on decision rights is exactly where we are stuck. Could we speak next week?")
    # A few people still to write to this month: prepared, waiting for the consultant's OK.
    await db.account_overrides.update_one({"_id": f"{ws_id}:book_cap"}, {"$set": {"value": 20}})
    for name, role, company in [("Prem Chandra", "MD", "Chandra Castings"), ("Asha Bhatt", "Founder", "Bhatt Organics")]:
        await call(ctx, "targets.add", {"name": name, "email": f"{name.split()[0].lower()}@{company.split()[0].lower()}.co.in", "company": company, "role": role})
    await run_agent(ws_id, "book_pr", trigger={"kind": "monthly"}, instruction="Prepare this month's book batch.", idem_prefix="book:topup")

    # ---------- Authority: weekly thinking (outcome 2) ----------
    from app.domain.authority.content import week_of
    for k, (title, body) in enumerate(POSTS):
        d = (now() - timedelta(days=7 * (k + 1))).astimezone(IST).date()
        await ctx.data.content_pieces.insert({"week": week_of(d), "key": f"{ws_id}:{week_of(d)}", "title": title, "body": body, "channel": "linkedin",
                                              "status": "posted", "planned_for": d.isoformat(), "sources": ["Your positioning from the setup interview"],
                                              "drafted_by": "agent:content_strategist", "posted_at": D(7 * (k + 1)), "posted_how": "by you",
                                              "post_url": f"https://www.linkedin.com/feed/update/urn:li:activity:73{k}880{k}12/"})
    await run_agent(ws_id, "content_strategist", trigger={"kind": "schedule"})

    # ---------- Authority: speaking and writing (outcome 4) ----------
    for kind, name, org, cname, email, status, notes in (
            ("event", "TiE Mumbai Founders Meet", "TiE Mumbai", "Rashmi Kale", "programs@tiemumbai.org", "accepted", "Panel on succession in family businesses, 24 Jan."),
            ("podcast", "The Family Business Podcast", "Bharat Rao", "Bharat Rao", "bharat@familybizpod.in", "pitched", "Episode on founders stepping out of sales."),
            ("publication", "Mint — SME column", "Mint", "Desk editor", "sme@livemint.com", "idea", "A guest column on writing the sales process down."),
            ("event", "CII Western Region SME Summit", "CII", "", "", "idea", "Ask Rao Logistics' Vikram for an introduction.")):
        o = await call(ctx, "opportunities.save", {"kind": kind, "name": name, "organiser": org, "contact_name": cname, "contact_email": email, "notes": notes})
        if status != "idea":
            await call(ctx, "opportunities.draft_pitch", {"id": o["id"]})
            await ctx.data.opportunities.update({"_id": o["id"]}, {"status": status, "pitched_at": D(9)},
                                                raw={"$push": {"history": {"at": D(9), "what": "Pitch sent"}}})
    form = await call(ctx, "lead_forms.save", {"name": "Invite Priya to speak", "kind": "speaking_request", "source": "Website"})
    fdoc = await ctx.data.lead_forms.get(form["id"])
    from app.core.context import system_ctx
    from app.domain.sales.forms import submit
    await submit(system_ctx(ws_id, actor="client", via="public"), fdoc,
                 {"contact": {"name": "Rajesh Kamat", "email": "rajesh@rotaryandheri.org", "phone": "9820455510"},
                  "answers": {"q_event": "Rotary Club of Andheri — evening talk on succession planning, 18 Dec", "q_aud": "60"}}, "10.0.0.88")
    await jobs()
    await run_agent(ws_id, "book_pr", trigger={"kind": "by_hand"}, instruction="Draft pitches for my speaking and writing list.", idem_prefix="pitch:seed")

    # ---------- Revenue and Client Success: a client at every journey step ----------
    # Proposal: a prospect added after a first meeting, the three-level proposal waiting for approval.
    await call(ctx, "prospects.add_after_meeting", {
        "name": "Sanjay Khanna", "phone": "9819877001", "email": "sanjay@khannapackaging.in", "company": "Khanna Packaging", "source": "Referral",
        "project_type": "Advisory", "notes": "Met Sanjay at the Rotary lunch in Andheri. Khanna Packaging, ₹28 Cr revenue, corrugated boxes for FMCG brands.\n"
                                             "Growth is flat for two years; he is in every big customer meeting.\n"
                                             "Wants to reach ₹40 Cr in two years and build a second line of sales managers.\n"
                                             "Could you share the last two years' sales by customer?\n"
                                             "I'll send a proposal by this evening."})

    # Start: advance confirmed today; the engagement plan waits for approval.
    _, nair = await signed_client(ctx, "Deepak Nair", "Nair Spices", "deepak@nairspices.in", "9847012345", "Book",
                                  "Nair Spices, ₹15 Cr revenue, sells through distributors across Kerala and Karnataka. Margins are thin at 9%. "
                                  "Deepak wants to reach ₹25 Cr and launch online.", 2, 0)

    # Delivery: Ali Exports (the original demo client), now with an approved plan, measures and updates.
    farhan = await ctx.data.projects.get(P["farhan"]["_id"])
    await set_client_level(ctx, farhan, 2, "chose it in the advisory proposal")
    await delivery_ready(ctx, farhan, 38, 12, [("Yearly revenue", "money", 22 * 10**7 * 100, 30 * 10**7 * 100, [(30, 23 * 10**7 * 100), (8, 24 * 10**7 * 100)]),
                                               ("Export markets", "number", 3, 5, [(20, 4)])])
    farhan = await put_at(ctx, await ctx.data.projects.get(farhan["_id"]), "delivery", 37, "the plan is approved")
    await run_agent(ws_id, "engagement", trigger={"kind": "journey", "step": "delivery"}, project_id=farhan["_id"],
                    instruction="Draft the problem-solving stages for delivery.")
    await run_agent(ws_id, "reporting", trigger={"kind": "schedule"}, project_id=farhan["_id"])
    from app.domain.success.updates import update_text
    for wk in (2, 1):
        key = f"{ws_id}:{farhan['_id']}:past{wk}"
        txt = update_text(farhan, {"done": ["Gulf distributor shortlist", "Pricing review with Farhan"] if wk == 2 else ["Saudi market sizing"],
                                   "next": ["UAE distributor calls"], "waiting": ["Q3 export figures"], "measures": []}, "Farhan")
        await ctx.data.updates.insert({"project_id": farhan["_id"], "week": f"past-{wk}", "key": key, "status": "sent", "text": txt, "channel": "email",
                                       "sent_at": D(7 * wk), "client_visible": True, "done": [], "next": [], "waiting": [], "measures": []})
    await call(ctx, "notes.add", {"project_id": farhan["_id"], "text": "Review call: Gulf buyers want 120 days' credit, so cash is getting tight. "
                                                                       "Farhan is pricing the new markets the same as India and margins are thin. "
                                                                       "Everything still comes to him for approval."})
    await call(ctx, "tasks.create", {"title": "Send Farhan the UAE distributor comparison", "project_id": farhan["_id"],
                                     "due_at": (now() + timedelta(hours=20)).isoformat()})

    # Results: Gupta Auto Components, work nearly done; results summary and further problems found.
    _, gupta = await signed_client(ctx, "Rakesh Gupta", "Gupta Auto Components", "rakesh@guptaauto.in", "9822033120", "Webinar",
                                   "Gupta Auto Components, ₹42 Cr revenue, supplies two-wheeler OEMs in Pune. Sales depend on Rakesh for every OEM meeting. "
                                   "Collections take 85 days. Wants a second line of leaders.", 1, 80)
    await delivery_ready(ctx, gupta, 80, 13, [("Days to collect", "number", 85, 60, [(40, 74), (10, 62)]),
                                              ("OEM meetings led by the team", "percent", 10, 60, [(30, 35), (6, 55)])])
    gupta = await put_at(ctx, await ctx.data.projects.get(gupta["_id"]), "results", 3, "the work nears its end")
    await call(ctx, "notes.add", {"project_id": gupta["_id"], "text": "Review call: Rakesh says pricing on the new OEM contract is too low and margins are thin. "
                                                                      "He also wants to expand to Chennai OEMs next year."})
    await run_agent(ws_id, "reporting", trigger={"kind": "journey", "step": "results"}, project_id=gupta["_id"], instruction="Write the results summary.")
    await run_agent(ws_id, "research", trigger={"kind": "journey", "round": "before_end"}, project_id=gupta["_id"], instruction="before_end")
    await ctx.data.alerts.insert({"key": f"{ws_id}:growth:{gupta['_id']}:near_end:{now().astimezone(IST):%Y-%m}", "kind": "growth_signal", "text": "seed",
                                  "project_id": gupta["_id"], "at": now(), "seen": True, "silent": True})
    await ctx.data.alerts.insert({"key": f"{ws_id}:growth:{gupta['_id']}:new_problem:{now().astimezone(IST):%Y-%m}", "kind": "growth_signal", "text": "seed",
                                  "project_id": gupta["_id"], "at": now(), "seen": True, "silent": True})

    # Next level: Bansal Steel reached its target; the Client Growth Manager prepared the next-level proposal.
    _, bansal = await signed_client(ctx, "Nikhil Bansal", "Bansal Steel", "nikhil@bansalsteel.in", "9811234567", "Referral",
                                    "Bansal Steel, ₹60 Cr revenue, structural steel in Gujarat. No repeatable sales process; leads depend on Nikhil. "
                                    "Wants to double enquiries from builders.", 1, 70)
    plan = await delivery_ready(ctx, bansal, 70, 10, [("Builder enquiries a month", "number", 12, 24, [(30, 17), (12, 21)])])
    bansal = await put_at(ctx, await ctx.data.projects.get(bansal["_id"]), "results", 4, "the work nears its end")
    m = await ctx.data.measures.find_one({"project_id": bansal["_id"]})
    await call(ctx, "measures.update", {"id": m["_id"], "value": 25, "note": "November"})
    await jobs()

    # Proof: Joshi Clinics, completed two months ago: case study published, testimonial on the proof page.
    kavita = await ctx.data.projects.get(P["kavita"]["_id"])
    await set_client_level(ctx, kavita, 1, "chose it in the audit proposal")
    await delivery_ready(ctx, kavita, 150, 12, [("Patients a month", "number", 900, 1200, [(100, 1010), (70, 1180), (64, 1260)])])
    kavita = await put_at(ctx, await ctx.data.projects.get(kavita["_id"]), "proof", 3, "the project is completed")
    await call(ctx, "notes.add", {"project_id": kavita["_id"], "text": "Kavita runs two clinics in Pune. Growth had stalled and every decision came to her; she wanted a third clinic."})
    await run_agent(ws_id, "case_study", trigger={"kind": "journey", "step": "proof"}, project_id=kavita["_id"])
    await approve_all(ctx, project_id=kavita["_id"], action="case_studies.publish")
    await ctx.data.case_studies.update({"project_id": kavita["_id"]}, {"published_at": D(2), "title": "A clinic chain grew past its founder"})
    await call(ctx, "testimonials.add", {"quote": "Priya helped us stop running every decision through me. Six months later we opened our third clinic.",
                                         "name": "Kavita Joshi", "role": "Founder, Joshi Clinics", "project_id": kavita["_id"]})
    await call(ctx, "testimonials.add", {"quote": "The weekly reviews alone were worth it. We finally know our numbers every Monday.",
                                         "name": "Neel Shah", "role": "Shah Hardware", "project_id": P["neel"]["_id"]})
    # (The testimonial request for Joshi Clinics was answered long ago: nothing left waiting.)
    for a in await ctx.data.approvals.find({"project_id": kavita["_id"], "status": "pending"}):
        await ctx.data.approvals.update({"_id": a["_id"]}, {"status": "approved", "decided_at": D(60)})

    # Retained: Shah Hardware on the advisory retainer.
    neel = await ctx.data.projects.get(P["neel"]["_id"])
    await set_client_level(ctx, neel, 3, "on the advisory retainer")
    await put_at(ctx, neel, "retained", 45, "a retainer is active")

    # The rest of the pipeline: Iyer Interiors signed and says she paid (agreement); Desai Foods' call is booked (first meeting).
    meera = await ctx.data.projects.get(P["meera"]["_id"])
    await set_client_level(ctx, meera, 1, "chose it in the proposal")

    # ---------- the day's work and a busy feed ----------
    await jobs()
    for ag in ("followup", "collections"):
        try:
            await run_agent(ws_id, ag, trigger={"kind": "schedule"})
        except Exception:
            pass
    await seed_today(ctx, farhan)
    # Work these clients agreed to months ago is history, not something waiting on you today.
    for pr, days in ((farhan, 36), (gupta, 78), (bansal, 68), (kavita, 140), (neel, 90)):
        await settle(ctx, pr["_id"], days)
    await past_clients(ctx)
    # Expected close dates on open proposals, so the pipeline estimate lands in the right months.
    for name, value, days in (("Khanna Packaging", 30000000, 25), ("Rohit Sharma", 30000000, 55), ("Anita Desai", 7500000, 14)):
        pr = await ctx.data.projects.find_one({"name": {"$regex": f"^{name}"}, "archived": False})
        if pr:
            await call(ctx, "projects.set_revenue_spread", {"id": pr["_id"], "value_paise": value,
                                                            "expected_close": (now() + timedelta(days=days)).astimezone(IST).date().isoformat()})
    from app.domain.journey.journey import sweep
    await sweep(ctx)
    await jobs()
    _ = (advance, plan, owner, team, stages, C)


async def settle(ctx, pid, days):
    """Mark the onboarding sends and plan approvals of an older client as done back then, and close their runs."""
    t = now() - timedelta(days=days)
    for a in await ctx.data.approvals.find({"project_id": pid, "status": "pending"}):
        if a.get("automation_id") or a["action"] in ("plans.publish", "messages.send") and a.get("agent") in (None, "engagement", "lead", "case_study"):
            await ctx.data.approvals.update({"_id": a["_id"]}, {"status": "approved", "decided_at": t, "delivered": True})
    for r in await ctx.data.automation_runs.find({"project_id": pid, "status": {"$in": ["waiting_approval", "waiting", "running"]}}):
        await ctx.data.automation_runs.update({"_id": r["_id"]}, {"status": "done", "ended_at": t})
    db = get_db()
    await db.activity.update_many({"workspace_id": ctx.ws_id, "project_id": pid, "actor": {"$regex": "^(automation:|system)"}}, {"$set": {"at": t}})
    await db.tasks.update_many({"workspace_id": ctx.ws_id, "project_id": pid, "done": False, "created_by": {"$regex": "^(automation:|system)"}},
                               {"$set": {"done": True, "done_at": t}})
    for al in await ctx.data.alerts.find({"project_id": pid, "kind": "step_ready"}):
        await ctx.data.alerts.update({"_id": al["_id"]}, {"at": t})
    for tk in await ctx.data.tasks.find({"project_id": pid, "done": False, "audience": {"$ne": "client"}, "due_at": {"$lt": now() - timedelta(days=1)}}):
        await ctx.data.tasks.update({"_id": tk["_id"]}, {"done": True, "done_at": tk["due_at"]})


PAST = [  # (name, company, level, fee in rupees, days ago paid, same client moved up from level)
    ("Arun Bhatt", "Bhatt Ceramics", 1, 75000, 230, None), ("Arun Bhatt", "Bhatt Ceramics", 2, 300000, 170, 1),
    ("Seema Kulkarni", "Kulkarni Dairy", 1, 75000, 215, None), ("Seema Kulkarni", "Kulkarni Dairy", 2, 300000, 150, 1),
    ("Mukesh Agarwal", "Agarwal Tiles", 1, 75000, 200, None), ("Ravi Menon", "Menon Rubber", 1, 75000, 120, None),
    ("Jaya Pillai", "Pillai Garments", 1, 75000, 60, None), ("Deepa Nair", "Nair Ayurveda", 1, 75000, 40, None),
    ("Sunil Mehta", "Mehta Pumps", 2, 300000, 225, None), ("Sunil Mehta", "Mehta Pumps", 3, 600000, 120, 2),
    ("Pankaj Shah", "Shah Chemicals", 2, 300000, 190, None), ("Pankaj Shah", "Shah Chemicals", 3, 600000, 90, 2),
    ("Lakshmi Rao", "Rao Silks", 2, 300000, 160, None), ("Lakshmi Rao", "Rao Silks", 2, 300000, 45, 2),
    ("Ashwin Patel", "Patel Agro", 2, 300000, 130, None), ("Farida Sheikh", "Sheikh Bakers", 2, 300000, 100, None),
    ("Gopal Iyer", "Iyer Castings", 3, 600000, 210, None), ("Vandana Joshi", "Joshi Pharma", 3, 600000, 180, None),
]


RETAINED = {("Pankaj Shah", 3), ("Vandana Joshi", 3)}


async def past_clients(ctx):
    """Engagements finished earlier this financial year: money received, levels entered, moved up and stayed."""
    from app.domain.revenue.levels import practice_levels, set_client_level
    from app.domain.sales.crm import upsert_contact
    db = get_db()
    ws = await ctx.ws()
    levels = {lv["n"]: lv for lv in practice_levels(ws)}
    stages = {st["key"]: st["_id"] for st in await ctx.data.stages.find({})}
    for i, (name, company, lvl, fee, days, frm) in enumerate(PAST):
        c, _ = await upsert_contact(ctx, {"name": name, "email": f"{name.split()[0].lower()}@{company.split()[0].lower()}.in", "company": company,
                                          "source": "Referral"})
        title = f"{company} — {levels[lvl]['name'] if lvl in levels else 'engagement'}"
        pr = await call(ctx, "projects.create", {"name": title, "contact_ids": [c["_id"]], "source": "Referral", "value_paise": fee * 100,
                                                 "stage_id": stages.get("completed")})
        await ctx.data.projects.update({"_id": pr["id"]}, {"booked": True, "booked_at": now() - timedelta(days=days + 20)})
        inv = await call(ctx, "invoices.create", {"project_id": pr["id"], "lines": [{"name": title.split(" — ")[1], "qty": 1, "price_paise": fee * 100}]})
        await call(ctx, "invoices.send", {"id": inv["id"], "channel": "email"})
        inv = await ctx.data.invoices.get(inv["id"])
        for s_ in inv["schedule"]:
            await call(ctx, "payments.confirm", {"invoice_id": inv["_id"], "item_id": s_["id"], "method": "bank"})
        await db.ledger.update_many({"invoice_id": inv["_id"]}, {"$set": {"created_at": now() - timedelta(days=days)}})
        await db.invoices.update_one({"_id": inv["_id"]}, {"$set": {"created_at": now() - timedelta(days=days + 7), "sent_at": now() - timedelta(days=days + 7)}})
        p = await ctx.data.projects.get(pr["id"])
        p = await set_client_level(ctx, p, lvl, "chose it in the proposal")
        await db.level_events.update_many({"project_id": pr["id"]}, {"$set": {"at": now() - timedelta(days=days + 10)}})
        await ctx.data.projects.update({"_id": pr["id"]}, {"created_at": now() - timedelta(days=days + 30), "last_activity_at": now() - timedelta(days=days),
                                                           "journey": {"step": "proof", "status": "finished", "steps": {}, "since": now() - timedelta(days=days)}})
        await db.activity.update_many({"project_id": pr["id"]}, {"$set": {"at": now() - timedelta(days=days)}})
        if (name, lvl) in RETAINED:
            # Still on the advisory retainer: billed monthly, so next quarter's income is already known.
            nm = (now().astimezone(IST).date().replace(day=1) + timedelta(days=32)).replace(day=1)
            await call(ctx, "recurring.create", {"project_id": pr["id"], "lines": [{"name": "Advisory retainer — monthly", "qty": 1, "price_paise": 10000000}],
                                                 "day_of_month": 1, "start_month": nm.strftime("%Y-%m"), "channel": "email"})
            await ctx.data.projects.update({"_id": pr["id"]}, {"journey": {"step": "retained", "status": "active", "since": now() - timedelta(days=days),
                                                                           "steps": {"retained": {"state": "active", "started_at": now() - timedelta(days=days),
                                                                                                  "by": "a retainer is active"}}}})
    await db.events.update_many({"workspace_id": ctx.ws_id, "processed": False, "type": {"$in": ["invoice.sent", "payment.first_paid", "invoice.paid_in_full",
                                                                                                  "project.created", "client.level_changed"]}},
                                {"$set": {"processed": True}})


async def seed_today(ctx, farhan):
    """A client review on today's calendar (or tomorrow's, late in the evening)."""
    db = get_db()
    t = now().astimezone(IST)
    if t.hour < 16:
        start = t.replace(hour=17, minute=0, second=0, microsecond=0)
    elif t.hour < 21:
        start = (t + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    else:
        start = (t + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0)
    st = await ctx.data.session_types.find_one({"key": "discovery"})
    c = await ctx.data.contacts.get(farhan["contact_ids"][0])
    await db.sessions.insert_one({"_id": f"review-{ctx.ws_id[:8]}", "workspace_id": ctx.ws_id, "type_id": st["_id"], "type_key": "review",
                                  "title": "Weekly review: Gulf expansion", "host_ids": st["host_ids"], "contact_id": c["_id"], "project_id": farhan["_id"],
                                  "start": start, "end": start + timedelta(minutes=45), "status": "booked", "buffer_before": 0, "buffer_after": 0,
                                  "lock_keys": [], "reminders_sent": [1440], "meet_link": "https://meet.google.com/mgh-weekly-ali", "calendar_event_ids": {},
                                  "notetaker": {"status": "off"}, "format": "video", "price_paise": 0, "attendee_count": 1, "answers": {},
                                  "created_at": now(), "updated_at": now(), "deleted_at": None})
