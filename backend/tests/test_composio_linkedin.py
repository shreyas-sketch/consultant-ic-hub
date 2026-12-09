"""LinkedIn through Composio (VENDOR_LINKEDIN=composio), against a simulated Composio v3.1 REST API:
connect (session -> Connect Link -> callback), post (GET_MY_INFO -> CREATE_LINKED_IN_POST), and the bad days."""
import json

import httpx
import pytest

from conftest import act
from app.core import settings
from app.db import get_db
from app.integrations import composio, vendors
from test_core_loop import setup_owner


class FakeComposio:
    def __init__(self):
        self.calls, self.status, self.owner = [], "ACTIVE", None
        self.post_ok, self.me, self.down = True, {"sub": "AbC123", "name": "Priya Mehta"}, False

    def __call__(self, req: httpx.Request):
        self.calls.append(req)
        if self.down:
            raise httpx.ConnectError("down", request=req)
        if req.method == "PUT" and req.url.host == "storage.composio.dev":
            assert "x-api-key" not in req.headers                 # the signed upload URL never gets our key
            self.put = (req.headers.get("content-type"), req.content)
            return httpx.Response(200)
        assert req.headers.get("x-api-key") == "test-key"
        p, body = req.url.path, json.loads(req.content or b"{}")
        if p.endswith("/tool_router/session"):
            self.session_body = body
            self.user = body["user_id"]
            assert all(ch.isalnum() or ch == "_" for ch in self.user), self.user
            return httpx.Response(200, json={"session_id": "sess_1"})
        if p.endswith("/tool_router/session/sess_1/link"):
            assert body["toolkit"] == "linkedin" and "state=" in body["callback_url"]
            self.link_body = body
            return httpx.Response(200, json={"redirect_url": "https://connect.composio.dev/link/xyz", "connected_account_id": "ca_1"})
        if "/connected_accounts/" in p:
            st = self.status.pop(0) if isinstance(self.status, list) else self.status
            if isinstance(self.status, list) and not self.status:
                self.status = st
            return httpx.Response(200, json={"id": "ca_1", "status": st, "user_id": self.owner or self.user})
        if p.endswith("/files/upload/request"):
            self.upload_req = body
            return httpx.Response(200, json={"id": "req_1", "key": "projects/pr_1/requests/linkedin/post.png", "type": "new",
                                             "newPresignedUrl": "https://storage.composio.dev/projects/pr_1/post.png?sig=1",
                                             "metadata": {"storage_backend": "s3"}})
        if req.method == "PUT" and req.url.host == "storage.composio.dev":
            self.put = (req.headers.get("content-type"), req.content)
            return httpx.Response(200)
        if p.endswith("/tools/execute/LINKEDIN_GET_MY_INFO"):
            return httpx.Response(200, json={"successful": True, "data": self.me, "error": None})
        if p.endswith("/tools/execute/LINKEDIN_CREATE_LINKED_IN_POST"):
            self.post_body = body
            if not self.post_ok:
                return httpx.Response(200, json={"successful": False, "data": {}, "error": "401 Unauthorized: token expired"})
            return httpx.Response(200, json={"successful": True, "data": {"x-restli-id": "urn:li:share:9001"}, "error": None})
        return httpx.Response(404, json={"error": {"message": "nope"}})


@pytest.fixture
def fake(monkeypatch):
    f = FakeComposio()
    real = httpx.AsyncClient

    def client(*a, **kw):
        if str(kw.get("base_url", "")).startswith(composio.BASE):
            kw["transport"] = httpx.MockTransport(f)
        return real(*a, **kw)
    monkeypatch.setattr(composio.httpx, "AsyncClient", client)
    monkeypatch.setattr(settings, "COMPOSIO_API_KEY", "test-key")
    monkeypatch.setattr(vendors, "mode", lambda name: "composio" if name == "linkedin" else "fake")
    from app.api.routes import connections
    monkeypatch.setattr(connections, "ACTIVE_WAIT_S", 0)
    return f


async def connect(c, fake):
    r = await c.get("/api/connect/linkedin/start")
    assert r.status_code == 200 and r.json()["url"] == "https://connect.composio.dev/link/xyz", r.text
    st = await get_db().oauth_states.find_one({"provider": "linkedin"})
    return st["_id"]


