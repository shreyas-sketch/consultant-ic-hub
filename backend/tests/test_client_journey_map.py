"""My client journey: the road the 13 event documents light up (instructions of 15 Dec 2026, section 11). The example is made up."""
import re

import pytest

from app.core.context import system_ctx
from app.db import get_db
from app.domain.event import journey
from app.domain.event.sample import INPUTS
from app.integrations import llm
from tests.conftest import act
from tests.test_event_work import _make, _participant


@pytest.fixture(autouse=True)
def _during_the_event(monkeypatch):
    """The tests run on "a Wednesday at 11:00": from 16 Dec after 11:00 that is 23 Dec, after the event. These tests are about the
    four days, so the event's last day is kept ahead of the test clock."""
    from datetime import date
    monkeypatch.setattr(journey, "LAST_DAY", date(2099, 12, 31))

DAY2 = ["origin_story", "client_brief", "meeting_brief", "diagnostic", "proposal", "fee_sheet", "engagement_plan"]
DAY3 = ["profile_pack", "findings", "negotiation", "retainer"]
BAD = re.compile(r"[\[\]{}]|TBD|None|\bhe\b|\bshe\b")


def _items(j):
    return {x["id"]: x for s in j["stages"] for x in s["items"]}


def _lit(j, kind="M"):
    return [i for i, x in _items(j).items() if x["lit"] and i.startswith(kind)]


def _stats(j):
    return [s["n"] for s in j["stats"]]


async def _built(c, ws, keys, inputs=None):
    """Finished documents put straight in, as the Office keeps them."""
    for key in keys:
        inp = INPUTS[key] if inputs is None else inputs[key]
        v = {"n": 1, "outputs": {}, "inputs": inp, "dream": INPUTS["client_brief"]}
        await get_db().event_docs.insert_one({"_id": f"{ws['_id']}-{key}", "workspace_id": ws["_id"], "deleted_at": None, "feature": key,
                                              "status": "ready", "inputs": inp, "versions": [v], "current": 1, "ready_at": journey.now()})


def _clean(j):
    for i, x in _items(j).items():
        for part, limit in {"card": 28, "title": 60, "impact": 220, "thought": 80}.items():
            assert x[part] and not BAD.search(x[part]), (i, part, x[part])
            if i[0] != "B":
                assert len(x[part]) <= limit, (i, part, x[part])
    assert not BAD.search(j["title"] + j["subtitle"])


def test_every_item_is_on_the_road_once_and_rests_only_on_what_stands_before_it():
    assert len(journey.BUILT) == 13 and len(journey.NEEDS) == 17 and len(set(journey.ORDER)) == 32
    for i, needs in journey.NEEDS.items():
        assert all(n in journey.ORDER for n in needs)
        assert all(journey.ORDER.index(n) < journey.ORDER.index(i) for n in needs)
    from app.domain.event.features import BY_KEY
    assert set(journey.BY_FEATURE) == set(BY_KEY)
    assert all(BY_KEY[key]["day"] == journey.DAY[i] for i, key in journey.BUILT.items())


async def test_nothing_built_yet_still_makes_a_whole_page():
    c, _ = await _participant()
    j = await act(c, "event.journey")
    assert _stats(j) == [0, 0, 0] and j["selected"] == "B01" and j["new"] == []
    assert j["title"] == "Meera Iyer and your dream client" and _items(j)["M05"]["title"] == "Your client calls you for a meeting"
    _clean(j)


async def test_1_the_origin_story_alone():
    c, _ = await _participant()
    await _make(c, "origin_story")
    j = await act(c, "event.journey")
    assert _lit(j, "B") == ["B01"] and _lit(j) == ["M01"] and _stats(j) == [1, 1, 1]
    assert [s["state"] for s in j["stages"]] == ["full"] + ["none"] * 8
    assert j["selected"] == "M01" and j["trust"]["now"] == "Remembers you" and j["trust"]["next"] == "Notices you"


async def test_2_and_3_everything_of_day_2():
    c, ws = await _participant()
    await _built(c, ws, DAY2)
    j = await act(c, "event.journey")
    assert _lit(j) == ["M01", "M02", "M06", "M07", "M08", "M11", "M12", "M14", "M15"] and _stats(j) == [7, 9, 4]
    assert [t["label"] for t in j["trust"]["levels"] if t["lit"]] == ["Remembers you", "Notices you", "Trusts you", "Pays you"]
    m05 = _items(j)["M05"]
    assert m05["note"] == "Lights up when you build: Profile (Day 3)" and m05["chip"] == "Unlocks with your Profile · Day 3"
    assert m05["kicker"] == "Because you built: Client Brief + Profile" and m05["title"] == "Kaveri calls you for a meeting"
    assert _items(j)["M08"]["chip"] == "From your Diagnostic"
    _clean(j)


