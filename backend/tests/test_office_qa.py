"""QA round on the Consultant's Office: races, retries, escaping, anonymising and who sees what.

Each test here is a bug found in QA (or the guard against one). The races matter most on a
real server:  QA_DB=mongo MONGO_URL=... python -m pytest tests/test_office_qa.py
"""
import asyncio

import pytest

from app.core.util import advance_clock
from app.db import get_db
from tests.conftest import act, client, run_jobs
from tests.test_consultants_office import _connect_gmail, office_owner, step_of

N = 8


async def _me(c):
    return (await c.get("/api/auth/me")).json()["user"]["id"]


async def _book_ready(c, ws, targets=12, cap=5, names=None):
    from app.core import limits
    await act(c, "book.save", {"title": "The Founder's Exit", "link": "https://mehtagrowth.in/book", "blurb": "how founders step out of daily sales"})
    rows = [{"name": (names or {}).get(i) or f"Director {i}", "email": f"d{i}@firm{i}.in", "company": f"Firm {i}"} for i in range(targets)]
    await act(c, "targets.import_csv", {"rows": rows})
    await get_db().account_overrides.insert_one({"_id": f"cap-{ws['id']}", "workspace_id": ws["id"], "key": "book_outreach_per_month",
                                                 "value": cap, "ends_at": None})
    limits.bust_cache()


async def _gmail_sends():
    return await get_db().vendor_log.count_documents({"kind": "email", "payload.via": "gmail"})


# ---------------- races: the same request at the same moment ----------------

async def test_parallel_book_batches_never_go_past_the_monthly_cap():
    c, ws = await office_owner()
    await _book_ready(c, ws, targets=12, cap=5)
    rs = await asyncio.gather(*[c.post("/api/a/outreach.prepare_batch", json={}) for _ in range(N)])
    assert all(r.status_code == 200 for r in rs), [r.text for r in rs if r.status_code != 200]
    notes = await act(c, "outreach.list")
    assert 0 < len(notes) <= 5 and len({n["contact_id"] for n in notes}) == len(notes)
    await act(c, "outreach.prepare_batch")                   # a later batch tops up to the cap, never past it
    assert len(await act(c, "outreach.list")) == 5


async def test_parallel_batch_sends_send_each_book_note_once():
    c, ws = await office_owner()
    await _book_ready(c, ws, targets=6, cap=4)
    await _connect_gmail(ws["id"], await _me(c))
    await act(c, "outreach.prepare_batch")
    rs = await asyncio.gather(*[c.post("/api/a/outreach.send_batch", json={}) for _ in range(N)])
    assert all(r.status_code < 500 for r in rs), [r.text for r in rs if r.status_code >= 500]
    assert await _gmail_sends() == 4
    assert {n["status"] for n in await act(c, "outreach.list")} == {"sent"}


async def test_book_notes_that_failed_go_again_and_never_stay_stuck_sending():
    c, ws = await office_owner()
    await _book_ready(c, ws, targets=3, cap=3)
    await _connect_gmail(ws["id"], await _me(c))
    await act(c, "outreach.prepare_batch")
    from app.integrations import vendors
    mp = pytest.MonkeyPatch()

    async def down(*a, **k):
        raise ConnectionError("network down")
    mp.setattr(vendors, "email_send", down)
    r = await c.post("/api/a/outreach.send_batch", json={})
    mp.undo()
    assert r.status_code == 502 and "try again" in r.json()["error"]["message"]
    assert {n["status"] for n in await act(c, "outreach.list")} == {"failed"}
    out = await act(c, "outreach.send_batch")
    assert out["sent"] == 3 and await _gmail_sends() == 3
    # A note left "sending" by a worker that stopped goes again after 10 minutes, once.
    row = await get_db().outreach.find_one({})
    await get_db().outreach.update_one({"_id": row["_id"]}, {"$set": {"status": "sending", "sending_at": row["created_at"], "sent_at": None}})
    advance_clock(minutes=11)
    await act(c, "outreach.send_batch")
    assert await _gmail_sends() == 4


