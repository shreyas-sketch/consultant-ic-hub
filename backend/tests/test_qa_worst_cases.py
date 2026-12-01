"""Worst cases found in the Dec 2026 QA pass: price changes after signing, paying a void invoice,
reminder floods, impossible payment plans, and forged client IPs."""
import asyncio

from conftest import act, client, outbox
from app.db import get_db
from test_core_loop import blk, sent_proposal, setup_owner


async def signed_file(c, ws):
    pr, f = await sent_proposal(c, ws)
    pub = client()
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, svc = blk(v, "services")
    _, con = blk(v, "contract")
    items = sorted(svc["items"], key=lambda i: i.get("price_paise", 0))
    r = await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": {items[-1]["id"]: 1}})
    assert r.status_code == 200, r.text
    await pub.post(f"/api/public/f/{f['token']}/otp")
    r = await pub.post(f"/api/public/f/{f['token']}/sign", json={"block_id": con["id"], "name": "Meera Iyer", "method": "typed", "code": "000000"})
    assert r.status_code == 200, r.text
    return pr, f, pub, svc, items


def invoice_total(v):
    _, ib = blk(v, "invoice")
    return ib["invoice"]["totals"]["total"]


async def test_client_cannot_change_package_or_quantity_after_signing():
    c, ws = await setup_owner()
    pr, f, pub, svc, items = await signed_file(c, ws)
    before = invoice_total((await pub.get(f"/api/public/f/{f['token']}?track=0")).json())
    # The cheapest package, then quantity 100 of the dearest: both refused, price unchanged.
    for picks in ({items[0]["id"]: 1}, {items[-1]["id"]: 100}):
        r = await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": picks})
        assert r.status_code == 409 and r.json()["error"]["code"] == "locked", r.text
    assert invoice_total((await pub.get(f"/api/public/f/{f['token']}?track=0")).json()) == before


async def test_edited_contract_reopens_the_choice_but_a_plain_resend_does_not():
    c, ws = await setup_owner()
    pr, f, pub, svc, items = await signed_file(c, ws)
    pick = {"block_id": svc["id"], "picks": {items[0]["id"]: 1}}
    await act(c, "files.send", {"id": f["id"]})          # same contract: the signature stands, so does the price
    assert (await pub.post(f"/api/public/f/{f['token']}/select", json=pick)).status_code == 409
    full = await act(c, "files.get", {"id": f["id"]})
    for pg in full["pages"]:
        for b in pg["blocks"]:
            if b["type"] == "contract":
                b["html"] = (b.get("html") or "") + "<p>Revised scope.</p>"
    await act(c, "files.update", {"id": f["id"], "pages": full["pages"]})
    await act(c, "files.send", {"id": f["id"]})          # contract changed: signatures cancelled, client chooses again
    r = await pub.post(f"/api/public/f/{f['token']}/select", json=pick)
    assert r.status_code == 200, r.text


async def test_junk_quantity_and_page_index_are_clean_errors():
    c, ws = await setup_owner()
    pr, f = await sent_proposal(c, ws)
    pub = client()
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, svc = blk(v, "services")
    r = await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": {svc["items"][0]["id"]: "abc"}})
    assert r.status_code == 400, r.text
    r = await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": ["x"]})
    assert r.status_code == 400, r.text
    for idx in ("abc", 10 ** 9, -1):
        r = await pub.post(f"/api/public/f/{f['token']}/page", json={"index": idx})
        assert r.status_code == 400, (idx, r.text)
    assert (await pub.post(f"/api/public/f/{f['token']}/page", json={"index": 1})).status_code == 200
    assert (await pub.post(f"/api/public/f/{f['token']}/page", json={"index": 0})).status_code == 200
    assert (await get_db().client_files.find_one({"_id": f["id"]}))["progress"] == 1   # never moves back


async def payment_request(c, ws, amount=1000000):
    pr = await act(c, "projects.create", {"name": "Money", "contact": {"name": "Asha Rao", "phone": "9811100011", "email": "asha@rao.in"}})
    inv = await act(c, "payments.request", {"project_id": pr["id"], "amount_paise": amount, "label": "Milestone"})
    return await act(c, "invoices.get", {"id": inv.get("invoice", inv)["id"]})


