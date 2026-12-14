"""The Meeting Brief (feature 3, instructions of 15 Dec 2026): nine parts, private, the five moves, every one of the
consultant's questions on the ladder, the insight ending in a question, and a follow-up note to fill and send."""
from app.domain.event import meeting
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

OWN = INPUTS["meeting_brief"]["questions"]
FACTS = [{"id": "S2", "text": "Kaveri opened a plant in Chakan in October 2026.", "url": "https://et.example/kaveri", "about": "earlier", "date": "2026-10-03"}]


async def test_the_meeting_brief_has_all_nine_parts_and_a_private_cover():
    c, ws = await _participant()
    await _make(c, "client_brief")
    _, g = await _make(c, "meeting_brief")
    assert g["status"] == "ready", g
    html = (await c.get("/api/event/doc/meeting_brief/preview")).text
    for h in ("The meeting on one page", "The plan: 45 minutes in five moves", "How to open", "The insight", "Your seven questions",
              "What they will ask you", "What not to say", "If the meeting is cut to 15 minutes", "After the meeting: your follow-up note",
              "Meeting Brief: Kaveri Auto Components", "Prepared by the Consultant&#x27;s Office for Meera Iyer", "Private: for your preparation only",
              meeting.FINISH, meeting.IF_DISAGREE.replace("'", "&#x27;")):
        assert h in html, h
    assert "Prepared for Kaveri" not in html and "Day 2" not in html
    b = g["version"]["outputs"]["brief"]
    assert [m["move"] for m in b["plan"]] == [m for m, _ in meeting.MOVES] and [m["minutes"] for m in b["plan"]] == [2, 3, 25, 5, 5]
    assert b["first_line"]["theirs"] == INPUTS["meeting_brief"]["first_line"]


def test_every_own_question_is_kept_on_the_ladder_and_added_ones_are_suggested():
    rows = [{"rung": "success", "q": "How would you know in a year that it's solved?", "why": "", "listen": "", "follow_up": ""},
            {"rung": "context", "q": OWN[0], "why": "w", "listen": "l", "follow_up": "f"}]
    out = {"brief": {"questions": rows}}
    meeting.assemble(out, {"questions": OWN, "first_line": "x"}, FACTS)
    qs = out["brief"]["questions"]
    assert len(qs) == 8 and all(any(meeting.same_question(o, q["q"]) for q in qs) for o in OWN)
    assert next(q for q in qs if q["q"].startswith("How would you know"))["own"] is False      # the added one is marked suggested
    assert [meeting.RUNGS.index(q["rung"]) for q in qs] == sorted(meeting.RUNGS.index(q["rung"]) for q in qs)


def test_the_insight_is_cited_and_ends_in_a_question():
    out = {"brief": {"insight": {"noticed": "I noticed Chakan opened", "source": "S2", "experience": "In my experience…", "question": "So you must fix approvals."},
                     "behind": [{"text": "made up", "source": "S9"}, {"text": "Chakan", "source": "S2"}]}}
    meeting.assemble(out, {"first_line": "x"}, FACTS)
    b = out["brief"]
    assert b["insight"]["url"] == "https://et.example/kaveri" and b["insight"]["question"].endswith("?")
    assert [x["text"] for x in b["behind"]] == ["Chakan"]


def test_a_first_line_about_them_keeps_no_rewrite():
    out = {"brief": {"first_line": {"theirs": "changed", "about_them": True, "better": "a rewrite"}}}
    meeting.assemble(out, {"first_line": "Most owners I meet are the bottleneck."}, FACTS)
    assert out["brief"]["first_line"] == {"theirs": "Most owners I meet are the bottleneck.", "about_them": True, "better": ""}


def test_the_writer_is_sent_back_for_a_long_intro_a_verdict_a_lost_question_and_missing_rungs():
    raw = {"brief": {"intro": ["word " * 170], "insight": {"question": "You need a diagnostic.", "source": ""},
                     "questions": [{"rung": "context", "q": OWN[0]}], "followup": {"thanks": "x " * 160}}}
    p = " ".join(meeting.raw_problems(raw, {"questions": OWN}))
    for want in ("60 seconds", "end in a question", "real fact", "missing:", "Cost question", "Success question", "under 150"):
        assert want in p, want
