"""The Fee and Answers Sheet (feature 6, instructions of 15 Dec 2026): one private card, value first; fees exactly as set,
"plus GST", each as a share of the first-year value; Level 2's words first; hedge words found; the two lines of maths;
a story with no number asked for once and never written for them; slide 9 of the proposal takes these fees."""
from app.domain.event import fees
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

K = {"levels": [{"n": 1, "name": "Plant Decisions Review", "fee": "₹3,00,000"}, {"n": 2, "name": "Decision Rights Build", "fee": "₹12,00,000"},
                {"n": 3, "name": "Operating partner", "fee": "₹1,00,000", "monthly": True}]}


def _sheet():
    return {"sheet": {"fees": K["levels"], "worth": {"figure": "₹1.2 crore", "working": "From the Client Brief's estimate.", "estimate": True},
                      "levels_rows": [{"gets": "A one-page report", "how_long": "Two weeks"}] * 3,
                      "say": [{"level": "Plant Decisions Review", "words": "a"}, {"level": "Decision Rights Build", "words": "b"}, {"level": "Operating partner", "words": "c"}],
                      "answers": [{"q": "Why so expensive?", "has_story": True}]}}


def test_fees_are_exact_plus_gst_with_their_share_and_level_two_is_said_first():
    out = fees.assemble(_sheet(), INPUTS["fee_sheet"], K)["sheet"]
    assert [r["fee"] for r in out["table"]] == ["₹3 lakh plus GST", "₹12 lakh plus GST", "₹1 lakh a month plus GST"]
    assert [r["share"] for r in out["table"]] == ["2%", "10%", "10%"]
    assert out["say"][0]["level"] == "Decision Rights Build"
    assert out["hedges"] == ["just", "we can discuss"]
    assert out["maths"]["one_client"].endswith("= ₹27 lakh.") and "a year of the monthly level" in out["maths"]["one_client"]
    assert out["maths"]["dream"] == "Clients like this needed for my dream number of ₹1.5 crore a year: 6."
    assert any("every fee is a tenth of the first-year value or less" in f for f in out["flags"])


def test_a_fee_over_a_tenth_of_the_value_is_flagged_and_never_changed():
    s = _sheet()
    s["sheet"]["worth"]["figure"] = "₹50 lakh"
    out = fees.assemble(s, INPUTS["fee_sheet"], K)["sheet"]
    assert out["table"][1]["fee"] == "₹12 lakh plus GST" and out["table"][1]["share"] == "24%"
    assert any("Decision Rights Build is 24%" in f for f in out["flags"])


def test_a_story_without_a_number_is_asked_for_once_and_a_missing_dream_number_is_flagged():
    inp = dict(INPUTS["fee_sheet"], stories=["A castings MD asked this and we started anyway.", INPUTS["fee_sheet"]["stories"][1], ""], dream="")
    qs = fees.story_questions(inp)
    assert len(qs) == 2 and "Why are you so expensive?" in qs[0] and "one number" in qs[0]
    out = fees.assemble(_sheet(), inp, K)["sheet"]
    assert out["maths"]["dream"] == "" and any("dream number" in f for f in out["flags"])
    assert any("still needs a real story" in f for f in out["flags"])


def test_the_writer_is_sent_back_for_brackets_hedges_and_negotiation():
    raw = {"sheet": {"worth": {"figure": ""}, "say": [{"level": "x", "words": "The fee is only ₹3 lakh, roughly."}],
                     "answers": [{"q": "Why?", "check": "Okay."}], "more": [{"a": "Too much?", "b": "My walk-away point is [x]."}]}}
    p = " ".join(fees.raw_problems(raw, {}))
    for want in ("square-bracket", "hedge words", "only", "roughly", "first year", "Negotiation Sheet", "Does that answer it?"):
        assert want in p, want


async def test_the_card_renders_private_with_the_flags_on_the_back_and_slide_nine_takes_its_fees():
    c, ws = await _participant()
    await _make(c, "client_brief")
    _, g = await _make(c, "proposal")
    typed = ["Plant diagnostic: ₹5,25,000", "Founder-free programme: ₹19,50,000", "Operating partner: ₹3,25,000 a month"]
    _, g = await _make(c, "fee_sheet", dict(INPUTS["fee_sheet"], fees=typed))
    assert g["status"] == "ready", g
    page = (await c.get("/api/event/doc/fee_sheet/preview")).text
    assert "Private: keep this in front of you" in page and "Private flags" in page and "Stop. Count to five." in page
    assert "₹5.25 lakh plus GST" in page and "Removed from your sentence: just, we can discuss." in page
    deck = (await c.get("/api/event/doc/proposal/preview")).text
    assert "₹5.25 lakh plus GST" in deck
