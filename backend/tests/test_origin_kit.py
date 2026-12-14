"""The Origin Story Kit (feature 1, instructions of 14 Dec 2026): eight parts, one round of questions, the sentence
woven in with one pause, the check, and the participant's own changes kept on a rewrite."""
from app.domain.event import check, engine, origin
from app.domain.event.features import BY_KEY
from app.domain.event.sample import INPUTS
from tests.conftest import act
from tests.test_event_work import _make, _participant

F = BY_KEY["origin_story"]


async def test_the_kit_has_all_eight_parts_and_renders_them():
    c, ws = await _participant()
    _, g = await _make(c, "origin_story")
    assert g["status"] == "ready", g
    out = g["version"]["outputs"]
    sp, pg, use = out["spoken"], out["page"], out["use"]
    script = " ".join(sp["script"])
    assert script.count("[pause]") == 1 and sp["line"] and sp["line"] in script                     # A
    assert pg["sentence"] == INPUTS["origin_story"]["sentence"] and pg["help_line"].startswith("I help")  # B
    assert all(pg.get(x) for x in ("problem", "moment", "why_now", "figure", "caption"))
    assert sp["short"] and sp["oneliner"]                                                            # C, D
    assert use["where"] and len(use["not_when"]) == 3                                                # E
    n = origin.spoken_words(sp["script"])
    assert f"is {n} words" in use["say"][0]                                                          # F: the exact count
    assert [x["point"] for x in use["checks"]] == origin.CHECK_POINTS                                # G
    assert use["practice"] == origin.PRACTICE                                                        # H
    assert "[pause]" not in g["version"]["placeholders"]
    html = (await c.get("/api/event/doc/origin_story/preview")).text
    for h in ("Your Origin Story Kit", "Your 60-second story", "Your one-page story", "Your 20-second version", "Your one-liner",
              "Where to use it, and how", "When not to use it", "How to say it", "The check", "Your practice for today",
              "The problem I kept seeing", "The moment it became clear", "Why I do this now", 'class="pause"', "Meera, this is your story"):
        assert h in html, h


async def test_the_screens_know_which_parts_are_spoken_and_which_are_not_editable():
    c, ws = await _participant()
    g = await act(c, "event.get", {"key": "origin_story"})
    secs = {(o["key"], s["key"]): s for o in g["feature"]["outputs"] for s in o["sections"]}
    assert secs[("spoken", "script")]["speak"] and secs[("spoken", "short")]["speak"]
    assert secs[("spoken", "line")]["hidden"] and secs[("use", "checks")]["hidden"] and secs[("use", "say")]["code"]


async def test_all_the_questions_come_at_once_and_only_once(monkeypatch):
    calls = []

    async def gaps(inputs):
        calls.append(1)
        return ["moment", "number"]
    monkeypatch.setattr(origin, "gaps", gaps)
    c, ws = await _participant()
    _, g = await _make(c, "origin_story")
    assert g["status"] == "needs_more" and g["questions"] == [origin.QUESTIONS["moment"], origin.QUESTIONS["number"]]
    assert g["questions_hint"] == origin.HINT and g["version"] is None
    _, g = await _make(c, "origin_story")              # pressed again, with or without answers: the kit is written
    assert g["status"] == "ready" and len(calls) == 1 and g["questions"] == []


async def test_four_gaps_are_still_at_most_three_questions():
    qs = origin.questions(["moment", "cost", "number", "who"])
    assert len(qs) == 3 and origin.QUESTIONS["moment"] in qs[0] and origin.QUESTIONS["cost"] in qs[0]
    assert origin.questions(["who"]) == [origin.QUESTIONS["who"]]


