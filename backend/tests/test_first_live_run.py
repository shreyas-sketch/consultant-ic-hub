"""What the first live runs showed (15 Dec 2026): nothing is put in the client's mouth, no internal paper is a source, no email has a
blank, and questions are asked in one round."""
import re
from datetime import date, timedelta

from app.domain.event import check, fees, findings, proposal
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

K = {"levels": [{"name": "Diagnosis", "fee": "₹3,00,000", "gets": "I map where trucks wait."}, {"name": "Build", "fee": "₹7,00,000", "gets": "Automations"}]}


def test_the_clients_words_are_quoted_only_when_they_said_them_and_a_level_is_described_in_their_world():
    out = {"deck": {"s2": {"headline": "Every change waits.", "quote": "Every change waits for the MD.", "told": False},
                    "s9": {"how_long": [{"level": "diagnosis", "how_long": "Three weeks", "gets": "I map where the close waits."}]}},
           "note": {"email": ["Dear [name],", "Thank you for your time today."]}}
    proposal.assemble(out, INPUTS["proposal"], K, {})
    assert out["deck"]["s2"]["quote"] == "" and out["note"]["email"] == ["Thank you for your time today."]
    assert [x["gets"] for x in out["deck"]["s9"]["levels"]] == ["I map where the close waits.", "Automations"]


def test_one_at_a_time_is_not_a_number():
    assert not fees.has_number("Tools are bought one at a time.") and fees.has_number("It took one week.") and fees.has_number("3 days")


def test_a_future_date_is_a_plan_and_a_past_one_is_still_checked():
    ahead, past = date.today() + timedelta(days=130), date.today() - timedelta(days=400)
    f = lambda d: f"{27 if d.day < 13 else d.day} {d.strftime('%B %Y')}"
    assert check.fix_numbers({"a": {"b": f"We finish on {f(ahead)}."}}, "")[1] == []
    assert check.fix_numbers({"a": {"b": f"They closed it on {f(past)}."}}, "")[1] != []


def test_our_own_papers_are_never_a_source_and_the_guide_skips_a_cost_slide_that_is_not_there():
    raw = {"deck": {"findings": [{"title": "The close depends on spreadsheets.", "source": "Client Brief, public company information, 2026"}],
                    "appendix": ["This deck uses public information and the brief only.", "One unit comes first."], "decision": {"decision": "Approve it."}},
           "guide": {"email": {"subject": "Next step", "body": "Hello,\nThank you for today.\nDecision agreed: [decision]."}}}
    assert any("own papers" in p for p in findings.raw_problems(raw, {}, {})) and any("have no blanks" in p for p in findings.raw_problems(raw, {}, {}))
    findings.assemble(raw, {"findings": [{"what": "x"}]}, {}, {})
    assert raw["deck"]["findings"][0]["source"] == "" and raw["deck"]["appendix"] == ["One unit comes first."]
    assert raw["guide"]["email"]["body"] == "Hello,\nThank you for today."
    assert not any("costing" in r["a"] for r in raw["guide"]["run"])


async def test_the_writer_asks_in_one_round_only(monkeypatch):
    from app.domain.event import engine
    c, ws = await _participant()
    seen = []
    real = engine.write_output

    async def ask(ctx, f, o, first, *a, **kw):
        got = await real(ctx, f, o, first, *a, **kw)
        seen.append("needs_more" in got)
        return {**got, "needs_more": ["What is your framework?"]} if "needs_more" in got else got
    monkeypatch.setattr(engine, "write_output", ask)
    _, g = await _make(c, "outlook")
    assert g["status"] == "needs_more" and g["questions"] == ["What is your framework?"]
    _, g = await _make(c, "outlook")
    assert g["status"] == "ready" and True in seen and not any(seen[-2:])


async def test_an_email_is_signed_once_and_a_footer_never_starts_with_a_dot():
    from app.domain.event import render, visuals
    from app.domain.event.features import BY_KEY
    d = render.Doc(BY_KEY["findings"], {"outputs": {}}, {}, {"name": "Shreyas"}, visuals.palette("#22318C"), {}, {"company": "Tata Steel"}, {})
    assert render.cmail(d, "Hello,\nRegards,\nShreyas").count("Shreyas") == 1 and render.cmail(d, "Hello,").count("Shreyas") == 1
    assert re.search(r'class="foot"><span>Shreyas · Tata Steel<', render.slide(d, "", "", 2, 3))