async def test_4_and_5_day_3_then_all_13():
    c, ws = await _participant()
    await _built(c, ws, DAY2 + DAY3)
    j = await act(c, "event.journey")
    assert _stats(j) == [11, 15, 6] and {"M03", "M05", "M09", "M10", "M13", "M16"} <= set(_lit(j))
    assert _items(j)["M09"]["kicker"] == "Because you built: Findings deck + My Diagnostic"
    assert _items(j)["M16"]["title"] == "Kaveri stays on at ₹1.5 lakh a month" and "₹18 lakh a year" in _items(j)["M16"]["impact"]
    await _built(c, ws, ["outlook", "ninety_days"])
    j = await act(c, "event.journey")
    assert _stats(j) == [13, 17, 6] and _lit(j, "F") == [] and j["trust"]["next"] == "Recommends you"
    assert all(s["state"] == "full" for s in j["stages"])
    assert _items(j)["M17"]["title"] == "You launch Iyer Operations Advisory" and "4 January 2027" in _items(j)["M17"]["impact"]
    assert _items(j)["F02"]["title"] == "3 clients: ₹1.75 crore a year"          # 4.5 + 18 + a year of 3 a month = ₹58.5 lakh
    _clean(j)


async def test_6_no_fee_and_no_numbers_use_the_plain_wording():
    c, ws = await _participant()
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"levels": [], "setup": {}, "profile": {}, "name": "My practice"}})
    bare = {**{k: {} for k in INPUTS}, "client_brief": {"company": "Kaveri Auto Components"}}
    await _built(c, ws, list(INPUTS), bare)
    j = await act(c, "event.journey")
    x = _items(j)
    assert x["M08"]["title"] == "Kaveri buys your diagnostic" and x["M08"]["card"] == "Buys the diagnostic"
    assert x["M13"]["title"] == "Engagement signed" and x["M15"]["card"] == "Results delivered" and x["M17"]["title"] == "You launch your practice"
    assert x["M09"]["title"] == "The decision-maker sees the problem in numbers" and x["F02"]["title"] == "Your dream number"
    _clean(j)


async def test_7_another_dream_client_rewrites_every_line_and_keeps_the_lights():
    c, ws = await _participant()
    await _built(c, ws, DAY2 + DAY3)
    before = await act(c, "event.journey")
    assert "Kaveri" in str(before)
    await _make(c, "client_brief", {**INPUTS["client_brief"], "company": "Nilgiri Tools Pvt. Ltd.", "role": "Chief Financial Officer"})
    j = await act(c, "event.journey")
    assert "Kaveri" not in str(j) and j["title"] == "Meera Iyer and Nilgiri Tools" and _lit(j) == _lit(before) and _stats(j) == _stats(before)
    assert _items(j)["M04"]["title"] == "Nilgiri Tools' CFO reads your outlook paper"
    assert "₹1.2 crore" in str(before) and "₹1.2 crore" not in str(j)        # what it was worth to the other client


async def test_a_document_removed_greys_its_lights_and_all_that_rested_on_them():
    c, ws = await _participant()
    await _built(c, ws, DAY2 + DAY3)
    await act(c, "event.journey")
    await get_db().event_docs.update_one({"workspace_id": ws["_id"], "feature": "diagnostic"}, {"$set": {"versions": [], "status": "draft"}})
    j = await act(c, "event.journey")
    assert not {"B06", "M08", "M09", "M10"} & set(_lit(j) + _lit(j, "B")) and "B07" in _lit(j, "B")


async def test_lines_are_stored_not_written_on_a_page_load(monkeypatch):
    c, _ = await _participant()
    await _make(c, "client_brief")

    async def never(*a, **k):
        raise AssertionError("written on a page load")
    monkeypatch.setattr(journey, "refresh", never)
    monkeypatch.setattr(llm, "complete_json", never)
    for _ in range(3):
        assert _stats(await act(c, "event.journey")) == [1, 1, 1]


async def test_only_what_is_new_since_the_last_look_moves():
    c, _ = await _participant()
    await _make(c, "client_brief")
    j = await act(c, "event.journey")
    assert j["new"] == ["B02", "M02"]
    await act(c, "event.journey_seen", {"lit": ["B02", "M02", "nonsense"]})
    again = await act(c, "event.journey")
    assert again["new"] == [] and again["seen"] and not j["seen"]
    await _make(c, "meeting_brief")
    j = await act(c, "event.journey")
    assert j["new"] == ["B05", "M06", "M07"] and j["selected"] == "M07"
    assert j["moves"]["meeting_brief"] == {"id": "B05", "built": "Meeting Brief", "lit": ["The meeting goes well", "Kaveri asks how you would fix it"], "trust": ["Trusts you"]}
    await _make(c, "client_brief")                                # written again: nothing new, and not the latest
    j = await act(c, "event.journey")
    assert j["new"] == ["B05", "M06", "M07"] and j["selected"] == "M07"