async def test_the_writer_is_never_asked_for_its_own_questions():
    o = F["outputs"][0]
    seen = {}

    async def fake_complete(size, system, prompt, fake, **kw):
        seen["schema"] = kw.get("schema")
        seen["system"] = system
        return fake, {"cost_paise": 0}
    import app.domain.event.engine as eng
    orig = eng.llm.complete_json
    eng.llm.complete_json = fake_complete
    try:
        class Ctx:
            ws_id, user_id = "w", None
        k = {"name": "Meera Iyer", "practice": "Iyer Ops", "tone": "warm"}
        await engine.write_output(Ctx(), F, o, True, k, INPUTS["origin_story"], {}, [], {})
    finally:
        eng.llm.complete_json = orig
    assert "needs_more" not in seen["schema"]["properties"]
    assert "never a placeholder in square brackets" in seen["system"]


def test_the_sentence_counts_as_woven_with_a_few_small_words_added():
    s = "Profitable on paper, broke in the bank."
    text = "I still remember one March. [pause] We were profitable on paper, and broke in the bank. From that day…"
    assert origin.woven_span(text, s) == "We were profitable on paper, and broke in the bank."
    assert origin.woven_span("We were broke in the bank and profitable on paper.", s) is None


def test_a_story_without_the_sentence_gets_it_straight_after_the_pause_and_only_one_pause():
    inputs = dict(INPUTS["origin_story"])
    out = {"spoken": {"script": ["For years I watched it. [pause] Then it changed.", "Today I help owners. [pause] More."], "line": ""}}
    origin.assemble(out, inputs, {"name": "Meera Iyer"})
    script = " ".join(out["spoken"]["script"])
    assert script.count("[pause]") == 1 and f"[pause] {inputs['sentence']}" in script and out["spoken"]["line"] == inputs["sentence"]


def test_the_check_judges_length_and_sentence_by_code():
    inputs = dict(INPUTS["origin_story"])
    out = {"spoken": {"script": ["Too short. [pause] " + inputs["sentence"]]},
           "use": {"checks": [{"n": i, "met": True, "missing": "", "question": ""} for i in range(1, 10)]}}
    origin.assemble(out, inputs, {})
    c = {x["n"]: x for x in out["use"]["checks"]}
    assert c[8]["met"] is False and "words; aim for 120 to 160" in c[8]["missing"] and c[8]["question"]
    assert c[7]["met"] is True and len(c) == 9


def test_banned_words_a_missing_pause_and_a_years_opening_go_back_to_the_writer():
    raw = {"spoken": {"script": ["I have 22 years of experience and I am passionate about solutions."]}, "page": {"help_line": "Helping owners grow"}}
    probs = " ".join(origin.raw_problems(raw, {"sentence": "Profitable on paper, broke in the bank."}))
    assert "passionate" in probs and "solutions" in probs and "[pause] once" in probs and "years of experience" in probs
    assert "start \"I help\"" in probs and "carry the participant's sentence" in probs
    assert not any(h in p for p in origin.raw_problems(raw, {"sentence": "x"}) for h in engine.HARD)     # none of these stops the kit


def test_the_example_numbers_in_the_instructions_are_never_allowed_in_a_story():
    allowed = engine.fixed_text(F, INPUTS["origin_story"])
    out = {"spoken": {"script": ["We brought it from 92 days to 54, with ₹40 crore released."]}}
    bad = check.unknown_numbers(out, allowed)
    assert "92" in " ".join(bad) and "54" in " ".join(bad)
    assert not check.unknown_numbers({"x": "Use the 60-second story, or the 20-second one."}, allowed)


async def test_a_line_they_changed_is_kept_when_the_kit_is_written_again(monkeypatch):
    c, ws = await _participant()
    await _make(c, "origin_story")
    await act(c, "event.edit_section", {"key": "origin_story", "output": "page", "section": "help_line",
                                        "value": "I help family manufacturers run plants without the founder in every meeting."})
    prompts = []
    orig = engine.write_output

    async def spy(*a, **kw):
        prompts.append((a[2]["key"], kw.get("keep")))
        return await orig(*a, **kw)
    monkeypatch.setattr(engine, "write_output", spy)
    from tests.conftest import run_research
    await act(c, "event.regenerate", {"key": "origin_story", "instruction": "A warmer opening"})
    await run_research()
    keep = dict(prompts)
    assert keep["page"] == {"help_line": "I help family manufacturers run plants without the founder in every meeting."}
    assert keep["spoken"] is None