# The second live run: someone was said to have been interviewed, and the proposal took a deck of opinions for a finished diagnostic.

def test_nobody_is_ever_said_to_have_been_interviewed_unless_the_consultant_wrote_it():
    raw = {"deck": {"looked": {"title": "We looked closely.", "people": "Finance operations and control", "data": "Public disclosures"},
                    "findings": [{"title": "The close depends on spreadsheets."}],
                    "answer": {"lines": ["Finding 1: The close depends on spreadsheets. Recommendation: map it. Decision: approve it."]}}}
    assert any("never say anyone was interviewed" in p for p in findings.raw_problems({"deck": {"looked": {"title": "We spoke to finance."}}}, {}, {}))
    findings.assemble(raw, {"findings": [{"what": "x"}]}, {}, {})
    assert raw["deck"]["looked"] == {} and any("What we looked at" in x for x in raw["guide"]["before"])
    assert raw["deck"]["answer"]["lines"] == ["The close depends on spreadsheets."]
    kept = {"deck": {"looked": {"people": "The MD and six plant heads"}, "findings": []}}
    findings.assemble(kept, INPUTS["findings"], {}, {})
    assert kept["deck"]["looked"]["people"] == "The MD and six plant heads"


def test_level_one_stays_until_a_diagnostic_with_evidence_has_been_run():
    doc = lambda basis: {"findings": {"versions": [{"n": 1, "outputs": {"deck": {}}, "inputs": {"basis": basis}}], "current": 1}}
    for basis, first, run in (("", "Diagnosis", False), ("Close calendar, April to September", "Build", True)):
        out = {"deck": {}}
        proposal.assemble(out, {}, K, doc(basis))
        assert out["deck"]["s9"]["levels"][0]["name"] == first and out["deck"]["findings_run"] is run


def test_a_target_is_never_shown_as_a_result():
    from app.domain.event import retainer
    raw = lambda: {"proposal": {"achieved": [{"measure": "Days to approve", "before": "19", "after": "3"}]}}
    out = retainer.assemble(raw(), dict(INPUTS["retainer"], results=""), {}, {})
    assert out["proposal"]["achieved"] == [] and any("No results yet" in x for x in out["playbook"]["before"])
    assert retainer.assemble(raw(), INPUTS["retainer"], {}, {})["proposal"]["achieved"][0]["after"] == "3"


# The full live sweep: an answer wrapped one level down failed whole documents; a name found by research ended on a cover.

def test_an_answer_wrapped_one_or_two_levels_down_is_still_read():
    from app.domain.event.engine import unwrap
    keys = {"agenda", "data"}
    good = {"agenda": [{"item": "Open"}], "data": []}
    assert unwrap(good, keys) == good
    assert unwrap({"kickoff": good}, keys) == good and unwrap({"document": {"kickoff": good}}, keys) == good
    assert unwrap({"needs_more": [], "kickoff": good}, keys) == {"needs_more": [], **good}
    assert unwrap({"nothing": "here"}, keys) == {"nothing": "here"}


def test_a_cover_names_only_the_person_the_consultant_named():
    from app.domain.event import render, visuals
    from app.domain.event.features import BY_KEY
    mb = {"meeting_brief": {"versions": [{"n": 1, "outputs": {"brief": {"summary": {"name": "Mr. Found Online (confirm)", "role": "Manager"}}}}], "current": 1}}
    d = lambda dream: render.Doc(BY_KEY["proposal"], {"outputs": {}}, {}, {"name": "Shreyas"}, visuals.palette("#22318C"), {}, dream, mb)
    assert render._prepared_for(d({"company": "X Ltd", "role": "Managing Director"})) == "Prepared for Managing Director, X Ltd"
    assert render._prepared_for(d({"company": "X Ltd", "role": "CFO", "person": "Anita Rao"})) == "Prepared for Anita Rao, CFO, X Ltd"
    # review of 16 Dec: a Meeting Brief that names its person plainly addresses every document to them
    mb["meeting_brief"]["versions"][0]["outputs"]["brief"]["summary"] = {"name": "Asha Rao", "role": "Chief Financial Officer"}
    assert render._prepared_for(d({"company": "X Ltd", "role": "Managing Director"})) == "Prepared for Asha Rao, Chief Financial Officer, X Ltd"


