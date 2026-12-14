"""The Findings Deck (feature 11, instructions of 15 Dec 2026): action titles; a chart only from numbers someone gave; a yearly
cost only with a working that holds; nothing missing on a slide; the deck, the guide and the leave-behind are three files."""
import copy

from app.domain.event import findings as F
from app.domain.event import visuals as V
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant

INP = INPUTS["findings"]


def _chart(*vals, **kw):
    return {"type": "bars", "label": "Days", "unit": "days", "items": [{"label": f"Step {v}", "value": v} for v in vals], **kw}


async def test_three_files_and_the_pdf_never_mixes_slides_and_pages():
    c, ws = await _participant()
    await _make(c, "client_brief")
    _, g = await _make(c, "findings")
    assert g["status"] == "ready", g
    screen = (await c.get("/api/event/doc/findings/preview")).text
    assert 'aria-label="Days for one approval' in screen and "Source: The approval log" in screen and "Prepared for" in screen
    assert "What it is costing</div>" not in screen                              # no working given: the slide is left out
    guide = (await c.get("/api/event/doc/findings/preview?part=guide")).text
    assert "Does this match what you see?" in guide and '<section class="slide' not in guide
    leave = (await c.get("/api/event/doc/findings/preview?part=leave")).text
    assert "What we recommend" in leave and "Private" not in leave and '<section class="slide' not in leave
    from app.domain.event import render
    from app.domain.event.features import BY_KEY
    d = render.Doc(BY_KEY["findings"], g["version"], INP, {}, V.palette("#22318C"), {}, {}, {})
    d.target = "pdf"
    assert 'class="doc sheet' not in render.r_findings(d)


def test_a_chart_with_a_number_nobody_gave_is_left_out_and_listed():
    out = {"deck": {"findings": [{"title": "Approvals take 19 days and 14 are spent waiting.", "what": "x", "exhibit": _chart("14", "5")},
                                 {"title": "Reports reach the plants late.", "what": "y", "exhibit": _chart("14", "[confirm: 37]")}]}}
    F.assemble(out, INP, {}, {})
    a, b = out["deck"]["findings"]
    assert [i["value"] for i in a["exhibit"]["items"]] == [14, 5] and a["exhibit"]["items"][0]["highlight"]
    assert b["exhibit"]["items"] == [] and any("Finding 2 has no chart" in x for x in out["guide"]["before"])


def test_the_yearly_cost_adds_up_and_only_from_known_numbers():
    cost = {"title": "The delays cost money.", "total": "₹9 crore", "rows": [
        {"item": "Waiting", "working": "14 days × ₹50,000 × 12 months", "amount": "₹84 lakh"},
        {"item": "Rework", "working": "37 people × ₹90,000", "amount": "₹33 lakh"}]}
    out = {"deck": {"cost": cost, "waiting": {"title": "It gets harder.", "points": ["Another year costs ₹9 crore.", "Engineers leave."]}}}
    F.assemble(out, dict(INP, numbers=INP["numbers"] + " Each day of delay costs ₹50,000."), {}, {})
    co = out["deck"]["cost"]
    assert [r["item"] for r in co["rows"]] == ["Waiting"] and co["total"] == "₹84 lakh"
    assert out["deck"]["waiting"]["points"] == ["Engineers leave."]
    out = {"deck": {"cost": copy.deepcopy(cost)}}
    F.assemble(out, INP, {}, {})
    assert out["deck"]["cost"] == {} and any("What it is costing" in x for x in out["guide"]["before"])


def test_missing_evidence_is_asked_for_once_in_one_list():
    bare = {"findings": [{"what": "Approvals wait at the top.", "why": "No limits.", "so_what": "Plants slow down."}]}
    qs = F.questions(bare, {})
    assert len(qs) == 2 and "what number from the client" in qs[0] and "period" in qs[1]
    assert F.questions(INP, {}) == []


def test_the_writer_is_sent_back_for_advice_titles_labels_and_unknown_numbers():
    raw = {"deck": {"findings": [{"title": "Connect the data sources across every plant", "what": "a " * 50, "exhibit": _chart("14", "88")}, {"title": "Approvals"}],
                    "cost": {"rows": [{"working": "88 × ₹1 lakh", "amount": "₹88 lakh"}]}}}
    p = " ".join(F.raw_problems(raw, INP, {}))
    for want in ("is a recommendation", "is a label", "words of body text", "chart uses a number", "working uses only", "an owner"):
        assert want in p, want


def test_charts_draw_every_value_and_the_waterfall_its_total():
    pal = V.palette("#22318C")
    items = [{"label": "Waiting", "value": 14, "highlight": True}, {"label": "In the plant", "value": 5}]
    bars = V.exhibit({"type": "bars", "label": "Days", "unit": "days", "items": items}, pal)
    assert "14 days" in bars and "Total" not in bars
    fall = V.exhibit({"type": "waterfall", "label": "Days", "unit": "days", "items": items}, pal)
    assert ">Total<" in fall and "19 days" in fall
    assert V.exhibit({"items": items[:1]}, pal) == ""


async def test_a_section_left_out_on_purpose_does_not_fail_the_document():
    from app.domain.event import engine
    from app.domain.event.features import BY_KEY
    f = {**BY_KEY["findings"], "musts": []}
    raw = {"deck": {"title": "Approvals can take 5 days, not 19."}, "guide": {"pushback": "Let's check it together. [add the source]"}}
    _, _, hard = engine.finish(f, raw, INP, {"levels": []}, [], {}, "5 19")
    assert not any("If they question the data" in h for h in hard) and any("Likely CXO questions" in h for h in hard)
