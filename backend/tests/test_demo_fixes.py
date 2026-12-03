"""Bugs found in the 3 Dec 2026 review: signed copies that wouldn't download, contracts that could change after signing,
code floods, stuck messages, unchecked AI edits, and quiet fakes in production."""
from datetime import timedelta

import httpx
import pytest
from conftest import act, client
from test_core_loop import blk, sent_proposal, setup_owner

from app.core import settings
from app.core.util import AppError, advance_clock, now
from app.db import get_db
from app.integrations import llm, vendors


def safe_client():
    from app.main import app
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test")


async def payment_request(c, amount=1000000):
    pr = await act(c, "projects.create", {"name": "Money", "contact": {"name": "Asha Rao", "phone": "9811100011", "email": "asha@rao.in"}})
    inv = await act(c, "payments.request", {"project_id": pr["id"], "amount_paise": amount, "label": "Work"})
    return await get_db().invoices.find_one({"_id": inv["id"]})


@pytest.mark.parametrize("name", ["Proposal — signed.pdf", "रिपोर्ट.pdf", 'a"b\r\nX: 1.pdf', ""])
async def test_files_with_any_name_download(name):
    await setup_owner()
    w = await get_db().workspaces.find_one({})
    key = await vendors.storage_put(w["_id"], "x.pdf", b"%PDF-1.4 x", "application/pdf")
    await get_db().uploads.insert_one({"_id": "u1", "workspace_id": w["_id"], "name": name, "key": key, "client_visible": True, "token": "tok",
                                       "deleted_at": None, "created_at": now()})
    r = await safe_client().get("/api/public/d/tok")
    assert r.status_code == 200 and r.content.startswith(b"%PDF"), r.text
    assert "filename*=UTF-8''" in r.headers["content-disposition"] and "x" not in r.headers


async def test_a_signed_contract_never_changes_and_its_copy_downloads(monkeypatch):
    from app.services import pdf
    seen = {}

    async def fake_pdf(practice, title, rendered, sigs, h):
        seen["html"] = rendered
        return b"%PDF-1.4 x"
    monkeypatch.setattr(pdf, "contract_pdf", fake_pdf)
    c, ws = await setup_owner()
    _, f = await sent_proposal(c, ws)
    db = get_db()
    for coll, q in ((db.file_versions, {"file_id": f["id"]}), (db.client_files, {"_id": f["id"]})):
        d = await coll.find_one(q)
        for pg in d["pages"]:
            for b in pg["blocks"]:
                if b["type"] == "contract":
                    b["fields"][0]["permission"] = "client_edit"
                    key = b["fields"][0]["key"]
        await coll.update_one({"_id": d["_id"]}, {"$set": {"pages": d["pages"]}})
    pub = safe_client()
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, svc = blk(v, "services")
    _, con = blk(v, "contract")
    await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": {svc["items"][0]["id"]: 1}})
    url, body = f"/api/public/f/{f['token']}/sign", {"block_id": con["id"], "name": "Meera Iyer", "method": "typed"}

    async def saved():
        d = await db.file_versions.find_one({"file_id": f["id"]})
        return next(b["fields"][0]["value"] for pg in d["pages"] for b in pg["blocks"] if b["type"] == "contract")
    # A wrong code saves nothing, before signing and after it.
    assert (await pub.post(url, json=dict(body, code="999999", fields={key: "SNEAKY"}))).status_code == 400
    assert await saved() != "SNEAKY"
    assert (await pub.post(url, json=dict(body, code="000000", fields={key: "AGREED"}))).status_code == 200
    for code in ("999999", "000000"):
        await pub.post(url, json=dict(body, code=code, fields={key: "SNEAKY"}))
        assert await saved() == "AGREED"
    await act(c, "files.consultant_sign", {"id": f["id"], "block_id": con["id"], "name": "Priya Mehta"})
    assert "AGREED" in seen["html"] and "SNEAKY" not in seen["html"]
    up = await db.uploads.find_one({"kind": "signed_contract"})
    assert "—" in up["name"] and (await pub.get(f"/api/public/d/{up['token']}")).status_code == 200


async def test_codes_are_capped_per_number_whatever_the_network(monkeypatch):
    monkeypatch.setattr(settings, "OTP_PER_PHONE_PER_HOUR", 10)
    from app.auth import issue_otp
    sent = 0
    for i in range(20):
        try:
            await issue_otp("+919000099999", f"10.0.0.{i}")
            sent += 1
        except AppError as e:
            assert e.code == "rate_limited"
        advance_clock(seconds=31)
    assert sent == 10
    advance_clock(hours=1)
    assert (await issue_otp("+919000099999", "10.0.1.1"))["ok"]


