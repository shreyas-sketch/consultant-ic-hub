"""The Consultant's Office: the three engines, the employees, the fifteen outcomes and the client journey.

The first test is the brief's check story, run end to end with nobody prompting the software:
only the consultant's own decisions (approve, sign, confirm a payment, record a number, complete
the project) and the passing of time.
"""
from datetime import timedelta

from app.core.util import advance_clock, now
from app.db import get_db
from tests.conftest import act, client, login, run_jobs
from tests.test_core_loop import blk

BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

NOTES = """Met Vikram Rao at the CII breakfast. Rao Logistics, ₹40 Cr revenue, trucking across Maharashtra and Gujarat.
Growth has stalled for two years and sales depend on Vikram; he is in every big customer meeting.
Vikram wants to reach ₹60 Cr in 18 months.
Margins are thin at 8%. Collections take 75 days.
Could you share last year's MIS and the customer list?
I'll send a proposal by tonight."""


async def office_owner(phone="+919822200101", name="Priya Mehta"):
    """A practice set up through the setup interview (three levels, a yearly goal)."""
    from app.qa.seed import SETUP
    c = await login(phone, name)
    await act(c, "onboarding.finish", {"answers": SETUP})
    await act(c, "workspace.update", {"invoice": {"upi_id": "priya.mehta@okhdfcbank"}})
    ws = await act(c, "workspace.get")
    return c, ws


async def office_jobs(times=2):
    """What the worker does in the background: events, automation steps and the journey sweep."""
    from app.core.context import system_ctx
    from app.domain.journey.journey import sweep
    for _ in range(times):
        await run_jobs()
        for w in await get_db().workspaces.find({}).to_list(None):
            await sweep(system_ctx(w["_id"]))
        await run_jobs()


async def pending(c, action=None, project_id=None):
    rows = await act(c, "approvals.list", {"status": "pending", **({"project_id": project_id} if project_id else {})})
    return [a for a in rows if not action or a["action"] == action]


async def approve(c, a, edits=None):
    return await act(c, "approvals.approve", {"id": a["id"], **({"edits": edits} if edits else {})})


async def step_of(c, pid):
    return (await act(c, "journey.get", {"project_id": pid}))["current"]