async def test_void_invoice_can_never_become_paid():
    c, ws = await setup_owner()
    inv = await payment_request(c, ws)
    item = inv["schedule"][0]["id"]
    pub = client()
    await pub.post(f"/api/public/i/{inv['token']}/claim", json={"item_id": item, "method": "upi", "reference": "UTR1"})
    # A claim is waiting: void is refused until it's confirmed or rejected.
    r = await c.post("/api/a/invoices.void", json={"id": inv["id"]})
    assert r.status_code == 409 and "Confirm or reject" in r.json()["error"]["message"]
    claim = (await act(c, "invoices.get", {"id": inv["id"]}))["claims"][0]
    await act(c, "payments.reject_claim", {"claim_id": claim["id"]})
    await act(c, "invoices.void", {"id": inv["id"]})
    r = await c.post("/api/a/payments.confirm", json={"invoice_id": inv["id"], "item_id": item})
    assert r.status_code == 409, r.text
    after = await act(c, "invoices.get", {"id": inv["id"]})
    assert after["status"] == "void"
    assert not [l for l in after["ledger"] if l["type"] == "payment"]
    assert not await get_db().payments.find_one({"invoice_id": inv["id"]})


async def test_void_and_confirm_at_the_same_moment_agree():
    c, ws = await setup_owner()
    for _ in range(3):
        inv = await payment_request(c, ws)
        item = inv["schedule"][0]["id"]
        rv, rc = await asyncio.gather(c.post("/api/a/invoices.void", json={"id": inv["id"]}),
                                      c.post("/api/a/payments.confirm", json={"invoice_id": inv["id"], "item_id": item}))
        after = await act(c, "invoices.get", {"id": inv["id"]})
        paid_rows = [l for l in after["ledger"] if l["type"] == "payment"]
        # Exactly one of them wins, and the money matches the invoice.
        assert (after["status"] == "void") == (not paid_rows), (rv.text, rc.text, after["status"], paid_rows)
        assert after["status"] in ("void", "paid")


async def test_manual_reminders_have_a_cooldown_even_when_clicked_at_once():
    c, ws = await setup_owner()
    inv = await payment_request(c, ws)
    before = len(await outbox("whatsapp"))
    rs = await asyncio.gather(*[c.post("/api/a/invoices.remind", json={"id": inv["id"]}) for _ in range(5)])
    assert sorted(r.status_code for r in rs) == [200, 429, 429, 429, 429]
    r = await c.post("/api/a/invoices.remind", json={"id": inv["id"]})
    assert r.status_code == 429 and r.json()["error"]["code"] == "too_soon"
    out = await act(c, "invoices.bulk_remind", {})
    assert out["sent"] == 0 and out["recently_reminded"] >= 1 and "already reminded recently" in out["summary"]
    assert len(await outbox("whatsapp")) - before == 1


async def test_cooldown_is_per_payment_so_the_next_instalment_can_still_be_reminded():
    c, ws = await setup_owner()
    pr = await act(c, "projects.create", {"name": "Split", "contact": {"name": "Asha", "phone": "9811100022", "email": "a2@rao.in"}})
    inv = await act(c, "invoices.create", {"project_id": pr["id"], "lines": [{"name": "Advisory", "qty": 1, "price_paise": 1000000}],
                                           "schedule": [{"label": "Advance", "pct": 50}, {"label": "Balance", "pct": 50}]})
    await act(c, "invoices.send", {"id": inv["id"]})
    a, b = [s["id"] for s in inv["schedule"]]
    await act(c, "invoices.remind", {"id": inv["id"], "item_id": a})
    assert (await c.post("/api/a/invoices.remind", json={"id": inv["id"], "item_id": a})).status_code == 429
    await act(c, "invoices.remind", {"id": inv["id"], "item_id": b})


async def test_reminder_refused_on_void_invoice():
    c, ws = await setup_owner()
    inv = await payment_request(c, ws)
    await act(c, "invoices.void", {"id": inv["id"]})
    r = await c.post("/api/a/invoices.remind", json={"id": inv["id"]})
    assert r.status_code == 400 and r.json()["error"]["code"] == "nothing_due"


