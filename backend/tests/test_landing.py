"""The public sales page: shown at / to visitors without a session, never to signed-in users or client domains."""
from app.api.routes import frontend
from tests.conftest import client, login


def _build(tmp_path, monkeypatch):
    for page in ("index.html", "client.html", "landing.html"):
        (tmp_path / page).write_text(f"<html><head></head><body>{page}</body></html>")
    monkeypatch.setattr(frontend, "FRONTEND", str(tmp_path))
    frontend._html.cache_clear()


async def test_visitor_gets_sales_page_at_root(tmp_path, monkeypatch):
    _build(tmp_path, monkeypatch)
    async with client() as c:
        r = await c.get("/")
        assert r.status_code == 200 and "landing.html" in r.text
        assert r.headers["cache-control"] == "no-cache"
        assert "landing.html" in (await c.get("/welcome")).text
        # Every other app path still gets the app, which sends visitors to /login itself.
        assert "index.html" in (await c.get("/login")).text
        assert "index.html" in (await c.get("/signup")).text
        assert "index.html" in (await c.get("/projects")).text


async def test_signed_in_user_gets_the_app_at_root(tmp_path, monkeypatch):
    _build(tmp_path, monkeypatch)
    c = await login("+919811100001")
    assert "index.html" in (await c.get("/")).text
    assert "landing.html" in (await c.get("/welcome")).text


async def test_client_pages_never_get_the_sales_page(tmp_path, monkeypatch):
    _build(tmp_path, monkeypatch)
    async with client() as c:
        assert "client.html" in (await c.get("/c/some-practice/proof")).text


async def test_missing_sales_page_falls_back_to_app(tmp_path, monkeypatch):
    _build(tmp_path, monkeypatch)
    (tmp_path / "landing.html").unlink()
    async with client() as c:
        assert "index.html" in (await c.get("/")).text


async def test_replay_pages_under_an(tmp_path, monkeypatch):
    """/an/... is the replay of the demo: the same app and client pages, never indexed, the recording served as a file."""
    _build(tmp_path, monkeypatch)
    (tmp_path / "an").mkdir()
    (tmp_path / "an" / "replay.json").write_text('{"entries": []}')
    async with client() as c:
        for path in ("/an", "/an/", "/an/approvals", "/an/projects/abc", "/an/signup", "/an/_"):
            r = await c.get(path)
            assert r.status_code == 200 and "index.html" in r.text, path
            assert '<meta name="robots" content="noindex">' in r.text
        r = await c.get("/an/c/akshat-dani-consulting/form/enquiry-1")
        assert "client.html" in r.text and "noindex" in r.text
        assert (await c.get("/an/replay.json")).json() == {"entries": []}
        # Elsewhere nothing changes.
        assert "noindex" not in (await c.get("/projects")).text
        assert "client.html" in (await c.get("/c/x/proof")).text
