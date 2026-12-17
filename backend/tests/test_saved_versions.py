"""Documents made before the contents changed (15 Dec 2026) still open with everything in them, and can be read by later features."""
from app.db import get_db
from app.domain.event.features import BY_KEY
from tests.test_event_work import _make, _participant

OLD = {"meeting_brief": {"brief": {"goal": "Leave with a pilot agreed", "questions": [{"q": "What slows you down?", "why": "x", "listen": "y"}]}},
       "diagnostic": {"diagnostic": {"title": "Plant check", "names": ["A"], "questions": [{"stage": "See", "q": "How long?", "type": "scale"}]}, "report": {"stages": [{"title": "See", "instruction": "Write"}]}},
       "proposal": {"deck": {"today": {"headline": "Every change waits", "points": ["For you"]}, "levels": [{"n": 1, "name": "Review", "fee": "₹3,00,000"}]}},
       "fee_sheet": {"sheet": {"say": "The fee is ₹3 lakh.", "answers": [{"q": "Why?", "story": "Once", "short": "So"}], "remember": "Scope"}},
       "engagement_plan": {"plan": {"goal": ["Free the MD"], "weeks": [["Week 1", "Interviews", "Time", "Notes"]], "rules": [{"label": "Scope", "text": "Price it"}]}, "scope_note": {"intro": ["Hi"]}},
       "profile_pack": {"profile": {"headline": "I help plants", "bio": ["Meera"], "topics": [{"name": "Plants"}]}, "slides": {"who": {"headline": "Meera"}}, "script": {"script": ["Welcome Meera"]}},
       "negotiation": {"sheet": {"asks": [{"a": "Less?", "b": "Less scope"}], "trades": [["Fee", "Scope", "Date"]], "walkaway_point": "Level 1"}},
       "retainer": {"offer": {"monthly": ["Two sessions"], "fee": "₹3,00,000", "month": [["Week 1", "Review"]]}},
       "findings": {"deck": {"answer": {"headline": "Write limits"}, "findings": [{"headline": "Waits", "what": "19 days"}]}},
       "outlook": {"paper": {"summary": ["Speed"], "trends": [{"trend": "EVs", "what": "x", "facts": [{"text": "f", "source": "S1", "url": "https://x"}], "view": False}]}},
       "ninety_days": {"plan": {"intro": ["Start"], "weeks": [{"week": 1, "action": "Call five MDs", "date": "2027-01-04"}], "launch": "2027-01-04"}}}
SEEN = {"meeting_brief": "What slows you down?", "diagnostic": "How long?", "proposal": "Every change waits", "fee_sheet": "The fee is ₹3 lakh.", "engagement_plan": "Interviews",
        "profile_pack": "Welcome Meera", "negotiation": "Less scope", "retainer": "Two sessions", "findings": "19 days", "outlook": "EVs", "ninety_days": "Call five MDs"}


async def test_every_older_document_still_shows_what_it_says_and_feeds_the_new_ones():
    c, ws = await _participant()
    await _make(c, "client_brief")
    db = get_db()
    await db.admin_settings.update_one({"_id": "event"}, {"$set": {"write_once": []}}, upsert=True)            # written twice here on purpose
    for key in OLD:
        await _make(c, key)                                     # a saved document, then its contents put back as they used to be
        await db.event_docs.update_one({"feature": key}, {"$set": {"versions": [{"n": 1, "outputs": OLD[key], "sources": [], "inputs": {}, "rev": 0}], "current": 1}})
    for key, want in SEEN.items():
        for part in [None, *(BY_KEY[key].get("parts") or {})]:
            r = await c.get(f"/api/event/doc/{key}/preview" + (f"?part={part}" if part else ""))
            assert r.status_code == 200 and want in r.text and "before the update" in r.text, (key, part)
    for key in OLD:                                             # and every new document can be written from the older ones
        _, g = await _make(c, key)
        assert g["status"] == "ready", (key, g.get("error"), g.get("questions"))
        page = (await c.get(f"/api/event/doc/{key}/preview")).text
        assert "before the update" not in page, key
        await db.event_docs.update_one({"feature": key}, {"$set": {"versions": [{"n": 1, "outputs": OLD[key], "sources": [], "inputs": {}, "rev": 0}], "current": 1}})
