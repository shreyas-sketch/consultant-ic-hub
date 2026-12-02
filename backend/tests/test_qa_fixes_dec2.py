"""Fixes from the 2 Dec 2026 QA of PRs #9-#11: who sees what, crashes on malformed input,
the client's payment-plan choice, and case studies on the public proof page."""
import re

import httpx

from conftest import act, client, run_jobs
from app import main as server
from app.db import get_db
from test_consultants_office import office_owner
from test_qa_worst_cases import payment_request

RUPEES = re.compile(r"₹\s?\d")


async def as_persona(persona):
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://t")
    assert (await c.post("/api/qa/login", json={"persona": persona})).status_code == 200
    return c


async def seeded():
    from app.qa.seed import PERSONAS, seed
    await seed()
    db = get_db()
    ws = await db.workspaces.find_one({"slug": "mehta-growth"})
    return db, ws, PERSONAS


# ---------------- the Employees screen ----------------

async def test_employees_screen_shows_only_runs_about_clients_you_can_see():
    db, ws, PERSONAS = await seeded()
    projects = await db.projects.find({"workspace_id": ws["_id"]}).to_list(None)
    for persona in ("member", "collaborator"):
        c = await as_persona(persona)
        u = await db.users.find_one({"phone": PERSONAS[persona]})
        m = await db.memberships.find_one({"workspace_id": ws["_id"], "user_id": u["_id"]})
        if persona == "collaborator":
            mine = set(m.get("project_ids") or [])
        else:
            mine = {p["_id"] for p in projects if p.get("owner_id") == u["_id"] or u["_id"] in (p.get("team_ids") or [])}
        hidden = [p["name"] for p in projects if p["_id"] not in mine and len(p["name"]) > 6]
        out = await act(c, "agents.list")
        runs = [r for a in out["agents"] for r in a["runs"]]
        text = str(out)
        assert not [n for n in hidden if n in text], persona
        assert "Money due this week" not in text, persona          # the daily brief is practice-wide
        for r in runs:
            assert (await db.agent_runs.find_one({"_id": r["id"]})).get("project_id") in mine, persona
    owner = await as_persona("owner")
    assert "Money due this week" in str(await act(owner, "agents.list"))   # the owner still sees everything


# ---------------- amounts written into text ----------------

async def test_collaborators_see_no_amounts_in_text_but_the_owner_does():
    db, ws, _ = await seeded()
    owner, collab = await as_persona("owner"), await as_persona("collaborator")
    for name in ("approvals.list", "home.get", "dashboard.get", "agents.list", "alerts.list", "notifications.list"):
        r = await collab.post(f"/api/a/{name}", json={})
        assert r.status_code in (200, 403), (name, r.text[:200])
        if r.status_code == 200:
            assert not RUPEES.search(r.text), (name, RUPEES.search(r.text) and r.text[max(0, RUPEES.search(r.text).start() - 80):][:160])
    assert RUPEES.search(str(await act(owner, "approvals.list")))


async def test_a_masked_draft_can_be_approved_as_it_is_but_not_edited():
    db, ws, _ = await seeded()
    collab = await as_persona("collaborator")
    items = await act(collab, "approvals.list")
    money = [a for a in items if "₹ —" in str(a.get("preview"))]
    assert money, "the seed has a payment reminder on the collaborator's project"
    a = money[0]
    r = await collab.post("/api/a/approvals.approve", json={"id": a["id"], "edits": {"subject": a["preview"].get("subject") or "x"}})
    assert r.status_code == 403 and "hidden for your role" in r.json()["error"]["message"]
    raw = await db.approvals.find_one({"_id": a["id"]})
    assert raw["status"] == "pending"
    r = await collab.post("/api/a/approvals.approve", json={"id": a["id"]})
    assert r.status_code == 200, r.text
    sent = (await db.approvals.find_one({"_id": a["id"]}))["args"]
    assert "₹ —" not in str(sent)                                  # what went out is the real draft


async def test_the_setup_answers_are_for_owners_and_admins():
    await seeded()
    for persona in ("member", "collaborator", "manager"):
        r = await (await as_persona(persona)).post("/api/a/onboarding.questions", json={})
        assert r.status_code == 403, persona
    assert (await (await as_persona("owner")).post("/api/a/onboarding.questions", json={})).status_code == 200


# ---------------- malformed input is a 400, never a crash ----------------

