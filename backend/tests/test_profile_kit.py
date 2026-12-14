"""The Profile Kit (feature 8, instructions of 15 Dec 2026): five separate files, never A4 and slides in one; nothing without a
photo; testimonials only as entered; the About text never opens with the headline; the organiser's gaps marked for them."""
from app.db import get_db
from app.domain.event import profile as P
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant


async def test_no_photo_means_it_asks_for_one_first():
    c, ws = await _participant()
    _, g = await _make(c, "profile_pack", dict(INPUTS["profile_pack"], photo=""))
    assert g["status"] == "needs_more" and g["questions"][0] == P.PHOTO_ASK


async def test_the_kit_is_five_files_and_the_profile_pdf_is_a4_alone():
    c, ws = await _participant()
    _, g = await _make(c, "profile_pack")
    assert g["status"] == "ready", g
    screen = (await c.get("/api/event/doc/profile_pack/preview")).text
    assert screen.count('<section class="slide') == 6 and "How to use your Profile Kit" in screen and "Introducing" in screen
    slides = (await c.get("/api/event/doc/profile_pack/preview?part=slides")).text
    assert slides.count('<section class="slide') == 6 and 'class="doc sheet' not in slides
    script = (await c.get("/api/event/doc/profile_pack/preview?part=script")).text
    assert "event name<i>for the organiser</i>" in script and "talk title<i>for the organiser</i>" in script and P.EVENT not in script
    bios = (await c.get("/api/event/doc/profile_pack/preview?part=bios")).text
    assert "50 words" in bios and "200 words" in bios and '<section class="slide' not in bios
    guide = (await c.get("/api/event/doc/profile_pack/preview?part=guide")).text
    assert "A CXO meeting request" in guide and "The profile only" in guide


def test_testimonials_only_as_entered_and_the_about_never_opens_with_the_headline():
    h = INPUTS["profile_pack"]["headline"]
    out = {"profile": {"testimonials": [{"a": "Brilliant.", "b": "A client"}], "about": [f"{h}. Every change waited for the MD."]}}
    P.assemble(out, dict(INPUTS["profile_pack"], testimonials=""), {"name": "Meera Iyer"}, {})
    assert out["profile"]["testimonials"] == [] and out["profile"]["about"] == ["Every change waited for the MD."]
    assert any("No testimonials yet" in x for x in out["guide"]["before"])
    sc = " ".join(out["script"]["script"])
    assert P.EVENT in sc and P.TALK in sc and h in sc


def test_testimonials_and_a_number_are_asked_for_once():
    qs = P.questions(dict(INPUTS["profile_pack"], testimonials="", result="I helped a castings company move decisions to its plants."))
    assert qs == [P.TESTIMONIAL_ASK, P.NUMBER_ASK]
    assert P.questions(INPUTS["profile_pack"]) == []


def test_the_writer_is_sent_back_for_invented_testimonials_topic_labels_and_missing_notes():
    inp = dict(INPUTS["profile_pack"], testimonials="")
    raw = {"profile": {"testimonials": [{"a": "Great"}], "talks": [{"title": inp["topics"][0]}], "about": [inp["headline"]]},
           "slides": {"notes": ["a"]}}
    p = " ".join(P.raw_problems(raw, inp))
    for want in ("Never write one", "makes people curious", "starts with the problem", "six slides"):
        assert want in p, want
