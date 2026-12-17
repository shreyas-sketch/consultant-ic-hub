"""The participant's Brain: two documents uploaded once, read in the background, and used to fill what they leave empty."""
import base64
import io
import zipfile

import pytest

from app.db import get_db
from app.domain.event import autofill, brain_docs, engine
from app.domain.event.features import BY_KEY, DEFAULT_TACTICS, FEATURES
from app.domain.event.sample import INPUTS
from tests.conftest import act, login, run_research
from tests.test_event_work import _make, _participant

NICHE = """# Niche Recommendation for Meera Iyer
I help second-generation owners build plants that run without the founder in every meeting.
- "Every decision still waits for my father and the plants stand still"
- "Our best engineers leave because they cannot decide anything"
"""
SCORE = """Credibility Score: 72/100
22 years running plants in four manufacturing companies.
Cut approval time for plant changes from 19 days to 3 days at a castings company with six plant heads.
Trained 40 plant heads to run their own weekly reviews.
"""


def _url(text, mime="text/plain"):
    return f"data:{mime};base64," + base64.b64encode(text if isinstance(text, bytes) else text.encode()).decode()


async def _upload(c, kind, text, name="doc.md"):
    await act(c, "event.brain_upload", {"kind": kind, "data_url": _url(text), "name": name})
    reading = await act(c, "event.brain")
    await run_research()
    return reading, await act(c, "event.brain")


def _docx(*paras):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:document><w:body>" + "".join(f'<w:p><w:r><w:t xml:space="preserve">{p}</w:t></w:r></w:p>' for p in paras) + "</w:body></w:document>")
    return buf.getvalue()


async def test_both_documents_are_read_in_the_background_and_shown_back():
    c, ws = await _participant()
    first = await act(c, "event.brain")
    assert [d["status"] for d in first["docs"]] == ["none", "none"] and not first["have"]
    during, after = await _upload(c, "credibility", SCORE)
    assert during["reading"] and during["docs"][1]["status"] == "reading"
    d = after["docs"][1]
    assert d["status"] == "ready" and d["in_use"] and any("72/100" in x["value"] for x in d["learned"])
    _, after = await _upload(c, "niche", NICHE)
    assert after["docs"][0]["status"] == "ready" and after["have"] and not after["reading"]
    w = await get_db().workspaces.find_one({"_id": ws["_id"]})
    assert "without the founder" in w["setup"]["brief"]["positioning"] and w["setup"]["credibility"]["facts"]
    assert w["levels"][0]["fee_paise"] == 450000_00                                   # the fees they set themselves stay