def test_the_framework_has_the_same_stages_in_every_document():
    from app.domain.event import profile
    out = {"profile": {"framework": [{"stage": "Map", "line": "a"}, {"stage": "Own", "line": "b"}, {"stage": "Connect", "line": "c"}, {"stage": "Build on top", "line": "d"}]}}
    profile.assemble(out, INPUTS["profile_pack"], {"name": "S"}, {"diagnostic": {"inputs": {"stages": ["Map", "Connect", "Automate", "Scale"]}}})
    assert [x["stage"] for x in out["profile"]["framework"]] == ["Map", "Connect", "Automate", "Scale"]


def test_a_list_is_read_however_the_model_wrapped_it():
    from app.domain.event.engine import KIND_SCHEMA, conform
    want = [{"a": "Last month's orders", "b": "Map"}, {"a": "Tool invoices", "b": "Automate"}]
    cells = [list(x.values()) for x in want]
    titled = [{"Ask for on day one": x["a"], "Stage": x["b"]} for x in want]
    for got in (want, {"items": want}, cells, {"items": cells}, titled, {"rows": titled}):
        assert conform(got, KIND_SCHEMA["pairs"]) == want, got
    agenda = [{"minutes": "10", "item": "Open", "who": "Me"}]
    for got in (agenda, {"items": agenda}, [["10", "Open", "Me"]], [{"Minutes": "10", "Item": "Open", "Who": "Me"}], {"total": "60", "items": agenda}):
        assert conform(got, KIND_SCHEMA["agenda"]) == agenda, got
    assert conform({"a": "one", "b": "row"}, KIND_SCHEMA["pairs"]) == [{"a": "one", "b": "row"}]
    assert conform({"items": ["x", "y"]}, KIND_SCHEMA["bullets"]) == ["x", "y"]


async def test_a_rewrite_that_sends_back_only_the_fixed_part_keeps_the_rest(monkeypatch):
    from app.domain.event import engine
    assert engine.filled({"a": "", "b": "new", "c": {"x": ""}}, {"a": "old", "b": "old", "c": {"x": "y"}}) == {"a": "old", "b": "new", "c": {"x": "y"}}
    c, ws = await _participant()
    await _make(c, "client_brief")
    real = engine.write_output

    async def partial(ctx, f, o, first, *a, **kw):
        got = await real(ctx, f, o, first, *a, **kw)
        problems = a[6] if len(a) > 6 else kw.get("problems")
        return {key: ([] if isinstance(v, list) else {} if isinstance(v, dict) else "") if i else v for i, (key, v) in enumerate(got.items())} if problems else got
    monkeypatch.setattr(engine, "write_output", partial)
    monkeypatch.setattr(engine, "review", lambda *a, **kw: ["Tighten the goal."])
    _, g = await _make(c, "engagement_plan")
    assert g["status"] == "ready", g.get("error")
    assert g["version"]["outputs"]["kickoff"]["data"] and g["version"]["outputs"]["hard"]["risks"]


def test_covers_fit_long_titles_years_are_not_bars_and_a_release_redraws_old_pdfs():
    from app.domain.event import outlook, pdfs, render, retainer, visuals
    from app.domain.event.features import BY_KEY
    d = render.Doc(BY_KEY["outlook"], {"outputs": {}}, {}, {"name": "S"}, visuals.palette("#22318C"), {}, {}, {})
    assert "<h1 class=l2>" in render.cover(d, "x" * 100, "") and "<h1 class=l1>" in render.cover(d, "x" * 60, "") and "<h1>" in render.cover(d, "Short", "")
    facts = [{"id": "S1", "url": "https://oecd.org/a", "text": "E-invoicing starts in Belgium in 2026 and the UK in 2029; 94 percent agree."}]
    out = {"paper": {"numbers": [{"figure": "94 percent", "label": "agree", "source": "S1"}], "trends": [{"title": "t", "exhibit": {"items": [
        {"label": "Belgium", "value": "2026", "source": "S1"}, {"label": "UK", "value": "2029", "source": "S1"}]}}]}}
    outlook.assemble(out, INPUTS["outlook"], {}, {}, facts)
    assert out["paper"]["trends"][0]["exhibit"]["items"] == [] and out["paper"]["numbers"][0]["figure"] == "94%"
    mb = {"versions": [{"n": 1, "outputs": {"brief": {"summary": {"name": "[add the name]", "role": "Director, reached through a friend"}}}}], "current": 1}
    got = retainer.assemble({}, INPUTS["retainer"], {}, {"meeting_brief": mb, "client_brief": {"inputs": {"role": "Managing Director"}}})
    assert got["proposal"]["for_whom"] == "Managing Director"
    assert len(pdfs._code_tag()) == 10


