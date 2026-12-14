"""First 90 Days (feature 13, instructions of 15 Dec 2026): the maths is worked out by code and every weekly number adds up to it;
a real practice name; no placeholder; the wall plan is its own file."""
from app.domain.event import ninety as N
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

INP = INPUTS["ninety_days"]
K = {"name": "Meera Iyer", "dream_paise": 150_00_000_00, "levels": [{"name": "Review", "fee_paise": 3_00_000_00}, {"name": "Build", "fee_paise": 12_00_000_00},
                                                                  {"name": "Run", "fee_paise": 1_00_000_00, "monthly": True}]}


def test_the_maths_runs_backwards_and_the_weeks_add_up_to_it():
    m = N.maths(INP, K, {})
    assert (m["paid"], m["proposed"], m["talks"], m["least"], m["contacts"]) == (2, 6, 12, 48, 96)
    assert m["elsewhere"] == 36 and m["alone"] == {"contacts": 60, "talks": 7, "proposed": 3, "paid": 1}
    assert m["money"] == "₹18 lakh" and m["client"] == "₹27 lakh" and m["clients"] == 6 and m["share"] == 12
    n = N.numbers(m)
    assert [sum(w[x] for w in n) for x in ("sent", "talks", "proposed", "paid")] == [96, 12, 6, 2] and all(w["sent"] > 0 for w in n)
    assert all(w["proposed"] == 0 for w in n[:3]) and all(w["paid"] == 0 for w in n[:5])


def test_a_revenue_goal_sets_the_number_of_diagnostics():
    assert N.maths(dict(INP, revenue="₹6 lakh"), K, {})["paid"] == 2
    assert N.maths(dict(INP, revenue="₹25 lakh"), K, {})["paid"] == 4
    assert N.maths(INP, {}, {})["money"] == ""                              # no fees: no rupee figure is made up


def test_hours_always_add_up_and_names_are_read():
    for h in (5, 12, 15, 40):
        assert all(sum(N.split_hours(h, b)) == h for b in range(3))
    assert N.names(INP) == [{"name": "Ravi Shah", "group": "former boss"}, {"name": "Anita Rao", "group": "client"}]
    assert N.names({"people": "20"}) == []


async def test_the_plan_is_private_dated_and_its_wall_plan_is_a_separate_page():
    c, ws = await _participant()
    _, g = await _make(c, "ninety_days")
    assert g["status"] == "ready", g
    page = (await c.get("/api/event/doc/ninety_days/preview")).text
    for want in ("launch Iyer Operations Advisory on 4 January 2027", "The maths", "Planning assumptions", "Before launch", "GST registration", "Week 13",
                 "Messages, ready to send", "The pipeline tracker", "Ravi Shah", "When things go off plan"):
        assert want in page, want
    wall = (await c.get("/api/event/doc/ninety_days/preview?part=wall")).text
    assert wall.count('class="doc sheet') == 1 and "Every week, whatever happens" in wall


async def test_a_made_up_practice_name_is_sent_back():
    c, ws = await _participant()
    _, g = await _make(c, "ninety_days", dict(INP, practice="Meera practice"))
    assert g["status"] == "needs_more" and "a real name" in g["questions"][0]


def test_the_writer_is_sent_back_for_gaps_early_talks_and_missing_messages():
    wk = [{"focus": "x", "outreach": "" if i == 3 else "Write to peers", "visibility": "Give a talk at the CII meet" if i == 2 else ""} for i in range(13)]
    p = " ".join(N.raw_problems({"plan": {"weeks": wk, "messages": [{"body": "Hi [name]"}]}}, INP))
    for want in ("No placeholders", "Outreach never stops", "No talk before week 10", "Seven messages"):
        assert want in p, want
    assert "organisers in weeks 1 to 3" in " ".join(N.raw_problems({"plan": {"weeks": [{"outreach": "a"}] * 13}}, INP))
