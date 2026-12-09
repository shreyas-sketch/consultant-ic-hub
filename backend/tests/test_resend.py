"""Email through Resend: sending, failures in plain words, and replies that arrive by signed webhook."""
import base64
import hashlib
import hmac
import json

import httpx
import pytest

from app.core import settings
from app.core.util import AppError, now
from app.db import get_db
from app.integrations import vendors
from tests.test_consultants_office import act, office_owner

SECRET = "whsec_" + base64.b64encode(b"a-test-signing-key-0123").decode()


class FakeResend:
    """Stands in for httpx.AsyncClient inside vendors only."""
    posts, replies, received, gets = [], [], {}, 0

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        pass

    async def post(self, url, headers=None, json=None):
        FakeResend.posts.append((url, headers, json))
        status, body = FakeResend.replies.pop(0) if FakeResend.replies else (200, {"id": "re-1"})
        return httpx.Response(status, json=body)

    async def get(self, url, headers=None):
        FakeResend.gets += 1
        return httpx.Response(200, json=FakeResend.received) if FakeResend.received else httpx.Response(500, json={})


@pytest.fixture
def resend(monkeypatch):
    FakeResend.posts, FakeResend.replies, FakeResend.received, FakeResend.gets = [], [], {}, 0
    real = vendors.mode
    monkeypatch.setattr(vendors, "mode", lambda v: "live" if v == "email" else real(v))
    for k, v in (("EMAIL_PROVIDER", "resend"), ("RESEND_API_KEY", "re_test"), ("RESEND_WEBHOOK_SECRET", SECRET), ("EMAIL_FROM", "office@example.in")):
        monkeypatch.setattr(settings, k, v)

    class H:
        AsyncClient = FakeResend
    monkeypatch.setattr(vendors, "httpx", H)

    async def no_wait(_):
        pass
    monkeypatch.setattr(vendors.asyncio, "sleep", no_wait)
    return FakeResend


async def test_sends_with_reply_to_and_retries_with_the_same_key(resend):
    resend.replies = [(429, {"name": "rate_limit_exceeded"}), (200, {"id": "re-9"})]
    r = await vendors.email_send("w", "c@example.in", "Hello", "<p>Hi</p>", reply_to="t-1@reply.example.in", from_name="Dani, Akshat")
    assert r == {"status": "sent", "provider_id": "re-9", "via": "resend"}
    (url, h, body), (_, h2, _) = resend.posts
    assert url == "https://api.resend.com/emails" and h["Idempotency-Key"] == h2["Idempotency-Key"] and h["Authorization"] == "Bearer re_test"
    assert body == {"from": '"Dani, Akshat" <office@example.in>', "to": ["c@example.in"], "subject": "Hello", "html": "<p>Hi</p>", "reply_to": "t-1@reply.example.in"}


async def test_a_refused_email_is_never_shown_as_sent(resend):
    resend.replies = [(429, {"name": "daily_quota_exceeded"})]
    with pytest.raises(AppError, match="limit in Resend is used up"):
        await vendors.email_send("w", "c@example.in", "Hello", "x")
    assert len(resend.posts) == 1      # a used-up quota isn't retried
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Sharma", "contact": {"name": "Vikram Sharma", "email": "v@example.com"}})
    resend.replies = [(403, {"name": "validation_error"})]
    await act(c, "messages.send", {"project_id": pr["id"], "channel": "email", "subject": "Hello", "body": "Hi"})
    m = await get_db().messages.find_one({"project_id": pr["id"], "subject": "Hello"})
    assert m["status"] == "failed" and "isn't verified" in m["error"]


def signed(body, secret=SECRET, ts=None):
    raw = json.dumps(body).encode()
    ts = str(int(ts or now().timestamp()))
    key = base64.b64decode(secret.removeprefix("whsec_"))
    sig = base64.b64encode(hmac.new(key, f"msg_1.{ts}.".encode() + raw, hashlib.sha256).digest()).decode()
    return {"content": raw, "headers": {"svix-id": "msg_1", "svix-timestamp": ts, "svix-signature": f"v1,bm8= v1,{sig}", "content-type": "application/json"}}


async def test_a_reply_lands_on_the_project_once_and_only_when_signed(resend):
    from app.main import app
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Sharma", "contact": {"name": "Vikram Sharma", "email": "v@example.com"}})
    await act(c, "messages.send", {"project_id": pr["id"], "channel": "email", "subject": "Hello", "body": "Hi"})
    to = resend.posts[-1][2]["reply_to"]
    ev = {"type": "email.received", "data": {"email_id": "e1", "from": "Vikram <v@example.com>", "to": [to], "received_for": [to], "subject": "Re: Hello"}}
    inbox = lambda: get_db().messages.count_documents({"project_id": pr["id"], "direction": "in"})   # noqa: E731
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as pub:
        other = "whsec_" + base64.b64encode(b"someone-else").decode()
        for bad in (signed(ev, secret=other), signed(ev, ts=now().timestamp() - 3600), {"json": ev}):
            assert (await pub.post("/api/hooks/resend", **bad)).status_code == 401
        assert (await pub.post("/api/hooks/resend", **signed(ev))).status_code == 503 and await inbox() == 0      # the body can't be read yet
        resend.received = {"text": "Friday works.\r\n\r\nOn Thu, 3 Dec 2026 at 18:00, Akshat wrote:\r\n> Hi"}
        for _ in range(2):
            assert (await pub.post("/api/hooks/resend", **signed(ev))).status_code == 200
        gets = resend.gets
        ev["data"].update(email_id="e2", to=["hello@example.in"], received_for=[])
        assert (await pub.post("/api/hooks/resend", **signed(ev))).json()["ignored"] and resend.gets == gets
    assert await inbox() == 1
    m = await get_db().messages.find_one({"project_id": pr["id"], "direction": "in"})
    assert m["body_text"] == "Friday works." and m["from"] == "Vikram <v@example.com>"