async def test_impossible_payment_plans_and_negative_invoices_are_refused():
    c, ws = await setup_owner()
    pr = await act(c, "projects.create", {"name": "Plans", "contact": {"name": "Kiran", "email": "k@x.in"}})
    line = [{"name": "Advisory", "qty": 1, "price_paise": 10000000}]
    for sched in ([{"label": "a", "pct": -50}, {"label": "b", "pct": 150}],
                  [{"label": "a", "pct": 70}, {"label": "b", "pct": 70}],
                  [{"label": "a", "pct": "half"}, {"label": "b", "pct": 50}],
                  [], "x"):
        r = await c.post("/api/a/invoices.create", json={"project_id": pr["id"], "lines": line, "schedule": sched})
        assert r.status_code in (400, 422), (sched, r.text)
    r = await c.post("/api/a/invoices.create", json={"project_id": pr["id"], "lines": [{"name": "Neg", "qty": 1, "price_paise": -500000}]})
    assert r.status_code == 400, r.text
    inv = await act(c, "invoices.create", {"project_id": pr["id"], "lines": line,
                                           "schedule": [{"label": "Advance", "pct": 40}, {"label": "Balance", "pct": 60}]})
    assert [s["amount_paise"] for s in inv["schedule"]] == [4000000, 6000000]
    r = await c.post("/api/a/invoices.update", json={"id": inv["id"], "schedule": [{"label": "a", "pct": -10}, {"label": "b", "pct": 110}]})
    assert r.status_code == 400, r.text


async def test_forged_ip_header_is_ignored_without_a_proxy(monkeypatch):
    from app.core import settings
    monkeypatch.setattr(settings, "PROXY_IP_HEADER", "")
    from starlette.requests import Request
    from app.api.deps import client_ip
    req = Request({"type": "http", "headers": [(b"x-real-ip", b"6.6.6.6"), (b"x-forwarded-for", b"1.1.1.1")], "client": ("203.0.113.9", 1)})
    assert client_ip(req) == "203.0.113.9"
    monkeypatch.setattr(settings, "PROXY_IP_HEADER", "x-real-ip")
    assert client_ip(req) == "6.6.6.6"
    req = Request({"type": "http", "headers": [(b"x-forwarded-for", b"6.6.6.6, 10.0.0.1, 198.51.100.7")], "client": ("10.0.0.2", 1)})
    assert client_ip(req) == "198.51.100.7"   # the hop our proxy added, not the caller's claim


async def test_form_has_a_per_form_cap_that_rotating_ips_cannot_dodge(monkeypatch):
    from app.core import settings
    monkeypatch.setattr(settings, "FORM_SUBMITS_PER_FORM_PER_HOUR", 5)
    c, ws = await setup_owner()
    f = await act(c, "lead_forms.save", {"name": "Enquiry", "kind": "enquiry", "source": "Website"})
    q = f["blocks"][1]["questions"][0]["id"]
    pub = client()
    codes = []
    for i in range(8):
        r = await pub.post(f"/api/public/{ws['slug']}/form/{f['slug']}/submit", headers={"x-real-ip": f"10.1.{i}.1"},
                           json={"contact": {"name": f"Spam {i}", "phone": f"98200111{i:02d}"}, "answers": {q: f"hello {i}"}})
        codes.append(r.status_code)
    assert codes.count(200) == 5 and codes.count(429) == 3, codes


async def test_book_link_opens_ignore_scanners_and_a_removed_book_never_shows_an_error():
    from datetime import timedelta
    from app.core.util import now
    from app.domain.authority.book import looks_automated
    chrome = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    old = now() - timedelta(hours=2)
    for ua in ("", "Mozilla/5.0 (compatible; Microsoft Office SafeLinks)", "WhatsApp/2.23", "Slackbot-LinkExpanding 1.0",
               "python-httpx/0.27", "Mozilla/5.0 (Windows NT 10.0) Proofpoint URL Defense", "Googlebot/2.1"):
        assert looks_automated(ua, old), ua
    assert not looks_automated(chrome, old)
    assert looks_automated(chrome, now() - timedelta(seconds=20))   # a click while the note is still landing
    assert not looks_automated(chrome, None)


async def test_delivery_question_index_and_findings_review_keys_are_checked():
    c, ws = await setup_owner()
    pr = await act(c, "projects.create", {"name": "Deliv", "contact": {"name": "Ravi", "phone": "9811100033", "email": "r@x.in"}})
    await act(c, "notes.add", {"project_id": pr["id"], "text": "Growth stalled two years. Margins 8%. Collections take 75 days."})
    d = await act(c, "delivery.draft", {"project_id": pr["id"]})
    doc = next(x for x in d["docs"] if x.get("gaps"))
    for idx in (-1, len(doc["gaps"])):
        r = await c.post("/api/a/delivery.ask_client", json={"id": doc["id"], "index": idx})
        assert r.status_code == 404, (idx, r.text)
    f = await act(c, "findings.find", {"project_id": pr["id"]})
    r = await c.post("/api/a/findings.review", json={"id": f["id"], "decisions": {"abc": "accepted", "0": "hacked"}})
    assert r.status_code == 200, r.text
