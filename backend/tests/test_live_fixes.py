"""Regression tests for issues found testing the live site as a user (21 Nov 2026)."""
import json
from datetime import timedelta

from app.core.context import Ctx
from app.core.util import IST, AppError, now
from app.db import get_db
from tests.conftest import act, client
from tests.test_core_loop import setup_owner


def _failing_whatsapp(monkeypatch, templates=None):
    """AiSensy refuses these templates (as a missing campaign does in production)."""
    from app.integrations import vendors
    real = vendors.whatsapp_send

    async def send(ws_id, to, template=None, params=None, text=None, buttons=None):
        if templates is None or template in templates:
            raise AppError("vendor_failed", f"WhatsApp didn't send '{template}'.", 502)
        return await real(ws_id, to, template=template, params=params, text=text, buttons=buttons)
    monkeypatch.setattr(vendors, "whatsapp_send", send)


async def _project(c, name="QA", phone="9833000111", email=None):
    contact = {"name": "Ravi Shah", "phone": phone}
    if email:
        contact["email"] = email
    return await act(c, "projects.create", {"name": name, "contact": contact})


async def _invoice(c, pr, paise=1000000):
    return await act(c, "invoices.create", {"project_id": pr["id"], "lines": [{"name": "Work", "qty": 1, "price_paise": paise}]})


# ---------------- WhatsApp failures are reported, hidden from the client, and retryable ----------------

async def test_a_failed_whatsapp_send_is_reported_to_the_screen_and_kept_from_the_client(monkeypatch):
    c, ws = await setup_owner()
    pr = await _project(c)
    inv = await _invoice(c, pr)
    _failing_whatsapp(monkeypatch, {"payment_reminder"})
    r = await c.post("/api/a/invoices.send", json={"id": inv["id"], "channel": "whatsapp"})
    assert r.status_code == 200
    failures = json.loads(r.headers["x-send-failures"])
    assert failures[0]["channel"] == "whatsapp" and "payment_reminder" in failures[0]["error"]
    act_rows = await get_db().activity.find({"project_id": pr["id"], "kind": "message"}).to_list(None)
    assert act_rows and all(not a["client_visible"] for a in act_rows if "failed" in a["text"])
    msg = (await act(c, "threads.get", {"project_id": pr["id"]}))["messages"][-1]
    assert msg["status"] == "failed"

    monkeypatch.undo()   # the campaign now exists
    again = await act(c, "messages.retry", {"id": msg["id"]})
    assert again["status"] in ("sent", "delivered")
    await act(c, "messages.retry", {"id": msg["id"]}, status=400)   # only failed messages can be retried


async def test_a_successful_action_has_no_failure_header():
    c, ws = await setup_owner()
    r = await c.post("/api/a/workspace.get", json={})
    assert "x-send-failures" not in r.headers


async def test_whatsapp_status_lists_each_campaign_and_its_last_failure(monkeypatch):
    c, ws = await setup_owner()
    pr = await _project(c)
    _failing_whatsapp(monkeypatch, {"general_update"})
    await act(c, "messages.send", {"project_id": pr["id"], "channel": "whatsapp", "wa_template": "general_update", "wa_params": ["Ravi", "hi"]})
    st = await act(c, "whatsapp.status")
    row = next(t for t in st["templates"] if t["template"] == "general_update")
    assert row["campaign"] == "general_update" and row["last_status"] == "failed" and row["last_error"]


async def test_approving_a_send_that_fails_says_so(monkeypatch):
    c, ws = await setup_owner()
    pr = await _project(c)
    from app.core.context import system_ctx
    from app.domain.workspace.approvals import create_approval
    ctx = system_ctx(ws["id"], actor="agent:lead", via="agent")
    a = await create_approval(ctx, "messages.send", {"project_id": pr["id"], "channel": "whatsapp", "wa_template": "general_update",
                                                     "wa_params": ["Ravi", "hello"]}, {"subject": "general_update"}, "test", project_id=pr["id"])
    _failing_whatsapp(monkeypatch)
    r = await act(c, "approvals.approve", {"id": a["_id"]})
    assert r["delivered"] is False
    row = await get_db().approvals.find_one({"_id": a["_id"]})
    assert row["status"] == "approved" and row["delivered"] is False