async def test_book_notes_go_through_resend_only_when_switched_on(resend, monkeypatch):
    c, ws = await office_owner()
    await act(c, "book.save", {"title": "Capacity", "link": "https://example.in/book"})
    for i in range(3):
        await act(c, "targets.add", {"name": f"Person {i}", "email": f"p{i}@example.com", "company": "Co"})
    await act(c, "outreach.prepare_batch", {})
    r = await c.post("/api/a/outreach.send_batch", json={})
    assert r.status_code == 400 and r.json()["error"]["code"] == "no_inbox" and not resend.posts
    monkeypatch.setattr(settings, "BOOK_NOTES_VIA_RESEND", True)
    assert (await act(c, "book.get"))["inbox"]["sends_from"] == "office@example.in"
    assert (await act(c, "outreach.send_batch", {}))["sent"] == 3
    assert len(resend.posts) == 3 and all(p[2]["reply_to"].startswith("o-") for p in resend.posts)
    monkeypatch.setattr(vendors, "mode", lambda v: "fake")      # a stand-in must never be reported as sent
    r = await c.post("/api/a/outreach.send_batch", json={})
    assert r.status_code == 400 and r.json()["error"]["code"] == "no_inbox"


async def test_a_pitch_goes_through_resend_when_switched_on_and_its_reply_comes_back(resend, monkeypatch):
    from app.main import app
    c, ws = await office_owner()
    await act(c, "book.save", {"title": "Capacity You Already Own", "link": "https://example.in/book",
                               "blurb": "Why trucks and people wait, and how logistics companies get that time back. A second sentence."})
    o = await act(c, "opportunities.save", {"kind": "event", "name": "Pune Logistics Forum", "contact_name": "Shreyas K", "contact_email": "s@example.com"})
    o = await act(c, "opportunities.draft_pitch", {"id": o["id"]})
    body = o["pitch"]["body"]
    # The topic is the book's own line, not a setup answer pasted in.
    assert "why trucks and people wait, and how logistics companies get that time back, from my book" in body and "A second sentence" not in body
    assert "— and what to do about it" not in body and "Hi Shreyas," in body
    r = await c.post("/api/a/opportunities.send_pitch", json={"id": o["id"]})
    assert r.status_code == 400 and r.json()["error"]["code"] == "no_inbox" and not resend.posts
    monkeypatch.setattr(settings, "BOOK_NOTES_VIA_RESEND", True)
    assert (await act(c, "opportunities.send_pitch", {"id": o["id"]}))["status"] == "pitched"
    (url, _, sent), = resend.posts
    assert sent["to"] == ["s@example.com"] and sent["reply_to"] == f"s-{o['id']}@{settings.INBOUND_DOMAIN}"
    resend.received = {"text": "Yes, let's talk about a slot in February."}
    ev = {"type": "email.received", "data": {"email_id": "p1", "from": "Shreyas <s@example.com>", "to": [sent["reply_to"]], "received_for": [], "subject": "Re"}}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as pub:
        assert (await pub.post("/api/hooks/resend", **signed(ev))).status_code == 200
    row = await get_db().opportunities.find_one({"_id": o["id"]})
    assert row["reply"].startswith("Yes, let's talk") and row["history"][-1]["what"] == "Reply received"
    assert await get_db().notifications.find_one({"body": {"$regex": "replied to your pitch"}})


async def test_a_pitch_drafted_by_hand_waits_in_approvals_once():
    c, ws = await office_owner()
    o = await act(c, "opportunities.save", {"kind": "podcast", "name": "Dock Talk", "contact_name": "Asha", "contact_email": "asha@example.com"})
    await act(c, "opportunities.draft_pitch", {"id": o["id"]})
    await act(c, "opportunities.queue_send", {"id": o["id"]})       # "Approve in Approvals" pressed as well: still one card
    ap = [a for a in await act(c, "approvals.list", {}) if a["action"] == "opportunities.send_pitch"]
    assert len(ap) == 1 and ap[0]["args"] == {"id": o["id"]} and "Dock Talk" in ap[0]["preview"]["subject"] and ap[0]["employee"] == "Book and PR Manager"


async def test_sends_are_paced_under_the_team_limit_and_a_busy_minute_is_waited_out(resend, monkeypatch):
    """The HVC event: fifty book batches approved together share Resend's 10 a second (for the whole team). Each
    process paces itself (RESEND_RPS), and a rate-limit refusal is retried, after Retry-After when Resend sends one."""
    import asyncio
    import time
    slept = []
    clock = [1000.0]

    async def sleep(s):
        slept.append(s)
        clock[0] += s
    monkeypatch.setattr(vendors.asyncio, "sleep", sleep)
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(settings, "RESEND_RPS", 3)
    vendors._resend_pace.next = 0.0
    await asyncio.gather(*(vendors.email_send("w", f"c{i}@example.in", "Hi", "x") for i in range(7)))
    assert len(resend.posts) == 7 and abs(sum(slept) - 2.0) < 0.01          # 7 starts at 3 a second: 2 seconds
    resend.posts, slept[:] = [], []
    busy = httpx.Response(429, json={"name": "rate_limit_exceeded"}, headers={"retry-after": "5"})
    resend.replies = [(429, {"name": "rate_limit_exceeded"})] * 4 + [(200, {"id": "re-5"})]
    r = await vendors.email_send("w", "c@example.in", "Hi", "x")
    assert r["provider_id"] == "re-5" and len(resend.posts) == 5
    assert vendors._retry_after(busy, 1) == 5.0