async def test_the_check_story_runs_without_prompting():
    c, ws = await office_owner()
    pub = client()

    # 1. A prospect added by hand after a first meeting, with the notes pasted in.
    r = await act(c, "prospects.add_after_meeting", {"name": "Vikram Rao", "phone": "9821033344", "email": "vikram@raologistics.in",
                                                     "company": "Rao Logistics", "source": "Event", "notes": NOTES})
    pid = r["project"]["id"]
    await office_jobs()

    # 2. A summary, tasks and a three-level proposal appear, waiting for approval.
    assert await get_db().meeting_notes.find_one({"project_id": pid})
    tasks = await act(c, "tasks.list", {"project_id": pid, "scope": "all"})
    assert any("proposal" in t["title"].lower() for t in tasks)
    assert await step_of(c, pid) == "proposal"
    props = await pending(c, "files.send", pid)
    assert len(props) == 1 and props[0]["employee"] == "Proposal Specialist" and props[0]["engine"] == "revenue"
    f = await act(c, "files.get", {"id": props[0]["args"]["id"]})
    _, svc = blk(f, "services")
    levels = [i for i in svc["items"] if i.get("level")]
    assert [i["level"] for i in levels] == [1, 2, 3] and levels[1]["price_paise"] == 30000000

    # 3. Sent, signed, countersigned; the advance is confirmed.
    await approve(c, props[0])
    await office_jobs()
    assert await step_of(c, pid) == "agreement"
    f = await act(c, "files.get", {"id": f["id"]})
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, svc = blk(v, "services")
    lvl2 = next(i for i in svc["items"] if i.get("level") == 2)
    assert (await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": {lvl2["id"]: 1}})).status_code == 200
    _, con = blk(v, "contract")
    await pub.post(f"/api/public/f/{f['token']}/otp")
    r = await pub.post(f"/api/public/f/{f['token']}/sign", json={"block_id": con["id"], "name": "Vikram Rao", "method": "typed", "code": "000000"})
    assert r.status_code == 200, r.text
    await act(c, "files.consultant_sign", {"id": f["id"], "block_id": con["id"], "name": "Priya Mehta"})
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, inv_b = blk(v, "invoice")
    inv = inv_b["invoice"]
    await pub.post(f"/api/public/f/{f['token']}/claim", json={"invoice_id": inv["id"], "item_id": inv["schedule"][0]["id"], "method": "upi",
                                                               "reference": "UTR 4411"})
    await act(c, "payments.confirm", {"invoice_id": inv["id"], "item_id": inv["schedule"][0]["id"]})
    await office_jobs()
    pr = await act(c, "projects.get", {"id": pid})
    assert pr["level"] == 2
    assert await step_of(c, pid) == "start"

    # 4. Onboarding goes out; an engagement plan with measures of success waits for approval.
    onboarding = [a for a in await pending(c, project_id=pid) if a.get("automation_id")]
    assert onboarding, "the onboarding automation prepared the welcome and the questionnaire"
    for a in onboarding:
        await approve(c, a)
    await office_jobs()
    for a in [a for a in await pending(c, project_id=pid) if a.get("automation_id")]:
        await approve(c, a)
    plan_ap = await pending(c, "plans.publish", pid)
    assert len(plan_ap) == 1 and plan_ap[0]["employee"] == "Engagement Manager" and plan_ap[0]["engine"] == "success"
    plan = await act(c, "plans.get", {"project_id": pid})
    assert len(plan["phases"]) == 4 and plan["start"] and plan["end"]
    rev = next(m for m in plan["measures"] if m["name"] == "Yearly revenue")
    assert rev["baseline"] == 40 * 10**7 * 100 and rev["target"] == 60 * 10**7 * 100
    portal_before = await _portal(pub, c, ws, pid)
    assert portal_before["plan"] is None
    await approve(c, plan_ap[0])
    await office_jobs()
    assert await step_of(c, pid) == "delivery"
    assert (await _portal(pub, c, ws, pid))["plan"]["phases"]

    # 5. In delivery: problem-solving drafts, a weekly update, and an alert for a promise close to its due date.
    docs = await act(c, "delivery.list", {"project_id": pid})
    assert [d["stage"] for d in docs] == ["define_problem", "objectives", "framework", "options", "prioritise", "charter"]
    dp = docs[0]["fields"]
    assert dp["region"]["value"] and dp["region"]["source"]["id"]          # from the notes, with its source
    assert any(g["field"] == "failure" for g in docs[1]["gaps"])            # not known: a question, never a guess
    upd = await pending(c, "updates.send", pid)
    assert len(upd) == 1 and upd[0]["employee"] == "Reporting Analyst"
    await act(c, "tasks.create", {"title": "Send Vikram the pricing analysis", "project_id": pid,
                                  "due_at": (now() + timedelta(hours=20)).isoformat()})
    await office_jobs()
    alerts = await act(c, "alerts.list", {"project_id": pid})
    assert any(a["kind"] == "promise_due" and "pricing analysis" in a["text"] for a in alerts)
    wa = await get_db().vendor_log.find({"kind": "whatsapp", "payload.template": "consultant_alert"}).to_list(None)
    assert any("pricing analysis" in str(x["payload"]) for x in wa)

    # 6. A measure is updated, a further problem is found, and a next-level proposal is prepared.
    await act(c, "measures.update", {"id": rev["id"], "value": 50 * 10**7 * 100, "note": "Q3 run-rate"})
    await office_jobs()
    advance_clock(days=50)
    await office_jobs()
    found = await act(c, "findings.list", {"project_id": pid})
    assert found and found[0]["items"] and all(i["source"]["id"] for i in found[0]["items"])
    nxt = [a for a in await pending(c, "files.send", pid) if a["employee"] == "Client Growth Manager"]
    assert len(nxt) == 1
    nf = await act(c, "files.get", {"id": nxt[0]["args"]["id"]})
    _, nsvc = blk(nf, "services")
    assert [i["level"] for i in nsvc["items"]] == [3]
    pr = await act(c, "projects.get", {"id": pid})
    assert pr["growth"]["due"]

    # 7. The project is completed: results summary, case study draft and testimonial request.
    stages = {s["key"]: s for s in (await act(c, "workspace.get"))["stages"]}
    await act(c, "projects.move_stage", {"id": pid, "stage_id": stages["completed"]["id"]})
    await office_jobs()
    assert await step_of(c, pid) == "proof"
    res = await act(c, "results.get", {"project_id": pid})
    assert res and any("Yearly revenue" in line for line in res["lines"])
    cs = await act(c, "case_studies.list")
    assert cs and cs[0]["anonymised"] and "Rao" not in (cs[0]["problem"] or "") + (cs[0]["title"] or "")
    assert await pending(c, "case_studies.publish", pid)
    assert any("few words" in (a["preview"].get("subject") or "") for a in await pending(c, "messages.send", pid))

    # 8. The dashboard shows the client's journey, the three engines and the employee feed.
    d = await act(c, "dashboard.get")
    row = next(x for x in d["clients"] if x["id"] == pid)
    assert row["step"] == "proof" and row["level"] == 2
    j = await act(c, "journey.get", {"project_id": pid})
    states = {s["key"]: s["state"] for s in j["steps"]}
    assert all(states[k] in ("done", "skipped") for k in ("enquiry", "first_meeting", "proposal", "agreement", "start", "delivery"))
    assert [e["key"] for e in d["engines"]] == ["authority", "revenue", "success"]
    assert all(e["headline"]["label"] for e in d["engines"])
    who = {x["employee"] for x in d["feed"]}
    assert {"Case Study Writer", "Research Analyst"} <= who
    assert d["goal"]["goal_paise"] == 1_50_00_000_00


async def _portal(pub, c, ws, pid):
    from app.domain.engagement.portal import client_project
    from app.core.context import system_ctx
    pr = await get_db().projects.find_one({"_id": pid})
    return await client_project(system_ctx(ws["id"], actor="client"), pr["contact_ids"], pid)


# ---------------- engines and employees ----------------

async def test_every_action_employee_event_and_automation_has_an_engine():
    from app.core.engines import ENGINES, EMPLOYEES, EVENT_ENGINE, automation_engine
    from app.core.events import EVENT_TYPES
    from app.domain.registry import ACTIONS
    from app.agents.defs import AGENTS
    assert all(a.engine in ENGINES for a in ACTIONS.values())
    assert ACTIONS["outreach.send_batch"].engine == "authority" and ACTIONS["invoices.send"].engine == "revenue"
    assert ACTIONS["plans.publish"].engine == "success" and ACTIONS["workspace.update"].engine == "office"
    assert set(AGENTS) <= set(EMPLOYEES) and all(d.engine in ENGINES for d in AGENTS.values())
    assert set(EVENT_TYPES) <= set(EVENT_ENGINE)
    c, ws = await office_owner()
    autos = await act(c, "automations.list")
    assert all(automation_engine(a) in ENGINES for a in autos)
    r = await act(c, "leads.create", {"name": "Anita Desai", "phone": "9833022233", "via": "manual"})
    acts = await get_db().activity.find({"project_id": r["project"]["id"]}).to_list(None)
    assert acts and all(a["engine"] in ENGINES for a in acts)
    ev = await get_db().events.find({"project_id": r["project"]["id"]}).to_list(None)
    assert all(e["engine"] in ENGINES for e in ev)


async def test_employees_have_role_names_never_agent_and_the_same_controls():
    c, ws = await office_owner()
    emp = (await act(c, "agents.list"))["agents"]
    names = {e["agent"]: e for e in emp}
    for key, name in (("content_strategist", "Content Strategist"), ("book_pr", "Book and PR Manager"), ("case_study", "Case Study Writer"),
                      ("lead", "Lead Manager"), ("followup", "Follow-up Executive"), ("proposal", "Proposal Specialist"),
                      ("client_growth", "Client Growth Manager"), ("collections", "Accounts Manager"), ("engagement", "Engagement Manager"),
                      ("research", "Research Analyst"), ("meeting", "Project Coordinator"), ("reporting", "Reporting Analyst"),
                      ("daily_brief", "Chief of Staff")):
        assert names[key]["label"] == name and "agent" not in names[key]["label"].lower()
    for key in ("content_strategist", "book_pr", "case_study", "client_growth", "engagement", "research", "reporting"):
        e = names[key]
        # The per-run cap follows the model size: ₹25 on the small model, ₹60 on the large one.
        from app.agents.runtime import MAX_COST_PER_RUN
        assert e["autonomy"] == "draft" and e["enabled"] and e["available"] and e["max_cost_paise"] == MAX_COST_PER_RUN[e["model_size"]] and not e["utility"]
    assert {k for k, e in names.items() if e["utility"]} == {"setup", "automation_builder", "chat"}
    # Standing instructions, autonomy and the per-run cost cap are settable; the cap is enforced.
    # Priced like a dearer model, so two turns of the fake model pass the ₹1 cap and the run stops before its next step.
    from app.db import get_db
    await get_db().admin_settings.update_one({"_id": "ai"}, {"$set": {"price_large": [34000, 170000]}}, upsert=True)
    await act(c, "agents.update", {"agent": "content_strategist", "instructions": "Write about hiring", "max_cost_paise": 100})
    from app.agents.runtime import run_agent
    r = await run_agent(ws["id"], "content_strategist", trigger={"kind": "by_hand"})
    assert r["status"] == "stopped"
    await act(c, "agents.update", {"agent": "content_strategist", "max_cost_paise": 5}, status=400)
    # The feature switch (limit key) turns an employee off for the account.
    from app.core import limits
    await get_db().account_overrides.insert_one({"_id": "o1", "workspace_id": ws["id"], "key": "agent_research", "value": False, "ends_at": None})
    limits.bust_cache()
    r = await c.post("/api/a/agents.run", json={"agent": "research"})
    assert r.status_code == 409 and r.json()["error"]["message"] == "Research Analyst is not available on this account."


async def test_ai_budget_default_is_raised_for_the_new_employees():
    from app.core import limits
    assert limits.REGISTRY["ai_cost_cap_paise"][2] == 1000000      # ₹10,000 for the event (founder, 9 Dec 2026)
    for k in ("book_outreach", "content_calendar", "proof_page", "speaking_pitches", "enquiry_target", "first_reply_auto", "lead_revival",
              "client_levels", "engagement_plans", "weekly_updates", "promise_alerts", "research_findings", "client_journey", "delivery_drafts",
              "agent_content_strategist", "agent_reporting", "book_outreach_per_month", "whatsapp_alerts_per_month"):
        assert k in limits.REGISTRY


# ---------------- Authority Engine ----------------

async def _connect_gmail(ws_id, user_id):
    from app.integrations import vendors
    await get_db().connections.insert_one({"_id": "conn1", "workspace_id": ws_id, "provider": "gmail", "user_id": user_id,
                                           "account": "priya@mehtagrowth.in", "lead_finder": True, "deleted_at": None,
                                           "tokens": vendors.encrypt({"access_token": "x", "refresh_token": "x",
                                                                      "expires_at": (now() + timedelta(days=1)).isoformat()})})


async def test_book_outreach_monthly_batch_cap_opt_out_gap_and_reply_becomes_lead():
    c, ws = await office_owner()
    me = (await c.get("/api/auth/me")).json()["user"]["id"]
    await act(c, "outreach.prepare_batch", status=400)                      # no book yet
    await act(c, "book.save", {"title": "The Founder's Exit", "link": "https://mehtagrowth.in/book", "blurb": "how founders step out of daily sales"})
    rows = [{"name": f"Director {i}", "email": f"d{i}@firm{i}.in", "company": f"Firm {i}", "role": "MD"} for i in range(6)]
    rows.append({"name": "No Email", "email": "not-an-email"})
    imp = await act(c, "targets.import_csv", {"rows": rows})
    assert imp["added"] == 6 and imp["skipped"] == 1 and imp["problems"]
    tl = (await act(c, "targets.list"))["items"]
    await act(c, "targets.update", {"id": tl[0]["id"], "opt_out": True})
    from app.core import limits
    await get_db().account_overrides.insert_one({"_id": "cap", "workspace_id": ws["id"], "key": "book_outreach_per_month", "value": 3, "ends_at": None})
    limits.bust_cache()
    from app.agents.runtime import run_agent
    r = await run_agent(ws["id"], "book_pr", trigger={"kind": "monthly"}, instruction="batch")
    notes = await act(c, "outreach.list")
    assert len(notes) == 3 and all(n["email"] != tl[0]["email"] for n in notes)   # capped, opted-out person skipped
    ap = await pending(c, "outreach.send_batch")
    assert len(ap) == 1 and ap[0]["employee"] == "Book and PR Manager" and ap[0]["engine"] == "authority"
    r = await c.post("/api/a/approvals.approve", json={"id": ap[0]["id"]})
    assert r.status_code == 400 and "Gmail" in r.json()["error"]["message"]    # email only, from your own inbox
    await _connect_gmail(ws["id"], me)
    await approve(c, (await act(c, "approvals.list", {"status": "failed"}))[0])
    sent = [n for n in await act(c, "outreach.list") if n["status"] == "sent"]
    assert len(sent) == 3
    mails = await get_db().vendor_log.find({"kind": "email", "payload.via": "gmail"}).to_list(None)
    assert len(mails) == 3 and all("/optout/" in m["payload"]["html"] and "/api/public/b/" in m["payload"]["html"] for m in mails)
    # Same month again: nothing new beyond the cap; nobody gets two.
    await act(c, "outreach.prepare_batch")
    assert len(await act(c, "outreach.list")) == 3
    # Opened (the book link) and opted out (always honoured).
    row = await get_db().outreach.find_one({"status": "sent"})
    pub = client()
    # The mail scanner fetches the link as the note lands: not an open.
    r = await pub.get(f"/api/public/b/{row['token']}", follow_redirects=False,
                      headers={"user-agent": "Mozilla/5.0 (compatible; Microsoft Office SafeLinks)"})
    assert r.status_code == 302 and r.headers["location"] == "https://mehtagrowth.in/book"
    assert (await get_db().outreach.find_one({"_id": row["_id"]}))["status"] == "sent"
    advance_clock(minutes=2)
    r = await pub.get(f"/api/public/b/{row['token']}", follow_redirects=False, headers={"user-agent": BROWSER})
    assert r.status_code == 302 and r.headers["location"] == "https://mehtagrowth.in/book"
    assert (await get_db().outreach.find_one({"_id": row["_id"]}))["status"] == "opened"
    other = await get_db().outreach.find_one({"status": "sent"})
    assert (await pub.post(f"/api/public/optout/{other['token']}")).status_code == 200
    assert (await get_db().contacts.find_one({"_id": other["contact_id"]}))["opt_out"]
    # A reply becomes a lead (inbound hook), once.
    from app.core import settings
    for _ in range(2):
        r = await pub.post("/api/hooks/email-inbound", json={"To": f"o-{row['_id']}@{settings.INBOUND_DOMAIN}", "TextBody": "Loved chapter 3. Can we talk?"})
        assert r.status_code == 200
    leads = await get_db().projects.find({"source": "Book"}).to_list(None)
    assert len(leads) == 1 and (await get_db().outreach.find_one({"_id": row["_id"]}))["status"] == "replied"
    # Next month, within the 90-day gap: the people already written to are not contacted again.
    advance_clock(days=32)
    await act(c, "outreach.prepare_batch")
    month2 = await act(c, "outreach.list")
    assert {n["contact_id"] for n in month2}.isdisjoint({n["contact_id"] for n in notes})
    assert all(n["contact_id"] not in (tl[0]["id"], other["contact_id"]) for n in month2)


async def test_content_strategist_drafts_weekly_and_never_pretends_it_was_posted():
    c, ws = await office_owner()
    me = (await c.get("/api/auth/me")).json()["user"]["id"]
    from app.agents.runtime import run_agent
    await run_agent(ws["id"], "content_strategist", trigger={"kind": "schedule"})
    await run_agent(ws["id"], "content_strategist", trigger={"kind": "schedule"})   # one piece a week
    cal = await act(c, "content.list")
    assert len(cal["items"]) == 1 and cal["items"][0]["status"] == "draft" and not cal["linkedin"]["connected"]
    piece = cal["items"][0]
    assert "Founders" in piece["body"] or "founders" in piece["body"]
    ap = await pending(c, "content.publish")
    assert ap and ap[0]["preview"]["subject"].startswith("Post on LinkedIn")
    await approve(c, ap[0])
    p1 = (await act(c, "content.list"))["items"][0]
    assert p1["status"] == "ready_to_post" and not p1["posted_at"]            # copy and post: not posted until you say so
    await act(c, "content.mark_posted", {"id": p1["id"], "url": "https://www.linkedin.com/feed/update/123"})
    posted = (await act(c, "content.list"))["items"][0]
    assert posted["status"] == "posted"
    # Correcting the link later keeps the day it was posted.
    await act(c, "content.mark_posted", {"id": p1["id"], "url": "https://www.linkedin.com/feed/update/456"})
    again = (await act(c, "content.list"))["items"][0]
    assert again["post_url"].endswith("/456") and again["posted_at"] == posted["posted_at"]
    # With LinkedIn connected (fake mode), approving posts it and records the link LinkedIn gave back.
    await get_db().connections.insert_one({"_id": "li", "workspace_id": ws["id"], "provider": "linkedin", "user_id": me, "account": "Priya",
                                           "tokens": "", "deleted_at": None})
    d = await act(c, "content.draft", {"week": "2027-W02"})
    out = await act(c, "content.publish", {"id": d["id"]})
    assert out["status"] == "posted" and out["posted_how"] == "linkedin" and out["post_url"]
    # LinkedIn switched off: it falls back to copy and post, never "posted".
    from app.integrations import vendors
    import pytest
    mp = pytest.MonkeyPatch()
    mp.setattr(vendors, "mode", lambda name: "off" if name == "linkedin" else "fake")
    d = await act(c, "content.draft", {"week": "2027-W03"})
    out = await act(c, "content.publish", {"id": d["id"]})
    mp.undo()
    assert out["status"] == "ready_to_post"


async def test_posts_already_on_linkedin_are_imported_once_in_the_week_they_went_out():
    c, ws = await office_owner()
    this = (await act(c, "content.list"))["this_week"]
    # A piece posted by hand and marked posted, without its link, filed under a later week.
    d = await act(c, "content.draft", {"week": "2027-W10", "title": "Spot the Fake Citation.", "body": "x"})
    await get_db().content_pieces.update_one({"_id": d["id"]}, {"$set": {"status": "posted", "posted_at": now()}})
    day = now() - timedelta(days=1)
    posts = [{"url": "https://www.linkedin.com/feed/update/urn:li:activity:7534614100727795712/", "posted_at": day.isoformat(),
              "body": "Spot the Fake Citation.\n\nThree Supreme Court authorities."},
             {"url": "https://www.linkedin.com/feed/update/urn:li:activity:7534566552579522560/", "posted_at": day.isoformat(),
              "body": "Shah Bano Never Said That.\n\nYou Asked"}]
    assert await act(c, "content.import_posted", {"posts": posts}) == {"added": 1, "updated": 1}
    assert await act(c, "content.import_posted", {"posts": posts}) == {"added": 0, "updated": 2}     # importing again changes nothing new
    items = (await act(c, "content.list"))["items"]
    got = {i["title"]: i for i in items}
    assert set(got) == {"Spot the Fake Citation.", "Shah Bano Never Said That."}                # two posts in one week, both listed
    spot = got["Spot the Fake Citation."]
    assert spot["id"] == d["id"] and spot["post_url"].endswith("7534614100727795712/") and spot["body"] == "Three Supreme Court authorities."
    assert spot["week"] <= this and spot["posted_how"] == "on LinkedIn"
    # The week's slot is free again for the Content Strategist's own draft.
    assert (await act(c, "content.draft", {"week": "2027-W10"}))["status"] == "draft"
    r = await c.post("/api/a/content.import_posted", json={"posts": [{"url": "https://example.com/1234567890123456", "posted_at": day.isoformat(), "body": "x"}]})
    assert r.status_code == 400


async def test_case_study_anonymised_permission_to_name_and_public_proof_page():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Joshi Clinics — audit", "contact": {"name": "Kavita Joshi", "email": "kavita@joshiclinics.in",
                                                                                       "company": "Joshi Clinics"}})
    await act(c, "notes.add", {"project_id": pr["id"], "text": "Kavita runs Joshi Clinics. Two clinics, growth has stalled and she wants a third."})
    await act(c, "plans.draft", {"project_id": pr["id"]})
    m = await act(c, "measures.save", {"project_id": pr["id"], "name": "Patients a month", "kind": "number", "baseline": 900, "target": 1200})
    await act(c, "measures.update", {"id": m["id"], "value": 1250})
    cs = await act(c, "case_studies.draft", {"project_id": pr["id"]})
    text = " ".join(str(cs.get(k) or "") for k in ("title", "client_label", "problem", "what_we_did")) + " ".join(cs["result_lines"])
    assert "Joshi" not in text and "Kavita" not in text and cs["anonymised"]
    assert any("Patients a month" in x for x in cs["result_lines"])
    await act(c, "case_studies.set_named", {"id": cs["id"], "named": True}, status=400)   # needs permission first
    await act(c, "case_studies.request_permission", {"id": cs["id"]})
    t = await get_db().tasks.find_one({"project_id": pr["id"], "audience": "client"})
    assert (await client().post(f"/api/public/t/{t['token']}/done", json={})).status_code == 200
    await run_jobs()
    assert (await act(c, "case_studies.list"))[0]["named_permission"] == "granted"
    await act(c, "case_studies.publish", {"id": cs["id"]})
    await act(c, "testimonials.add", {"quote": "Priya helped us open our third clinic in six months.", "name": "Kavita J.", "project_id": pr["id"]})
    page = (await client().get(f"/api/public/{ws['slug']}/proof")).json()
    assert len(page["case_studies"]) == 1 and len(page["testimonials"]) == 1 and page["brand"]["name"]