async def test_word_files_are_read_and_what_cannot_be_read_is_said_at_once():
    from app.domain.workspace.brief import decode
    raw = _docx("Credibility Score: 81/100", "She &amp; her team cut 19 days to 3 days.")
    assert decode(_url(raw, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"), "score.docx") == ("text", "Credibility Score: 81/100\nShe & her team cut 19 days to 3 days.")
    c, ws = await _participant()
    _, after = await _upload(c, "credibility", raw, "score.docx")
    assert after["docs"][1]["status"] == "ready"
    await act(c, "event.brain_upload", {"kind": "niche", "data_url": _url(b"PK\x03\x04broken"), "name": "x.docx"}, status=400)
    await act(c, "event.brain_upload", {"kind": "niche", "data_url": _url("hello"), "name": "x.txt"}, status=400)
    await act(c, "event.brain_upload", {"kind": "other", "data_url": _url(SCORE), "name": "x.txt"}, status=400)


async def test_a_failed_read_is_shown_and_keeps_what_was_there(monkeypatch):
    c, ws = await _participant()
    await _upload(c, "credibility", SCORE)

    async def broken(*a, **kw):
        raise RuntimeError("down")
    monkeypatch.setattr(brain_docs, "read_credibility", broken)
    _, after = await _upload(c, "credibility", SCORE + "More.")
    d = after["docs"][1]
    assert d["status"] == "failed" and "upload it again" in d["error"] and d["in_use"] and after["have"]


async def test_with_a_brain_empty_forms_are_written_without_asking():
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    await _upload(c, "credibility", SCORE)
    _, g = await _make(c, "client_brief", {})
    assert g["status"] == "needs_more" and len(g["questions"]) == 1                   # only who the client is
    _, g = await _make(c, "client_brief", {"company": "Kaveri Auto Components", "role": "Managing Director", "problem": "Everything waits for me."})
    assert g["status"] == "ready", g
    assert g["inputs"]["problem"].startswith("Everything waits for me. ") and g["filled"]["problem"] == "added"
    assert g["inputs"]["role"] == "Managing Director" and "role" not in g["filled"]
    assert any(n.startswith("Filled from your Brain:") for n in g["version"]["notes"])
    only = {"profile_pack": {"photo": "sample-photo"}, "retainer": {"option_fees": INPUTS["retainer"]["option_fees"]}, "findings": {"findings": INPUTS["findings"]["findings"]},
            "ninety_days": {"practice": "Iyer Operations Advisory"}}
    for f in FEATURES:
        if f["key"] != "client_brief":
            _, g = await _make(c, f["key"], only.get(f["key"], {}))
            assert g["status"] == "ready", (f["key"], g["questions"], g["error"])


@pytest.mark.parametrize("ideas", [True, False])
async def test_a_document_never_fails_for_what_the_brain_could_not_fill(monkeypatch, ideas):
    """No facts in the documents: written around. No ideas either (the AI left them out): asked for, never a failed document."""
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    real = autofill._fake

    def fake(f, want, *a):
        return {"boxes": real(f, {x: y for x, y in want.items() if y.startswith("IDEA")}, *a)["boxes"] if ideas else {"none": ""}, "proof": {}}
    monkeypatch.setattr(autofill, "_fake", fake)
    only = {"client_brief": {"company": "Kaveri Auto Components"}, "origin_story": {"problem": "A plant waited for me."}, "profile_pack": {"photo": "sample-photo"},
            "retainer": {"option_fees": INPUTS["retainer"]["option_fees"]}, "findings": {"findings": [{"what": "Approvals take 19 days", "why": "", "so_what": ""}]},
            "ninety_days": {"practice": "Iyer Operations Advisory"}}
    bad = {}
    for key in ["client_brief"] + [f["key"] for f in FEATURES if f["key"] != "client_brief"]:
        _, g = await _make(c, key, only.get(key, {}))
        if g["status"] == "needs_more" and not ideas and g["questions"]:
            continue
        if g["status"] != "ready":
            bad[key] = (g["status"], g["questions"], g["error"])
        else:
            r = await c.get(f"/api/event/doc/{key}/preview")
            if r.status_code != 200:
                bad[key] = ("preview", r.status_code)
    assert not bad, bad


async def test_without_a_brain_nothing_changes():
    c, ws = await _participant()
    _, g = await _make(c, "client_brief", {"company": "Kaveri"})
    assert g["status"] == "needs_more" and not g["brain"] and g["filled"] == {}
    await act(c, "event.fill", {"key": "client_brief", "inputs": {}}, status=409)


async def test_the_fill_button_gives_the_boxes_back_to_check_and_keeps_what_was_typed():
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    typed = ["What slows you down?", "", "", "", "", "", ""]
    r = await act(c, "event.fill", {"key": "meeting_brief", "inputs": {"questions": typed, "first_line": "Most owners are the bottleneck."}})
    assert r["inputs"]["questions"][0] == typed[0] and len([x for x in r["inputs"]["questions"] if x]) == 7
    assert r["inputs"]["first_line"] == "Most owners are the bottleneck." and "first_line" not in r["filled"]
    assert r["filled"]["questions"] == "suggested"


async def test_create_pressed_while_a_document_is_read_waits_for_it(monkeypatch):
    c, ws = await _participant()
    await act(c, "event.brain_upload", {"kind": "credibility", "data_url": _url(SCORE), "name": "s.txt"})
    await act(c, "event.create", {"key": "origin_story", "inputs": {}})
    await run_research()
    await run_research()
    g = await act(c, "event.get", {"key": "origin_story"})
    assert g["brain"] and g["status"] == "ready", g


# ---------------- what may be filled, and from where ----------------

K = {"name": "Meera", "brief": {}, "credibility": {"facts": [{"kind": "result", "text": "Cut approval time from 19 days to 3 days at a castings company."}]}, "levels": []}


def _apply(key, inputs, got, proof=None):
    f = BY_KEY[key]
    return autofill.apply(f, inputs, autofill.wanted(f, inputs), got, proof or {}, K, {}, DEFAULT_TACTICS)


def test_a_fact_needs_its_words_in_the_documents():
    real = "I cut approval time from 19 days to 3 days at a castings company."
    out, how = _apply("profile_pack", {}, {"result": real}, {"result": "Cut approval time from 19 days to 3 days"})
    assert out["result"] == real and how["result"] == "document"
    made_up = "At a bank in Mumbai I saved the treasury team a fortune by rebuilding their forecasts."
    assert "result" not in _apply("profile_pack", {}, {"result": made_up}, {"result": "saved the treasury team a fortune"})[1]
    assert "result" not in _apply("profile_pack", {}, {"result": made_up})[1]
    out, how = _apply("fee_sheet", {}, {"stories": [real, made_up]}, {"stories": "Cut approval time from 19 days to 3 days"})
    assert out["stories"][0] == real and out["stories"][1] == ""                       # each story has to be there itself


def test_the_client_and_what_was_found_there_are_never_taken_from_the_documents():
    real = "Cut approval time from 19 days to 3 days at a castings company."
    assert not {"company", "website", "person", "way_in"} & set(autofill.wanted(BY_KEY["client_brief"], {}))
    assert autofill.wanted(BY_KEY["findings"], {}) == {}
    assert "company" not in _apply("client_brief", {}, {"company": "A castings company"}, {"company": real})[1]


def test_a_suggestion_made_earlier_is_not_proof_of_a_fact():
    said = "The owner of a pump maker lost three engineers in one month."
    f, want = BY_KEY["origin_story"], autofill.wanted(BY_KEY["origin_story"], {})
    docs = {"client_brief": {"inputs": {"problem": said}, "filled": {"problem": "suggested"}}}
    assert "problem" not in autofill.apply(f, {}, want, {"problem": said}, {"problem": said}, K, docs, [])[1]
    docs["client_brief"]["filled"] = {}                                                # typed by the participant: it counts
    assert autofill.apply(f, {}, want, {"problem": said}, {"problem": said}, K, docs, [])[0]["problem"] == said


async def test_a_box_they_change_is_no_longer_marked():
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    r = await act(c, "event.fill", {"key": "client_brief", "inputs": {"company": "Kaveri"}})
    assert r["filled"]["worries"] == "suggested"
    await act(c, "event.save_inputs", {"key": "client_brief", "inputs": {**r["inputs"], "worries": "He worries about his son."}})
    left = (await act(c, "event.get", {"key": "client_brief"}))["filled"]
    assert "worries" not in left and left["measured"] == "suggested"


async def test_an_origin_story_is_asked_for_when_no_document_tells_one(monkeypatch):
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    monkeypatch.setattr(autofill, "_fake", lambda *a: {"boxes": {"resolution": "I teach owners to decide less.", "sentence": "The plant should not wait for you."}, "proof": {}})
    _, g = await _make(c, "origin_story", {})
    assert g["status"] == "needs_more" and len(g["questions"]) == 1
    _, g = await _make(c, "origin_story", {"problem": "A plant that waited for me."})      # one line is enough
    assert g["status"] == "ready", g


def test_a_figure_nobody_gave_never_gets_in():
    out, how = _apply("fee_sheet", {}, {"value_line": "It frees time for the owner. It is worth ₹47 lakh a year."})
    assert out["value_line"] == "It frees time for the owner."


def test_typed_words_stand_and_word_for_word_boxes_are_never_added_to():
    f = BY_KEY["fee_sheet"]
    want = autofill.wanted(f, {"fee_sentence": "It is ₹3 lakh.", "value_line": "It saves time.", "fears": ["Too much?", "", ""]})
    assert "fee_sentence" not in want and want["value_line"].endswith("ADD") and "fears" in want
    out, _ = _apply("fee_sheet", {"fears": ["Too much?", "", ""]}, {"fears": ["Too much?", "Why you?", "Can you wait?"]})
    assert out["fears"] == ["Too much?", "Why you?", "Can you wait?"]
    board = [{"headline": "Mine stays.", "line": ""}] + [{"headline": "", "line": ""}] * 9
    out, _ = _apply("proposal", {"storyboard": board}, {"storyboard": [{"headline": f"Slide {w} makes a point.", "line": "Because."} for w in "a b c d e f g h i j".split()]})
    assert out["storyboard"][0] == {"headline": "Mine stays.", "line": "Because."} and out["storyboard"][9]["headline"] == "Slide j makes a point."
    out, _ = _apply("negotiation", {}, {"tactics": ["Made up tactic", DEFAULT_TACTICS[0], DEFAULT_TACTICS[2], DEFAULT_TACTICS[3]]})
    assert out["tactics"] == [DEFAULT_TACTICS[0], DEFAULT_TACTICS[2], DEFAULT_TACTICS[3]]
    out, _ = _apply("client_brief", {"dials": {"trust": "task"}}, {"dials": {"trust": "relationship", "saying": "softly", "deciding": "top", "time": "whenever"}})
    assert out["dials"] == {"trust": "task", "saying": "softly", "deciding": "top"}


def test_a_plans_numbers_have_ordinary_defaults_marked_as_suggestions():
    out, how = _apply("ninety_days", {"hours": 12}, {"notes": "Write to people I know and open conversations."})
    from datetime import date
    d = date.fromisoformat(out["launch"])
    assert d.weekday() == 0 and (d - date.today()).days >= 21 and out["hours"] == 12 and how["network"] == "suggested"


def test_the_score_itself_is_never_filled_in():
    k = {**K, "credibility": {**K["credibility"], "score": "72/100"}}
    f, said = BY_KEY["profile_pack"], "I have a credibility score of 72/100 from my assessment."
    assert "future" not in autofill.apply(f, {}, autofill.wanted(f, {}), {"future": said}, {}, k, {}, [])[1]


def test_the_score_itself_never_reaches_the_writer():
    k = {"credibility": {"score": "72/100", "gaps": ["No book yet"], "facts": [{"kind": "result", "text": "Cut it to 3 days"}]}, "levels": []}
    said = str(engine._profile_for_prompt(k))
    assert "Cut it to 3 days" in said and "72/100" not in said and "No book yet" not in said


async def test_setting_up_the_office_later_keeps_the_brain():
    from app.agents.setup import build_account
    from app.core.context import system_ctx
    c, ws = await _participant()
    await _upload(c, "credibility", SCORE)
    await build_account(system_ctx(ws["_id"]), {"name": "Meera Iyer, Iyer Operations Advisory", "who": "plant owners"})
    b = await act(c, "event.brain")
    assert b["docs"][1]["in_use"] and (await get_db().workspaces.find_one({"_id": ws["_id"]}))["setup"]["credibility"]["facts"]


async def test_a_first_login_knows_it_is_an_event_practice():
    c, ws = await _participant()
    me = (await c.get("/api/auth/me")).json()
    assert me["workspaces"][0]["event"] is True


async def test_brain_documents_have_their_own_queue():
    """A hall uploads at once: reading never waits behind the documents being written, nor they behind it."""
    from app.workers import research
    c, ws = await _participant()
    await act(c, "event.create", {"key": "client_brief", "inputs": INPUTS["client_brief"]})
    await act(c, "event.brain_upload", {"kind": "credibility", "data_url": _url(SCORE), "name": "s.txt"})
    main, brain = research.Runners().all
    assert main.worker != brain.worker and "event_doc" in main.kinds and "brain_doc" not in main.kinds
    assert (await research.claim(brain.worker, brain.kinds))["kind"] == "brain_doc" and await research.claim(brain.worker, brain.kinds) is None
    assert (await research.claim(main.worker, main.kinds))["kind"] == "event_doc"


def test_a_hall_on_one_network_can_sign_in_while_the_event_is_on():
    import os
    import subprocess
    import sys
    show = "from app.core import settings as s; print(s.OTP_PER_IP_PER_HOUR, s.SIGNUP_CODES_PER_HOUR, s.OTP_PER_PHONE_PER_HOUR)"

    def limits(on):
        env = {k: v for k, v in os.environ.items() if k not in ("QA_MODE", "OTP_PER_IP_PER_HOUR", "SIGNUP_CODES_PER_HOUR")}
        return subprocess.run([sys.executable, "-c", show], env={**env, "QA_MODE": "false", "EVENT_OPEN_SIGNUP": on}, capture_output=True, text=True).stdout.split()
    assert limits("true") == ["400", "400", "10"] and limits("false") == ["30", "100", "10"]


# ---------------- imagined client lines, private notes and empty boxes (all content here is made up) ----------------

GUESS = "Every small change waits for my father, and the plant stands still."
REAL = {"headline": "Advisor to second-generation plant owners", "problems": [{"label": "Waiting", "quote": GUESS}],
        "sponsor_sentence": "Our plant heads decide for themselves now, and nobody waits for a signature.",
        "constraints": ["Works only three days a week"], "self_scores": [{"skill": "Public speaking", "score": 2}], "targets": {"six_months": "₹9 L"},
        "plan_90": [{"days": "1-30", "focus": "First calls", "items": []}], "first_actions": ["Call five old colleagues"]}


def test_a_line_imagined_for_a_client_is_never_told_as_theirs():
    k = {"brief": REAL, "credibility": {}, "levels": [], "problem": GUESS, "name": "Meera Iyer", "practice": "", "tone": "warm"}
    f = BY_KEY["origin_story"]
    for said in (REAL["sponsor_sentence"], GUESS):
        out, how = autofill.apply(f, {"problem": "x"}, {"sentence": "IDEA"}, {"sentence": said}, {}, k, {}, DEFAULT_TACTICS)
        assert not out.get("sentence") and not how
    out, _ = autofill.apply(f, {"problem": "x"}, {"sentence": "IDEA"}, {"sentence": "The plant was ready, the signature was not."}, {}, k, {}, DEFAULT_TACTICS)
    assert out["sentence"]
    seen = engine._profile_for_prompt(k)
    assert "problem" not in seen and any("never quote it" in x for x in seen)
    from app.domain.event import origin
    assert "Never write that the client" in origin.writer_notes([], "Ready plant, missing signature.")
    assert "client's voice" in origin.writer_notes([], "He found where our work was waiting.")


def test_what_is_for_the_consultant_alone_stays_out_of_the_forms():
    seen = autofill.for_fill(REAL, "engagement_plan")
    assert not {"constraints", "self_scores", "targets", "plan_90", "first_actions", "sponsor_sentence"} & set(seen)
    assert "quote" not in seen["problems"][0] and GUESS in seen["problems"][0].values()
    mine = autofill.for_fill(REAL, "ninety_days")                       # their private plan may use the plan and its limits, never the scores
    assert mine["plan_90"] and mine["constraints"] and "self_scores" not in mine and "targets" not in mine


def test_a_box_with_nothing_to_say_is_left_empty_not_filled_with_that():
    facts = "At a castings company I moved approvals to the plant heads and waiting time dropped sharply across six plants."
    k = {"brief": {}, "credibility": {"facts": [{"kind": "result", "text": facts}, {"kind": "other", "text": "decision rights common family owned plants example give"}]}, "levels": []}
    out, _ = autofill.apply(BY_KEY["outlook"], {}, {"examples": "FACT"}, {"examples": [facts, "I have not seen decision rights become common in family owned plants, so I have no example to give."]},
                            {"examples": facts}, k, {}, DEFAULT_TACTICS)
    assert out["examples"][0] and not any("no example" in x for x in out["examples"])


async def test_story_boxes_left_empty_are_asked_for_again_when_the_documents_tell_stories(monkeypatch):
    story = "A castings company was about to lose two plant heads because every decision waited for the founder."
    asked = []

    async def ai(size, system, prompt, fake, **kw):
        asked.append(prompt)
        if len(asked) == 1:
            return {"boxes": {"value_line": "Not counted yet."}, "proof": {}}, {}
        return {"boxes": {"stories": [story]}, "proof": {"stories": story}}, {}
    monkeypatch.setattr(autofill.llm, "complete_json", ai)

    async def free(*a):
        return None
    monkeypatch.setattr(autofill.limits, "add_ai_cost", free)

    class Ctx:
        ws_id = "w"
    inputs = {"fees": ["a", "b", "c"], "fears": ["1?", "2?", "3?"], "fee_sentence": "The fee is fixed.", "dream": "x"}
    k = {"brief": {}, "credibility": {"stories": [{"situation": story}]}, "levels": []}
    out, how = await autofill.fill(Ctx(), BY_KEY["fee_sheet"], inputs, k, {}, DEFAULT_TACTICS)
    assert len(asked) == 2 and out["stories"][0] == story and how["stories"] == "document"


def test_a_long_sixty_second_story_is_sent_back_to_be_cut():
    from app.domain.event import origin
    raw = {"spoken": {"script": ["word " * 100 + origin.PAUSE, "word " * 82]}}
    assert any("Cut it to" in x for x in origin.raw_problems(raw, {}))
    assert not any("Cut it to" in x for x in origin.raw_problems({"spoken": {"script": ["word " * 100 + origin.PAUSE, "word " * 45]}}, {}))


ODD = [None, 0, 2.5, True, [None], [[]], ["a", ["b"]], [1, 2], {"a": {"b": 1}}, {"trust": ["task", "person"], "saying": None}, [{"q": ["x"], "stage": ["y"]}],
       [{"headline": None, "line": ["a"]}], [{"text": None}], "text"]


@pytest.mark.parametrize("key", [f["key"] for f in FEATURES])
def test_an_answer_in_an_odd_shape_never_fails_the_document(key):
    """On the live site a list came back for a dial, and the whole Client Brief failed."""
    f, proof = BY_KEY[key], "Cut approval time from 19 days to 3 days"
    for fld in f["fields"]:
        for value in ODD:
            for kind in ("IDEA", "FACT", "IDEA ADD"):
                out, how = autofill.apply(f, {}, {fld["key"]: kind}, {fld["key"]: value}, {fld["key"]: proof}, K, {}, DEFAULT_TACTICS)
                engine.gate(f, out, {**K, "name": "A", "levels": []}, {})          # and what is kept can be read by the form


def test_a_dial_given_as_a_list_of_one_is_that_choice():
    f = BY_KEY["client_brief"]
    d = next(x for x in f["fields"] if x["type"] == "dials")["dials"]
    a, b = d[0], d[1]
    out, _ = autofill.apply(f, {}, {"dials": "IDEA"}, {"dials": {a["key"]: [a["options"][0][0]], b["key"]: [o[0] for o in b["options"]]}}, {}, K, {}, DEFAULT_TACTICS)
    assert out["dials"] == {a["key"]: a["options"][0][0]}


async def test_a_headline_filled_from_the_one_liner_is_printed_once():
    from app.core.context import system_ctx
    from app.domain.event import render
    c, ws = await _participant()
    _, g = await _make(c, "origin_story")
    ctx = system_ctx(ws["_id"])
    d = await ctx.data.event_docs.find_one({"feature": "origin_story"})
    line = engine.current(d)["outputs"]["spoken"]["oneliner"]
    INP = {**INPUTS["profile_pack"], "headline": line.rstrip(".") + "."}
    r = await act(c, "event.create", {"key": "profile_pack", "inputs": INP})
    assert r["run_id"]
    await run_research()
    page = await render.build(ctx, "profile_pack", "pdf", 1, None)
    assert 'class="pf-one"' not in page and 'class="pf-head"' in page and ".." not in "".join(
        x for x in page.split("own words:")[1:2])[:400]


def test_a_plan_split_into_half_weeks_is_put_back_into_whole_ones():
    f = BY_KEY["engagement_plan"]
    rows = [{"phase": "Agree", "i_do": "Week 1, first half (Agree): Agree the scope.", "team": "Name a contact.", "see": "A note.", "number": ""},
            {"phase": "Agree", "i_do": "Week 1, second half: Interview the leads.", "team": "Arrange the interviews.", "see": "A list.", "number": "Interviews held"},
            {"phase": "Decide", "i_do": "Week 2 (Decide): Write the report.", "team": "Join the talk.", "see": "The report.", "number": ""}]
    out, _ = autofill.apply(f, {}, {"weeks": "IDEA"}, {"weeks": rows}, {}, K, {}, DEFAULT_TACTICS)
    assert [w["i_do"] for w in out["weeks"]] == ["Agree the scope. Interview the leads.", "Write the report."]
    assert out["weeks"][0]["team"] == "Name a contact. Arrange the interviews." and out["weeks"][0]["number"] == "Interviews held"
    plain = [{"phase": "", "i_do": f"Do thing {i}", "team": "", "see": "", "number": ""} for i in range(4)]
    assert len(autofill.apply(f, {}, {"weeks": "IDEA"}, {"weeks": plain}, {}, K, {}, DEFAULT_TACTICS)[0]["weeks"]) == 4


async def test_a_role_with_nobody_named_says_so():
    from app.core.context import system_ctx
    from app.domain.event import render
    c, ws = await _participant()
    for key in ("client_brief", "diagnostic", "proposal", "fee_sheet", "engagement_plan"):
        _, g = await _make(c, key)
        assert g["status"] == "ready", (key, g["questions"])
    page = await render.build(system_ctx(ws["_id"]), "engagement_plan", "pdf", 1, None)
    assert "Named in week 1" in page and "<td>Sponsor</td>" not in page


def test_another_clients_result_is_never_filled_in_as_this_clients():
    assert "results" not in autofill.wanted(BY_KEY["retainer"], {})


def test_a_sentence_left_out_never_leaves_a_quotation_open():
    from app.domain.event.proposal import strip
    from app.domain.event.render import one_stop, tclean
    assert strip('Say: "Thank you. [Name], what next?"')[0] == 'Say: "Thank you."'
    assert strip('Open with the result. Say "[Result] so far. Thank you all."')[0] == "Open with the result. Thank you all."
    assert strip("Say: “Thank you. [Name], what next?”")[0] == "Say: “Thank you.”"
    assert strip('Say "yes". [Name] agrees.')[0] == 'Say "yes".'
    assert tclean("[Your result]. On another job it held.") == "On another job it held."
    assert one_stop('<a href="../x">My point: never free..</a> Wait... then go..') == '<a href="../x">My point: never free.</a> Wait... then go.'


def test_the_launch_plan_prints_no_label_twice_and_asks_for_a_name_not_a_sentence():
    from app.domain.event import ninety
    assert ninety.unlabelled("Week 3: Target list") == "Target list" and ninety.unlabelled("Days 1 to 30, Open doors: build the list") == "Build the list"
    assert ninety.unlabelled("Weekly rhythm: write first") == "Weekly rhythm: write first"
    assert ninety.name_question({"practice": "I help plants run on time."}, {"name": "Meera Iyer"})
    assert ninety.name_question({"practice": "Iyer Operations Advisory"}, {"name": "Meera Iyer"}) == []


@pytest.mark.parametrize("kind", ["niche", "credibility"])
async def test_one_document_is_enough_for_every_feature(kind):
    """Someone new, with nothing set up and only one of the two documents: every document is made, the fees suggested (17 Dec)."""
    phone = "+919800000777"
    await get_db().invites.insert_one({"_id": "inv-one", "phone": phone, "name": "Meera Iyer", "status": "invited", "via": "event", "event": {"role": "participant", "group": "A"}})
    c = await login(phone, "Meera Iyer", invited=False)
    _, after = await _upload(c, kind, {"niche": NICHE, "credibility": SCORE}[kind])
    assert after["have"] and [d["status"] for d in after["docs"]] == (["ready", "none"] if kind == "niche" else ["none", "ready"])
    only = {"client_brief": {"company": "Kaveri Auto Components"}, "origin_story": {"problem": "A plant waited for me."}, "profile_pack": {"photo": "sample-photo"},
            "retainer": {"option_fees": INPUTS["retainer"]["option_fees"]}, "findings": {"findings": INPUTS["findings"]["findings"]},
            "ninety_days": {"practice": "Iyer Operations Advisory"}}
    fees = {"proposal", "fee_sheet", "negotiation", "ninety_days"}
    for f in FEATURES:
        _, g = await _make(c, f["key"], only.get(f["key"], {}))
        if g["status"] == "needs_more" and any("Settings › Profile" in q or "Your photo" in q for q in g["questions"]):
            _, g = await _make(c, f["key"], only.get(f["key"], {}))       # the one round of profile questions (review of 16 Dec), then written
        assert g["status"] == "ready", (f["key"], g["questions"], g["error"])
        if f["key"] in fees:                                       # no document gave a fee: suggested, and said so on screen
            assert any("suggestions from the AI" in n for n in g["version"]["notes"]), f["key"]
    await get_db().workspaces.update_one({}, {"$set": {"levels": [{"n": n, "name": f"Level {n}", "gets": "A review", "fee_paise": n * 300000_00} for n in (1, 2, 3)]}})
    for key in sorted(fees):
        _, g = await _make(c, key, only.get(key, {}))
        assert g["status"] == "ready", (key, g["questions"], g["error"])
        assert (await c.get(f"/api/event/doc/{key}/preview")).status_code == 200


def test_a_line_with_no_amount_is_not_a_fee():
    fld = next(x for x in BY_KEY["fee_sheet"]["fields"] if x["key"] == "fees")
    assert autofill.merge(fld, [], ["Ran plants for 22 years", "Level 2: ₹4,00,000", ""], DEFAULT_TACTICS, {})[:2] == ["", "Level 2: ₹4,00,000"]
    assert autofill.merge(fld, [], ["Not given", "", ""], DEFAULT_TACTICS, {}) is None


def test_partner_always_shows_what_sets_it_apart_and_a_blank_to_fill_stays_visible():
    from app.domain.event import retainer
    out = retainer.assemble({"proposal": {"options": [{"name": o, "includes": ["A monthly check"], "suits": ""} for o in ("Care", "Grow", "Partner")]}, "playbook": {}},
                            {"monthly": ["A monthly check"], **INPUTS["retainer"]}, {}, {})
    by = {o["name"]: o["includes"] for o in out["proposal"]["options"]}
    assert any("leadership" in x for x in by["Partner"]) and not any("leadership" in x for x in by["Grow"])


async def test_a_documents_title_is_never_taken_for_the_practice_name(monkeypatch):
    c, ws = await _participant()
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"profile.practice_name": "Meera practice"}})
    real = brain_docs._fake
    for title, kept in (("Credibility Code", "Meera practice"), ("CREDIBILITY SCORE", "Meera practice"), ("Iyer Operations Advisory", "Iyer Operations Advisory")):
        monkeypatch.setattr(brain_docs, "_fake", lambda text, t=title: {**real(text), "practice_name": t})
        await _upload(c, "credibility", SCORE)
        assert (await get_db().workspaces.find_one({"_id": ws["_id"]}))["profile"]["practice_name"] == kept
    assert engine.real_practice("Credibility Code", "Meera Iyer") == "" and engine.real_practice("A Niche & Positioning Document", "") == ""