async def test_a_phrase_is_used_only_when_the_document_says_it(monkeypatch):
    text = "Receivables stand at 95 days. The interest bill was ₹4.2 crore last year."
    ok = journey.accept("client_brief", {"client": "Kaveri", "pain_metric": "95-day receivables.", "cost_metric": "the ₹4.3 crore interest bill",
                                         "industry": "auto components", "decider": "[the MD]"}, text, "Kaveri Auto Components")
    assert ok == {"client": "Kaveri", "pain_metric": "95-day receivables", "industry": "auto components"}
    assert journey.accept("client_brief", {"client": "Auto"}, text, "Kaveri Auto Components") == {}
    assert journey.accept("origin_story", {"niche_outcome": "gets his clients paid"}, "") == {}


async def test_the_story_starts_at_zero_and_each_activity_says_what_it_lights_and_the_trust_it_earns():
    c, ws = await _participant()
    j = await act(c, "event.journey")
    assert [(d["day"], d["goal"], d["have"]) for d in j["climb"]] == [(0, 0, 0), (1, 1, 0), (2, 4, 0), (3, 6, 0), (4, 6, 0)]
    first = j["steps"][0]
    assert first["key"] == "origin_story" and not first["done"] and (first["from"], first["to"], first["earns"]) == (0, 1, ["Remembers you"])
    assert first["gains"][0]["title"] == "You can say what you do in 60 seconds" and first["gains"][0]["impact"].startswith("People remember you")
    told = [g["id"] for s in j["steps"] for g in s["gains"]]
    assert sorted(told) == sorted(journey.NEEDS) and j["steps"][-1]["to"] == 6          # every milestone once, zero to six
    assert all(a["to"] == b["from"] for a, b in zip(j["steps"], j["steps"][1:]))
    await _built(c, ws, ["origin_story", "client_brief", "findings"])
    j = await act(c, "event.journey")
    assert [(s["key"], s["done"], s["from"], s["to"]) for s in j["steps"][:4]] == [
        ("origin_story", True, 0, 1), ("client_brief", True, 1, 2), ("findings", True, 2, 2), ("meeting_brief", False, 2, 3)]
    assert j["steps"][2]["gains"] == [] and j["steps"][2]["note"] == "It lights up together with your Diagnostic."
    assert [(d["have"], d["done"], d["of"]) for d in j["climb"]] == [(0, 0, 0), (1, 1, 1), (2, 1, 6), (2, 1, 4), (2, 0, 2)]


def test_a_figure_named_in_passing_is_not_a_value_and_a_to_do_count_is_not_a_result():
    k = {"levels": [{"name": "Check", "fee_paise": 150_000_00}, {"name": "Reset", "fee_paise": 300_000_00}]}

    def doc(outputs, **inputs):
        return {"versions": [{"n": 1, "outputs": outputs, "inputs": inputs}], "current": 1}
    passing = doc({"sheet": {"worth": {"figure": "Not stated yet. An early estimate is ₹5–15 crore, to be confirmed."}}},
                  value_line="I can't state a figure. The check at ₹1,50,000 is weighed against it later.")
    assert "value" not in journey.variables({"fee_sheet": passing}, k)
    assert "value" not in journey.variables({"fee_sheet": doc({}, value_line="It is worth more than the ₹3 lakh fee")}, k)
    said = journey.variables({"fee_sheet": doc({"sheet": {"worth": {"figure": "₹5 crore"}}})}, k)
    assert said["value"] == 5_00_00_000 and said["value_context"] == "at stake"
    assert journey.measure_of([{"measure": "Papers received", "start": "0 of 5", "target": "5 of 5"}]) == ("", "", "")
    assert journey.measure_of([{"measure": "Error rate", "start": "0.8%", "target": "0.2%"}])[0] == "Error rate"
    text = "5 of 5 papers, from 0 of 5. ₹5 crore avoided delay cost."
    assert journey.accept("engagement_plan", {"measure_name": "Papers", "before": "0 of 5", "after": "5 of 5"}, text) == {"measure_name": "Papers", "after": "5 of 5"}
    assert journey.accept("fee_sheet", {"value_context": "avoided delay cost", "value_verb": "avoid"}, text) == {"value_verb": "avoid"}
    assert journey.accept("fee_sheet", {"value_context": "lost to avoided delay", "value_verb": "released"}, text) == {}


