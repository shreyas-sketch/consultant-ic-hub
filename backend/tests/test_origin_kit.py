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
    # B: the sample's sentence is in a client's voice ("She made our plant run…"): the story and the page carry it in the first person
    assert pg["sentence"] == sp["line"] and sp["line"].startswith("I ") and not origin.client_voice(sp["line"], {"name": "Meera Iyer"})
    assert pg["help_line"].startswith("I help")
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
    assert g["status"] == "ready" and g["questions"] == []            # never asked again (the check still informs the writer)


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
    mine = origin.first_person_line(inputs["sentence"], {"name": "Meera Iyer"})        # the sample's sentence is in a client's voice
    assert mine.startswith("I made our plant run")
    assert script.count("[pause]") == 1 and f"[pause] {mine}" in script and out["spoken"]["line"] == mine == out["page"]["sentence"]
    own = {"sentence": "Profitable on paper, broke in the bank."}                       # their own line is kept word for word
    out = {"spoken": {"script": ["For years I watched it. [pause] Then it changed."], "line": ""}}
    origin.assemble(out, own, {"name": "Meera Iyer"})
    assert out["spoken"]["line"] == own["sentence"]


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


# ---------------- the standards for every output (14 Dec 2026), as they apply to the kit ----------------

def test_a_stand_in_practice_name_is_never_used():
    assert engine.real_practice("Shreyas practice", "Shreyas") == "" and engine.real_practice("My practice", "") == ""
    assert engine.real_practice("Meera practice", "Meera Iyer") == ""
    assert engine.real_practice("Iyer Operations Advisory", "Meera Iyer") == "Iyer Operations Advisory"


async def test_missing_profile_details_are_asked_in_the_same_single_round(monkeypatch):
    async def gaps(inputs):
        return ["number"]
    monkeypatch.setattr(origin, "gaps", gaps)
    from app.db import get_db
    c, ws = await _participant()
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"profile.practice_name": "Meera practice", "profile.linkedin": "",
                                                                         "profile.city": "", "setup.profile_asked": False}})
    inputs = {k: v for k, v in INPUTS["origin_story"].items() if k != "photo"}
    _, g = await _make(c, "origin_story", inputs)
    qs = " ".join(g["questions"])
    assert g["status"] == "needs_more" and "practice name, LinkedIn URL and city" in qs and "photo" in qs
    assert origin.QUESTIONS["number"] in g["questions"]
    _, g = await _make(c, "origin_story", inputs)                  # asked once: the next press writes the kit
    assert g["status"] == "ready"
    html = (await c.get("/api/event/doc/origin_story/preview")).text
    assert "Meera practice" not in html and "Add your practice name" in html and "Add your photo" in html


async def test_the_one_page_story_is_clean_and_the_private_pages_say_so():
    c, ws = await _participant()
    await _make(c, "origin_story")
    html = (await c.get("/api/event/doc/origin_story/preview")).text
    assert "Private: for you only" in html and "Day 1" not in html and "Origin Story</div>" not in html
    page = html[html.index('class="doc sheet onepage"'):]
    page = page[:page.index("</section>")]
    assert "[" not in page and "Private" not in page and "Your one-page story" not in page
    assert "linkedin.com/in/meera-iyer-ops" in page and "Pune" in page and "Iyer Operations Advisory" in page
    assert "Before you send it" in html and "Add your photo" in html          # no photo: no stand-in picture, and it says so


def test_a_sentence_with_a_number_nobody_gave_is_left_off_the_one_page_and_listed():
    raw = {"page": {"problem": ["I kept seeing it. It cost them ₹12 crore a year. Nobody owned it."], "moment": ["One day [add the date] it broke."],
                    "why_now": ["Now I help owners."], "help_line": "I help owners", "figure": "9 days to 2", "caption": "approval time"}}
    origin.clean_page(raw, "Approval time: 9 days down to 2")
    pg = raw["page"]
    assert pg["problem"] == ["I kept seeing it. Nobody owned it."] and pg["moment"] == [] and pg["figure"] == "9 days to 2"
    assert len(pg["left_out"]) == 2 and "₹12 crore" in pg["left_out"][0]