def test_a_fall_is_never_drawn_as_a_rise():
    from app.domain.event import findings
    def chart(title, items, unit="% change"):
        out = {"deck": {"findings": [{"title": title, "what": title, "exhibit": {"type": "bars", "label": "Change", "unit": unit, "items": items}}]}, "guide": {}}
        done = findings.assemble(out, {"findings": [{"what": title}], "numbers": "11 5 19 3"}, {}, {})
        return done["deck"]["findings"][0]["exhibit"]["items"]
    two = [{"label": "Revenue", "value": "11"}, {"label": "Profit", "value": "5"}]
    assert chart("Profit fell 5% while revenue rose 11%.", two) == []
    assert chart("Revenue and profit moved apart.", [two[0], {"label": "Profit", "value": "-5"}]) == []
    assert len(chart("Revenue rose 11% and profit 5%.", two)) == 2
    assert len(chart("Approval time fell from 19 days to 3 days.", [{"label": "Before", "value": "19"}, {"label": "After", "value": "3"}], "days")) == 2


def test_the_fee_line_never_stops_at_a_length_nobody_gave():
    from app.domain.event import fees
    out = fees.assemble({"sheet": {"say": [{"level": "Check", "words": "The check is three weeks. The fee is ₹1,50,000, plus GST."},
                                           {"level": "Reset", "words": "The reset is [add the length]. The fee is ₹3,00,000, plus GST."}], "fees": []}}, {}, {})
    sh = out["sheet"]
    assert [x["words"] for x in sh["say"]] == ["The fee is ₹3,00,000, plus GST.", "The check is three weeks. The fee is ₹1,50,000, plus GST."]
    assert any("Reset has no length" in x for x in sh["flags"])