async def test_an_approval_whose_action_errors_is_failed_retryable_and_ends_its_automation_run():
    c, ws = await setup_owner()
    pr = await _project(c, phone=None, email="ravi@x.in")
    from app.core.context import system_ctx
    from app.domain.workspace.approvals import create_approval
    run_id = "run-1"
    await get_db().automation_runs.insert_one({"_id": run_id, "workspace_id": ws["id"], "status": "waiting_approval", "path": [0],
                                               "snapshot": {"steps": [{"id": "s1", "type": "action", "action": "send_whatsapp"}]}, "log": []})
    ctx = system_ctx(ws["id"], actor="automation:x", via="automation")
    # WhatsApp to a client with no mobile number: the action itself raises.
    a = await create_approval(ctx, "messages.send", {"project_id": pr["id"], "channel": "whatsapp", "body": "hi"}, {"subject": "x"}, "t",
                              project_id=pr["id"], source="automation", run_id=run_id)
    await act(c, "approvals.approve", {"id": a["_id"]}, status=400)
    assert (await get_db().approvals.find_one({"_id": a["_id"]}))["status"] == "failed"
    assert (await act(c, "approvals.list", {"status": "failed"}))[0]["id"] == a["_id"]
    run = await get_db().automation_runs.find_one({"_id": run_id})
    assert run["status"] == "failed" and run["log"][-1]["status"] == "failed"
    await act(c, "approvals.skip", {"id": a["_id"]})   # a failed item can still be cleared


# ---------------- automation builder ----------------

async def test_create_from_spec_returns_a_short_result_and_bad_triggers_list_the_valid_ones():
    c, ws = await setup_owner()
    spec = {"name": "After a call", "trigger": {"type": "session.ended"},
            "steps": [{"type": "wait", "wait": {"kind": "time", "minutes": 1440}},
                      {"type": "action", "action": "create_task", "title": "Send the call summary", "due_minutes": 60}]}
    from app.core.context import system_ctx
    from app.domain.registry import call
    ctx = system_ctx(ws["id"], actor="agent:automation_builder", via="agent")
    r = await call(ctx, "automations.create_from_spec", {"spec": spec})
    assert set(r) == {"id", "name", "active", "trigger", "steps"} and r["active"] is False
    assert len(json.dumps(r)) < 600   # agent tool results are cut at 600 characters
    try:
        await call(ctx, "automations.create_from_spec", {"spec": dict(spec, trigger={"kind": "by_hand"})})
        raise AssertionError("should refuse")
    except AppError as e:
        assert "session.ended" in e.message


def test_builder_prompt_lists_triggers_and_says_the_run_trigger_is_not_the_automations():
    from app.agents.defs import AGENTS
    p = AGENTS["automation_builder"].prompt
    assert "session.ended" in p and "create_task" in p and "limit_minutes" in p and "never the automation's trigger" in p


# ---------------- sessions and archiving ----------------

async def _booked(c, ws):
    st = next(t for t in await act(c, "session_types.list") if t["key"] == "discovery")
    pub = client()
    day = now().astimezone(IST).replace(hour=0, minute=0) + timedelta(days=2)
    slot = (await pub.get(f"/api/public/{ws['slug']}/book/{st['slug']}/slots", params={"date_from": day.isoformat()})).json()[0]
    r = await pub.post(f"/api/public/{ws['slug']}/book/{st['slug']}", json={"contact": {"name": "Anita", "phone": "9833022233"}, "start": slot})
    assert r.status_code == 200, r.text
    return st, slot, r.json()


async def test_booking_page_only_promises_confirmations_that_went(monkeypatch):
    c, ws = await setup_owner()
    _failing_whatsapp(monkeypatch, {"booking_confirmed"})
    st, slot, res = await _booked(c, ws)
    assert res["session"]["confirmations"] == []
    note = await get_db().notifications.find_one({"kind": "alert"})
    assert note and "failed" in note["body"]