# The four left before the event.

async def _research(monkeypatch, answer, key="client_brief", inputs=None, docs=None):
    import json
    from app.domain.event import engine
    from app.domain.event.features import BY_KEY

    async def found(*a, **kw):
        return {"text": json.dumps(answer), "urls": {x["url"] for x in answer["facts"]}, "cost_paise": 0, "searches": 1}

    async def nothing(*a, **kw):
        return "s"
    trace = type("T", (), {"step": nothing, "end": nothing, "found": nothing})()
    monkeypatch.setattr(engine.llm, "web_research", found)
    monkeypatch.setattr(engine.limits, "add_ai_cost", nothing)
    return await engine.research(type("C", (), {"ws_id": "w"})(), trace, BY_KEY[key], inputs or {"company": "Sahyog Distributors", "place": "Pune"}, {}, docs or {})


async def test_a_namesake_is_never_taken_for_the_client(monkeypatch):
    fact = lambda url, about: {"text": f"Something about {about}.", "url": url, "about": about}
    facts = [fact("https://sahyog.example/about", "glance"), fact("https://sahyog.example/team", "person"), fact("https://other.example/x", "alternative")]
    sure = await _research(monkeypatch, {"found": True, "same_company": "yes", "facts": facts})
    assert sure["found"] and len(sure["facts"]) == 3 and not sure["unsure"]
    maybe = await _research(monkeypatch, {"found": True, "same_company": "unsure", "facts": facts})
    assert maybe["unsure"] and not maybe["found"] and [x["about"] for x in maybe["facts"]] == ["alternative"]
    told = await _research(monkeypatch, {"found": True, "same_company": "unsure", "facts": facts}, inputs={"company": "Sahyog", "website": "sahyog.example"})
    assert told["found"] and len(told["facts"]) == 3                       # its website settles which one it is
    buys = await _research(monkeypatch, {"found": True, "same_company": "unsure", "facts": facts}, key="negotiation", docs={"client_brief": {"inputs": {"company": "Sahyog"}}})
    assert buys["facts"] == []
    listed = await _research(monkeypatch, {"found": True, "same_company": "yes", "facts": [fact("https://www.indiamart.com/sahyog", "person"), facts[0]]})
    assert [x["url"] for x in listed["facts"]] == ["https://sahyog.example/about"]


def test_other_companies_in_the_client_brief_are_not_facts_about_the_client():
    from app.domain.event import engine
    doc = {"versions": [{"n": 1, "outputs": {"brief": {"alternatives": [{"company": "Other Ltd", "source": "S2"}]}},
                         "sources": [{"id": "S1", "url": "https://a", "text": "About them"}, {"id": "S2", "url": "https://b", "text": "About Other Ltd"}]}], "current": 1}
    assert [x["id"] for x in engine.earlier_facts(doc)] == ["S1"]


def test_the_meeting_brief_names_a_person_or_nobody():
    from app.domain.event import meeting
    who = lambda name, role: meeting.assemble({"brief": {"summary": {"name": name, "role": role}}}, INPUTS["meeting_brief"], [])["brief"]["summary"]
    assert who("[add the Managing Director's name; it is not in the research]", "Managing Director, X Co., Pune. Reached through a friend.") == {"name": "", "role": "Managing Director, X Co., Pune"}
    assert who("The Managing Director (name not yet known)", "Managing Director")["name"] == ""
    assert who("Koushik Chatterjee", "Executive Director and CFO")["name"] == "Koushik Chatterjee"


def test_the_deal_is_one_level_and_its_own_work():
    from app.domain.event import negotiation as N
    levels = [{"name": "Diagnosis", "fee": "₹3 lakh plus GST", "gets": "A written report with the fixes in order.", "how_long": "Three weeks", "recommended": True},
              {"name": "Workflows", "fee": "₹7 lakh plus GST", "gets": "We build the workflows."}]
    docs = {"proposal": {"versions": [{"n": 1, "outputs": {"deck": {"s9": {"levels": levels}}}}], "current": 1}}
    raw = lambda mail: {"pack": {"deal": {"level": "x", "scope": "Three weeks, then six months of building."}, "close": {"email": mail}}}
    out = N.assemble(raw("The fee is ₹7,00,000 plus GST."), INPUTS["negotiation"], {}, docs, [])["pack"]
    assert out["deal"]["scope"] == "A written report with the fixes in order (three weeks)" and out["deal"]["fee"] == "₹3 lakh plus GST"
    assert any("another level's fee" in x for x in out["checklist"])
    assert any("Diagnosis alone" in p for p in N.raw_problems(raw("The fee is ₹7 lakh."), {}, {}, docs))
    assert not any("Diagnosis alone" in p for p in N.raw_problems(raw("The fee is ₹3,00,000 plus GST."), {}, {}, docs))