def test_the_first_level_stays_on_the_proposal_until_a_diagnostic_was_really_run():
    from app.domain.event import proposal
    k = {"levels": [{"n": n, "name": x, "gets": "", "fee": "₹3,00,000"} for n, x in ((1, "Health check"), (2, "Reset"), (3, "Lead"))]}
    def names(basis, recommended=""):
        deck = {"findings": {"current": 1, "versions": [{"n": 1, "inputs": {"basis": basis}, "outputs": {}}]}}
        out = proposal.assemble({"deck": {"s9": {"recommended": recommended}}, "note": {}}, {}, k, deck)
        return [x["name"] for x in out["deck"]["s9"]["levels"]]
    assert names("Public information only: the annual report. No interviews and no internal data.") == ["Health check", "Reset", "Lead"]
    assert names("12 interviews and the approval log, April to June") == ["Reset", "Lead"]
    assert names("12 interviews and the approval log", "Health check") == ["Health check", "Reset", "Lead"]


async def test_a_moment_and_a_client_story_nobody_gave_are_left_out(monkeypatch):
    """A Niche Recommendation holds no stories. With only that, the kit once described a meeting and a client result nobody had told it about."""
    from app.domain.event import origin
    async def no_moment(inputs):
        return ["moment", "cost", "number"]
    monkeypatch.setattr(origin, "gaps", no_moment)
    c, _ = await _participant()
    await _upload(c, "niche", NICHE)
    _, g = await _make(c, "origin_story", {"problem": "A plant waited for me."})
    assert g["status"] == "ready", (g["status"], g["questions"], g["error"])
    out = g["version"]["outputs"]
    assert not g["inputs"].get("tension") and out["page"]["moment"] == []
    page = (await c.get("/api/event/doc/origin_story/preview")).text
    assert "The moment it became clear" not in page and "only you know it" in page and "the problem you kept seeing" in page
    _, g = await _make(c, "profile_pack", {"photo": "sample-photo"})
    assert g["status"] == "ready" and not g["inputs"].get("result") and g["version"]["outputs"]["profile"]["case"] == {}
    kit = (await c.get("/api/event/doc/profile_pack/preview")).text
    assert "A client story" not in kit and "One result" not in kit and "5 of 5" in kit and "There is no client story yet" in kit and "Slide 6" not in kit
    _, g = await _make(c, "profile_pack", {"photo": "sample-photo", "result": "A castings maker waited 19 days for approvals; I cut it to 3 days."})
    kit = (await c.get("/api/event/doc/profile_pack/preview")).text
    assert "A client story" in kit and "6 of 6" in kit


