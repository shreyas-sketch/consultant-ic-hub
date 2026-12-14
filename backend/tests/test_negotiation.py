"""The Negotiation Prep Pack (feature 9, instructions of 15 Dec 2026): private; the deal from the proposal and fee sheet with the
walk-away point word for word; never a lower fee for the same scope; every trade has a get; unsourced buying points are
labelled as typical; questions grouped; the five things to take in."""
from app.domain.event import negotiation as N
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

K = {"levels": [{"name": "Review", "fee": "₹3,00,000"}, {"name": "Build", "fee": "₹12,00,000"}]}


async def test_the_pack_is_private_researched_and_takes_the_deal_from_the_proposal():
    c, ws = await _participant()
    await _make(c, "client_brief")
    await _make(c, "proposal")
    await _make(c, "fee_sheet")
    _, g = await _make(c, "negotiation")
    assert g["status"] == "ready", g
    pk = g["version"]["outputs"]["pack"]
    assert pk["deal"]["walkaway"] == INPUTS["negotiation"]["walkaway"] and pk["deal"]["fee"].endswith("plus GST") and pk["deal"]["value"]
    assert len(pk["questions"]) >= 15 and pk["questions"][0]["group"] == "Price"
    page = (await c.get("/api/event/doc/negotiation/preview")).text
    assert page.count("Private: never goes to the client") == 6 and "The deal on one page" in page
    assert "Never: a lower fee for the same scope." in page and "The proposal, printed." in page


def test_no_same_scope_discount_every_trade_has_a_get_and_the_nevers_stay():
    out = {"pack": {"trades": [{"ask": "Less", "offer": "A 10% discount", "get": "Nothing"}, {"ask": "Less", "offer": "One plant, not three", "get": ""},
                               {"ask": "Faster", "offer": "Remote days", "get": "A start on 6 January"}],
                    "ladder": [{"give": "A lower price for the same work", "get": "x"}, {"give": "A longer timeline", "get": "y"}],
                    "buying": [{"topic": "procurement", "point": "They pay in 90 days.", "source": "S9", "inferred": False}],
                    "questions": [{"group": "stalling", "q": "Next quarter?"}, {"group": "price", "q": "Best price?"}, {"group": "odd", "q": "New CFO?"}]}}
    N.assemble(out, INPUTS["negotiation"], K, {}, [{"id": "S1", "url": "https://x"}])
    pk = out["pack"]
    assert [r["offer"] for r in pk["trades"]] == ["Remote days"] and "The fee for the same scope" in pk["trades"][0]["never"]
    assert [x["give"] for x in pk["ladder"]] == ["A longer timeline"]
    assert pk["buying"][0]["inferred"] is True and pk["buying"][0]["source"] == ""
    assert [q["group"] for q in pk["questions"]] == ["Price", "Stalling", "This client"]
    assert pk["deal"]["level"] == "Build" and pk["deal"]["fee"] == "₹12,00,000 plus GST"
    assert any("no get" in x for x in pk["checklist"]) and any("no proposal yet" in x for x in pk["checklist"])
    assert pk["take"][3] == f"Your walk-away point: {INPUTS['negotiation']['walkaway']}."


def test_the_writer_is_sent_back_for_discounts_placeholders_and_thin_question_lists():
    raw = {"pack": {"questions": [{"group": "Price", "q": "Less?", "answer": "I can offer a 10% discount on the same scope.", "trade": ""}],
                    "trades": [{"offer": "x", "get": ""}], "deal": {"scope": "Start on [date]"}, "phrases": {"use": ["a"], "avoid": []}}}
    p = " ".join(N.raw_problems(raw, INPUTS["negotiation"]))
    for want in ("placeholder", "lower fee for the same scope", "At least 15", "Stalling missing", "has a get", "Eight phrases"):
        assert want in p, want


def test_a_sourced_buying_point_keeps_its_link_for_the_footnote():
    out = {"pack": {"buying": [{"topic": "budget", "point": "Their year ends in March.", "source": "S1"}]}}
    N.assemble(out, INPUTS["negotiation"], K, {}, [{"id": "S1", "url": "https://x.in/ar"}])
    assert out["pack"]["buying"][0]["url"] == "https://x.in/ar" and not out["pack"]["buying"][0].get("inferred")