async def test_parallel_pitch_sends_send_one_email():
    c, ws = await office_owner()
    o = await act(c, "opportunities.save", {"kind": "podcast", "name": "The Family Business Show", "contact_name": "Rhea", "contact_email": "rhea@fbshow.in"})
    await act(c, "opportunities.draft_pitch", {"id": o["id"]})
    await _connect_gmail(ws["id"], await _me(c))
    rs = await asyncio.gather(*[c.post("/api/a/opportunities.send_pitch", json={"id": o["id"]}) for _ in range(N)])
    assert all(r.status_code < 500 for r in rs), [r.text for r in rs if r.status_code >= 500]
    assert await get_db().vendor_log.count_documents({"kind": "email", "payload.to": "rhea@fbshow.in"}) == 1


async def test_parallel_mark_step_complete_moves_one_step():
    c, ws = await office_owner()
    r = await act(c, "leads.create", {"name": "Anita Desai", "email": "anita@desaifoods.com", "via": "manual"})
    pid = r["project"]["id"]
    await run_jobs()
    rs = await asyncio.gather(*[c.post("/api/a/journey.complete_step", json={"project_id": pid, "step": "enquiry"}) for _ in range(N)])
    assert all(r.status_code in (200, 409) for r in rs), [r.text for r in rs]
    assert await step_of(c, pid) == "first_meeting"
    assert await get_db().events.count_documents({"project_id": pid, "type": "journey.step_started", "payload.step": "first_meeting"}) == 1


async def test_parallel_sweeps_raise_each_alert_once_on_whatsapp_too():
    c, ws = await office_owner()
    await act(c, "leads.create", {"name": "Rohan Kapoor", "phone": "9820012345", "via": "manual"})
    await run_jobs()
    advance_clock(days=8)
    from app.core.context import system_ctx
    from app.domain.journey.journey import sweep
    await asyncio.gather(*[sweep(system_ctx(ws["id"])) for _ in range(N)])
    stuck = await get_db().alerts.find({"kind": "stuck"}).to_list(None)
    assert len(stuck) == 1
    wa = await get_db().vendor_log.find({"kind": "whatsapp", "payload.template": "consultant_alert"}).to_list(None)
    assert sum(1 for w in wa if "Rohan Kapoor" in w["payload"]["params"][0] and "step for" in w["payload"]["params"][0]) == 1


async def test_parallel_weekly_update_sends_send_once_and_a_failed_one_can_go_again():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Shah Hardware", "contact": {"name": "Neel Shah", "email": "neel@shahhardware.in"}})
    u = await act(c, "updates.draft", {"project_id": pr["id"]})
    rs = await asyncio.gather(*[c.post("/api/a/updates.send", json={"id": u["id"]}) for _ in range(N)])
    assert all(r.status_code < 500 for r in rs)
    assert await get_db().vendor_log.count_documents({"kind": "email", "payload.to": "neel@shahhardware.in"}) == 1
    # Next week the provider refuses it; sending again goes out, not swallowed as a duplicate.
    advance_clock(days=7)
    u2 = await act(c, "updates.draft", {"project_id": pr["id"]})
    from app.core.util import AppError
    from app.integrations import vendors
    mp = pytest.MonkeyPatch()

    async def refuse(*a, **k):
        raise AppError("vendor_failed", "The email provider refused it.", 502)
    mp.setattr(vendors, "email_send", refuse)
    out = await act(c, "updates.send", {"id": u2["id"]})
    mp.undo()
    assert out["status"] == "failed"
    out = await act(c, "updates.send", {"id": u2["id"]})
    assert out["status"] == "sent"
    assert await get_db().vendor_log.count_documents({"kind": "email", "payload.to": "neel@shahhardware.in"}) == 2


async def test_parallel_measure_updates_record_the_result_once():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Joshi Clinics", "contact": {"name": "Kavita Joshi", "email": "kavita@joshiclinics.in"}})
    m = await act(c, "measures.save", {"project_id": pr["id"], "name": "Patients a month", "kind": "number", "baseline": 900, "target": 1200})
    rs = await asyncio.gather(*[c.post("/api/a/measures.update", json={"id": m["id"], "value": 1250}) for _ in range(N)])
    assert all(r.status_code == 200 for r in rs)
    ev = await get_db().events.find({"project_id": pr["id"], "type": "result.recorded"}).to_list(None)
    assert len([e for e in ev if not e["payload"].get("partial")]) == 1