def test_the_writer_is_told_not_to_make_up_a_scene_or_a_client():
    from app.domain.event import origin, profile
    assert "Never describe a scene" in origin.writer_notes(["moment"]) and "Never describe a scene" not in origin.writer_notes(["cost"])
    assert "no career result" in profile.writer_notes({"result": " "}) and profile.writer_notes({"result": "Cut 19 days to 3"}) == ""
    raw = {"profile": {"case": {"client": "A manufacturer", "did": "I fixed it"}}}
    assert any("No career result" in p for p in profile.raw_problems(raw, {})) and not any("No career result" in p for p in profile.raw_problems(raw, {"result": "x 3"}))


def test_the_proposal_never_calls_a_fee_it_shows_missing():
    from app.domain.event import proposal
    k = {"levels": [{"n": 1, "name": "Health check", "gets": "", "fee": "₹1,50,000", "fee_paise": 15000000}]}
    raw = lambda: {"deck": {}, "note": {"gaps": ["The fee is not set. Fix the fee before you present.", "Agree a start date."], "fee_scope": ["The fee is not in your notes."]}}
    note = proposal.assemble(raw(), {}, k, {})["note"]
    assert not any("fee is not" in x for x in note["gaps"] + note["fee_scope"]) and "Agree a start date." in note["gaps"]
    assert any("fee is not" in x for x in proposal.assemble(raw(), {}, {"levels": []}, {})["note"]["gaps"])
    assert "₹1,50,000" in proposal.writer_notes(k) and proposal.writer_notes({"levels": []}) == ""