async def test_archiving_cancels_upcoming_sessions_and_clears_waiting_approvals():
    c, ws = await setup_owner()
    st, slot, _ = await _booked(c, ws)
    pr = (await act(c, "projects.search", {}))["items"][0]
    from app.core.context import system_ctx
    from app.domain.workspace.approvals import create_approval
    a = await create_approval(system_ctx(ws["id"], actor="agent:lead", via="agent"), "messages.send",
                              {"project_id": pr["id"], "channel": "whatsapp", "body": "hi"}, {"subject": "x"}, "t", project_id=pr["id"])
    await act(c, "projects.archive", {"id": pr["id"], "reason": "Not a fit"})
    sess = await get_db().sessions.find_one({"project_id": pr["id"]})
    assert sess["status"] == "cancelled"
    assert (await get_db().approvals.find_one({"_id": a["_id"]}))["status"] == "expired"
    slots = (await client().get(f"/api/public/{ws['slug']}/book/{st['slug']}/slots", params={"date_from": slot})).json()
    assert slot in slots   # the slot is free again


async def test_consultant_can_reschedule_and_mark_sessions():
    c, ws = await setup_owner()
    st, slot, _ = await _booked(c, ws)
    pr = (await act(c, "projects.search", {}))["items"][0]
    s = (await act(c, "projects.get", {"id": pr["id"]}))["sessions"][0]
    later = await act(c, "availability.find_slots", {"session_type_id": st["id"], "date_from": (now() + timedelta(days=3)).isoformat()})
    new = await act(c, "sessions.reschedule", {"id": s["id"], "start": later[0]["start"]})
    assert new["status"] == "booked"
    await act(c, "sessions.mark", {"id": new["id"], "status": "no_show"})
    assert (await get_db().sessions.find_one({"_id": s["id"]}))["status"] == "cancelled"


def test_session_actions_are_for_staff_only():
    from app.domain.registry import ACTIONS
    for n in ("sessions.cancel", "sessions.reschedule", "sessions.mark"):
        assert "collaborator" not in ACTIONS[n].roles


# ---------------- daily brief ----------------

async def test_daily_brief_spends_nothing_and_counts_only_confirmed_payments():
    c, ws = await setup_owner()
    pr = await _project(c, email="ravi@x.in")
    inv = await _invoice(c, pr)
    await act(c, "invoices.send", {"id": inv["id"]})
    full = await act(c, "invoices.get", {"id": inv["id"]})
    pub = client()
    r = await pub.post(f"/api/public/i/{full['token']}/claim", json={"item_id": full["schedule"][0]["id"], "method": "upi", "reference": "X1"})
    assert r.status_code == 200, r.text
    from app.agents.runtime import run_agent
    run = await run_agent(ws["id"], "daily_brief", trigger={"kind": "test"})
    assert run["cost_paise"] == 0
    b = await get_db().daily_briefs.find_one({"workspace_id": ws["id"]}, sort=[("created_at", -1)])
    assert not any("payment" in x and "confirmed" in x for x in b["changes"])   # a claim isn't a confirmed payment
    assert "Confirm 1 payment clients say" in " ".join(i["text"] for i in b["items"])
    await act(c, "payments.confirm", {"invoice_id": inv["id"], "item_id": full["schedule"][0]["id"]})
    # The test clock is pinned, so both briefs share a created_at and "newest" would be a coin toss: drop the first.
    await get_db().daily_briefs.delete_many({"workspace_id": ws["id"]})
    await run_agent(ws["id"], "daily_brief", trigger={"kind": "test"})
    b = await get_db().daily_briefs.find_one({"workspace_id": ws["id"]}, sort=[("created_at", -1)])
    assert "1 payment confirmed" in b["changes"]


# ---------------- contacts, dates, money ----------------

async def test_a_new_name_with_a_known_number_is_kept_and_flagged():
    c, ws = await setup_owner()
    await _project(c, phone="9833000111")
    r = await act(c, "leads.create", {"name": "Someone Else", "phone": "9833000111", "via": "manual"})
    assert r["matched_existing"] == "Ravi Shah"
    contact = await get_db().contacts.find_one({"_id": r["contact"]["id"]})
    assert contact["name"] == "Ravi Shah" and "Someone Else" in contact["other_names"]
    acts = await get_db().activity.find({"project_id": r["project"]["id"]}).to_list(None)
    assert any("Someone Else" in a["text"] for a in acts)