async def test_speaking_list_pitches_only_what_is_on_the_list_and_form_requests_join_it():
    c, ws = await office_owner()
    me = (await c.get("/api/auth/me")).json()["user"]["id"]
    o = await act(c, "opportunities.save", {"kind": "podcast", "name": "The Family Business Show", "contact_name": "Rhea", "contact_email": "rhea@fbshow.in"})
    from app.agents.runtime import run_agent
    await run_agent(ws["id"], "book_pr", trigger={"kind": "by_hand"}, instruction="pitch")
    assert (await act(c, "opportunities.list"))["counts"]["pitch_drafted"] == 1
    ap = await pending(c, "opportunities.send_pitch")
    assert len(ap) == 1 and "The Family Business Show" in ap[0]["preview"]["subject"]
    await _connect_gmail(ws["id"], me)
    await approve(c, ap[0])
    got = (await act(c, "opportunities.list"))["items"][0]
    assert got["status"] == "pitched" and got["id"] == o["id"]
    # A speaking request through the existing form joins the list and gets a reply pitch drafted.
    f = await act(c, "lead_forms.save", {"name": "Speak at your event", "kind": "speaking_request", "source": "Website"})
    q = {x["id"]: x for b in f["blocks"] for x in b.get("questions", [])}
    r = await client().post(f"/api/public/{ws['slug']}/form/{f['slug']}/submit",
                            json={"contact": {"name": "Arvind Shetty", "email": "arvind@tie-pune.org"}, "answers": {"q_event": "TiE Pune Founders Day, 14 Feb"}})
    assert r.status_code == 200, r.text
    await run_jobs()
    lst = (await act(c, "opportunities.list"))["items"]
    inbound = next(x for x in lst if x["source"] == "speaking-request form")
    assert inbound["name"].startswith("TiE Pune") and inbound["status"] == "pitch_drafted"
    assert len(lst) == 2      # never invents opportunities
    _ = q