def test_words_from_the_example_and_brackets_go_back_to_the_writer():
    raw = {"spoken": {"script": ["We were profitable on paper and broke in the bank. [pause] [add the year]"]}}
    probs = " ".join(origin.raw_problems(raw, {"sentence": "Plants that run without the founder."}))
    assert "profitable on paper" in probs and "[add the year]" in probs
    assert not origin.raw_problems({"spoken": {"script": ["Profitable on paper, broke in the bank. [pause]"]}},
                                   {"sentence": "Profitable on paper, broke in the bank."})     # their own words are theirs


def test_the_check_speaks_to_the_consultant_not_about_them():
    assert not any(" they " in f" {p} " or " them " in f" {p} " for p in origin.CHECK_POINTS)


async def test_the_one_page_story_downloads_on_its_own_and_a_profile_change_makes_a_fresh_pdf(monkeypatch):
    import app.services.pdf as pdfmod
    pages = []

    async def fake_render(page, *a, **k):
        pages.append(page)
        return b"%PDF-1.7 test"
    monkeypatch.setattr(pdfmod, "render_document", fake_render)
    c, ws = await _participant()
    await _make(c, "origin_story")
    r = await c.get("/api/event/doc/origin_story/pdf?part=page")
    assert r.status_code == 200 and "One-page-story" in r.headers["content-disposition"]
    assert 'class="doc sheet onepage"' in pages[-1] and "Your Origin Story Kit" not in pages[-1]
    assert (await c.get("/api/event/doc/origin_story/pdf?part=nope")).status_code == 404
    await c.get("/api/event/doc/origin_story/pdf")
    n = len(pages)
    await c.get("/api/event/doc/origin_story/pdf")
    assert len(pages) == n                                          # kept
    await act(c, "workspace.update", {"profile": {"email": "new@iyerops.in"}})
    await c.get("/api/event/doc/origin_story/pdf")
    assert len(pages) == n + 1 and "new@iyerops.in" in pages[-1]    # the new email is on it


# ---------------- found in the first live run (14 Dec 2026) ----------------

def test_a_header_row_in_the_where_table_is_dropped():
    out = {"spoken": {"script": ["x [pause] y"]}, "use": {"where": [["Situation", "Which version", "How long", "How to lead in", "How to hand over"],
                                                                      ["A first client meeting", "60-second", "One minute", "a", "b"]]}}
    origin.assemble(out, {"sentence": ""}, {})
    assert out["use"]["where"] == [["A first client meeting", "60-second", "One minute", "a", "b"]]


def test_the_sentence_presented_as_what_they_want_to_hear_goes_back_to_the_writer():
    for line in ("I wanted to hear one line from a client afterwards: he made it stop.", "He made it stop: that is what I want to hear.",
                 "My aim is that clients say he made it stop."):
        probs = " ".join(origin.raw_problems({"spoken": {"script": [line + " [pause]"]}}, {"sentence": "he made it stop"}))
        assert "something they want to hear" in probs, line


def test_years_and_counts_are_never_set_apart_as_the_result():
    raw = {"spoken": {"script": ["x [pause]"]}, "page": {"figure": "14 years, 60 warehouses"}}
    inputs = {"number": "14 years, 60 warehouses", "sentence": ""}
    assert any("not an outcome" in p for p in origin.raw_problems(raw, inputs, ["number"]))
    assert not any("not an outcome" in p for p in origin.raw_problems(raw, inputs, []))
    assert "never as the figure set apart" in origin.writer_notes(["number"]) and "never invent a day" in origin.writer_notes(["moment"])