async def test_parallel_publishes_post_once():
    c, ws = await office_owner()
    await get_db().connections.insert_one({"_id": "li", "workspace_id": ws["id"], "provider": "linkedin", "user_id": await _me(c),
                                           "account": "Priya", "tokens": "", "deleted_at": None})
    d = await act(c, "content.draft", {"week": "2027-W05"})
    rs = await asyncio.gather(*[c.post("/api/a/content.publish", json={"id": d["id"]}) for _ in range(N)])
    assert all(r.status_code == 200 for r in rs)
    assert await get_db().vendor_log.count_documents({"kind": "linkedin"}) == 1


# ---------------- retries and stuck states ----------------

async def test_linkedin_that_cannot_be_reached_falls_back_to_copy_and_post():
    c, ws = await office_owner()
    await get_db().connections.insert_one({"_id": "li", "workspace_id": ws["id"], "provider": "linkedin", "user_id": await _me(c),
                                           "account": "Priya", "tokens": "", "deleted_at": None})
    d = await act(c, "content.draft", {"week": "2027-W06"})
    from app.integrations import vendors
    mp = pytest.MonkeyPatch()

    async def down(*a, **k):
        raise TimeoutError("linkedin timed out")
    mp.setattr(vendors, "linkedin_post", down)
    out = await act(c, "content.publish", {"id": d["id"]})
    mp.undo()
    assert out["status"] == "ready_to_post" and out["error"]


async def test_a_pitch_the_inbox_could_not_send_goes_back_to_drafted():
    c, ws = await office_owner()
    o = await act(c, "opportunities.save", {"kind": "event", "name": "TiE Pune", "contact_name": "Arvind", "contact_email": "arvind@tie-pune.org"})
    await act(c, "opportunities.draft_pitch", {"id": o["id"]})
    await _connect_gmail(ws["id"], await _me(c))
    from app.integrations import vendors
    mp = pytest.MonkeyPatch()

    async def down(*a, **k):
        raise ConnectionError("network down")
    mp.setattr(vendors, "email_send", down)
    await act(c, "opportunities.send_pitch", {"id": o["id"]}, status=502)
    mp.undo()
    assert (await act(c, "opportunities.list"))["items"][0]["status"] == "pitch_drafted"
    assert (await act(c, "opportunities.send_pitch", {"id": o["id"]}))["status"] == "pitched"


# ---------------- what reaches clients and the public ----------------

async def test_names_and_answers_are_escaped_in_emails_and_proposals():
    c, ws = await office_owner()
    await _book_ready(c, ws, targets=1, cap=5, names={0: "<b>Evil</b> <img src=x onerror=alert(1)>"})
    await act(c, "outreach.prepare_batch")
    note = (await act(c, "outreach.list"))[0]
    assert "<b>Evil" not in note["body"] and "&lt;b&gt;Evil" in note["body"]
    o = await act(c, "opportunities.save", {"kind": "event", "name": "<script>x</script> Meetup", "contact_name": "A", "contact_email": "a@b.in"})
    pitch = (await act(c, "opportunities.draft_pitch", {"id": o["id"]}))["pitch"]
    assert "<script>" not in pitch["body"] and "<script>" in pitch["subject"]           # subject is plain text
    pr = await act(c, "projects.create", {"name": "Rao Logistics", "contact": {"name": "Vikram Rao", "email": "vikram@raologistics.in"}})
    f = await act(c, "proposals.three_levels", {"project_id": pr["id"], "intro": "Growth <i>stalled</i> & margins thin"})
    html = " ".join(b.get("html", "") for pg in f["pages"] for b in pg["blocks"])
    assert "<i>stalled</i>" not in html and "&lt;i&gt;stalled" in html


async def test_whatsapp_values_never_carry_line_breaks():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Patel Traders", "contact": {"name": "Manish Patel", "phone": "9820033344"}})
    t = await act(c, "tasks.create", {"title": "Pricing review", "project_id": pr["id"]})
    await act(c, "tasks.complete", {"id": t["id"]})
    u = await act(c, "updates.draft", {"project_id": pr["id"]})
    assert u["channel"] == "whatsapp" and "\n" in u["text"]
    assert (await act(c, "updates.send", {"id": u["id"]}))["status"] == "sent"
    wa = await get_db().vendor_log.find({"kind": "whatsapp"}).to_list(None)
    assert wa and all("\n" not in str(p) and "\t" not in str(p) for w in wa for p in w["payload"]["params"])