async def test_enquiries_by_source_against_target_and_one_alert_naming_what_went_quiet():
    c, ws = await office_owner()
    for i, src in enumerate(["Webinar", "Webinar", "Referral"]):
        await act(c, "leads.create", {"name": f"Lead {i}", "phone": f"98200111{i:02d}", "source": src, "via": "manual"})
    await act(c, "contacts.import_csv", {"rows": [{"name": "Imported", "phone": "9820099999"}], "create_projects": True})
    await act(c, "enquiries.set_target", {"target": 30})
    m = await act(c, "enquiries.monthly", {"months": 3})
    cur = m["months"][-1]
    assert cur["count"] == 3 and cur["by_source"] == {"Webinar": 2, "Referral": 1} and m["target"] == 30
    from app.core.util import IST
    t = now().astimezone(IST)
    if t.day < 10:
        advance_clock(days=10 - t.day)
    advance_clock(hours=max(0, 19 - now().astimezone(IST).hour))
    from app.core.context import system_ctx
    from app.domain.journey.journey import sweep
    await sweep(system_ctx(ws["id"]))
    await sweep(system_ctx(ws["id"]))
    al = [a for a in await act(c, "alerts.list") if a["kind"] == "enquiries_low"]
    assert len(al) == 1 and "outcome 1" in al[0]["text"] and "outcome 4" in al[0]["text"]
    eng = await act(c, "engines.get", {"engine": "authority"})
    assert eng["headline"]["value"] >= 3 and next(o for o in eng["outcomes"] if o["n"] == 5)["status"] == "needs_attention"