async def test_a_date_only_due_date_means_6pm_india_not_midnight_utc():
    c, ws = await setup_owner()
    t = await act(c, "tasks.create", {"title": "Call", "due_at": "2026-11-24"})
    assert t["due_at"].startswith("2026-11-24T12:30:00")


async def test_credit_notes_cannot_add_up_to_more_than_the_invoice():
    c, ws = await setup_owner()
    pr = await _project(c, email="ravi@x.in")
    inv = await _invoice(c, pr, 1000000)
    await act(c, "invoices.credit_note", {"id": inv["id"], "amount_paise": 100, "reason": "x"}, status=400)   # draft
    await act(c, "invoices.send", {"id": inv["id"]})
    await act(c, "invoices.credit_note", {"id": inv["id"], "amount_paise": 600000, "reason": "part"})
    await act(c, "invoices.credit_note", {"id": inv["id"], "amount_paise": 600000, "reason": "again"}, status=400)
    await act(c, "invoices.credit_note", {"id": inv["id"], "amount_paise": 400000, "reason": "rest"})


async def test_a_double_clicked_refund_is_recorded_once():
    c, ws = await setup_owner()
    pr = await _project(c, email="ravi@x.in")
    inv = await _invoice(c, pr)
    await act(c, "invoices.send", {"id": inv["id"]})
    full = await act(c, "invoices.get", {"id": inv["id"]})
    await act(c, "payments.confirm", {"invoice_id": inv["id"], "item_id": full["schedule"][0]["id"]})
    for _ in range(2):
        await act(c, "payments.refund", {"invoice_id": inv["id"], "amount_paise": 1000, "request_key": "k1"})
    assert await get_db().ledger.count_documents({"invoice_id": inv["id"], "type": "refund"}) == 1


async def test_project_value_is_at_least_what_was_invoiced():
    c, ws = await setup_owner()
    pr = await _project(c, email="ravi@x.in")
    inv = await _invoice(c, pr, 1000000)
    await act(c, "invoices.send", {"id": inv["id"]})
    assert (await act(c, "projects.get", {"id": pr["id"]}))["value_paise"] == 1000000


async def test_unbilled_time_flags_entries_with_no_rate():
    c, ws = await setup_owner()
    pr = await _project(c)
    await act(c, "time.log", {"project_id": pr["id"], "minutes": 150, "note": "scoping"})
    un = await act(c, "time.unbilled", {"project_id": pr["id"]})
    assert un["items"][0]["no_rate_minutes"] == 150 and un["items"][0]["amount_paise"] == 0


def test_scope_parser_reads_a_word_between_number_and_days():
    from app.domain.billing.estimates import parse_scope
    s = parse_scope("A 6-week operations audit. Two consulting days a week, plus a final workshop.")
    assert s["days"] == 12
    assert parse_scope("3 full days")["days"] == 3


def test_ai_edit_summaries_never_talk_in_paise():
    from app.agents.writer import rupees_text
    assert rupees_text("Set the fee to 5,000,000 paise") == "Set the fee to ₹50,000"


def test_hidden_money_covers_totals_and_prices():
    from app.domain.perm import strip_money
    ctx = Ctx(ws_id="w", user_id="u", role="member", hide_money=True)
    out = strip_money(ctx, {"totals": {"total": 5, "due": 3, "currency": "INR"}, "lines": [{"name": "x", "price_paise": 9}]})
    assert out["totals"] == {"total": None, "due": None, "currency": "INR"} and out["lines"][0]["price_paise"] is None


# ---------------- request hygiene ----------------

async def test_actions_only_accept_json_bodies():
    c, ws = await setup_owner()
    r = await c.post("/api/a/workspace.get", content=b"{}", headers={"content-type": "text/plain"})
    assert r.status_code == 415


async def test_login_codes_lock_after_five_wrong_tries():
    pub = client()
    from tests.conftest import invite
    await invite("+919800000777")
    assert (await pub.post("/api/auth/otp/request", json={"phone": "+919800000777"})).status_code == 200
    codes = [(await pub.post("/api/auth/otp/verify", json={"phone": "+919800000777", "code": "111111"})).status_code for _ in range(6)]
    assert codes[:5] == [400] * 5 and codes[5] == 429


