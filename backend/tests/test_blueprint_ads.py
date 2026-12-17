"""The LinkedIn Ads view of a Blueprint: the AI only sorts the pages' words; anything not on the pages is dropped. Made-up data."""
from app.db import get_db
from app.domain.event import blueprint, blueprint_ads as ba
from tests.test_event_work import _participant
from tests.test_linkedin_blueprint import _admin, _pdf, _url

PAGES = [
    ["LINKEDIN CLIENT BLUEPRINT", "Your next clients are", "already in your network."],
    ["01 \xb7 WHERE YOU STAND", "What your LinkedIn says", "We read your profile."],
    ["02 \xb7 LINKEDIN ADS", "How your ads will work", "Ads do one job: bring interested owners back until they book.",
     "RULE 1", "Promote you, not a logo", "Your own posts, sponsored, beat page ads.",
     "1 \xb7 Be known Ads 1, 2 A, C Owners follow and comment"],
    ["03 \xb7 BUDGET", "Your 12-month ad budget, month by month", "Total Rs in rupees over 12 months, before GST.",
     "1-6 ₹0 None. Profile and outreach 5 warm talks", "7-12 ₹20,000 Ad 1 to owners 10 engagers",
     "Total ₹1,20,000 Pays for itself with one project."],
    ["04 \xb7 THE ADS", "Two ads", "AD 1 \xb7 THOUGHT LEADER AD \xb7 YOUR FIRST POST", "Asha Rao", "Plant advisor",
     "Most plants lose a shift a week to changeovers.", "Why it works: one sharp number first."],
    ["05 \xb7 MEASURE AND GROW", "The Friday scorecard", "Every Friday."],
]
PDF = _pdf([[ln.replace("\u20b9", "Rs ") for ln in pg] for pg in PAGES])     # the small test PDF has no rupee sign...
TEXTS = ["\n".join(pg) for pg in PAGES]                                            # ...so the page text is given as it reads


def _good():
    return {"intro": "Ads do one job: bring interested owners back until they book.",
            "rules": [{"title": "Promote you, not a logo", "text": "Your own posts, sponsored, beat page ads."}],
            "audiences": [], "exclusions": "",
            "stages": [{"name": "1 \xb7 Be known", "ads": "Ads 1, 2", "audiences": "A, C", "success": "Owners follow and comment"}],
            "budget": {"total": "₹1,20,000", "summary": "", "total_line": "Pays for itself with one project.", "how_estimated": "", "stop_rule": "",
                       "rows": [{"months": "1-6", "per_month": "₹0", "campaigns": "None. Profile and outreach", "expected": "5 warm talks", "gate": ""},
                                {"months": "7-12", "per_month": "₹20,000", "campaigns": "Ad 1 to owners", "expected": "10 engagers", "gate": ""}]},
            "setup": [],
            "ads": [{"n": 1, "kind": "Thought Leader Ad", "label": "Your first post", "name": "Asha Rao", "headline": "Plant advisor",
                     "text": "Most plants lose a shift a week to changeovers.", "card_title": "", "cta": "", "visual": "", "why": "one sharp number first."}]}


def test_only_what_is_on_the_pages_is_kept():
    read = blueprint.read_pdf(PDF)
    assert [s["label"] for s in read["sections"]] == ["WHERE YOU STAND", "LINKEDIN ADS", "BUDGET", "THE ADS", "MEASURE AND GROW"]
    text = ba.pages_for(read, TEXTS)
    assert "How your ads will work" in text and "Two ads" in text and "Friday scorecard" not in text and "What your LinkedIn says" not in text
    view, dropped = ba.check(_good(), text)
    assert dropped == 0 and view["ads"][0]["text"].startswith("Most plants")
    assert [(r["from"], r["to"], r["amount"]) for r in view["budget"]["rows"]] == [(1, 6, 0), (7, 12, 20000)] and view["budget"]["sum"] == 120000

    bad = _good()
    bad["ads"][0]["text"] = "Most plants lose a shift a week to changeovers. We guarantee results in 30 days."     # a sentence not on the pages
    bad["ads"].append({"n": 2, "kind": "Video", "label": "", "name": "", "headline": "", "text": "Book now and save 50%.", "card_title": "", "cta": "", "visual": "", "why": ""})
    bad["rules"][0]["text"] = "Company pages always win."
    view, dropped = ba.check(bad, text)
    assert dropped >= 3 and view["ads"] == [] and view["rules"] == [] and view["stages"]          # the rest stays

    wrong = _good()
    wrong["budget"]["rows"][1]["per_month"] = "₹25,000"                    # not on the pages: the row goes
    view, _ = ba.check(wrong, text)
    assert view["budget"]["rows"] == []                                         # what's left no longer adds up to the total: no chart


def test_amounts_and_months():
    assert ba._rupees("₹30,000") == 30000 and ba._rupees("₹0") == 0 and ba._rupees("+ ₹1.2 lakh") == 120000 and ba._rupees("about") is None
    assert ba._months("4–6") == (4, 6) and ba._months("13-18") == (13, 18) and ba._months("7") == (7, 7) and ba._months("later") is None


async def test_queued_on_upload_built_by_the_worker_and_shown(monkeypatch):
    from app.integrations import llm
    calls = []

    async def fake(size, system, prompt, fake, **kw):
        calls.append(prompt)
        return _good(), {"cost_paise": 1}
    monkeypatch.setattr(llm, "complete_json", fake)
    monkeypatch.setattr(ba, "_page_texts", lambda data: TEXTS)
    c, ws = await _participant()
    admin = await _admin(monkeypatch)
    w = ws["_id"]
    r = await admin.post(f"/api/admin/blueprints/{w}", json={"pdf": _url(PDF, "application/pdf")})
    assert r.json()["ads"]["status"] == "queued"
    assert await ba.run_queued() == 1 and len(calls) == 1 and "How your ads will work" in calls[0]
    b = (await admin.get(f"/api/blueprint/{w}")).json()
    assert b["ads"]["status"] == "ready" and b["ads"]["view"]["budget"]["sum"] == 120000
    assert await ba.run_queued() == 0                                                         # built once
    assert (await c.get(f"/api/blueprint/{w}")).status_code == 403                             # still locked for the participant
    assert (await c.post(f"/api/admin/blueprints/{w}/ads")).status_code == 403
    assert (await admin.post(f"/api/admin/blueprints/{w}/ads")).status_code == 200            # draw it again
    assert await ba.run_queued() == 1 and len(calls) == 2
    rows = (await admin.get("/api/admin/blueprints")).json()["rows"]
    assert next(x for x in rows if x["id"] == w)["ads"] == "ready"


async def test_an_ai_failure_is_marked_not_shown(monkeypatch):
    from app.integrations import llm

    async def empty(*a, **kw):
        return {}, {}
    monkeypatch.setattr(llm, "complete_json", empty)
    c, ws = await _participant()
    admin = await _admin(monkeypatch)
    await admin.post(f"/api/admin/blueprints/{ws['_id']}", json={"pdf": _url(PDF, "application/pdf")})
    await ba.run_queued()
    b = await blueprint.get(ws["_id"])
    assert b["ads"] == {"status": "failed", "view": None}
    assert await get_db().linkedin_blueprints.count_documents({"ads.status": "failed"}) == 1
