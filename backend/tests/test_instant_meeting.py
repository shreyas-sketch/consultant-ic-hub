"""Instant meetings from the Calendar: a Meet started now (or a pasted link), the notetaker sent in at once, and the call
written up as any booked call is. Internal meetings never become a lead, a client or a client message."""
from app.core.context import system_ctx
from app.db import get_db
from tests.conftest import act
from tests.test_lead_flow import _setup


async def _calendar(c, w):
    st = next(t for t in await act(c, "session_types.list") if t["key"] == "discovery")
    me = st["host_ids"][0]
    await get_db().connections.insert_one({"_id": "gm-i", "workspace_id": w["_id"], "provider": "gmail", "user_id": me,
                                           "account": "me@practice.in", "deleted_at": None})
    return me


async def test_start_a_meet_now_with_a_client_sends_the_notetaker_at_once_and_skips_prep():
    c, w, ctx = await _setup()
    await _calendar(c, w)
    contact = await ctx.data.contacts.insert({"name": "Kavya Rao", "first_name": "Kavya", "email": "kavya@firm.in"})
    r = await act(c, "sessions.instant", {"mode": "start", "contact_id": contact["_id"], "minutes": 30, "notify": ["email"]})
    assert r["meet_link"].startswith("https://meet.google.com/") and r["notetaker"] == "scheduled" and r["sent"] == ["email"]
    s = await ctx.data.sessions.get(r["session_id"])
    assert s["type_key"] == "instant" and s["notetaker"]["bot_id"] and s["prep_at"] and s["starting_emitted"]
    pr = await ctx.data.projects.get(r["project_id"])
    assert pr["contact_ids"] == [contact["_id"]] and not pr.get("internal")
    assert await get_db().events.find_one({"type": "session.scheduled", "project_id": pr["_id"]})      # the journey moves on
    assert await get_db().messages.find_one({"project_id": pr["_id"], "channel": "email", "kind": "booking"})
    week = await act(c, "calendar.list", {"date_from": s["start"].isoformat() if hasattr(s["start"], "isoformat") else s["start"],
                                          "date_to": s["end"].isoformat() if hasattr(s["end"], "isoformat") else s["end"]})
    assert any(i.get("id") == s["_id"] for i in week)                  # a call with no session type shows on the week
    assert (await act(c, "projects.get", {"id": pr["_id"]}))["id"] == pr["_id"]
    from app.workers.jobs import j_sessions
    await j_sessions()
    assert not await get_db().events.find_one({"type": "session.starting", "payload.session_id": s["_id"]})
    assert not await get_db().messages.find_one({"project_id": pr["_id"], "kind": "reminder"})


async def test_an_internal_meeting_lands_on_one_archived_place_and_never_asks_a_client():
    c, w, ctx = await _setup()
    await _calendar(c, w)
    a = await act(c, "sessions.instant", {"mode": "start"})
    b = await act(c, "sessions.instant", {"mode": "link", "url": "https://meet.google.com/abc-defg-hij"})
    assert a["internal"] and a["project_id"] == b["project_id"]
    pr = await ctx.data.projects.get(a["project_id"])
    assert pr["internal"] and pr["archived"] and not pr["contact_ids"]
    assert not await get_db().events.find_one({"project_id": pr["_id"], "type": {"$in": ["session.scheduled", "project.created"]}})
    out = await act(c, "client_tasks.assign", {"project_id": pr["_id"], "title": "Share the deck"}, status=400)
    assert "no client" in str(out)


async def test_links_the_notetaker_cant_join_are_refused_plainly():
    c, w, ctx = await _setup()
    r = await act(c, "sessions.instant", {"mode": "link", "url": "https://us02web.zoom.us/j/123"}, status=400)
    assert "Zoom" in str(r)
    r = await act(c, "sessions.instant", {"mode": "link", "url": "http://example.com/x"}, status=400)
    assert "https://" in str(r)
    r = await act(c, "sessions.instant", {"mode": "start"}, status=409)            # no calendar connected
    assert "Connect Google Calendar" in str(r)


async def test_a_contact_from_another_practice_is_not_found():
    c, w, ctx = await _setup()
    await _calendar(c, w)
    theirs = await system_ctx("someone-else").data.contacts.insert({"name": "Not yours", "email": "x@y.in"})
    await act(c, "sessions.instant", {"mode": "start", "contact_id": theirs["_id"]}, status=404)
    assert not await get_db().sessions.find_one({"contact_id": theirs["_id"]})


async def test_a_call_that_runs_long_is_waited_for_not_given_up_on(monkeypatch):
    """An instant call has no real end: while the notetaker is still in the call, the poller waits instead of writing
    "add your notes" and then skipping the real transcript."""
    from datetime import timedelta
    from app.core.util import now
    from app.integrations import vendors
    from app.workers.jobs import j_notetaker
    c, w, ctx = await _setup()
    await _calendar(c, w)
    r = await act(c, "sessions.instant", {"mode": "start", "minutes": 30})
    await get_db().sessions.update_one({"_id": r["session_id"]}, {"$set": {"end": now() - timedelta(minutes=90)}})

    async def nothing_yet(bot_id):
        return ""

    async def still_in(bot_id):
        return {"code": "in_call_recording", "sub_code": None, "since": None, "recorded": True}
    monkeypatch.setattr(vendors, "meetbot_transcript", nothing_yet)
    monkeypatch.setattr(vendors, "meetbot_state", still_in)
    await j_notetaker()
    s = await get_db().sessions.find_one({"_id": r["session_id"]})
    assert not s["notetaker"].get("gave_up") and not s["notetaker"].get("written")


async def test_a_notetaker_left_in_the_waiting_room_is_explained_and_asks_for_notes_at_once(monkeypatch):
    from app.integrations import vendors
    from app.workers.jobs import j_notetaker
    c, w, ctx = await _setup()
    await _calendar(c, w)
    r = await act(c, "sessions.instant", {"mode": "start", "minutes": 30})
    state = {"code": "in_waiting_room", "sub_code": None, "since": "2026-01-01T00:00:00Z", "recorded": False}

    async def where(bot_id):
        return dict(state)

    async def no_text(bot_id):
        return ""
    monkeypatch.setattr(vendors, "meetbot_state", where)
    monkeypatch.setattr(vendors, "meetbot_transcript", no_text)
    await j_notetaker()
    await j_notetaker()
    nudges = await get_db().notifications.find({"workspace_id": w["_id"], "body": {"$regex": "click Admit"}}).to_list(None)
    assert len(nudges) == 1                                                  # told once to let it in
    state.update(code="done", sub_code="timeout_exceeded_waiting_room")
    await j_notetaker()
    s = await get_db().sessions.find_one({"_id": r["session_id"]})
    assert s["notetaker"]["gave_up"] and "nobody admitted it" in s["notetaker"]["why"]
    assert await get_db().tasks.find_one({"workspace_id": w["_id"], "title": {"$regex": "Add your notes"}})
