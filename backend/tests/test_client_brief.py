"""The Client Brief (feature 2, instructions of 15 Dec 2026): ten parts, private, every fact sourced and dated, the way in
from Box 5, the value hypothesis as an estimate, and nothing that suggests it is for the company."""
from datetime import date

from app.domain.event import brief, check, engine
from app.domain.event.features import BY_KEY
from app.domain.event.sample import INPUTS
from tests.conftest import act
from tests.test_event_work import _make, _participant

F = BY_KEY["client_brief"]
FACTS = [{"id": "S1", "text": "Kaveri makes brake parts for carmakers.", "url": "https://kaveri.example/about", "about": "glance", "date": "2026-05"},
         {"id": "S2", "text": "Kaveri opened a plant in Chakan in October 2026.", "url": "https://et.example/kaveri", "about": "recent", "date": "2026-10-03"},
         {"id": "S3", "text": "Pune Brakes is a ₹200 crore family firm.", "url": "https://bs.example/pb", "about": "alternative", "date": "2025-01"},
         {"id": "S4", "text": "Sources disagree: revenue ₹900 crore or ₹1,100 crore.", "url": "", "about": "conflict"}]


async def test_the_brief_has_all_ten_parts_and_a_private_cover():
    c, ws = await _participant()
    await _make(c, "origin_story")
    _, g = await _make(c, "client_brief")
    assert g["status"] == "ready", g
    html = (await c.get("/api/event/doc/client_brief/preview")).text
    for h in ("The brief on one page", "The company at a glance", "What has changed recently, and why it matters to you", "The decision-maker",
              "The four dials for this person", "Where your problem shows up, and what it could be worth", "How to open", "Your way in",
              "Your approach letter", "What to find out in the first meeting", "Client Brief: Kaveri Auto Components",
              "Prepared by the Consultant&#x27;s Office for Meera Iyer", "Private: for your preparation only", brief.LETTER_LABEL, "[date]"):
        assert h in html, h
    assert "Prepared for Kaveri" not in html and "Day 2" not in html
    b = g["version"]["outputs"]["brief"]
    assert b["intro"] and b["routes"] == [] and b["letter"]["next_step"] == brief.NEXT_STEP      # Box 5 named someone


async def test_the_four_dials_are_asked_for_and_only_their_own_settings_are_kept():
    c, ws = await _participant()
    inputs = dict(INPUTS["client_brief"], dials={"trust": "task", "saying": "loudly", "evil": "x"})
    await act(c, "event.save_inputs", {"key": "client_brief", "inputs": inputs})
    g = await act(c, "event.get", {"key": "client_brief"})
    assert g["inputs"]["dials"] == {"trust": "task"}
    _, g = await _make(c, "client_brief", inputs)
    assert g["status"] == "needs_more" and any("four dials" in q for q in g["questions"])
    fld = next(x for x in F["fields"] if x["key"] == "dials")
    assert engine.dial_text(fld, INPUTS["client_brief"]["dials"]) == {"Trust": "Relationship first", "Saying it": "Softly",
                                                                       "Deciding": "The top decides", "Time": "Flexible"}


def test_without_a_way_in_there_are_routes_and_no_introduction():
    out = {"brief": {"connect": "x", "intro": "Hi Anil", "routes": [{"a": "LinkedIn", "b": "Second-degree"}]}}
    brief.assemble(out, {"way_in": ""}, FACTS)
    assert out["brief"]["intro"] == "" and out["brief"]["connect"] == "" and out["brief"]["routes"]
    out = {"brief": {"intro": "Hi Anil", "routes": [{"a": "LinkedIn", "b": "x"}]}}
    brief.assemble(out, {"way_in": "Anil Joshi"}, FACTS)
    assert out["brief"]["routes"] == [] and out["brief"]["intro"] == "Hi Anil"