def test_the_meeting_brief_is_told_the_fee_that_is_set():
    from app.domain.event import meeting
    lv = [{"n": 1, "name": "Health check", "fee": "₹1,50,000", "fee_paise": 15000000}, {"n": 2, "name": "Reset", "fee": "₹3,00,000", "fee_paise": 30000000}]
    note = meeting.writer_notes({"levels": lv})
    assert "₹1,50,000" in note and "₹3,00,000" not in note and meeting.writer_notes({"levels": [{"n": 1, "name": "Health check", "fee": ""}]}) == ""


def test_how_i_work_keeps_its_lines_and_every_slide_its_note():
    from app.domain.event import profile
    docs = {"diagnostic": {"inputs": {"stages": ["Measure", "Scope", "Reset"]}}}
    notes = ["me", "problem", "how", "talks", "contact"]                    # the empty fourth, for the story nobody gave, is already dropped
    def made(framework, notes=notes):
        return profile.assemble({"profile": {"framework": framework}, "slides": {"notes": list(notes)}, "script": {}, "bios": {}}, {}, {}, docs)
    out = made([{"stage": "Step 1: Measure", "line": "a"}, {"stage": "scope", "line": "b"}, {"stage": "Step 3: Reset", "line": "c"}])
    assert out["profile"]["framework"] == [{"stage": "Measure", "line": "a"}, {"stage": "Scope", "line": "b"}, {"stage": "Reset", "line": "c"}]
    assert out["slides"]["notes"] == ["me", "problem", "how", "", "talks", "contact"]
    assert made([], ["me", "problem", "how", "a story", "talks", "contact"])["slides"]["notes"] == ["me", "problem", "how", "", "talks", "contact"]
    assert any("How I work" in g for g in made([{"stage": "Health check", "line": "a"}])["guide"]["before"])
    assert "Measure, Scope, Reset" in profile.writer_notes({"result": "19 days to 3"}, {}, docs)