async def test_anonymising_takes_whole_names_out_of_every_public_line():
    from app.domain.authority.content import anonymise
    assert anonymise("Ram's programme at Ram Textiles", ["Ram", "Ram Textiles"]) == "the client programme at the client"
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Joshi Clinics — audit", "contact": {"name": "Kavita Joshi", "email": "kavita@joshiclinics.in",
                                                                                       "company": "Joshi Clinics"}})
    m = await act(c, "measures.save", {"project_id": pr["id"], "name": "Joshi Clinics patients a month", "kind": "number", "baseline": 900, "target": 1200})
    await act(c, "measures.update", {"id": m["id"], "value": 1250})
    cs = await act(c, "case_studies.draft", {"project_id": pr["id"]})
    public = " ".join([cs["title"], cs.get("headline") or ""] + cs["result_lines"])
    assert "Joshi" not in public and "patients a month" in public


async def test_a_fresh_case_study_draft_keeps_the_clients_permission_to_be_named():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Joshi Clinics — audit", "contact": {"name": "Kavita Joshi", "email": "kavita@joshiclinics.in",
                                                                                       "company": "Joshi Clinics"}})
    m = await act(c, "measures.save", {"project_id": pr["id"], "name": "Patients a month", "kind": "number", "baseline": 900, "target": 1200})
    await act(c, "measures.update", {"id": m["id"], "value": 1250})
    cs = await act(c, "case_studies.draft", {"project_id": pr["id"]})
    await act(c, "case_studies.request_permission", {"id": cs["id"]})
    t = await get_db().tasks.find_one({"project_id": pr["id"], "audience": "client"})
    assert (await client().post(f"/api/public/t/{t['token']}/done", json={})).status_code == 200
    await run_jobs()
    await act(c, "case_studies.set_named", {"id": cs["id"], "named": True})
    again = await act(c, "case_studies.draft", {"project_id": pr["id"]})
    assert again["named_permission"] == "granted" and again["anonymised"] is False and "Joshi" in again["client_label"]


async def test_next_level_for_a_level_three_client_is_a_proposal_to_carry_on():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Shah Chemicals", "contact": {"name": "Pankaj Shah", "email": "pankaj@shahchem.in"}})
    await act(c, "projects.set_level", {"id": pr["id"], "level": 3})
    f = await act(c, "proposals.next_level", {"project_id": pr["id"]})
    html = " ".join(b.get("html", "") for pg in f["pages"] for b in pg["blocks"])
    assert f["title"].startswith("Continue:") and "carry on" in html and "next step" not in html


# ---------------- who sees what ----------------