async def test_malformed_lists_and_numbers_are_clean_errors():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Rao Logistics", "contact": {"name": "Vikram Rao", "email": "vikram@rao.in"}})
    pid = pr["id"]
    await act(c, "notes.add", {"project_id": pid, "text": "Vikram says sales depend on him and the team can't close without him."})
    await act(c, "plans.draft", {"project_id": pid})
    bad = [
        ("findings.save", {"project_id": pid, "items": ["a"]}),
        ("findings.save", {"project_id": pid, "items": [{"problem": "x", "evidence": "y", "source": "nope", "level": "abc"}]}),
        ("plans.save", {"project_id": pid, "phases": ["a"]}),
        ("plans.save", {"project_id": pid, "phases": [{"name": "Diagnose", "milestones": ["x"]}]}),
        ("recurring.create", {"project_id": pid, "lines": ["a"], "day_of_month": 5}),
        ("recurring.create", {"project_id": pid, "lines": [{"name": "Retainer", "qty": "abc", "price_paise": 100}], "day_of_month": 5}),
        ("invoices.create", {"project_id": pid, "lines": [{"name": 5, "qty": 1, "price_paise": 100}]}),
        ("proposals.three_levels", {"project_id": pid, "weeks": 10 ** 18}),
        ("proposals.three_levels", {"project_id": pid, "weeks": -3}),
    ]
    for name, body in bad:
        r = await c.post(f"/api/a/{name}", json=body)
        assert r.status_code == 400, (name, body, r.status_code, r.text[:200])
    # the well-formed versions still work
    await act(c, "plans.save", {"project_id": pid, "phases": [{"name": "Diagnose", "milestones": [{"title": "Interviews", "due": "2026-12-20"}]}]})
    await act(c, "recurring.create", {"project_id": pid, "lines": [{"name": "Retainer", "qty": 1, "price_paise": 5000000}], "day_of_month": 5})


# ---------------- the client's payment-plan choice ----------------

async def test_payment_plan_choice_refuses_junk_and_cancelled_invoices():
    from test_qa_worst_cases import signed_file
    from test_core_loop import blk, setup_owner
    c, ws = await setup_owner()
    pr, f, pub, svc, items = await signed_file(c, ws)
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, ib = blk(v, "invoice")
    inv_id = ib["invoice"]["id"]
    await get_db().invoices.update_one({"_id": inv_id}, {"$set": {"client_choice": {"allowed": True, "months": 3}}})
    r = await pub.post(f"/api/public/f/{f['token']}/plan", json={"invoice_id": inv_id, "plan": "split", "months": "abc"})
    assert r.status_code == 400
    # Choosing how to pay after signing is the normal order on the client's page (pay comes after sign).
    r = await pub.post(f"/api/public/f/{f['token']}/plan", json={"invoice_id": inv_id, "plan": "split", "months": 3})
    assert r.status_code == 200
    await get_db().invoices.update_one({"_id": inv_id}, {"$set": {"status": "void"}})
    r = await pub.post(f"/api/public/f/{f['token']}/plan", json={"invoice_id": inv_id, "plan": "full"})
    assert r.status_code == 409


# ---------------- case studies on the public proof page ----------------

async def _case_study(c):
    pr = await act(c, "projects.create", {"name": "Joshi Clinics — audit", "contact": {"name": "Kavita Joshi", "email": "kavita@joshiclinics.in",
                                                                                       "company": "Joshi Clinics"}})
    m = await act(c, "measures.save", {"project_id": pr["id"], "name": "Patients a month", "kind": "number", "baseline": 900, "target": 1200})
    await act(c, "measures.update", {"id": m["id"], "value": 1250})
    return pr, await act(c, "case_studies.draft", {"project_id": pr["id"]})


async def test_an_anonymous_case_study_that_names_the_client_is_not_published():
    c, ws = await office_owner()
    pr, cs = await _case_study(c)
    for field, value in (("client_label", "Joshi Clinics, Pune"), ("quote_by", "Kavita, founder"), ("what_we_did", "We rebuilt joshi clinics' front desk")):
        await act(c, "case_studies.update", {"id": cs["id"], field: value})
        r = await c.post("/api/a/case_studies.publish", json={"id": cs["id"]})
        assert r.status_code == 400 and r.json()["error"]["code"] == "names_client", (field, r.text)
        await act(c, "case_studies.update", {"id": cs["id"], field: "A clinic group" if field == "client_label" else "The founder" if field == "quote_by" else "We rebuilt the front desk"})
    await act(c, "case_studies.publish", {"id": cs["id"]})
    page = (await client().get(f"/api/public/{ws['slug']}/proof")).json()
    assert len(page["case_studies"]) == 1 and "Joshi" not in str(page) and "Kavita" not in str(page)


