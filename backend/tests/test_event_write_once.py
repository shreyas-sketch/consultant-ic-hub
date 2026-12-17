"""Written once only: the documents a host limits can be written once per participant; editing by hand still works, and a
host can allow one more for one person. Made-up data."""
from app.db import get_db
from tests.conftest import act, login, run_research
from tests.test_event_work import _make, _participant


async def _host():
    await get_db().invites.insert_one({"_id": "i-host-w1", "phone": "+919800000312", "name": "Host Person", "status": "invited", "via": "event",
                                       "event": {"role": "host", "group": ""}})
    return await login("+919800000312", "Host Person", invited=False)


async def test_a_limited_document_is_written_once_and_edited_by_hand_after():
    c, ws = await _participant()
    host = await _host()
    me = (await host.get("/api/event-room/me")).json()
    assert me["settings"]["write_once"] == ["meeting_brief", "diagnostic", "proposal"]           # the default
    assert (await host.post("/api/event-room/settings", json={"write_once": ["origin_story", "nonsense"]})).status_code == 200
    assert (await host.get("/api/event-room/me")).json()["settings"]["write_once"] == ["origin_story"]

    assert (await act(c, "event.get", {"key": "origin_story"}))["writes_left"] == 1
    _, g = await _make(c, "origin_story")
    assert g["status"] == "ready" and g["writes_left"] == 0
    for name in ("event.regenerate", "event.create"):
        out = await act(c, name, {"key": "origin_story", "instruction": "make it shorter"}, status=409)
        assert out["error"]["code"] == "written_once" and "Edit the text" in out["error"]["message"]
    await act(c, "event.edit_section", {"key": "origin_story", "output": "page", "section": "help_line", "value": "A new headline"})
    assert (await act(c, "event.get", {"key": "origin_story"}))["version"]["outputs"]["page"]["help_line"] == "A new headline"
    assert (await act(c, "event.get", {"key": "client_brief"}))["writes_left"] is None              # not on the list: no limit

    # One more, for this participant only.
    assert (await host.post(f"/api/event-room/participant/{ws['_id']}", json={"allow_rewrite": "origin_story"})).status_code == 200
    assert (await act(c, "event.get", {"key": "origin_story"}))["writes_left"] == 1
    await act(c, "event.regenerate", {"key": "origin_story", "instruction": "make it shorter"})
    await run_research()
    g = await act(c, "event.get", {"key": "origin_story"})
    assert len(g["versions"]) == 2 and g["writes_left"] == 0

    # Taken off the list: written again freely.
    await host.post("/api/event-room/settings", json={"write_once": []})
    assert (await act(c, "event.get", {"key": "origin_story"}))["writes_left"] is None


async def test_questions_and_a_document_written_before_the_limit_count_correctly():
    c, ws = await _participant()
    out, g = await _make(c, "origin_story", inputs={})                    # thin notes: questions, nothing written
    await get_db().admin_settings.update_one({"_id": "event"}, {"$set": {"write_once": ["origin_story"]}}, upsert=True)
    assert (await act(c, "event.get", {"key": "origin_story"}))["writes_left"] == 1
    # A document written before the count existed counts as written once.
    await get_db().event_docs.update_one({"workspace_id": ws["_id"], "feature": "origin_story"}, {"$set": {"versions": [{"n": 1}]}, "$unset": {"writes": ""}})
    assert (await act(c, "event.get", {"key": "origin_story"}))["writes_left"] == 0


async def test_only_a_host_sets_the_list_or_allows_another():
    c, ws = await _participant()
    assert (await c.post("/api/event-room/settings", json={"write_once": []})).status_code in (401, 403)
    assert (await c.post(f"/api/event-room/participant/{ws['_id']}", json={"allow_rewrite": "proposal"})).status_code in (401, 403)
    host = await _host()
    assert (await host.post(f"/api/event-room/participant/{ws['_id']}", json={"allow_rewrite": "nothing"})).status_code == 400