async def test_form_codes_need_a_form_that_asks_for_them_and_are_capped(monkeypatch):
    monkeypatch.setattr(settings, "FORM_CODES_PER_HOUR", 2)
    c, ws = await setup_owner()
    pub, url = client(), f"/api/public/{ws['slug']}/otp"
    assert (await pub.post(url, json={"phone": "9000011111"})).status_code == 404
    await act(c, "lead_forms.save", {"name": "Enquiry", "kind": "enquiry", "otp_required": True})
    got = [(await pub.post(url, json={"phone": f"900001111{i}"})).status_code for i in range(3)]
    assert got == [200, 200, 429]


async def scheduled_email(c, name="Out"):
    pr = await act(c, "projects.create", {"name": name, "contact": {"name": "Asha Rao", "phone": "9811100011", "email": "asha@rao.in"}})
    await act(c, "messages.send", {"project_id": pr["id"], "channel": "email", "subject": name, "body": "<p>b</p>",
                                   "schedule_at": (now() + timedelta(minutes=5)).isoformat()})


async def test_a_network_error_fails_the_message_loudly_and_the_rest_still_go(monkeypatch):
    from app.workers.jobs import j_outbound
    c, ws = await setup_owner()
    await scheduled_email(c, "First")
    await scheduled_email(c, "Second")
    advance_clock(minutes=10)
    real, n = vendors.email_send, {"n": 0}

    async def flaky(*a, **k):
        n["n"] += 1
        if n["n"] == 1:
            raise httpx.ConnectError("down")
        return await real(*a, **k)
    monkeypatch.setattr(vendors, "email_send", flaky)
    await j_outbound()
    db = get_db()
    assert sorted(m["status"] for m in await db.messages.find({"channel": "email", "direction": "out"}).to_list(None)) == ["delivered", "failed"]
    assert not await db.outbound_queue.count_documents({"status": {"$in": ["sending", "pending"]}})
    assert await db.notifications.count_documents({"body": {"$regex": "failed"}})


async def test_a_send_interrupted_by_a_restart_is_reported_not_repeated():
    from app.workers.jobs import j_outbound
    c, ws = await setup_owner()
    await scheduled_email(c)
    db = get_db()
    await db.outbound_queue.update_many({}, {"$set": {"status": "sending", "sending_at": now()}})
    before = await db.vendor_log.count_documents({"kind": "email"})
    await j_outbound()
    assert await db.messages.count_documents({"status": "scheduled"}) == 1      # still within 10 minutes: leave it
    advance_clock(minutes=11)
    await j_outbound()
    m = await db.messages.find_one({"channel": "email", "direction": "out"})
    assert m["status"] == "failed" and await db.vendor_log.count_documents({"kind": "email"}) == before