async def test_public_slots_never_look_into_the_past_or_far_ahead():
    c, ws = await setup_owner()
    st = next(t for t in await act(c, "session_types.list") if t["key"] == "discovery")
    r = await client().get(f"/api/public/{ws['slug']}/book/{st['slug']}/slots",
                           params={"date_from": "2020-01-01T00:00:00Z", "date_to": "2030-01-01T00:00:00Z"})
    assert r.status_code == 200
    slots = r.json()
    assert slots and min(slots) >= (now() - timedelta(days=1)).isoformat()[:10]
    assert max(slots) <= (now() + timedelta(days=33)).isoformat()


# ---------------- found in the full local QA pass ----------------

async def test_same_lead_form_submit_twice_makes_one_project():
    c, ws = await setup_owner()
    f = await act(c, "lead_forms.save", {"name": "Enquiry", "kind": "enquiry", "source": "Website"})
    q = f["blocks"][1]["questions"][0]["id"]
    body = {"contact": {"name": "Asha Rao", "phone": "9820011199", "email": "asha@x.in"}, "answers": {q: "Pricing help"}}
    pub = client()
    a = (await pub.post(f"/api/public/{ws['slug']}/form/{f['slug']}/submit", json=body)).json()
    b = (await pub.post(f"/api/public/{ws['slug']}/form/{f['slug']}/submit", json=body)).json()
    assert a["project_id"] == b["project_id"]
    assert await get_db().projects.count_documents({"workspace_id": ws["id"], "deleted_at": None, "name": {"$regex": "Asha"}}) == 1
    body["answers"] = {q: "A new question a week later"}
    c2 = (await pub.post(f"/api/public/{ws['slug']}/form/{f['slug']}/submit", json=body)).json()
    assert c2["project_id"] != a["project_id"]


async def test_invited_member_shows_and_removed_member_can_come_back():
    from tests.conftest import login
    c, ws = await setup_owner()
    team = await act(c, "team.add", {"phone": "9811100001", "name": "Neha", "role": "member"})
    neha = next(m for m in team if m["name"] == "Neha")
    assert neha["joined"] is False
    await act(c, "team.update_role", {"membership_id": neha["membership_id"], "role": "manager"})
    # Withdrawn invite: gone from the list and not activated when they later log in.
    await act(c, "team.remove", {"membership_id": neha["membership_id"]})
    assert not any(m["name"] == "Neha" for m in await act(c, "team.list"))
    # Added again: back, with the new role.
    team = await act(c, "team.add", {"phone": "9811100001", "name": "Neha", "role": "member"})
    assert next(m for m in team if m["name"] == "Neha")["role"] == "member"
    await act(c, "team.add", {"phone": "9811100001", "name": "Neha", "role": "member"}, status=409)
    n = await login("+919811100001", "Neha", invited=False)
    me = (await n.get("/api/auth/me")).json()
    assert any(w["id"] == ws["id"] and w["role"] == "member" for w in me["workspaces"])


async def test_withdrawn_invite_does_not_join_on_login():
    from tests.conftest import login
    c, ws = await setup_owner()
    team = await act(c, "team.add", {"phone": "9811100002", "name": "Old", "role": "admin"})
    await act(c, "team.remove", {"membership_id": next(m for m in team if m["name"] == "Old")["membership_id"]})
    n = await login("+919811100002", "Old", invited=False)
    me = (await n.get("/api/auth/me")).json()
    assert not any(w["id"] == ws["id"] for w in me["workspaces"])


async def test_template_kind_cannot_change_on_save():
    c, ws = await setup_owner()
    t = await act(c, "templates.save", {"kind": "email", "name": "Hi", "body": {"subject": "Hi", "body": "x"}})
    r = await c.post("/api/a/templates.save", json={"id": t["id"], "kind": "file", "name": "Hi", "body": {"pages": []}})
    assert r.status_code == 400


def test_collaborators_cannot_build_automations_or_edit_views():
    from app.domain.registry import ACTIONS
    for n in ("automations.create_from_spec", "onboarding.test_proposal", "views.save", "views.delete"):
        assert "collaborator" not in ACTIONS[n].roles, n
    assert "member" not in ACTIONS["automations.create_from_spec"].roles
