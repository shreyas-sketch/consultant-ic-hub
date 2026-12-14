"""The Proposal (feature 5, instructions of 15 Dec 2026): ten slides from the storyboard, the client's story with the
consultant in one line; nothing unconfirmed on a slide; a private note with the headline test and the gaps; the PDF is the
deck alone."""
from app.domain.event import proposal
from app.domain.event.render import tclean
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

K = {"levels": [{"name": "Plant Decisions Review", "fee": "₹3,00,000", "gets": "A one-page report"},
                {"name": "Decision Rights Build", "fee": "₹7,00,000"}, {"name": "We run it for you", "fee": "₹1,00,000", "monthly": True}]}


async def test_the_deck_has_ten_slides_and_the_note_is_separate():
    c, ws = await _participant()
    await _make(c, "client_brief")
    _, g = await _make(c, "proposal")
    assert g["status"] == "ready", g
    screen = (await c.get("/api/event/doc/proposal/preview")).text
    assert screen.count('<section class="slide') == 10 and "Before you send" in screen and "The headline test" in screen
    assert "Prepared for" in screen and "Kaveri Auto Components" in screen
    assert screen.count('class="slide tension') == 4                         # slides 2 to 5 look different
    note = (await c.get("/api/event/doc/proposal/preview?part=note")).text
    assert "Before you send" in note and '<section class="slide' not in note
    for kick in ("What we understand", "What it is costing", "What we expect to find", "The way forward", "Ways forward"):
        assert kick in screen, kick


def test_a_sentence_with_a_gap_never_reaches_a_slide_and_becomes_a_gap_in_the_note():
    out = {"deck": {"s3": {"headline": "Waiting costs output.", "points": ["It costs [confirm: ₹40 lakh] a month. Engineers leave.", "[add a number]"],
                           "big": "[confirm: ₹40 lakh]", "big_label": "a month"}}}
    proposal.assemble(out, INPUTS["proposal"], K, {})
    s3 = out["deck"]["s3"]
    assert s3["points"] == ["Engineers leave."] and s3["big"] == ""
    gaps = " ".join(out["note"]["gaps"])
    assert "Slide 3" in gaps and "₹40 lakh" in gaps and "what we understand" in gaps


def test_the_headline_test_shows_the_original_beside_a_changed_one():
    board = INPUTS["proposal"]["storyboard"]
    out = {"deck": {"s4": {"headline": "Most delays sit above the plant, in the approval chain, and nobody measures them."}}}
    proposal.assemble(out, INPUTS["proposal"], K, {})
    rows = out["note"]["headlines"]
    assert len(rows) == 10 and rows[3]["changed"] and rows[3]["original"] == board[3]["headline"]
    assert not rows[0]["changed"] and rows[0]["headline"] == board[0]["headline"]          # an empty one keeps theirs


def test_slide_nine_uses_the_consultants_levels_and_marks_the_recommended_one():
    out = {"deck": {"s9": {"headline": "Start small.", "recommended": "decision rights build", "how_long": [{"level": "Plant Decisions Review", "how_long": "Two weeks"}]}}}
    proposal.assemble(out, {}, K, {})
    lv = out["deck"]["s9"]["levels"]
    assert [x["name"] for x in lv] == ["Plant Decisions Review", "Decision Rights Build", "We run it for you"]
    assert [x["recommended"] for x in lv] == [False, True, False] and lv[0]["how_long"] == "Two weeks" and lv[0]["fee"] == "₹3,00,000 plus GST"
    out = {"deck": {"s9": {"headline": "x"}}}
    proposal.assemble(out, {}, K, {"findings": {"versions": [{"n": 1, "outputs": {}, "inputs": {"basis": "The approval log, July to September"}}], "current": 1}})
    assert [x["name"] for x in out["deck"]["s9"]["levels"]][0] in ("Decision Rights Build", "Plant Decisions Review")


def test_the_writer_is_sent_back_for_placeholders_labels_why_me_and_a_soft_close():
    raw = {"deck": {"s3": {"headline": "What it is costing", "points": ["[add the figure]"]}, "s7": {"headline": "Why me: my aim is that clients say yes."},
                    "s10": {"headline": "Let's have a short conversation next week about this."}}, "note": {"email": ["word " * 130]}}
    p = " ".join(proposal.raw_problems(raw, {}))
    for want in ("no square brackets", "never a label", "Why me", "one line: their origin", "short conversation", "under 120"):
        assert want in p, want


def test_client_text_drops_any_placeholder():
    assert tclean("We start on [date to confirm] 6 January.") == "We start on 6 January."