async def test_editing_a_published_case_study_takes_it_off_the_page_until_published_again():
    c, ws = await office_owner()
    pr, cs = await _case_study(c)
    await act(c, "case_studies.publish", {"id": cs["id"]})
    out = await act(c, "case_studies.update", {"id": cs["id"], "client_label": "Kavita Joshi"})
    assert out["status"] == "draft"
    page = (await client().get(f"/api/public/{ws['slug']}/proof")).json()
    assert page["case_studies"] == []                               # the edit never reached the public page
    r = await c.post("/api/a/case_studies.publish", json={"id": cs["id"]})
    assert r.status_code == 400 and r.json()["error"]["code"] == "names_client"
    await run_jobs()


async def test_a_collaborator_gets_the_look_of_the_practice_not_its_payment_details_or_prices():
    await seeded()
    w = await act(await as_persona("collaborator"), "workspace.get")
    for k in ("invoice", "setup", "book", "connections", "domains", "ai_budget"):
        assert k not in w, k
    assert w["theme"] and w["stages"] and all(set(lv) <= {"n", "name"} for lv in w["levels"])
    assert not RUPEES.search(str(w["levels"]))
    owner = await act(await as_persona("owner"), "workspace.get")
    assert owner["invoice"]["upi_id"] and owner["setup"] and "ai_budget" in owner


# ---------------- monthly caps under parallel sends ----------------

async def test_monthly_caps_hold_when_sends_happen_at_the_same_moment():
    import asyncio
    from app.core import limits
    got = await asyncio.gather(*[limits.take("ws-cap", "whatsapp_alerts", 3) for _ in range(8)])
    assert sum(got) == 3
    assert (await limits.usage("ws-cap"))["whatsapp_alerts"] == 3
    assert await limits.take("ws-cap", "other", None, 5) and (await limits.usage("ws-cap"))["other"] == 5   # no cap: just counts


async def test_whatsapp_alerts_stop_at_the_cap_and_a_failed_send_gives_its_place_back(monkeypatch):
    from app.core import limits
    from app.core.context import system_ctx
    from app.domain.journey.alerts import raise_alert
    from app.integrations import vendors
    c, ws = await office_owner()
    await get_db().account_overrides.insert_one({"_id": "cap-alerts", "workspace_id": ws["id"], "key": "whatsapp_alerts_per_month",
                                                 "value": 2, "ends_at": None})
    limits.bust_cache()
    ctx = system_ctx(ws["id"])
    calls = {"n": 0}
    real = vendors.whatsapp_send

    async def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise vendors.AppError("vendor_failed", "AiSensy said no", 502)
        return await real(*a, **k)
    monkeypatch.setattr(vendors, "whatsapp_send", flaky)
    out = [await raise_alert(ctx, f"k{i}", "promise_due", f"Alert {i}") for i in range(4)]
    assert [a["whatsapp"] for a in out] == ["failed: AiSensy said no", "sent", "sent", "over_cap"]
    assert (await limits.usage(ws["id"]))["whatsapp_alerts"] == 2


async def test_bringing_back_a_lost_lead_twice_at_once_sends_one_message():
    import asyncio
    from datetime import timedelta
    from app.core.util import now
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Old Lead", "contact": {"name": "Rakesh Gupta", "email": "rakesh@gupta.in"}})
    await get_db().projects.update_one({"_id": pr["id"]}, {"$set": {"archived": True, "archived_reason": "No budget",
                                                                     "archived_at": now() - timedelta(days=90)}})
    before = await get_db().vendor_log.count_documents({"kind": "email"})
    body = {"project_id": pr["id"], "channel": "email", "subject": "Checking in", "body": "<p>Still on your list?</p>"}
    rs = await asyncio.gather(*[c.post("/api/a/leads.revive", json=body) for _ in range(6)])
    assert all(r.status_code == 200 for r in rs), [r.text for r in rs]
    await run_jobs()
    assert await get_db().vendor_log.count_documents({"kind": "email"}) - before == 1
    assert sum(1 for r in rs if r.json().get("already")) == 5


async def test_deleting_something_that_isnt_there_says_so_but_a_second_click_is_fine():
    c, ws = await office_owner()
    for name in ("automations.delete", "expenses.delete", "lead_forms.delete", "templates.delete", "task_templates.delete",
                 "views.delete", "services.restore", "connections.disconnect", "mcp.revoke_token"):
        r = await c.post(f"/api/a/{name}", json={"id": "does-not-exist"})
        assert r.status_code == 404, (name, r.status_code, r.text[:120])
    r = await c.post("/api/a/connections.update", json={"id": "does-not-exist", "lead_finder": True})
    assert r.status_code == 404
    tpl = (await act(c, "templates.list"))[0]
    await act(c, "templates.delete", {"id": tpl["id"]})
    await act(c, "templates.delete", {"id": tpl["id"]})      # double click: still fine
