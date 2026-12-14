"""My Diagnostic (feature 4, instructions of 15 Dec 2026): a product, not a questionnaire. Four parts, no event labels,
every question kept with a stronger version beside a yes/no or a rating, the checks worked out in code, the report one
page with one block per stage, and never Level 1 as the next step."""
from app.domain.event import diagnostic
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

IN = INPUTS["diagnostic"]
K = {"levels": [{"name": "Plant Decisions Review", "fee": "₹3,00,000"}, {"name": "Decision Rights Build", "fee": "₹7,00,000"}]}


async def test_the_kit_has_four_parts_and_no_event_labels():
    c, ws = await _participant()
    await _make(c, "client_brief")
    await _make(c, "meeting_brief")
    _, g = await _make(c, "diagnostic")
    assert g["status"] == "ready", g
    html = (await c.get("/api/event/doc/diagnostic/preview")).text
    for h in ("The Founder-Free Plant Diagnostic", "What happens, week by week", "What you get", "What we need from you", "The investment",
              "Your guide to The Founder-Free Plant Diagnostic", "The check", "The data request", "Report for Kaveri Auto Components",
              "What we found", "The three priorities", "The recommended next step"):
        assert h in html, h
    assert "Day 2" not in html and "My Diagnostic" not in html
    sheet = (await c.get("/api/event/doc/diagnostic/preview?part=sheet")).text
    assert "The investment" in sheet and "Report for" not in sheet and "[" not in sheet.split("<body>")[1]


def test_every_question_is_kept_and_a_yes_no_gets_a_stronger_version_beside_it():
    rows = [{"stage": "Decide", "q": "Are decision limits written down?", "type": "yes_no", "stronger": "Walk me through the last decision that waited.",
             "stronger_type": "story"},
            {"stage": "See", "q": "How many decisions reached the MD last month, roughly?", "type": "number", "stronger": "x", "stronger_type": "story"},
            {"stage": "Sustain", "q": "Once nothing waits for you, what will you spend the freed hours on?", "type": "story", "after": True}]
    out = {"guide": {"questions": rows}}
    diagnostic.assemble(out, IN, K)
    qs = out["guide"]["questions"]
    own = [q["q"] for q in qs if q["own"]]
    assert own == [q["q"] for q in sorted(IN["questions"], key=lambda q: IN["stages"].index(q["stage"]))]     # word for word, by stage
    yn = next(q for q in qs if q["q"] == "Are decision limits written down?")
    assert yn["stronger"] and yn["type"] == "yes_no"
    seen = next(q for q in qs if q["q"].startswith("How many decisions reached"))
    assert seen["stronger"] == "" and seen["q"] == "How many decisions reached the MD last month?"      # only yes/no and ratings get one
    assert next(q for q in qs if q["q"].startswith("Once nothing waits"))["own"] is False


def test_the_checks_are_worked_out_from_the_questions():
    rows = [{"stage": "See", "type": "number"}, {"stage": "See", "type": "story"}, {"stage": "Decide", "type": "yes_no", "stronger": "s", "stronger_type": "number"}]
    c = {x["check"]: x["met"] for x in diagnostic.checks(rows, ["See", "Decide"])}
    assert c == {"At least two questions for every stage": False, "At least four questions get a number": False,
                 "At least two questions get a story": False, "One question about after it is solved": False}


def test_name_fee_and_one_report_block_per_stage():
    out = {"report": {"found": [{"stage": "Decide", "score": 9, "evidence": "e"}]}}
    diagnostic.assemble(out, IN, K)
    assert out["product"]["name"] == "The Founder-Free Plant Diagnostic" and out["product"]["investment"] == "₹3,00,000 plus GST"
    assert [x["stage"] for x in out["report"]["found"]] == IN["stages"] and out["report"]["found"][1]["score"] == 5
    out = {}
    diagnostic.assemble(out, dict(IN, name="Plant Decisions Review"), {"levels": []})
    assert out["product"]["name"] == "Plant Decisions Review" and out["product"]["investment"] == ""


def test_the_writer_is_sent_back_for_labels_brackets_lost_questions_weak_ratings_and_level_1():
    raw = {"product": {"question": "Day 2: where does [add] time go?"}, "guide": {"questions": [{"q": "Rate it 1-5", "type": "rating"}]},
           "report": {"next": "Run the Plant Decisions Review again."}}
    p = " ".join(diagnostic.raw_problems(raw, IN, K))
    for want in ("event labels", "square-bracket", "missing:", "stronger version", "check not met", "never Level 1"):
        assert want in p, want


def test_a_client_page_never_shows_a_bracket_and_the_report_greys_the_gaps():
    from app.domain.event.render import tclean, treport
    assert tclean("It takes [confirm: 3] weeks [add the date].") == "It takes 3 weeks."
    r = treport("Cost [confirm: ₹40 lakh] a year, [the figure]")
    assert 'class="tbc">₹40 lakh' in r and "from the diagnostic" in r and "[" not in r