# ---------------- Revenue Engine ----------------

async def _form_lead(c, ws, name="Rohit Sharma", phone="9820011122", email="rohit@sharmaautoparts.in"):
    from tests.test_core_loop import form_and_submit
    return await form_and_submit(c, ws, "We're a ₹18 Cr auto parts distributor. Growth has stalled.", email)


async def test_first_reply_waits_by_default_then_alerts_on_whatsapp_after_30_minutes_once():
    c, ws = await office_owner()
    _, out = await _form_lead(c, ws)
    await run_jobs()
    ap = await pending(c, "messages.send", out["project_id"])
    assert len(ap) == 1 and ap[0]["employee"] == "Lead Manager"
    from app.core.context import system_ctx
    from app.domain.journey.journey import sweep
    await sweep(system_ctx(ws["id"]))
    assert not [a for a in await act(c, "alerts.list") if a["kind"] == "first_reply"]
    advance_clock(minutes=31)
    await sweep(system_ctx(ws["id"]))
    await sweep(system_ctx(ws["id"]))
    al = [a for a in await act(c, "alerts.list") if a["kind"] == "first_reply"]
    assert len(al) == 1 and al[0]["whatsapp"] == "sent"
    wa = await get_db().vendor_log.find({"kind": "whatsapp", "payload.template": "consultant_alert"}).to_list(None)
    assert len([w for w in wa if "first reply" in str(w["payload"])]) == 1
    await approve(c, ap[0])
    st = await act(c, "first_reply.stats")
    assert st["answered"] == 1 and st["typical_minutes"] >= 31


async def test_first_reply_opt_in_sends_only_the_first_reply_without_approval_and_in_quiet_hours_if_allowed():
    c, ws = await office_owner()
    await act(c, "workspace.update", {"settings": {"first_reply_auto": True}})
    _, out = await _form_lead(c, ws)
    await run_jobs()
    pr = await act(c, "projects.get", {"id": out["project_id"]})
    assert pr["first_reply_at"] and "your setting" in pr["first_reply_how"]
    assert not await pending(c, "messages.send", out["project_id"])
    # Nothing waits, but every message that went on its own has a card in Approved, marked so.
    done = [a for a in await act(c, "approvals.list", {"status": "approved"}) if a["project_id"] == out["project_id"]]
    assert done and all(a["auto"] and a["action"] == "messages.send" and a["employee"] == "Lead Manager" and a["delivered"] for a in done)
    assert len(done) == await get_db().messages.count_documents({"project_id": out["project_id"], "direction": "out"})
    # Quiet hours: held for the morning unless the second setting is on.
    from app.core.util import IST
    advance_clock(hours=(22 - now().astimezone(IST).hour) % 24)
    _, out2 = await _form_lead(c, ws, email="anita@desaifoods.com")
    await run_jobs()
    m = await get_db().messages.find_one({"project_id": out2["project_id"], "direction": "out"})
    assert m["status"] == "scheduled"
    await act(c, "workspace.update", {"settings": {"first_reply_quiet_hours": True}})
    from tests.test_core_loop import form_and_submit
    f = await act(c, "lead_forms.save", {"name": "Late", "kind": "enquiry", "source": "Website"})
    qid = f["blocks"][1]["questions"][0]["id"]
    r = await client().post(f"/api/public/{ws['slug']}/form/{f['slug']}/submit",
                            json={"contact": {"name": "Meera Iyer", "phone": "9819044455", "email": "meera@iyerinteriors.in"}, "answers": {qid: "Margins are thin."}})
    await run_jobs()
    m3 = await get_db().messages.find_one({"project_id": r.json()["project_id"], "direction": "out"})
    assert m3["status"] in ("sent", "delivered")
    _ = form_and_submit


async def test_nudges_then_close_with_no_reply_and_quarterly_revival_for_approval():
    c, ws = await office_owner()
    await act(c, "workspace.update", {"settings": {"followup_max_nudges": 2, "followup_gap_days": 3}})
    r = await act(c, "leads.create", {"name": "Suresh Patel", "email": "suresh@pateltextiles.in", "phone": "9822077788", "via": "manual"})
    pid = r["project"]["id"]
    from app.agents.runtime import run_agent
    for i in range(2):
        advance_clock(days=4)
        await run_agent(ws["id"], "followup", trigger={"kind": "schedule"})
        for a in await pending(c, "messages.send", pid):
            await approve(c, a)
    pr = await get_db().projects.find_one({"_id": pid})
    assert pr["nudges"] == 2
    advance_clock(days=4)
    await run_agent(ws["id"], "followup", trigger={"kind": "schedule"})
    assert not await pending(c, "messages.send", pid)                    # no third nudge
    from app.core.context import system_ctx
    from app.domain.journey.journey import sweep
    await sweep(system_ctx(ws["id"]))
    pr = await get_db().projects.find_one({"_id": pid})
    assert pr["archived"] and pr["archived_reason"] == "No reply"
    # Next quarter: one fresh message, for approval; sending it reopens the lead.
    from app.core.util import IST
    t = now().astimezone(IST)
    nq = {1: 4, 2: 4, 3: 4, 4: 7, 5: 7, 6: 7, 7: 10, 8: 10, 9: 10, 10: 1, 11: 1, 12: 1}[t.month]
    while not (now().astimezone(IST).month == nq and now().astimezone(IST).day <= 7):
        advance_clock(days=1)
    advance_clock(days=60) if (now() - pr["archived_at"].replace(tzinfo=now().tzinfo)).days < 60 else None
    from app.workers.jobs import j_revive_quarterly
    while not (now().astimezone(IST).month in (1, 4, 7, 10) and now().astimezone(IST).day <= 7):
        advance_clock(days=1)
    await j_revive_quarterly()
    await j_revive_quarterly()
    rev = await pending(c, "leads.revive", pid)
    assert len(rev) == 1 and rev[0]["employee"] == "Follow-up Executive"
    await approve(c, rev[0])
    pr = await get_db().projects.find_one({"_id": pid})
    assert not pr["archived"] and await get_db().messages.find_one({"project_id": pid, "subject": "A quick check-in"})


