"""The Engagement Kit (feature 7, instructions of 15 Dec 2026): six parts, each labelled; one row a week, in order; a client-facing
page never carries a gap; an unknown starting number is "measured in week 1" and goes on the checklist; the plan is held to
the proposal's length; the scope note always has the same three options."""
from app.domain.event import engagement as E
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant


async def test_the_kit_has_six_labelled_parts_and_one_row_a_week():
    c, ws = await _participant()
    await _make(c, "client_brief")
    await _make(c, "proposal")
    _, g = await _make(c, "engagement_plan")
    assert g["status"] == "ready", g
    out = g["version"]["outputs"]
    assert [w["week"] for w in out["plan"]["weeks"]] == [f"Week {i}" for i in range(1, 11)]
    assert out["plan"]["weeks"][4]["phase"] == "Delegate" and out["plan"]["weeks"][5]["phase"] == "Delegate"   # a blank phase keeps the one before
    page = (await c.get("/api/event/doc/engagement_plan/preview")).text
    assert "Engagement Kit: Kaveri Auto Components" in page and "Prepared by the Consultant&#x27;s Office for" in page
    for part in range(1, 7):
        assert f"Part {part} · " in page, part
    assert "Part 1 · Client-facing" in page and "Part 4 · For you: private, never shared" in page
    assert "If the numbers haven&#x27;t moved by this point, we stop and rethink together." in page
    assert "Add it now" in page and "Park it for later" in page and "A blank one, for the next request" in page


def test_an_unknown_start_is_measured_in_week_one_and_a_gap_never_reaches_the_client():
    out = {"plan": {"measures": [{"measure": "Days to approval", "start": "[confirm: 21 days]", "target": "5 days", "by": "June"},
                                 {"measure": "Plant decisions", "start": "", "target": "", "by": ""}],
                    "goal": "Plant heads decide in weeks by June. We start on [date]."},
           "kickoff": {"checklist": ["Send the invites."]}}
    E.assemble(out, INPUTS["engagement_plan"], {}, {})
    ms = out["plan"]["measures"]
    assert ms[1]["start"] == E.WEEK1 and out["plan"]["goal"] == "Plant heads decide in weeks by June."
    assert any("Plant decisions" in x for x in out["kickoff"]["checklist"]) and out["kickoff"]["checklist"][0] == "Send the invites."
    before = " ".join(out["glance"]["before"])
    assert "We start on [date]" in before and "needs a target and a date" in before and "it needs three" in before
    assert "Week 7: write what the client's team does" in before   # the sample leaves week 7's team empty
    assert "There is no proposal yet" in before


def test_the_plan_is_held_to_the_proposal_and_the_scope_note_keeps_three_options():
    prop = {"versions": [{"n": 1, "outputs": {"deck": {"s9": {"levels": [{"name": "Decision Rights Build", "how_long": "Twelve weeks", "recommended": True}]}}}}], "current": 1}
    out = {"hard": {"scope": {"options": [{"name": "Do it", "what": "We add the third plant for ₹4 lakh."}]}}}
    E.assemble(out, INPUTS["engagement_plan"], {}, {"proposal": prop})
    assert out["plan"]["level"] == "Decision Rights Build"
    assert any("Your plan has 10 weeks; the proposal gives 12" in x for x in out["glance"]["before"])
    sc = out["hard"]["scope"]
    assert [o["name"] for o in sc["options"]] == E.OPTIONS and sc["options"][0]["what"] == "We add the third plant for ₹4 lakh."
    assert sc["asked"] == INPUTS["engagement_plan"]["scope_request"]
    assert len(out["glance"]["calendar"]) == 10


def test_older_plain_week_lines_still_work():
    assert [w["i_do"] for w in E.week_inputs({"weeks": ["Interviews", "", "Map decisions"]})] == ["Interviews", "Map decisions"]


def test_the_writer_is_sent_back_for_gaps_on_client_pages_missing_milestones_and_risks():
    raw = {"plan": {"goal": "We cut approval time [add number].", "phases": [{"name": "See", "weeks": "1-3"}], "weeks": [{}],
                    "measures": [{"measure": "x", "start": "1"}]}, "hard": {"risks": [{}]},
           "kickoff": {"checklist": ["[add] fine here: it is the consultant's own"]}}
    p = " ".join(E.raw_problems(raw, INPUTS["engagement_plan"]))
    for want in ("No square brackets", "one row for each of the 10 weeks", "milestone", "target with a date", "five risks"):
        assert want in p, want
