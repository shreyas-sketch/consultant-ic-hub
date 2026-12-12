"""LinkedIn live posting against a simulated LinkedIn: the Posts API as documented on Microsoft Learn
(201 + x-restli-id, 426 for a version that isn't active, little-text escaping), plus the bad days:
expired connection, no refresh token, timeouts, refusals."""
import httpx
import pytest

from app.core import settings
from app.integrations import vendors
from app.integrations.vendors import little_text, linkedin_versions

ACTIVE = {"202610", "202609"}      # what our fake LinkedIn accepts


def fake_linkedin(calls, posts=201, me=200, raise_on=None):
    def handler(req: httpx.Request):
        calls.append(req)
        if raise_on and raise_on in str(req.url):
            raise httpx.ConnectTimeout("timed out", request=req)
        if req.url.path == "/v2/userinfo":
            return httpx.Response(me, json={"sub": "abc123"} if me == 200 else {})
        if req.url.path == "/rest/images":
            return httpx.Response(200, json={"value": {"uploadUrl": "https://www.linkedin.com/dms-uploads/img1?sig=x",
                                                       "image": "urn:li:image:C4E10AQ"}})
        if req.url.path.startswith("/dms-uploads/"):
            return httpx.Response(201)
        if req.url.path == "/rest/posts":
            for h in ("LinkedIn-Version", "X-Restli-Protocol-Version", "Authorization"):
                if h not in req.headers:
                    return httpx.Response(400, json={"code": "VERSION_MISSING"})
            if req.headers["LinkedIn-Version"] not in ACTIVE:
                return httpx.Response(426, json={"code": "NONEXISTENT_VERSION"})
            if posts == 201:
                return httpx.Response(201, headers={"x-restli-id": "urn:li:share:7001"})
            return httpx.Response(posts, json={"message": "nope"})
        if "accessToken" in str(req.url):
            return httpx.Response(400, json={"error": "invalid_grant"})
        return httpx.Response(404)
    return handler


@pytest.fixture
def live(monkeypatch):
    calls = []
    state = {"handler": fake_linkedin(calls)}
    real = httpx.AsyncClient

    def client(*a, **kw):
        kw["transport"] = httpx.MockTransport(lambda r: state["handler"](r))
        return real(*a, **kw)
    monkeypatch.setattr(vendors.httpx, "AsyncClient", client)
    monkeypatch.setattr(vendors, "mode", lambda name: "live")
    monkeypatch.setattr(settings, "LINKEDIN_VERSION", "")
    import app.core.util as util
    monkeypatch.setattr(vendors, "now", lambda: util.now().replace(year=2026, month=12, day=2))
    return calls, state


def conn(expired=False, refresh=None):
    from datetime import timedelta
    # The same clock the code checks expiry with (the fixture pins vendors.now to a fixed day for the version list).
    tok = {"access_token": "tok", "expires_at": (vendors.now() + timedelta(days=-1 if expired else 30)).isoformat()}
    if refresh:
        tok["refresh_token"] = refresh
    return {"_id": "c1", "provider": "linkedin", "tokens": vendors.encrypt(tok)}


def test_little_text_escapes_every_reserved_character():
    s = "Growth (in 2026) is #1 for @founders: a*b_c ~ [x] {y} <z> | back\\slash"
    out = little_text(s)
    for ch in "()#@*_~[]{}<>|":
        assert "\\" + ch in out
    assert "\\\\slash" in out
    assert little_text("plain words, commas. ok!") == "plain words, commas. ok!"


async def test_posts_with_the_documented_request_and_reads_the_post_urn(live):
    calls, _ = live
    r = await vendors.linkedin_post("ws", conn(), "Pricing (part 2) #consulting")
    assert r == {"status": "posted", "post_id": "urn:li:share:7001", "url": "https://www.linkedin.com/feed/update/urn:li:share:7001/"}
    post = [c for c in calls if c.url.path == "/rest/posts"][-1]
    import json
    body = json.loads(post.content)
    assert body["author"] == "urn:li:person:abc123" and body["lifecycleState"] == "PUBLISHED"
    assert body["commentary"] == "Pricing \\(part 2\\) \\#consulting"
    assert post.headers["X-Restli-Protocol-Version"] == "2.0.0"


async def test_steps_back_when_linkedin_says_the_version_is_not_active(live):
    calls, _ = live
    assert linkedin_versions() == ["202610", "202609", "202608"]
    await vendors.linkedin_post("ws", conn(), "hi")
    assert [c.headers["LinkedIn-Version"] for c in calls if c.url.path == "/rest/posts"] == ["202610"]
    ACTIVE.discard("202610")
    try:
        calls.clear()
        r = await vendors.linkedin_post("ws", conn(), "hi")
        assert r["status"] == "posted"
        assert [c.headers["LinkedIn-Version"] for c in calls if c.url.path == "/rest/posts"] == ["202610", "202609"]
    finally:
        ACTIVE.add("202610")


async def test_old_pinned_version_fails_cleanly(live, monkeypatch):
    monkeypatch.setattr(settings, "LINKEDIN_VERSION", "202405")
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post("ws", conn(), "hi")
    assert e.value.code == "vendor_failed"


@pytest.mark.parametrize("status", [400, 422, 429, 500, 503])
async def test_refusals_never_report_a_post(live, status):
    calls, state = live
    state["handler"] = fake_linkedin(calls, posts=status)
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post("ws", conn(), "hi")
    assert e.value.code == "vendor_failed"


async def test_revoked_connection_asks_to_reconnect(live):
    calls, state = live
    state["handler"] = fake_linkedin(calls, me=401)
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post("ws", conn(), "hi")
    assert e.value.code == "reconnect" and "Reconnect" in e.value.message


async def test_expired_token_without_refresh_token_asks_to_reconnect_not_500(live):
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post("ws", conn(expired=True), "hi")
    assert e.value.code == "reconnect"


async def test_failed_refresh_asks_to_reconnect(live):
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post("ws", conn(expired=True, refresh="r1"), "hi")
    assert e.value.code == "reconnect"


@pytest.mark.parametrize("where", ["userinfo", "rest/posts"])
async def test_network_timeouts_are_clean_errors(live, where):
    calls, state = live
    state["handler"] = fake_linkedin(calls, raise_on=where)
    with pytest.raises(vendors.AppError) as e:
        await vendors.linkedin_post("ws", conn(), "hi")
    assert e.value.code == "vendor_failed" and "reached" in e.value.message


async def test_a_post_with_a_picture_uploads_it_and_names_it_in_the_post(live):
    calls, _ = live
    import json
    r = await vendors.linkedin_post("ws", conn(), "Hook line", {"name": "p.png", "mimetype": "image/png", "data": b"PNG"})
    assert r["status"] == "posted"
    init = next(c for c in calls if c.url.path == "/rest/images")
    assert json.loads(init.content) == {"initializeUploadRequest": {"owner": "urn:li:person:abc123"}}
    put = next(c for c in calls if c.url.path.startswith("/dms-uploads/"))
    assert put.method == "PUT" and put.content == b"PNG"
    body = json.loads([c for c in calls if c.url.path == "/rest/posts"][-1].content)
    assert body["content"] == {"media": {"id": "urn:li:image:C4E10AQ"}}