async def test_connect_then_post_through_composio(fake):
    c, ws = await setup_owner()
    state = await connect(c, fake)
    r = await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1", follow_redirects=False)
    assert r.headers["location"] == "/settings/connections?connected=linkedin"
    conns = await act(c, "connections.list")
    li = next(x for x in conns if x["provider"] == "linkedin")
    assert li["account"] == "Priya Mehta"
    conn = await get_db().connections.find_one({"provider": "linkedin"})
    out = await vendors.linkedin_post(ws["id"], conn, "Pricing (part 2) #consulting")
    assert out == {"status": "posted", "post_id": "urn:li:share:9001", "url": "https://www.linkedin.com/feed/update/urn:li:share:9001/"}
    args = fake.post_body["arguments"]
    assert args["author"] == "urn:li:person:AbC123" and args["commentary"] == "Pricing \\(part 2\\) \\#consulting"
    assert fake.post_body["connected_account_id"] == "ca_1" and fake.post_body["user_id"] == conn["composio_user"]


async def test_callback_is_single_use_and_checks_the_account(fake):
    c, ws = await setup_owner()
    state = await connect(c, fake)
    r = await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_OTHER", follow_redirects=False)
    assert r.headers["location"] == "/settings/connections?connect=failed"
    r = await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1", follow_redirects=False)
    assert r.headers["location"] == "/settings/connections?connect=failed"         # the state was used up
    assert not await get_db().connections.find_one({"provider": "linkedin"})


@pytest.mark.parametrize("problem", ["failed_status", "not_active", "someone_elses"])
async def test_callback_refuses_bad_connections(fake, problem):
    c, ws = await setup_owner()
    state = await connect(c, fake)
    status = "failed" if problem == "failed_status" else "success"
    fake.status = "INITIATED" if problem == "not_active" else "ACTIVE"
    fake.owner = "another-practice:user" if problem == "someone_elses" else None
    r = await c.get(f"/api/connect/linkedin/callback?state={state}&status={status}&connected_account_id=ca_1", follow_redirects=False)
    assert r.headers["location"] == "/settings/connections?connect=failed"
    assert not await get_db().connections.find_one({"provider": "linkedin"})


async def test_expired_linkedin_asks_to_reconnect_and_content_falls_back(fake):
    c, ws = await setup_owner()
    state = await connect(c, fake)
    await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1")
    fake.post_ok = False
    conn = await get_db().connections.find_one({"provider": "linkedin"})
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post(ws["id"], conn, "hi")
    assert e.value.code == "reconnect"


async def test_missing_person_id_fails_loudly_not_a_bad_post(fake):
    c, ws = await setup_owner()
    state = await connect(c, fake)
    await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1")
    fake.me = {"headline": "Advisor"}
    conn = await get_db().connections.find_one({"provider": "linkedin"})
    with pytest.raises(vendors.AppError):
        await vendors.linkedin_post(ws["id"], conn, "hi")
    assert not hasattr(fake, "post_body")


async def test_old_direct_connection_must_reconnect_after_switching(fake):
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post("ws", {"_id": "x", "provider": "linkedin", "tokens": "..."}, "hi")
    assert e.value.code == "reconnect"


async def test_composio_down_is_a_clean_error(fake):
    c, ws = await setup_owner()
    fake.down = True
    r = await c.get("/api/connect/linkedin/start")
    assert r.status_code == 502 and "Composio" in r.json()["error"]["message"]


def test_production_config_needs_the_key(monkeypatch):
    monkeypatch.setattr(settings, "QA_MODE", False)
    monkeypatch.setattr(settings, "vendor_mode", lambda n: "composio" if n == "linkedin" else "fake")
    monkeypatch.setattr(settings, "COMPOSIO_API_KEY", "")
    out = settings.problems()
    assert any("needs COMPOSIO_API_KEY" in x for x in out)
    assert not any("VENDOR_LINKEDIN must be" in x for x in out)      # composio is a valid LinkedIn mode


async def test_an_account_that_turns_active_a_moment_later_still_connects(fake):
    c, ws = await setup_owner()
    state = await connect(c, fake)
    fake.status = ["INITIATED", "INITIATED", "ACTIVE"]
    r = await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1", follow_redirects=False)
    assert r.headers["location"] == "/settings/connections?connected=linkedin"


async def test_our_own_auth_config_goes_with_the_session_not_the_link(fake, monkeypatch):
    monkeypatch.setattr(settings, "COMPOSIO_LINKEDIN_AUTH_CONFIG", "ac_123")
    c, ws = await setup_owner()
    await connect(c, fake)
    assert fake.session_body["auth_configs"] == {"linkedin": "ac_123"}
    assert "auth_config_id" not in fake.link_body