async def test_three_levels_from_setup_level_choice_growth_stats_and_proposal_end_of_day_alert():
    c, ws = await office_owner()
    lv = await act(c, "levels.get")
    assert [x["name"] for x in lv["levels"]] == ["Business health audit", "Growth programme", "Advisory retainer"]
    assert lv["levels"][2]["monthly"] and lv["levels"][1]["fee_paise"] == 30000000
    await act(c, "levels.save", {"levels": lv["levels"][:2]}, status=400)
    await act(c, "levels.save", {"levels": lv["levels"], "targets": {"1": 6, "2": 4, "3": 3}})
    r = await act(c, "leads.create", {"name": "Neel Shah", "phone": "9833088899", "email": "neel@shahhardware.in", "via": "manual"})
    pid = r["project"]["id"]
    f = await act(c, "proposals.three_levels", {"project_id": pid, "intro": "Sales depend on Neel."})
    _, svc = blk(f, "services")
    assert [i["level"] for i in svc["items"] if i.get("level")] == [1, 2, 3]
    await act(c, "projects.set_level", {"id": pid, "level": 1})
    await act(c, "projects.set_level", {"id": pid, "level": 2})
    st = await act(c, "growth.stats")
    assert st["entered"] == 1 and st["moved_up"] == 1
    # A discovery call ended today and no proposal went out by 6 pm: one alert.
    from app.core.util import IST
    s = await get_db().sessions.insert_one({"_id": "s1", "workspace_id": ws["id"], "project_id": pid, "type_key": "discovery", "status": "completed",
                                            "start": now() - timedelta(hours=1), "end": now() - timedelta(minutes=30), "deleted_at": None})
    advance_clock(hours=max(0, 19 - now().astimezone(IST).hour))
    from app.core.context import system_ctx
    from app.domain.journey.journey import sweep
    await sweep(system_ctx(ws["id"]))
    await sweep(system_ctx(ws["id"]))
    assert len([a for a in await act(c, "alerts.list") if a["kind"] == "proposal_eod"]) == 1
    _ = s


async def test_forecast_by_quarter_uses_indian_financial_year_quarters():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Ali Exports — retainer", "contact": {"name": "Farhan Ali", "email": "farhan@aliexports.com"}})
    await act(c, "projects.mark_booked", {"id": pr["id"]})
    inv = await act(c, "invoices.create", {"project_id": pr["id"], "lines": [{"name": "Work", "qty": 1, "price_paise": 6000000}]})
    q = await act(c, "forecast.by_quarter", {"quarters": 4})
    assert q["quarters"][0]["label"].startswith("FY") and "Q" in q["quarters"][0]["label"]
    assert q["next"] and q["summary"].startswith("Next quarter")
    _ = inv


# ---------------- Client Success Engine ----------------

async def test_research_findings_must_cite_a_source_on_the_project():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Iyer Interiors", "contact": {"name": "Meera Iyer", "email": "meera@iyerinteriors.in"}})
    n = await act(c, "notes.add", {"project_id": pr["id"], "text": "Margins are thin. Collections take 90 days. Everything comes to me."})
    bad = {"project_id": pr["id"], "round": "midway", "items": [{"problem": "Made up", "evidence": "x", "source": {"kind": "note", "id": "nope"}}]}
    r = await c.post("/api/a/findings.save", json=bad)
    assert r.status_code == 400 and "point to the note" in r.json()["error"]["message"]
    other = await act(c, "projects.create", {"name": "Other", "contact": {"name": "X Y", "email": "x@y.in"}})
    n2 = await act(c, "notes.add", {"project_id": other["id"], "text": "Cash is tight."})
    bad["items"][0]["source"] = {"kind": "note", "id": n2["id"]}         # a note from another project doesn't count
    assert (await c.post("/api/a/findings.save", json=bad)).status_code == 400
    found = await act(c, "findings.find", {"project_id": pr["id"], "round": "midway"})
    assert found["items"] and all(i["source"]["id"] == n["id"] for i in found["items"])
    assert {i["area"] for i in found["items"]} >= {"margin", "cash"}
    rv = await act(c, "findings.review", {"id": found["id"], "decisions": {"0": "accepted", "1": "dismissed"}})
    assert rv["status"] == "reviewed"


async def test_delivery_drafts_state_missing_facts_and_turn_them_into_client_tasks():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Desai Foods", "contact": {"name": "Anita Desai", "email": "anita@desaifoods.com", "phone": "9833022233"}})
    await act(c, "notes.add", {"project_id": pr["id"], "text": "Three outlets in Pune. They sell packaged snacks through distributors."})
    out = await act(c, "delivery.draft", {"project_id": pr["id"]})
    docs = {d["stage"]: d for d in out["docs"]}
    dp = docs["define_problem"]["fields"]
    assert "Pune" in dp["region"]["value"] and "distributors" in dp["channel"]["value"].lower()
    assert dp["time"]["value"] is None and any(g["field"] == "time" for g in docs["define_problem"]["gaps"])
    assert docs["framework"]["fields"]["framework"]["suggested"]
    gap_i = next(i for i, g in enumerate(docs["define_problem"]["gaps"]) if g["field"] == "time")
    r = await act(c, "delivery.ask_client", {"id": docs["define_problem"]["id"], "index": gap_i})
    again = await act(c, "delivery.ask_client", {"id": docs["define_problem"]["id"], "index": gap_i})
    assert r["task_id"] and again["already"]
    assert await get_db().tasks.count_documents({"project_id": pr["id"], "audience": "client"}) == 1


async def test_weekly_update_goes_after_approval_and_stays_in_the_portal():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Shah Hardware", "contact": {"name": "Neel Shah", "email": "neel@shahhardware.in"}})
    t = await act(c, "tasks.create", {"title": "Hiring scorecard", "project_id": pr["id"]})
    await act(c, "tasks.complete", {"id": t["id"]})
    u = await act(c, "updates.draft", {"project_id": pr["id"]})
    assert "Hiring scorecard" in u["text"] and (await act(c, "updates.draft", {"project_id": pr["id"]}))["id"] == u["id"]
    out = await act(c, "updates.send", {"id": u["id"]})
    assert out["status"] == "sent"
    portal = await _portal(client(), c, ws, pr["id"])
    assert portal["updates"] and "Hiring scorecard" in portal["updates"][0]["text"]


async def test_weekly_updates_screen_shows_who_got_which_update_and_the_reply():
    from app.core.util import new_id
    c, ws = await office_owner()
    a = await act(c, "projects.create", {"name": "Shah Hardware", "contact": {"name": "Neel Shah", "email": "neel@shahhardware.in"}})
    b = await act(c, "projects.create", {"name": "Joshi Textiles", "contact": {"name": "Meera Joshi", "email": "meera@joshitex.in"}})
    ua = await act(c, "updates.send", {"id": (await act(c, "updates.draft", {"project_id": a["id"]}))["id"]})
    await act(c, "updates.draft", {"project_id": b["id"]})                       # waits for the OK
    th = await get_db().threads.find_one({"project_id": a["id"]})
    await get_db().messages.insert_one({"_id": new_id(), "workspace_id": ws["id"], "thread_id": th["_id"], "project_id": a["id"],
                                        "channel": "email", "direction": "in", "body_text": "Thanks, the scorecard looks good.",
                                        "status": "received", "actor": "client", "created_at": now() + timedelta(hours=2), "deleted_at": None})
    feed = await act(c, "updates.feed", {})
    assert feed["total"] == 2 and feed["counts"] == {"sent": 1, "waiting": 1, "clients": 1}
    row = next(i for i in feed["items"] if i["id"] == ua["id"])
    assert row["project"] == "Shah Hardware" and row["contact"] == "Neel Shah" and row["sent_at"]
    assert row["replies"] == 1 and [m["preview"] for m in row["conversation"]] == ["Thanks, the scorecard looks good."]
    only = await act(c, "updates.feed", {"project_id": b["id"]})
    assert only["total"] == 1 and only["items"][0]["status"] == "draft" and not only["items"][0]["conversation"]
    assert (await act(c, "updates.feed", {"status": "sent"}))["total"] == 1
    assert (await act(c, "updates.feed", {"until": "2000-01-01"}))["total"] == 0
    assert (await act(c, "updates.feed", {"since": now().strftime("%Y-%m-%d")}))["total"] == 2
    assert [i["status"] for i in feed["items"]] == ["sent", "draft"]           # sent ones by the day they went, drafts after


