"""Day 2 morning (17 Dec 2026): the Client Brief and the Meeting Brief stop at most once, then write. Made-up data."""
from app.db import get_db
from app.domain.event import engine
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant


async def _bare(**kw):
    """A new account as it is at the event: no profile details, no levels, no Brain documents."""
    c, ws = await _participant(**kw)
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"profile": {}, "levels": []}, "$unset": {"setup": ""}})
    return c, ws


async def test_a_new_account_gets_both_briefs_on_the_first_press():
    c, _ = await _bare()
    for key in ("client_brief", "meeting_brief"):
        _, g = await _make(c, key)
        assert g["status"] == "ready", (key, g["questions"])


async def test_a_short_answer_never_stops_either_brief():
    c, _ = await _bare()
    _, g = await _make(c, "client_brief", {**INPUTS["client_brief"], "problem": "Late decisions"})
    assert g["status"] == "ready", g["questions"]
    _, g = await _make(c, "meeting_brief", {**INPUTS["meeting_brief"], "insight": "Approvals are slow", "questions": INPUTS["meeting_brief"]["questions"][:4]})
    assert g["status"] == "ready", g["questions"]


async def test_elsewhere_a_short_answer_is_asked_about_once_then_written_from():
    c, _ = await _participant()
    short = {**INPUTS["origin_story"], "tension": "It cost us people"}
    _, g = await _make(c, "origin_story", short)
    assert g["status"] == "needs_more" and len(g["questions"]) == 1
    _, g = await _make(c, "origin_story", short)
    assert g["status"] == "ready"


async def test_every_empty_box_is_asked_for_in_one_go():
    c, _ = await _bare()
    await _make(c, "client_brief")
    _, g = await _make(c, "meeting_brief", {})
    assert g["status"] == "needs_more" and len(g["questions"]) == 4          # next step, first line, insight, questions: never two rounds
    _, g = await _make(c, "meeting_brief")
    assert g["status"] == "ready"


async def test_a_company_nobody_can_find_is_asked_about_once_then_written(monkeypatch):
    async def nothing(*a, **k):
        return {"facts": [], "found": False, "unsure": True}
    monkeypatch.setattr(engine, "research", nothing)
    c, _ = await _bare()
    inputs = {k: v for k, v in INPUTS["client_brief"].items() if k != "website"}
    _, g = await _make(c, "client_brief", inputs)
    assert g["status"] == "needs_more" and len(g["questions"]) == 1 and "website" in g["questions"][0]
    _, g = await _make(c, "client_brief", inputs)
    assert g["status"] == "ready"