async def test_profile_returned_as_json_text_still_finds_the_person(fake):
    import json as _json
    c, ws = await setup_owner()
    state = await connect(c, fake)
    await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1")
    fake.me = _json.dumps({"sub": "XyZ789", "name": "Priya Mehta"})
    conn = await get_db().connections.find_one({"provider": "linkedin"})
    out = await vendors.linkedin_post(ws["id"], conn, "hello")
    assert out["status"] == "posted" and fake.post_body["arguments"]["author"] == "urn:li:person:XyZ789"


async def test_an_approved_post_goes_up_with_its_picture_and_without_its_label(fake, monkeypatch):
    """Staging, 9 Dec: the approved post went to LinkedIn as text only; its picture was left behind."""
    c, w = await setup_owner()
    ws = w["id"]
    state = await connect(c, fake)
    await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1", follow_redirects=False)
    monkeypatch.setattr(vendors, "mode", lambda name: "composio" if name == "linkedin" else "fake")
    from app.core import limits
    async def on(ctx, key):
        return True if key == "linkedin_posting" else await real_get(ctx, key)
    real_get = limits.get
    monkeypatch.setattr(limits, "get", on)
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 64
    key = await vendors.storage_put(ws, "post-1.png", png, "image/png", count=False)
    db = get_db()
    up = {"_id": "up_pic", "workspace_id": ws, "key": key, "name": "Post 1 image", "kind": "content_image"}
    await db.uploads.insert_one(up)
    await db.content_pieces.insert_one({"_id": "cp_1", "workspace_id": ws, "week": "2026-W50", "key": f"{ws}:k1", "title": "Good work, still losing money",
                                        "hook": "Good technical work does not, on its own, make a delivery centre profitable.",
                                        "body": "Good technical work does not, on its own, make a delivery centre profitable.\n\nSend me a message.",
                                        "status": "draft", "image_upload_id": "up_pic", "channel": "linkedin", "planned_for": "2026-12-10"})
    out = await act(c, "content.publish", {"id": "cp_1"})
    assert out["status"] == "posted", out
    assert fake.upload_req["tool_slug"] == "LINKEDIN_CREATE_LINKED_IN_POST" and fake.upload_req["mimetype"] == "image/png"
    assert fake.put == ("image/png", png)
    assert fake.post_body["arguments"]["images"] == [{"name": "Good work, still losing money.png", "mimetype": "image/png",
                                                      "s3key": "projects/pr_1/requests/linkedin/post.png"}]
    assert fake.post_body["arguments"]["commentary"].startswith("Good technical work")      # the label isn't posted


async def test_a_picture_that_does_not_go_up_means_nothing_is_posted(fake, monkeypatch):
    c, w = await setup_owner()
    ws = w["id"]
    state = await connect(c, fake)
    await c.get(f"/api/connect/linkedin/callback?state={state}&status=success&connected_account_id=ca_1", follow_redirects=False)
    from app.core import limits
    real_get = limits.get
    async def on(ctx, key):
        return True if key == "linkedin_posting" else await real_get(ctx, key)
    monkeypatch.setattr(limits, "get", on)
    key = await vendors.storage_put(ws, "post-1.png", b"png", "image/png", count=False)
    db = get_db()
    await db.uploads.insert_one({"_id": "up_pic2", "workspace_id": ws, "key": key, "name": "Post 1 image", "kind": "content_image"})
    await db.content_pieces.insert_one({"_id": "cp_2", "workspace_id": ws, "week": "2026-W50", "key": f"{ws}:k2", "title": "T", "hook": "H",
                                        "body": "H\n\nBody", "status": "draft", "image_upload_id": "up_pic2", "channel": "linkedin",
                                        "planned_for": "2026-12-10"})
    real = composio._call
    async def no_upload(method, path, body=None, what="LinkedIn"):
        if path == "/files/upload/request":
            raise composio.AppError("vendor_failed", "nope", 502)
        return await real(method, path, body, what)
    monkeypatch.setattr(composio, "_call", no_upload)
    out = await act(c, "content.publish", {"id": "cp_2"})
    assert out["status"] == "ready_to_post" and "picture" in out["error"]
    assert not hasattr(fake, "post_body")