async def test_plan_missing_seven_days_after_the_advance_alerts_once():
    c, ws = await office_owner()
    r = await act(c, "leads.create", {"name": "Farhan Ali", "email": "farhan@aliexports.com", "via": "manual"})
    pid = r["project"]["id"]
    await get_db().agent_settings.update_many({"agent": "engagement"}, {"$set": {"enabled": False}})
    pr = await get_db().projects.find_one({"_id": pid})
    from app.core.context import system_ctx
    from app.domain.journey.journey import advance, sweep
    await advance(system_ctx(ws["id"]), pr, "start", "the advance is confirmed")
    advance_clock(days=8)
    await sweep(system_ctx(ws["id"]))
    await sweep(system_ctx(ws["id"]))
    al = [a for a in await act(c, "alerts.list") if a["kind"] == "plan_missing"]
    assert len(al) == 1


async def test_promises_view_both_sides():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Rao Logistics", "contact": {"name": "Vikram Rao", "email": "vikram@raologistics.in"}})
    await act(c, "tasks.create", {"title": "Send the pricing note", "project_id": pr["id"], "due_at": (now() - timedelta(days=1)).isoformat()})
    await act(c, "client_tasks.assign", {"project_id": pr["id"], "title": "Share last year's MIS", "due_at": (now() + timedelta(days=3)).isoformat(),
                                         "channel": "email"})
    p = await act(c, "promises.list")
    assert p["you"] == 1 and p["client"] == 1 and p["items"][0]["state"] == "overdue"


# ---------------- journey, dashboard and roles ----------------

async def test_mark_step_complete_moves_forward_and_does_the_next_steps_work():
    c, ws = await office_owner()
    r = await act(c, "leads.create", {"name": "Anita Desai", "email": "anita@desaifoods.com", "phone": "9833022233", "via": "manual"})
    pid = r["project"]["id"]
    await run_jobs()
    assert await step_of(c, pid) == "enquiry"
    j = await act(c, "journey.complete_step", {"project_id": pid, "step": "enquiry"})
    assert j["current"] == "first_meeting"
    await act(c, "journey.complete_step", {"project_id": pid, "step": "enquiry"}, status=409)   # already moved on
    await act(c, "notes.add", {"project_id": pid, "text": "Three outlets, wants to franchise. Margins thin."})
    await act(c, "journey.complete_step", {"project_id": pid})
    await run_jobs()
    assert await step_of(c, pid) == "proposal"
    assert await pending(c, "files.send", pid)                            # the proposal, the same day
    panel = await act(c, "journey.get", {"project_id": pid})
    assert panel["waiting"] and panel["next"]["key"] == "agreement" and panel["done"]


async def test_stuck_step_alert_is_sent_once_and_shows_in_the_brief():
    c, ws = await office_owner()
    r = await act(c, "leads.create", {"name": "Rohan Kapoor", "phone": "9820012345", "via": "manual"})
    await run_jobs()
    advance_clock(days=8)
    from app.core.context import system_ctx
    from app.domain.journey.journey import sweep
    for _ in range(3):
        await sweep(system_ctx(ws["id"]))
    al = [a for a in await act(c, "alerts.list") if a["kind"] == "stuck"]
    assert len(al) == 1 and "Enquiry" in al[0]["text"]
    from app.agents.runtime import run_agent
    await run_agent(ws["id"], "daily_brief", trigger={"kind": "schedule"})
    b = await get_db().daily_briefs.find_one({}, sort=[("created_at", -1)])
    assert any("Enquiry" in i["text"] for i in b["all_items"])
    _ = r


async def test_dashboard_and_engines_respect_roles_and_hidden_money():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Kapoor Textiles", "contact": {"name": "Rohan Kapoor", "email": "rohan@kapoortex.in"}})
    await act(c, "projects.mark_booked", {"id": pr["id"]})
    d = await act(c, "dashboard.get")
    assert d["goal"]["goal_paise"] and any(x["id"] == pr["id"] for x in d["clients"])
    for e in ("authority", "revenue", "success"):
        g = await act(c, "engines.get", {"engine": e})
        assert len(g["outcomes"]) == 5 and all(o["status"] in ("running", "needs_attention", "not_set_up") for o in g["outcomes"])
        assert g["employees"] and g["headline"]["label"]
    await act(c, "engines.get", {"engine": "nope"}, status=404)
    await act(c, "workspace.update", {"settings": {"hide_money_roles": ["member"]}})
    await act(c, "team.add", {"phone": "9000000044", "name": "Kabir Singh", "role": "member"})
    m = await login("+919000000044", "Kabir Singh", invited=False)
    md = await act(m, "dashboard.get")
    assert md["goal"] is None and not md["clients"]                       # not on any project, no money
    rv = await act(m, "engines.get", {"engine": "revenue"})
    assert rv["headline"]["value"] is None


async def test_setup_interview_asks_for_three_levels_and_the_yearly_number_in_ten_questions():
    c = await login("+919833300199", "New Consultant")
    q = await act(c, "onboarding.questions")
    ids = [x["id"] for x in q["questions"]]
    assert "levels" in ids and "goal" in ids and len(ids) == 10
    pv = await act(c, "onboarding.preview", {"answers": {"levels": "Audit: a 2-week review — ₹75,000\nProgramme: 3 months — ₹3 lakh\nRetainer — ₹1L a month",
                                                         "goal": "₹1.5 crore", "payment": "50% advance · priya@okhdfcbank"}})
    assert [x["fee_paise"] for x in pv["levels"]] == [7500000, 30000000, 10000000] and pv["levels"][2]["monthly"] and pv["goal_paise"] == 1_50_00_000_00
    out = await act(c, "onboarding.finish", {"answers": {"name": "Asha Rao — Rao Advisory", "levels": "Audit: a 2-week review — ₹75,000\n"
                                                         "Programme: 3 months — ₹3 lakh\nRetainer — ₹1L a month", "goal": "1.5 cr",
                                                         "payment": "50% advance, rest in 30 days · asha@okicici"}})
    assert out["upi_set"] and out["services"] == 3
    ws = await act(c, "workspace.get")
    assert len(ws["levels"]) == 3 and ws["settings"]["revenue_goal_paise"] == 1_50_00_000_00


async def test_new_events_trigger_automations_and_new_conditions_evaluate():
    c, ws = await office_owner()
    tpl = next(t for t in await act(c, "templates.list", {}) if t.get("gallery_key") == "welcome")
    await act(c, "automations.save", {"name": "When delivery starts", "trigger": {"type": "journey.step_started", "step": "delivery"}, "active": True,
                                      "steps": [{"type": "condition", "cond": {"kind": "plan_approved"},
                                                 "yes": [{"type": "action", "action": "create_task", "title": "Kickoff the delivery", "due_minutes": 60}], "no": []}]})
    r = await act(c, "leads.create", {"name": "Neel Shah", "email": "neel@shahhardware.in", "via": "manual"})
    pid = r["project"]["id"]
    await act(c, "plans.draft", {"project_id": pid})
    plan = await act(c, "plans.get", {"project_id": pid})
    await act(c, "plans.publish", {"id": plan["id"]})
    pr = await get_db().projects.find_one({"_id": pid})
    from app.core.context import system_ctx
    from app.domain.journey.journey import advance
    await advance(system_ctx(ws["id"]), pr, "delivery", "the plan is approved")
    await run_jobs()
    tasks = await act(c, "tasks.list", {"project_id": pid, "scope": "all"})
    assert any(t["title"] == "Kickoff the delivery" for t in tasks)
    _ = tpl