async def test_the_story_is_looked_for_twice_before_it_is_asked_for(monkeypatch):
    """The first answer said more than the documents do and was refused: 3 of 24 participants were asked for what their document tells."""
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    await _upload(c, "credibility", SCORE)
    told, asked = "Cut approval time for plant changes from 19 days to 3 days at a castings company with six plant heads.", []

    def fake(f, want, *a):
        asked.append(set(want))
        said = "Everywhere, good people quietly gave up hoping somebody upstairs might finally notice." if len(asked) == 1 else told
        rest = {x: "I help owners let their plants run." for x in want if x in ("resolution", "sentence")}
        return {"boxes": {**rest, "problem": said}, "proof": {"problem": told}}
    monkeypatch.setattr(autofill, "_fake", fake)
    _, g = await _make(c, "origin_story", {})
    assert g["status"] == "ready" and g["inputs"]["problem"] == told and g["filled"]["problem"] == "document", g["questions"]
    assert asked[1:] == [{"problem"}]                              # only what is missing, and once


async def test_ask_the_brain_knows_how_far_the_event_work_is(monkeypatch):
    from app.agents.defs import AGENTS
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    await _make(c, "origin_story", {"problem": "A plant that waited for me."})
    await act(c, "event.save_inputs", {"key": "client_brief", "inputs": {"company": "Kaveri Auto Components"}})
    seen = []

    async def plan(ctx, pack, *a):
        seen.append(pack.get("event_work"))
        return [], "ok"
    monkeypatch.setattr(AGENTS["chat"], "plan", plan)
    await act(c, "chat.send", {"message": "What have I finished?"}, status=409)         # their office is closed: no brain to ask
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"event.office_unlocked": True}})
    await act(c, "chat.send", {"message": "What have I finished?"})
    assert seen[0]["finished"] == ["Origin Story"] and seen[0]["started, not finished"] == ["Client Brief"] and seen[0]["next"] == "Client Brief (Day 2)"
    await get_db().workspaces.update_many({}, {"$set": {"event.on": False}})
    await act(c, "chat.send", {"message": "What have I finished?"})
    assert seen[1] is None                                         # an office that isn't at the event is told nothing new


