"""The Research Analyst finds podcasts, events and exhibitions on the web; the Book and PR Manager pitches each with the book.

Only what the searches really returned goes on the list, an organiser's email only from the opportunity's own site,
and nothing is sent without the consultant's OK. Fifty practices pressing Find at once each get one search."""
import asyncio

from app.db import get_db
from app.workers.research import drain
from tests.conftest import act
from tests.test_consultants_office import office_jobs, office_owner, pending

BRIEF = {"positioning": "Delivery turnarounds for IT services firms whose releases keep slipping",
         "who": {"locations": ["Pune, India"], "segments": [{"name": "IT services firms"}]}}


async def _practice(phone):
    c, ws = await office_owner(phone)
    await get_db().workspaces.update_one({"_id": ws["id"]}, {"$set": {"setup.brief": BRIEF}})
    await act(c, "book.save", {"title": "Release Slips", "link": "https://example.com/release-slips"})
    return c, ws


async def test_found_opportunities_are_only_what_the_search_returned_and_are_pitched_with_the_book():
    c, ws = await _practice("+919822200701")
    run_id = (await act(c, "opportunities.find"))["run_id"]
    assert (await act(c, "opportunities.find"))["run_id"] == run_id          # pressed twice: one search
    await drain()
    run = await act(c, "research.run", {"id": run_id})
    assert run["run"]["status"] == "done", run["run"]
    items = {o["name"]: o for o in (await act(c, "opportunities.list"))["items"]}
    # The fourth answer's site never came back from a search: it is not on the list.
    assert set(items) == {"The Operators' Hour", "Leaders Summit Pune, India", "Industry Expo"}
    pod, summit, expo = items["The Operators' Hour"], items["Leaders Summit Pune, India"], items["Industry Expo"]
    assert pod["kind"] == "podcast" and pod["contact_email"] == "guests@operatorshour.example"
    assert summit["contact_email"] == "" and "check it before sending" in summit["notes"]     # an address on another site
    assert expo["kind"] == "exhibition" and expo["contact_page"] == "https://industryexpo.example/contact"
    assert all(o["status"] == "idea" and o["source"] == "found by your Research Analyst" for o in items.values())

    await office_jobs()          # the dispatcher hands the new ones to the Book and PR Manager
    items = {o["name"]: o for o in (await act(c, "opportunities.list"))["items"]}
    assert all(o["status"] == "pitch_drafted" for o in items.values())
    assert all("https://example.com/release-slips" in o["pitch"]["body"] and "Release Slips" in o["pitch"]["body"] for o in items.values())
    assert "Speaker idea" in items["Industry Expo"]["pitch"]["subject"]
    ap = await pending(c, "opportunities.send_pitch")
    assert [a["args"]["id"] for a in ap] == [pod["id"]]        # only the one with the organiser's email waits to be sent

    # Searching again never adds the same ones twice.
    await act(c, "opportunities.find")
    await drain()
    assert len((await act(c, "opportunities.list"))["items"]) == 3


async def test_the_brief_is_needed_and_a_spent_budget_stops_the_search_with_a_plain_reason():
    c, ws = await office_owner("+919822200702")
    await get_db().workspaces.update_one({"_id": ws["id"]}, {"$unset": {"setup.brief": ""}})
    r = await act(c, "opportunities.find", status=409)
    assert "Practice Brief" in r["error"]["message"]
    await get_db().workspaces.update_one({"_id": ws["id"]}, {"$set": {"setup.brief": BRIEF}})
    from app.core import limits
    await limits.add_ai_cost(ws["id"], None, 10_000_000_00)
    run_id = (await act(c, "opportunities.find"))["run_id"]
    await drain()
    run = (await act(c, "research.run", {"id": run_id}))["run"]
    assert run["status"] == "failed" and "AI budget" in run["summary"]
    assert not (await act(c, "opportunities.list"))["items"]


async def test_many_practices_pressing_find_together_each_get_their_own_list():
    """Event day: every practice searches at once; each run is claimed by one worker and fills only its own list."""
    practices = [await _practice(f"+9198222008{i:02d}") for i in range(6)]
    runs = await asyncio.gather(*(act(c, "opportunities.find") for c, _ in practices))
    assert len({r["run_id"] for r in runs}) == 6
    from app.workers.research import Runner
    r = Runner(concurrency=4, worker="test-worker").start()
    for _ in range(100):
        if not await get_db().research_runs.count_documents({"kind": "opportunities", "status": "running"}):
            break
        await asyncio.sleep(0.05)
    await r.stop()
    for c, ws in practices:
        assert len((await act(c, "opportunities.list"))["items"]) == 3
    assert await get_db().research_runs.count_documents({"kind": "opportunities", "status": "done"}) >= 6