@pytest.mark.parametrize("bad", [
    {"lines": [{"name": "Work", "qty": 1, "price_paise": -500000}]},
    {"lines": "junk"}, {"lines": [{"name": "", "qty": 1, "price_paise": 5}]},
    {"schedule": [{"label": "A", "pct": 400}, {"label": "B", "pct": -300}]},
    {"discount": {"kind": "pct_bp", "value": 10000}}, {"discount": {"kind": "pct_bp", "value": "lots"}}, {"discount": "10%"},
])
async def test_a_wrong_ai_edit_is_refused_and_nothing_changes(monkeypatch, bad):
    c, ws = await setup_owner()
    inv = await payment_request(c)

    async def ai(*a, **k):
        return {"changes": bad, "summary": "ok"}, {"cost_paise": 0}
    monkeypatch.setattr(llm, "complete_json", ai)
    r = await c.post("/api/a/invoices.ai_edit", json={"id": inv["_id"], "instruction": "x"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "unclear", r.text
    d = await get_db().invoices.find_one({"_id": inv["_id"]})
    assert d["lines"] == inv["lines"] and d["totals"] == inv["totals"] and not d.get("ai_previous")


async def test_a_good_ai_edit_works_and_the_client_never_sees_the_old_version(monkeypatch):
    c, ws = await setup_owner()
    inv = await payment_request(c)

    async def ai(*a, **k):
        return {"changes": {"lines": [{"name": "Work", "qty": 1, "price_paise": 900000.0}], "schedule": [{"pct": 50}, {"pct": 50}]},
                "summary": "ok"}, {"cost_paise": 0}
    monkeypatch.setattr(llm, "complete_json", ai)
    out = await act(c, "invoices.ai_edit", {"id": inv["_id"], "instruction": "x"})
    assert out["totals"]["total"] == 900000 and out["ai_previous"] and [s["label"] for s in out["schedule"]] == ["Payment 1", "Payment 2"]
    v = (await client().get(f"/api/public/i/{inv['token']}")).json()["invoice"]
    assert not {"ai_previous", "rev", "workspace_id", "number_key"} & set(v)
    back = await act(c, "invoices.undo_ai_edit", {"id": inv["_id"]})
    assert back["totals"]["total"] == 1000000


async def test_an_ai_timeout_is_a_clean_failure_with_a_saved_run(monkeypatch):
    c, ws = await setup_owner()
    w = await get_db().workspaces.find_one({})
    monkeypatch.setattr(settings, "QA_MODE", False)
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("VENDOR_AI", "live")

    async def slow(*a, **k):
        raise httpx.ReadTimeout("slow")
    monkeypatch.setattr(httpx.AsyncClient, "post", slow)
    from app.agents.runtime import run_agent
    r = await run_agent(w["_id"], "chat", instruction="hello")
    assert r["status"] == "failed" and await get_db().agent_runs.count_documents({"status": "failed"}) == 1


def test_every_two_decimal_quantity_bills_exactly():
    from app.domain.billing.money import line_total
    assert all(line_total({"qty": i / 100, "price_paise": 1000000}) == i * 10000 for i in range(1, 10000))


async def test_an_unreadable_ai_draft_says_so(monkeypatch):
    assert llm.read_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1} and llm.read_json('{"a": ') is None

    async def cut(*a, **k):
        return {"content": [{"type": "text", "text": '{"subject": "Hi", "body_ht'}], "cost_paise": 5, "usage": {}, "stop_reason": "max_tokens"}
    c, ws = await setup_owner()
    pr = await act(c, "projects.create", {"name": "Draft", "contact": {"name": "Asha Rao", "email": "asha@rao.in"}})
    monkeypatch.setattr(llm, "messages", cut)
    from app.agents.writer import draft_message
    from app.core.context import system_ctx
    ctx = system_ctx((await get_db().workspaces.find_one({}))["_id"])
    with pytest.raises(AppError) as e:
        await draft_message(ctx, await ctx.data.projects.get(pr["id"]), "say hi", "warm", "short", "email")
    assert e.value.code == "ai_failed"


def test_production_warns_about_fake_storage(monkeypatch):
    monkeypatch.setattr(settings, "QA_MODE", False)
    assert any("VENDOR_STORAGE" in w for w in settings.warnings())
    monkeypatch.setenv("VENDOR_STORAGE", "live")
    assert not any("VENDOR_STORAGE" in w for w in settings.warnings())


async def test_the_inbox_list_shows_what_a_whatsapp_template_said():
    from app.domain.engagement.inbox import wa_text
    assert wa_text({"wa_template": "file_link", "wa_params": ["Asha", "Mehta", "https://x"]}) == "Hi Asha, Mehta sent you a document: https://x"
    c, ws = await setup_owner()
    pr = await act(c, "projects.create", {"name": "Inbox", "contact": {"name": "Asha Rao", "phone": "9811100011"}})
    await act(c, "payments.request", {"project_id": pr["id"], "amount_paise": 100000, "label": "Work", "channel": "whatsapp"})
    row = next(r for r in await act(c, "inbox.list", {}) if r["project_id"] == pr["id"])
    assert row["preview"].startswith("Hi Asha")


async def test_the_dashboard_brief_follows_the_live_approval_count():
    c, ws = await setup_owner()
    w = await get_db().workspaces.find_one({})
    from app.core.context import system_ctx
    ctx = system_ctx(w["_id"])
    for i in range(3):
        await ctx.data.approvals.insert({"status": "pending", "idempotency_key": f"k{i}", "action": "tasks.create", "args": {}, "preview": {}})
    d = await act(c, "dashboard.get", {})
    assert any(p["text"].startswith("3 things waiting") for p in d["today"]["priorities"])
    await get_db().approvals.update_one({"idempotency_key": "k0"}, {"$set": {"status": "skipped"}})
    d = await act(c, "dashboard.get", {})
    assert any(p["text"].startswith("2 things waiting") for p in d["today"]["priorities"])


async def test_a_failed_signed_pdf_shows_plain_words_not_a_system_error(monkeypatch):
    from app.services import pdf

    async def broken(*a):
        raise OSError("cannot load library 'libgobject-2.0-0'")
    monkeypatch.setattr(pdf, "contract_pdf", broken)
    c, ws = await setup_owner()
    _, f = await sent_proposal(c, ws)
    pub = safe_client()
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, svc = blk(v, "services")
    _, con = blk(v, "contract")
    await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": {svc["items"][0]["id"]: 1}})
    r = await pub.post(f"/api/public/f/{f['token']}/sign", json={"block_id": con["id"], "name": "Meera Iyer", "method": "typed", "code": "000000"})
    assert r.status_code == 200
    await act(c, "files.consultant_sign", {"id": f["id"], "block_id": con["id"], "name": "Priya Mehta"})
    rows = [str(a) for a in await get_db().activity.find({}).to_list(None)]
    assert any("The signed PDF could not be made" in x for x in rows) and not any("libgobject" in x for x in rows)