async def test_create_waits_for_a_slow_read_when_the_whole_hall_uploads(monkeypatch):
    """Six minutes behind everyone else's documents: still used, never asked for as if nothing had been uploaded."""
    c, ws = await _participant()
    await _upload(c, "niche", NICHE)
    await _upload(c, "credibility", SCORE)
    await get_db().brain_docs.update_many({}, {"$set": {"status": "reading"}})
    real, slept = brain_docs.asyncio.sleep, [0]

    async def sleep(s):
        slept[0] += s
        if slept[0] >= 360:
            await get_db().brain_docs.update_many({}, {"$set": {"status": "ready"}})
        await real(0)
    monkeypatch.setattr(brain_docs.asyncio, "sleep", sleep)
    from app.core.context import system_ctx
    await brain_docs.wait(system_ctx(ws["_id"]))
    assert not await get_db().brain_docs.find_one({"status": "reading"}) and slept[0] < 400


def test_questions_with_only_their_stage_picked_are_written_from_the_brain():
    f, stages = BY_KEY["diagnostic"], ["Look", "Weigh", "Decide"]
    picked = [{"q": "", "stage": stages[i % 3]} for i in range(10)]
    inputs = {"framework": "The Clear Plant", "stages": stages, "questions": picked}
    assert autofill.wanted(f, inputs).get("questions") == "IDEA"           # a stage alone is not a question
    rows = [{"q": f"Which {s.lower()} question number {i} matters most to the plant?", "stage": s} for i, s in enumerate(reversed(stages * 4))][:10]
    out, how = _apply("diagnostic", inputs, {"questions": rows})
    assert how["questions"] == "suggested"
    assert len(out["questions"]) == 10 and all(x["q"] for x in out["questions"])
    assert [x["stage"] for x in out["questions"]][:3] == stages              # each keeps the stage they picked
    typed = [{"q": "Who signs off on a new press?", "stage": "Decide"}] + picked[1:]
    out, _ = _apply("diagnostic", {**inputs, "questions": typed}, {"questions": rows})
    assert out["questions"][0] == typed[0] and all(x["q"] for x in out["questions"])     # what they typed stands