def test_every_owner_has_something_to_own_and_the_name_reads_right():
    from app.domain.event import diagnostic, render, visuals
    from app.domain.event.features import BY_KEY
    rep = lambda rows: {"report": {"owners": rows}}
    half = [{"a": "Managing Director", "b": ""}, {"a": "Operations head", "b": "The order process"}]
    assert any("Who owns what" in p for p in diagnostic.raw_problems(rep(half), INPUTS["diagnostic"], {}))
    out = diagnostic.assemble(rep(half), INPUTS["diagnostic"], {})
    assert [x["a"] for x in out["report"]["owners"]] == ["Operations head"]
    d = render.Doc(BY_KEY["diagnostic"], {"outputs": out}, INPUTS["diagnostic"], {"name": "S"}, visuals.palette("#22318C"), {}, {"company": "X"}, {})
    out["product"]["preread"] = ["How long does an approval take?"]
    page = render.r_diagnostic(d)
    assert "Part of The Founder-Free Plant" in page and "the The" not in page and "Who owns what" in page
    out["report"]["owners"] = []
    assert "Who owns what" not in render.r_diagnostic(d)


async def test_a_research_answer_cut_off_is_rescued_and_an_unreadable_one_is_searched_again(monkeypatch):
    from app.domain.event import engine
    whole = '{"found": true, "same_company": "yes", "facts": [{"text": "It sells beauty.", "url": "https://a.example/1", "about": "glance"}, {"text": "It grew 28%.", "url": "https://a.example/2", "about": "rec'
    got = engine._rescued(whole)
    assert [x["text"] for x in got["facts"]] == ["It sells beauty."] and got["same_company"] == "yes"
    assert engine._rescued("I could not finish the search.") is None and engine._rescued("") is None
    answers = iter(["Sorry, I ran out of room.", '{"found": true, "facts": [{"text": "A report notes this.", "url": "https://example.com/report", "about": "trend 1 global"}]}'])
    calls = []

    async def found(*a, **kw):
        calls.append(1)
        return {"text": next(answers), "urls": {"https://example.com/report"}, "cost_paise": 0, "searches": 1, "stop_reason": "max_tokens"}
    monkeypatch.setattr(engine.llm, "web_research", found)
    monkeypatch.setattr(engine, "WRITE_RETRY_SECONDS", 0)
    c, ws = await _participant()
    _, g = await _make(c, "outlook")
    assert g["status"] == "ready" and len(calls) == 2 and g["version"]["notes"] == []


# From the Nykaa run.

def test_stages_are_asked_for_by_name_terms_stay_out_of_the_options_and_fact_ids_become_footnotes():
    from app.domain.event import profile, render, retainer, visuals
    from app.domain.event.features import BY_KEY
    docs = {"diagnostic": {"inputs": {"stages": ["Map", "Connect"]}}}
    raw = lambda *rows: {"profile": {"framework": [{"stage": a, "line": b} for a, b in rows]}}
    assert any("Map, Connect" in p for p in profile.raw_problems(raw(("Own", "x")), INPUTS["profile_pack"], {}, docs))
    assert not any("own stages" in p for p in profile.raw_problems(raw(("Map", "x"), ("Connect", "y")), INPUTS["profile_pack"], {}, docs))
    out = retainer.assemble({"proposal": {"options": [{"name": "Care", "includes": ["A monthly review", "Fee: ₹1,00,000 a month", "Minimum term of 6 months"]}]}},
                            INPUTS["retainer"], {}, {})
    assert out["proposal"]["options"][0]["includes"] == ["A monthly review"]
    src = [{"id": "S3", "url": "https://bse.example/brsr", "text": "x", "publisher": "BSE"}]
    d = render.Doc(BY_KEY["negotiation"], {"outputs": {"pack": {"who": {"decider": "The CFO (S3)."}}}, "sources": src}, {}, {"name": "S"}, visuals.palette("#22318C"), {}, {"company": "X"}, {})
    page = render.r_negotiation(d)
    assert "S3" not in page and '<sup class="src">1</sup>' in page