def test_nothing_unsourced_survives_and_a_strong_fit_has_no_alternatives():
    out = {"brief": {"summary": {"fit": "medium", "source": "S9"},
                     "changed": [{"date": "", "text": "Opened Chakan", "means": "m", "source": "S2"}, {"date": "2026", "text": "Made up", "means": "m", "source": "S9"}],
                     "others": [{"role": "Plant head", "name": "R. Kulkarni", "why": "w", "source": ""}],
                     "alternatives": [{"company": "Pune Brakes", "why": "w", "source": "S3"}, {"company": "Imagined Ltd", "why": "w", "source": ""}],
                     "letter": {"why_company": "x", "source": "S4"}}}
    brief.assemble(out, {}, FACTS)
    b = out["brief"]
    assert [e["text"] for e in b["changed"]] == ["Opened Chakan"] and b["changed"][0]["date"] == "2026-10-03"
    assert b["others"][0]["name"] == "" and [a["company"] for a in b["alternatives"]] == ["Pune Brakes"]
    assert b["summary"]["source"] == "" and b["letter"]["source"] == ""          # a conflict note has no page: never a source
    out["brief"]["summary"]["fit"] = "strong"
    brief.assemble(out, {}, FACTS)
    assert out["brief"]["alternatives"] == []


def test_the_value_estimate_shows_its_working_and_is_not_wrapped_as_unknown():
    raw = {"brief": {"value": {"figure": "Roughly ₹4.8 crore a year, an estimate", "working": ["12 days × ₹40 lakh a day = ₹4.8 crore"], "assumptions": ["₹40 lakh a day of sales"]},
                     "summary": {"worth": "About ₹4.8 crore a year (estimate)"}, "glance": [{"text": "Revenue is ₹77 crore.", "source": "S1"}]}}
    rest, est, est_text = engine._estimates(F, raw)
    assert "value" not in rest["brief"] and "4.8" in est_text
    bad = check.unknown_numbers(rest, "notes\n" + est_text)
    assert "₹77 crore" in bad and not any("4.8" in x for x in bad)        # the summary may repeat the estimate; a made-up fact may not


def test_a_fact_over_a_year_old_is_marked_old():
    today = date(2026, 12, 15)
    assert engine.is_old("2025-06-01", today) and engine.is_old("2024", today)
    assert not engine.is_old("2026-03", today) and not engine.is_old("", today)


def test_the_writer_is_sent_back_for_prepared_for_personal_details_a_missing_intro_and_a_long_letter():
    raw = {"brief": {"person": "Prepared for Kaveri. Her husband runs a hospital.", "intro": "", "letter": {"why_company": "word " * 260}, "value": {}}}
    p = " ".join(brief.raw_problems(raw, {"way_in": "Anil Joshi"}))
    assert "prepared for" in p and "husband" in p and "introduction request" in p and "under 250" in p and "working shown" in p
    assert "two realistic routes" in " ".join(brief.raw_problems({"brief": {"routes": []}}, {"way_in": ""}))


async def test_sources_list_publisher_title_date_and_mark_old_and_wiki_ones():
    c, ws = await _participant()
    await _make(c, "client_brief")
    html = (await c.get("/api/event/doc/client_brief/preview")).text
    src = html[html.index('<div class="sources">'):]
    assert "Example News" in src and "“New plant”" in src and "2 October 2026" in src
    assert "<li>. <a" not in src and "<li></li>" not in src                  # no empty entries


def test_the_brief_is_not_sent_as_a_strict_schema_and_its_answer_is_put_into_shape():
    # the API refuses the brief's 20-section schema ("compiled grammar is too large"), so it is shaped in code instead
    assert F.get("loose_schema")
    schema = engine.schema_for(F["outputs"][0], True)
    got = engine.conform({"summary": {"fit": "Stretch", "extra": 1}, "glance": "One fact", "dials": [{"dial": "Trust", "differs": "yes"}],
                          "opening": ["Para one", "Para two"], "find_out": ["Q1", "", None], "stray": "x"}, schema)
    assert got["summary"]["fit"] == "stretch" and "extra" not in got["summary"] and got["summary"]["why_now"] == ""
    assert got["dials"][0] == {"dial": "Trust", "setting": "", "reason": "", "differs": True}
    assert got["find_out"] == ["Q1"] and got["needs_more"] == [] and "stray" not in got and got["letter"]["discuss"] == []
    assert got["glance"] == [{"text": "One fact", "source": ""}] and got["opening"] == ["Para one", "Para two"]
    assert engine.conform({"people": [{}, {"role": "Plant head"}]}, {"type": "object", "properties": {"people": engine.KIND_SCHEMA["people"]}})["people"] \
        == [{"role": "Plant head", "name": "", "why": "", "source": ""}]


