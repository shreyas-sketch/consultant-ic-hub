"""The Industry Outlook Paper (feature 12, instructions of 15 Dec 2026): a figure only as its source states it, charts only from such
figures, sources numbered once and listed in the paper, every doubt in the private kit, and the kit its own file."""
from app.domain.event import outlook as O
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

INP = INPUTS["outlook"]
FACTS = [{"id": "S1", "url": "https://www.mckinsey.com/a", "text": "31% of suppliers did this in 2024 and 42% in 2026.", "about": "trend 1 global", "date": "2026-05", "publisher": "McKinsey"},
         {"id": "S2", "url": "https://example.com/b", "text": "Indian exports grew 11.5%.", "about": "trend 1 india", "date": "2026-02"}]


async def test_the_paper_lists_its_sources_and_the_kit_is_private_and_separate():
    c, ws = await _participant()
    _, g = await _make(c, "outlook")
    assert g["status"] == "ready", g
    assert g["version"]["sources"][0]["url"] == "https://example.com/report"
    screen = (await c.get("/api/event/doc/outlook/preview")).text
    assert "An outlook for 2027 to 2029" in screen and "Day 4" not in screen and screen.count('<div class="sources">') == 1
    assert "Where does your business stand?" in screen and "0 to 5" in screen and "11 to 16" in screen
    assert "30-minute conversations" in screen and "Example Institute" in screen and 'aria-label="Share of suppliers' in screen
    kit = (await c.get("/api/event/doc/outlook/preview?part=kit")).text
    assert "Six LinkedIn posts" in kit and "Week 3, Friday" in kit and "An outlook for" not in kit and O.TITLE not in kit


def test_a_worked_out_figure_is_dropped_and_goes_in_the_kit_notes():
    out = {"paper": {"title": "Fix the plants first: speed will beat size.", "trends": [
        {"title": "Suppliers speed up.", "globally": [{"text": "42% of suppliers now do this.", "source": "S1"}, {"text": "That is 11 points more than 2024.", "source": "S1"}],
         "india": [{"text": "Exports grew 11.5%.", "source": "S2"}, {"text": "Owners are changing.", "source": ""}],
         "exhibit": {"type": "waterfall", "label": "Share", "unit": "%", "items": [{"label": "2024", "value": "31", "source": "S1"}, {"label": "2026", "value": "42", "source": "S1"}, {"label": "2028", "value": "55", "source": "S1"}]}}],
        "numbers": [{"figure": "42%", "label": "x", "source": "S1"}, {"figure": "73%", "label": "y", "source": "S1"}]},
        "kit": {"messages": [{"name": "Email to a peer", "body": "I wrote PAPER_TITLE."}]}}
    O.assemble(out, INP, {}, {}, FACTS)
    t = out["paper"]["trends"][0]
    assert [x["text"] for x in t["globally"]] == ["42% of suppliers now do this."] and t["globally"][0]["url"].startswith("https://www.mckinsey")
    assert [x["text"] for x in t["india"]] == ["Exports grew 11.5%.", "Owners are changing."]
    assert [i["value"] for i in t["exhibit"]["items"]] == [31, 42] and t["exhibit"]["type"] == "bars"
    assert [n["figure"] for n in out["paper"]["numbers"]] == ["42%"]
    assert any("11 points" in n for n in out["kit"]["notes"])
    assert out["kit"]["messages"][0]["body"] == "I wrote Fix the plants first: speed will beat size."


def test_the_horizon_examples_and_two_trends_that_say_the_same():
    assert O.horizon({"horizon": "the next three years"}, "2026-12-15") == (2027, 2029)
    assert O.horizon({"horizon": "five years"}, "2026-12-15") == (2027, 2031)
    assert O.horizon({"horizon": "2027 to 2030"}, "2026-12-15") == (2027, 2030)
    assert O.questions(INP) == []
    qs = O.questions({"trends": ["AI tools are replacing manual reporting", "Manual reporting replaced by AI tools", "Owners are changing"]})
    assert "Trends 1 and 2 make the same point" in qs[0] and qs[1] == O.EXAMPLE_ASK


def test_blogs_never_count_and_the_writer_is_sent_back():
    assert O.WEAK.search("someone.medium.com") and O.WEAK.search("www.linkedin.com") and not O.WEAK.search("rbi.org.in")
    raw = {"paper": {"title": "Where AI is heading", "thesis": ["This is a secondary source."], "trends": [{"globally": [{"text": "It rose 12.7%.", "source": "S1"}]}],
                     "ready": {"questions": ["a"]}}, "kit": {"posts": []}}
    p = " ".join(O.raw_problems(raw, INP, FACTS))
    for want in ("No doubts", "makes the paper's point", "its source doesn't state", "eight to ten", "Six messages", "Six LinkedIn posts"):
        assert want in p, want


def test_the_first_live_paper_bands_keep_their_names_percent_reads_right_and_age_stays_in_the_kit():
    from app.domain.event import visuals
    out = {"paper": {"ready": {"questions": ["q"] * 9, "bands": [{"name": "Not yet (0 to 6)"}, {"name": "Part way: 7-12"}, {"name": "Ready to scale ([confirm: 13] to 18)"}]},
                     "trends": [{"title": "t", "globally": [{"text": "Owners change.", "source": "S1"}, {"text": "Buyers change.", "source": "S2"}]}]},
           "kit": {"messages": [{"name": O.MESSAGES[0], "body": "Hi,\n[add a personal line: something specific]\nI wrote PAPER_TITLE."}]}}
    old = [dict(FACTS[0], date="2023-01"), dict(FACTS[1], date="2025-10", old=True)]
    O.assemble(out, INP, {}, {}, old)
    assert [(b["name"], b["from"], b["to"]) for b in out["paper"]["ready"]["bands"]] == [("Not yet", 0, 6), ("Part way", 7, 12), ("Ready to scale", 13, 18)]
    assert out["kit"]["messages"][0]["body"].startswith("Hi,\nI wrote") and not any("personal line" in n for n in out["kit"]["notes"])
    assert sum("older source" in n for n in out["kit"]["notes"]) == 1
    svg = visuals.exhibit({"label": "x", "unit": "% of Indian respondents", "items": [{"label": "a", "value": 60}, {"label": "b", "value": 56}]}, visuals.palette("#22318C"))
    assert ">60%<" in svg


def test_with_no_email_the_invitation_uses_the_phone():
    from app.domain.event import render, visuals
    from app.domain.event.features import BY_KEY
    d = render.Doc(BY_KEY["outlook"], {"outputs": {"paper": {"title": "x", "bio": ["y"]}, "kit": {}}}, INP, {"name": "Shreyas", "phone": "+91 1"}, visuals.palette("#22318C"), {}, {}, {})
    assert "call or message me on +91 1. I set aside" in render.r_outlook(d)