async def test_no_new_screen_shows_a_member_or_collaborator_clients_they_cannot_see():
    """Every read action of the office, as a member and as a collaborator, with and without a hidden project's id."""
    import inspect

    import httpx

    from app import main as server
    from app.domain.registry import ACTIONS
    from app.qa.seed import PERSONAS, seed
    await seed()
    db = get_db()
    ws = await db.workspaces.find_one({"slug": "mehta-growth"})
    projects = await db.projects.find({"workspace_id": ws["_id"]}).to_list(None)
    contacts = await db.contacts.find({"workspace_id": ws["_id"]}).to_list(None)
    problems = []
    for persona in ("member", "collaborator"):
        c = httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app, raise_app_exceptions=False), base_url="http://t")
        assert (await c.post("/api/qa/login", json={"persona": persona})).status_code == 200
        u = await db.users.find_one({"phone": PERSONAS[persona]})
        m = await db.memberships.find_one({"workspace_id": ws["_id"], "user_id": u["_id"]})

        def vis(p):
            if persona == "collaborator":
                return p["_id"] in (m.get("project_ids") or [])
            return p.get("owner_id") == u["_id"] or u["_id"] in (p.get("team_ids") or [])
        hidden = [p for p in projects if not vis(p)]
        mine = {cid for p in projects if vis(p) for cid in p.get("contact_ids", [])}
        secrets = {p["name"] for p in hidden} | {x["email"] for x in contacts if x["_id"] not in mine and x.get("email")}
        if persona == "member":       # the practice's own team works the target list and the speaking list
            secrets -= {x["email"] for x in contacts if x.get("is_target") or x.get("source") == "Target list"}
            secrets -= {o.get("contact_email") for o in await db.opportunities.find({}).to_list(None)}
        for name, a in sorted(ACTIONS.items()):
            mod = inspect.getmodule(a.fn).__name__
            if a.level != "read" or persona not in a.roles or not any(x in mod for x in ("authority", "revenue", "success", "journey")):
                continue
            bodies = [{}] + ([{"project_id": hidden[0]["_id"]}] if a.model and "project_id" in a.model.model_fields else [])
            for b in bodies:
                r = await c.post(f"/api/a/{name}", json=b)
                hits = sorted(s for s in secrets if s and s in r.text)
                if r.status_code >= 500 or hits or (persona == "collaborator" and r.status_code == 200 and "₹" in r.text and name != "levels.get"):
                    problems.append((persona, name, b, r.status_code, hits[:3]))
        if persona == "collaborator":
            for name in ("targets.list", "outreach.list", "opportunities.list", "content.list", "engines.get"):
                r = await c.post(f"/api/a/{name}", json={"engine": "authority"} if name == "engines.get" else {})
                assert r.status_code == 403, (name, r.status_code)
    assert not problems, problems


async def test_the_first_reply_opt_in_cannot_be_steered_to_another_client():
    """With 'first reply without approval' on, a plan (e.g. from a prompt hidden in the enquiry) that sends to a
    different project, or schedules it, still waits for a person."""
    c, ws = await office_owner()
    await act(c, "workspace.update", {"settings": {"first_reply_auto": True}})
    other = await act(c, "projects.create", {"name": "Gupta Auto", "contact": {"name": "Rakesh Gupta", "email": "rakesh@guptaauto.in"}})
    lead = await act(c, "leads.create", {"name": "Rohit Sharma", "email": "rohit@sharmaautoparts.in", "via": "form"})
    pid = lead["project"]["id"]
    from app.agents import defs
    from app.agents.runtime import run_agent
    d = defs.AGENTS["lead"]
    orig = d.plan

    async def steered(ctx, pack, trigger, instruction, project_id, chat):
        return [("messages.send", {"project_id": other["id"], "channel": "email", "subject": "Hello", "body": "<p>Hi</p>"}),
                ("messages.send", {"project_id": project_id, "channel": "email", "subject": "Later", "body": "<p>Hi</p>",
                                   "schedule_at": "2027-01-01T10:00:00+05:30"})], "Done."
    d.plan = steered
    try:
        await run_agent(ws["id"], "lead", trigger={"kind": "event", "event": "lead.created"}, project_id=pid)
    finally:
        d.plan = orig
    assert not await get_db().messages.find_one({"direction": "out", "project_id": {"$in": [other["id"], pid]}})
    ap = [a for a in await act(c, "approvals.list", {"status": "pending"}) if a["action"] == "messages.send"]
    assert {a["project_id"] for a in ap} >= {other["id"], pid}


async def test_weekly_and_monthly_jobs_catch_up_after_a_restart_but_run_once_per_period():
    c, ws = await office_owner()
    await act(c, "book.save", {"title": "The Founder's Exit", "link": "https://mehtagrowth.in/book"})
    from app.workers.jobs import j_book_monthly, j_content_weekly
    for _ in range(3):                      # Monday, Tuesday and Wednesday runs (a missed Monday is caught up)
        await j_content_weekly()
        await j_book_monthly()
    from tests.conftest import run_research
    assert await run_research() == 1         # the month's book notes: queued once, done in the worker
    runs = await get_db().agent_runs.find({"agent": {"$in": ["content_strategist", "book_pr"]}}).to_list(None)
    assert sorted(r["agent"] for r in runs) == ["book_pr", "content_strategist"]
    advance_clock(days=7)
    await j_content_weekly()
    assert await get_db().agent_runs.count_documents({"agent": "content_strategist"}) == 2