def test_events_run_newest_first():
    facts = FACTS + [{"id": "S5", "text": "Results.", "url": "https://bs.example/q2", "about": "recent", "date": "2026-11-07"}]
    out = {"brief": {"changed": [{"text": "a", "source": "S2", "date": "2026-10-03"}, {"text": "b", "source": "S5", "date": ""}]}}
    brief.assemble(out, {}, facts)
    assert [e["text"] for e in out["brief"]["changed"]] == ["b", "a"]


def test_an_estimate_with_blanks_and_a_stretch_without_alternatives_are_sent_back():
    raw = {"brief": {"summary": {"fit": "stretch", "worth": "Estimate only: [your %]"}, "value": {"working": ["x"]}, "alternatives": []}}
    p = " ".join(brief.raw_problems(raw, {"way_in": "A"}, FACTS))
    assert "rough rupee figure" in p and "S3" in p
    raw["brief"]["summary"] = {"fit": "strong", "worth": "About ₹2 crore, an estimate"}
    p = " ".join(brief.raw_problems(raw, {"way_in": "A"}, FACTS))
    assert "rough rupee figure" not in p and "better-fit" not in p


def test_fact_ids_in_running_text_become_footnotes():
    from app.domain.event import render
    class D:                                       # just what _inline_cites needs
        src = {"S4": {"url": "https://a.example"}, "S10": {"url": "https://b.example"}}
        src_order = []
        sup = render.Doc.sup
    d = D()
    out = render._inline_cites(d, "<p>He is CFO (S4, 6 August 2026). Mention NINL (15 November 2026, S10). See S10. Galaxy S23 (S99).</p>")
    assert "S4" not in out and "S10" not in out and "(6 August 2026)" in out and "(15 November 2026)" in out
    assert out.count('<sup class="src">2</sup>') == 2 and "Galaxy S23" in out and "S99" not in out


def test_the_cover_date_is_the_date_in_india():
    from datetime import datetime
    from app.domain.event import render
    class D:
        v = {"made_at": datetime(2026, 12, 14, 19, 52)}      # 01:22 on the 15th in India
    assert render.made(D()) == "15 December 2026"


def test_events_sort_by_their_real_date_whatever_way_the_writer_wrote_it():
    facts = [{"id": "S1", "text": "a", "url": "https://x.example/1", "about": "recent", "date": "2026-11-07"},
             {"id": "S2", "text": "b", "url": "https://x.example/2", "about": "recent", "date": "2026-06-03"},
             {"id": "S3", "text": "c", "url": "https://x.example/3", "about": "recent", "date": ""},
             {"id": "S4", "text": "d", "url": "https://x.example/4", "about": "recent", "date": "2026-12-01"}]
    out = {"brief": {"changed": [{"text": "a", "source": "S1", "date": "7 November 2026"}, {"text": "b", "source": "S2", "date": "3 June 2026"},
                                 {"text": "c", "source": "S3", "date": "15 November 2026"}, {"text": "d", "source": "S4", "date": "1 December 2026"}]}}
    brief.assemble(out, {}, facts)
    assert [e["text"] for e in out["brief"]["changed"]] == ["d", "c", "a", "b"]
    assert brief.sort_date("July 2026") == "2026-07-28" and brief.sort_date("2026") == "2026-12-28" and brief.sort_date("soon") == ""


def test_the_letter_ends_on_the_call_line_then_only_the_sign_off():
    out = {"brief": {"letter": {"close": "I would be glad to share a one-page outline. Warm regards, Shreyas"}}}
    brief.assemble(out, {}, FACTS)
    assert out["brief"]["letter"]["close"] == "Warm regards, Shreyas"
    out = {"brief": {"letter": {"close": "With regards, Shreyas"}}}
    brief.assemble(out, {}, FACTS)
    assert out["brief"]["letter"]["close"] == "With regards, Shreyas"