async def test_migration_moves_existing_practices_onto_the_office():
    c, ws = await login_and_ws()
    db = get_db()
    await db.agent_settings.delete_many({"workspace_id": ws["id"], "agent": "research"})
    await db.automations.update_many({"workspace_id": ws["id"], "key": "after_completion"}, {"$set": {
        "steps": [{"id": "a", "type": "wait", "wait": {"kind": "time", "minutes": 4320}}, {"id": "b", "type": "action", "action": "send_email", "template_id": "t1", "approve": True},
                  {"id": "c", "type": "wait", "wait": {"kind": "time", "minutes": 10080}}, {"id": "d", "type": "action", "action": "send_email", "template_id": "t2", "approve": True}]}})
    pr = await act(c, "projects.create", {"name": "Old project", "contact": {"name": "Old Client", "email": "old@client.in"}})
    await db.projects.update_one({"_id": pr["id"]}, {"$set": {"journey": None}})
    import importlib
    m = importlib.import_module("app.db.migrations.m0004_consultants_office")
    n = await m.up(db)
    assert n >= 3
    a = await db.automations.find_one({"workspace_id": ws["id"], "key": "after_completion"})
    assert a["name"] == "Referral request after completion" and len(a["steps"]) == 2 and a["steps"][1]["template_id"] == "t2"
    assert await db.agent_settings.find_one({"workspace_id": ws["id"], "agent": "research", "autonomy": "draft"})
    assert (await db.projects.find_one({"_id": pr["id"]}))["journey"]["step"] == "enquiry"


async def login_and_ws():
    c = await login("+919822200177", "Priya Mehta")
    return c, await act(c, "workspace.get")


async def test_approvals_carry_employee_engine_and_plain_activity_text():
    c, ws = await office_owner()
    _, out = await _form_lead(c, ws)
    await run_jobs()
    a = (await pending(c, "messages.send", out["project_id"]))[0]
    assert a["employee"] == "Lead Manager" and a["engine"] == "revenue"
    acts = await get_db().activity.find({"project_id": out["project_id"], "kind": "approval"}).to_list(None)
    assert acts and all("agent" not in x["text"].lower() for x in acts)
    await approve(c, a)
    msg = await get_db().activity.find_one({"project_id": out["project_id"], "kind": "message"})
    assert "Lead Manager" in msg["text"] and "agent" not in msg["text"].lower()


async def test_opt_out_page_and_public_routes_refuse_unknown_tokens():
    pub = client()
    assert (await pub.get("/api/public/optout/nope")).status_code == 404
    assert (await pub.get("/api/public/b/nope", follow_redirects=False)).status_code == 404
    assert (await pub.get("/api/public/no-such-practice/proof")).status_code == 404


async def test_content_tabs_put_every_piece_in_one_tab_and_count_them():
    from app.core.util import new_id
    c, ws = await office_owner()
    start = await act(c, "content.list")
    this, base = start["this_week"], start["counts"]
    now_draft = await act(c, "content.draft", {"week": this, "title": "This week", "body": "x"})
    await get_db().content_pieces.update_one({"_id": now_draft["id"]}, {"$set": {"status": "draft"}})
    later = await act(c, "content.draft", {"week": "2099-W10", "title": "Later, nothing waiting", "body": "x"})
    asked = await act(c, "content.draft", {"week": "2099-W11", "title": "Later, waiting in Approvals", "body": "x"})
    await get_db().approvals.insert_one({"_id": new_id(), "workspace_id": ws["id"], "action": "content.publish", "args": {"id": asked["id"]},
                                         "status": "pending", "created_at": now(), "deleted_at": None})
    posted = await act(c, "content.draft", {"week": "2099-W12", "title": "Posted", "body": "x"})
    await get_db().content_pieces.update_one({"_id": posted["id"]}, {"$set": {"status": "posted", "posted_at": now()}})
    ready = await act(c, "content.draft", {"week": "2099-W13", "title": "Ready", "body": "x"})
    await get_db().content_pieces.update_one({"_id": ready["id"]}, {"$set": {"status": "ready_to_post"}})
    skipped = await act(c, "content.draft", {"week": "2099-W14", "title": "Skipped", "body": "x"})
    await act(c, "content.update", {"id": skipped["id"], "skip": True})

    cal = await act(c, "content.list")
    assert cal["tab"] == "all"
    tabs = ("needs_ok", "drafts", "ready", "posted", "skipped")
    lists = {t: await act(c, "content.list", {"tab": t, "limit": 500}) for t in tabs}
    ids = {t: {i["id"] for i in lists[t]["items"]} for t in tabs}
    # Each tab lists exactly what it counts, and no piece is in two tabs.
    assert all(len(ids[t]) == cal["counts"][t] for t in tabs)
    assert sum(len(v) for v in ids.values()) == len(set().union(*ids.values()))
    assert {now_draft["id"], asked["id"]} <= ids["needs_ok"] and later["id"] in ids["drafts"] and ready["id"] in ids["ready"]
    assert posted["id"] in ids["posted"] and skipped["id"] in ids["skipped"]
    assert cal["counts"]["drafts"] - base["drafts"] == 1 and cal["counts"]["skipped"] - base["skipped"] == 1
    ok = {i["id"]: i for i in lists["needs_ok"]["items"]}
    assert ok[asked["id"]]["approval_id"] and ok[asked["id"]]["needs_ok"] and ok[now_draft["id"]]["needs_ok"]
    assert not {i["id"]: i for i in lists["drafts"]["items"]}[later["id"]]["needs_ok"]
    first = await act(c, "content.list", {"tab": "needs_ok", "limit": 1})
    assert len(first["items"]) == 1 and first["more"] == cal["counts"]["needs_ok"] - 1
    assert (await act(c, "content.list", {"tab": "nonsense"}))["tab"] == "all"


async def test_plan_milestones_each_fall_on_their_own_day():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Shah Exports — rollout", "contact": {"name": "Neel Shah", "email": "neel@shahexports.in"}})
    await get_db().projects.update_one({"_id": pr["id"]}, {"$set": {"start_date": "2026-07-01", "end_date": "2027-07-01"}})
    plan = await act(c, "plans.draft", {"project_id": pr["id"]})
    due = {m["title"]: m["due"] for ph in plan["phases"] for m in ph["milestones"]}
    assert plan["start"] == "2026-07-01" and plan["end"] == "2027-07-01"
    assert due["Kickoff call and access to numbers"] == "2026-07-01"           # the first day, not the end of Diagnose
    assert due["Mid-point review"] == "2026-12-30"                             # half way through the year
    assert due["Results summary and next steps"] == "2027-07-01"
    for ph in plan["phases"]:                                                  # every milestone falls inside its phase
        assert all(ph["start"] <= m["due"] <= ph["end"] for m in ph["milestones"])
    assert sorted(due.values()) == [m["due"] for ph in plan["phases"] for m in ph["milestones"]]   # in date order