async def test_the_writer_is_told_what_is_missing_and_no_cover_picture_is_drawn(monkeypatch):
    async def gaps(inputs):
        return ["number"]
    monkeypatch.setattr(origin, "gaps", gaps)
    seen, covers = [], []
    orig = engine.write_output

    async def spy(*a, **kw):
        seen.append(kw.get("gaps_note"))
        return await orig(*a, **kw)

    async def cover(*a, **kw):
        covers.append(1)
    monkeypatch.setattr(engine, "write_output", spy)
    monkeypatch.setattr(engine, "_cover", cover)
    c, ws = await _participant()
    await _make(c, "origin_story")                     # the question round
    _, g = await _make(c, "origin_story")              # written
    assert g["status"] == "ready" and seen and all("no outcome number" in (x or "") for x in seen) and not covers


# ---------------- the second live run (14 Dec 2026) ----------------

def test_a_client_voice_sentence_is_rewritten_into_the_first_person():
    # review of 16 Dec: "<Name> built the foundation…" is rewritten into the first person, and the check says what changed
    k = {"name": "Meera Iyer"}
    assert origin.client_voice("He found where our work was waiting and made it stop.")
    assert origin.client_voice("Meera built the foundation that finally made our automation work.", k)
    assert not origin.client_voice("Profitable on paper, broke in the bank.", k)
    note = origin.writer_notes([], "Meera built the foundation that finally made our automation work.", k)
    assert "first person" in note and "`line`" in note
    assert "first person" not in origin.writer_notes([], "Profitable on paper, broke in the bank.", k)
    sent = "Meera built the foundation that finally made our automation work."
    line = "I build the foundation that finally makes automation work."
    out = {"spoken": {"script": ["One Monday it all stopped. [pause] " + line], "line": line},
           "use": {"checks": [{"n": i, "met": True, "missing": "", "question": "", "fixed": ""} for i in range(1, 10)]}}
    origin.assemble(out, {"sentence": sent}, k)
    assert out["page"]["sentence"] == line == out["spoken"]["line"]
    c7 = next(x for x in out["use"]["checks"] if x["n"] == 7)
    assert c7["fixed"].startswith("Fixed: you wrote") and line in c7["fixed"]
    probs = " ".join(origin.raw_problems({"spoken": {"script": ["x [pause] Meera built it."], "line": "Meera built it."}}, {"sentence": sent}, [], k))
    assert "first person" in probs


def test_the_one_page_paragraphs_never_repeat_the_headline_sentence():
    s = "He found where our work was waiting and made it stop."
    raw = {"page": {"moment": [f"One Monday a truck waited six hours. {s} That day I knew."], "problem": ["Work waited."], "why_now": ["Now I help."]}}
    assert any("repeat the sentence" in p for p in origin.raw_problems(raw, {"sentence": s}))
    origin.clean_page(raw, "six", s)
    assert raw["page"]["moment"] == ["One Monday a truck waited six hours. That day I knew."]


def test_a_first_name_alone_is_asked_for_in_full():
    qs = " ".join(origin.setup_questions({"name": "Shreyas", "practice": "Abhyankar Advisory", "email": "a", "phone": "b", "linkedin": "c", "city": "d"},
                                         {"photo": "x"}))
    assert "your full name" in qs and "practice" not in qs
    assert any("full name" in x for x in origin.before_send({"name": "Shreyas", "practice": "P"}, True, {}, {"number": "1"}))


def test_a_long_lead_in_still_counts_as_repeating_the_sentence_on_the_one_page():
    s = "He found where our work was waiting and made it stop."
    para = ("The work was simply stuck. That is what an operations head tells their boss after we work together: "
            "he found where our work was waiting and made it stop.")
    raw = {"page": {"moment": [para], "problem": ["Work waited."], "why_now": ["Now I help."]}}
    assert any("repeat the sentence" in p for p in origin.raw_problems(raw, {"sentence": s}))
    origin.clean_page(raw, "", s)
    assert raw["page"]["moment"] == ["The work was simply stuck."]


def test_the_name_and_practice_question_reads_well():
    k = {"email": "a", "phone": "b", "linkedin": "c", "city": "d"}
    assert origin.setup_questions(k | {"name": "Shreyas"}, {"photo": "x"})[0].startswith("What is your full name, and what is your practice called?")
    assert origin.setup_questions(k | {"name": "Shreyas Abhyankar"}, {"photo": "x"})[0].startswith("What is your practice called?")