async def test_the_phrases_reach_the_lines_and_survive_an_ai_that_is_down(monkeypatch):
    c, ws = await _participant()
    await _make(c, "client_brief")
    real, asked = llm.complete_json, []

    async def phrases(size, system, prompt, fake, **k):
        if size != "small":
            return await real(size, system, prompt, fake, **k)
        asked.append(prompt)
        if len(asked) == 1:
            raise TimeoutError()
        return {"insight": "Most delays sit in the approval chain above the plant", "cost_metric": "the cost of late changes"}, {}
    monkeypatch.setattr(llm, "complete_json", phrases)
    _, g = await _make(c, "meeting_brief")
    assert g["status"] == "ready"                                  # the document never fails for the map
    assert _items(await act(c, "event.journey"))["M06"]["impact"].startswith("You open with one insight about their business")
    await _make(c, "origin_story")                                 # the next document brings the missing phrases too
    j = _items(await act(c, "event.journey"))
    assert j["M06"]["impact"] == ("You open with one insight: Most delays sit in the approval chain above the plant. The managing director starts "
                                  "talking about the cost of late changes.")


def test_names_roles_and_money_read_as_people_say_them():
    assert [journey.short_name(x) for x in ("Rathod Precision Castings", "Tata Steel Limited", "Kaveri Auto Components Pvt. Ltd.", "The Blue Company")] \
        == ["Rathod", "Tata Steel", "Kaveri", "The Blue"]
    assert [journey.role_name(x) for x in ("Chief Financial Officer", "Managing Director", "Head of Operations, West", "VP Operations", "CFO / CEO", "")] \
        == ["CFO", "managing director", "head of operations", "VP operations", "CFO", ""]
    assert journey.decider_from("Builds a case with the team, then takes it to the MD.", "CFO") == "managing director"
    assert journey.decider_from("Alone, after talking it over with family.", "founder") == "founder" and journey.decider_from("On data.", "CFO") == ""
    assert [journey.money(x) for x in (75_000, 400_000, 1_560_0000, 21_00_00_000)] == ["₹75,000", "₹4 lakh", "₹1.56 crore", "₹21 crore"]
    assert [journey.money_short(x) for x in (400_000, 21_00_00_000)] == ["₹4L", "₹21 cr"]
    assert journey.measure_of([{"measure": "Go-live dates", "start": "Measured in week 1", "target": "All listed"},
                               {"measure": "Receivables", "start": "95 days", "target": "70 days"}]) == ("Receivables", "95 days", "70 days")
    assert journey.measure_card("Receivables", "95 days", "70 days") == "Receivables 95 → 70 days"


def test_the_sunil_example_reads_as_the_instructions_do():
    v = {"me": "Sunil", "client": "Rathod", "Client": "Rathod", "clients": "Rathod's", "Clients": "Rathod's", "client_full": "Rathod Precision Castings",
         "role": "CFO", "Role": "CFO", "decider": "managing director", "industry": "auto components", "niche_outcome": "gets manufacturers paid on time",
         "pain_metric": "95-day receivables", "insight": "1 in 4 invoices to their German carmaker is sent back", "cost_metric": "the ₹4.2 crore interest bill",
         "fee1": 400_000, "fee2": 900_000, "value": 21_00_00_000, "value_context": "stuck in working capital", "value_verb": "free up",
         "annual_cost": "₹2.2 crore a year in interest", "measure": ["Receivables", "95 days", "70 days"], "retainer": 150_000,
         "dream": 1_50_00_000, "clients_needed": 6, "dream_total": 1_56_00_000}
    t = journey.lines(v)
    assert t["M01"]["thought"] == "I know someone who gets manufacturers paid on time."
    assert t["M06"]["impact"] == ("You open with one insight: 1 in 4 invoices to their German carmaker is sent back. The CFO starts talking about the "
                                  "₹4.2 crore interest bill.")
    assert [t[i]["card"] for i in ("M08", "M09", "M11", "M13", "M15", "M16", "F02")] == [
        "Buys the diagnostic · ₹4L", "CFO sees ₹21 cr at stake", "Proposal with the MD", "Signed · ₹9L", "Receivables 95 → 70 days",
        "Retainer · ₹1.5L a month", "6 clients · ₹1.56 cr"]
    assert t["M09"]["title"] == "The CFO sees ₹21 crore stuck in working capital" and t["M12"]["thought"] == "₹9 lakh to free up ₹21 crore makes sense."
    assert t["M15"]["title"] == "Receivables move from 95 days to 70 days" and t["M16"]["impact"].startswith("₹18 lakh a year from one client.")


async def test_one_participant_never_sees_anothers_journey():
    c, ws = await _participant()
    await _make(c, "client_brief")
    c2, _ = await _participant("+919800000102", "Arjun Rao")
    assert "Kaveri" not in str(await act(c2, "event.journey")) and "Kaveri" in str(await act(c, "event.journey"))
    assert system_ctx(ws["_id"])
