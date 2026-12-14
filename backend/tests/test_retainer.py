"""The Retainer Proposal (feature 10, instructions of 15 Dec 2026): a proposal ready to sign and a private playbook, separate files;
Care, Grow, Partner with the consultant's fees plus GST and the recommended one marked; standard terms asked once and saved;
"results so far" until the findings are in; never a placeholder in the proposal."""
from app.db import get_db
from app.domain.event import retainer as R
from app.domain.event.sample import INPUTS
from tests.test_event_work import _make, _participant


async def test_the_proposal_and_playbook_are_separate_and_the_terms_are_saved_once():
    c, ws = await _participant()
    await _make(c, "client_brief")
    _, g = await _make(c, "retainer", dict(INPUTS["retainer"], notice="60 days' notice by either side after the minimum term"))
    assert g["status"] == "ready", g
    saved = ((await get_db().workspaces.find_one({"_id": ws["_id"]})).get("settings") or {}).get("retainer_terms") or {}
    assert saved["notice"].startswith("60 days") and saved["min_term"] == R.DEFAULT_TERMS["min_term"]
    page = (await c.get("/api/event/doc/retainer/preview")).text
    assert "Terms and acceptance" in page and "Retainer Playbook" in page and "Recommended" in page and "₹1.5 lakh a month plus GST" in page
    assert "Results so far" in page or "No results yet" in page
    book = (await c.get("/api/event/doc/retainer/preview?part=playbook")).text
    assert "Retainer Playbook" in book and "Terms and acceptance" not in book


def test_options_carry_the_fees_and_the_recommended_one():
    out = {"proposal": {"options": [{"name": "Care", "includes": ["A review"], "suits": "x"}]}}
    R.assemble(out, dict(INPUTS["retainer"], recommend="partner"), {"dream_paise": 150_00_000_00}, {})
    opts = out["proposal"]["options"]
    assert [o["name"] for o in opts] == R.OPTIONS and [o["recommended"] for o in opts] == [False, False, True]
    assert [o["fee"] for o in opts] == ["₹1 lakh a month plus GST", "₹1.5 lakh a month plus GST", "₹2.25 lakh a month plus GST"]
    assert out["proposal"]["so_far"] is True and len(out["proposal"]["year"]) == 12 and out["proposal"]["year"][2]["review"]
    pb = out["playbook"]
    assert pb["journey"]["year"] == "₹2.25 lakh a month × 12 = ₹27 lakh a year from one client."
    assert pb["journey"]["dream"].endswith(": 6.")
    assert any("No results yet" in x for x in pb["before"])


def test_a_missing_option_fee_is_asked_for():
    from app.domain.event import engine
    from app.domain.event.features import BY_KEY
    qs = engine.gate(BY_KEY["retainer"], dict(INPUTS["retainer"], option_fees=["Care: ", "Grow: ₹1,50,000", "Partner: "],
                                               **R.DEFAULT_TERMS), {}, {"client_brief": {"inputs": {"company": "Kaveri"}}})
    assert any("Care, Grow and Partner" in q for q in qs)


def test_the_writer_is_sent_back_for_placeholders_few_objections_and_discounts():
    raw = {"proposal": {"title": "Keeping [Company] fast"}, "playbook": {"objections": [{"a": "x", "b": "I can give you a 10% discount for the same option."}]}}
    p = " ".join(R.raw_problems(raw, {}))
    for want in ("never a placeholder", "At least ten objections", "lower fee for the same option"):
        assert want in p, want
