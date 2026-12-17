"""17 Dec: a participant with no levels gets three suggested by the AI, with fees, marked as suggestions until they save their own.
Made-up data only."""
from app.core.context import system_ctx
from app.db import get_db
from app.domain.event import levels_suggest
from app.integrations import llm
from tests.conftest import act
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

OFFERS = [{"name": "Plant decision review", "what": "Two weeks on how plant decisions get approved.", "monthly": False},
          {"name": "Decision rights programme", "what": "Four months moving decisions to the plant.", "monthly": False},
          {"name": "Operating partner", "what": "A monthly review with the plant head.", "monthly": True}]


async def _no_levels(offers=None):
    c, ws = await _participant()
    ch = {"levels": []}
    if offers is not None:
        ch.update({"setup.brief": {"headline": "Plant decisions for family-owned manufacturers", "offers": offers}, "setup.brief_version": 1})
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": ch})
    return c, ws


async def _levels(ws):
    return (await get_db().workspaces.find_one({"_id": ws["_id"]}))["levels"]


async def test_no_levels_the_proposal_suggests_three_from_the_niche_offers_and_says_so():
    c, ws = await _no_levels(OFFERS)
    await _make(c, "client_brief")
    _, g = await _make(c, "proposal")
    assert g["status"] == "ready", g.get("questions")
    lv = await _levels(ws)
    assert [x["name"] for x in lv] == [o["name"] for o in OFFERS] and all(x["suggested"] and x["fee_paise"] for x in lv)
    assert lv[2]["monthly"] and lv[1]["fee_paise"] > lv[0]["fee_paise"]
    assert any("suggestions from the AI" in n and "Settings › Levels" in n for n in g["version"]["notes"])
    assert (await act(c, "event.list"))["levels_suggested"] is True


async def test_a_price_written_in_the_niche_recommendation_is_kept_exactly():
    offers = [dict(OFFERS[0], fee_low_rupees=212000), dict(OFFERS[1], fee_low_rupees=1130000), OFFERS[2]]
    c, ws = await _no_levels(offers)
    await _make(c, "proposal")
    lv = await _levels(ws)
    assert [x["fee_paise"] for x in lv[:2]] == [21200000, 113000000] and lv[2]["suggested"]


async def test_with_no_documents_at_all_a_plain_ladder_is_suggested():
    c, ws = await _no_levels()
    await _make(c, "client_brief")
    _, g = await _make(c, "fee_sheet", dict(INPUTS["fee_sheet"], fees=[]))
    assert g["status"] == "ready", g.get("questions")
    assert len(await _levels(ws)) == 3


async def test_saving_the_levels_makes_them_theirs_and_the_note_goes():
    c, ws = await _no_levels(OFFERS)
    await _make(c, "client_brief")
    await _make(c, "proposal")
    lv = (await act(c, "levels.get"))["levels"]
    lv[0]["fee_paise"] = 17500000
    await act(c, "levels.save", {"levels": lv})
    mine = await _levels(ws)
    assert not any(x.get("suggested") for x in mine) and mine[0]["fee_paise"] == 17500000
    _, g = await _make(c, "proposal")
    assert not any("suggestions from the AI" in n for n in g["version"]["notes"])
    assert (await act(c, "event.list"))["levels_suggested"] is False


async def test_their_own_levels_are_never_replaced():
    c, ws = await _participant()
    before = await _levels(ws)
    await _make(c, "proposal")
    assert await _levels(ws) == before


async def test_if_the_ai_cannot_answer_the_document_asks_as_before(monkeypatch):
    async def nothing(*a, **k):
        return {}, {"cost_paise": 0}
    monkeypatch.setattr(llm, "complete_json", nothing)
    c, ws = await _no_levels(OFFERS)
    await act(c, "event.create", {"key": "fee_sheet", "inputs": {}})
    from tests.conftest import run_research
    await run_research()
    g = await act(c, "event.get", {"key": "fee_sheet"})
    assert g["status"] == "needs_more" and await _levels(ws) == []


def test_only_a_real_ladder_is_kept():
    row = lambda n, fee, m=False: {"name": n, "gets": "x", "fee_rupees": fee, "monthly": m, "why": "y"}
    got = levels_suggest.clean({"levels": [row("Level 1: Review", 148000), row("Programme", 612000), row("Retainer", 81000, True)]}, {})
    assert [x["name"] for x in got] == ["Review", "Programme", "Retainer"]
    assert [x["fee_paise"] // 100 for x in got] == [150000, 600000, 80000]          # round figures
    assert levels_suggest.clean({"levels": [row("A", 500000), row("B", 200000), row("C", 1)]}, {}) == []
    assert levels_suggest.clean({"levels": [row("A", 100000)]}, {}) == [] and levels_suggest.clean({}, {}) == []
    brief = {"offers": [{"name": "Review", "fee_low_rupees": 150000, "fee_high_rupees": 200000}, {"name": "Programme", "fee_low_rupees": 600000}]}
    got = levels_suggest.clean({"levels": [row("Review", 175000), row("Programme", 650000), row("Retainer", 81000, True)]}, brief)
    assert [x["fee_paise"] // 100 for x in got] == [175000, 600000, 80000]          # inside their range kept; outside it, their price


async def test_a_niche_recommendation_with_three_prices_replaces_suggested_levels():
    from app.domain.event import brain_docs
    c, ws = await _no_levels(OFFERS)
    await _make(c, "proposal")
    priced = [dict(o, fee_low_rupees=f) for o, f in zip(OFFERS, (200000, 900000, 100000))]
    await brain_docs._apply(system_ctx(ws["_id"]), "niche", {"headline": "Plant decisions", "offers": priced}, {"name": "niche.pdf"})
    lv = await _levels(ws)
    assert [x["fee_paise"] // 100 for x in lv] == [200000, 900000, 100000] and not any(x.get("suggested") for x in lv)
