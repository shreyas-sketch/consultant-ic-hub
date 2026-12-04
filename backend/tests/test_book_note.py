"""A practice's own book note: written once on the Book page, filled in for each person, and waiting in Approvals."""
from app.core import limits
from app.db import get_db
from tests.conftest import act
from tests.test_consultants_office import _connect_gmail, approve, office_owner, pending

NOTE = ("Hi {first_name},\n\nThank you for being with us on Day 2. AI produces & you judge.\n\n"
        "I wrote {book_title}. Here is a copy, with my compliments.\n\nWarmly,\n{my_name}")


def test_greeting_skips_titles_and_initials():
    from app.domain.authority.book import greeting_name
    assert greeting_name("Malathi K S") == "Malathi"
    assert greeting_name("K Suresh") == "K Suresh"
    assert greeting_name("MP Verma") == "MP Verma"
    assert greeting_name("Prof Dr Ravi Kumar") == "Prof Dr Ravi Kumar"
    assert greeting_name("Tribhuwan") == "Tribhuwan" and greeting_name("") == "there"


async def test_the_practices_own_note_goes_to_every_person_and_waits_in_approvals():
    c, ws = await office_owner()
    me = (await c.get("/api/auth/me")).json()["user"]["id"]
    await act(c, "book.save", {"title": "Capacity You Already Own", "link": "https://example.com/book",
                               "note_subject": "Day 2, and a book for you, {first_name}", "note_body": NOTE})
    rows = [{"name": n, "email": f"p{i}@example.com", "why": "Attended Day 2"} for i, n in
            enumerate(["Asha Rao", "K Suresh", "Prof Dr Ravi Kumar"] + [f"Person {i}" for i in range(61)])]
    assert (await act(c, "targets.import_csv", {"rows": rows}))["added"] == 64
    await get_db().account_overrides.insert_one({"_id": "cap", "workspace_id": ws["id"], "key": "book_outreach_per_month", "value": 100, "ends_at": None})
    limits.bust_cache()
    from app.agents.runtime import run_agent
    await run_agent(ws["id"], "book_pr", trigger={"kind": "by_hand"}, instruction="Prepare this month's book batch.")
    notes = {n["name"]: n for n in await act(c, "outreach.list")}
    assert len(notes) == 64 and len(await pending(c, "outreach.send_batch")) == 1     # everyone, in one batch for your OK
    a, k, p = notes["Asha Rao"], notes["K Suresh"], notes["Prof Dr Ravi Kumar"]
    assert a["subject"] == "Day 2, and a book for you, Asha"
    assert a["body"].startswith("<p>Hi Asha,</p><p>Thank you for being with us on Day 2. AI produces &amp; you judge.</p>")
    assert "<b>" not in a["body"] and "I wrote Capacity You Already Own." in a["body"] and "<p>Warmly,<br>" in a["body"]
    assert "Hi K Suresh," in k["body"] and "Hi Prof Dr Ravi Kumar," in p["body"]
    assert all("{" not in n["body"] and "{" not in n["subject"] and "Attended" not in n["body"] for n in notes.values())
    # Sent with the book link and the opt-out added at the end.
    await _connect_gmail(ws["id"], me)
    await approve(c, (await pending(c, "outreach.send_batch"))[0])
    mail = await get_db().vendor_log.find_one({"kind": "email", "payload.to": "p0@example.com"})
    assert "/api/public/b/" in mail["payload"]["html"] and "/optout/" in mail["payload"]["html"]


async def test_an_empty_note_goes_back_to_the_standard_one():
    c, ws = await office_owner()
    await act(c, "book.save", {"title": "The Founder's Exit", "link": "https://example.com/book", "note_body": NOTE})
    await act(c, "book.save", {"note_subject": "", "note_body": ""})
    await act(c, "targets.add", {"name": "Asha Rao", "email": "asha@example.com"})
    await act(c, "outreach.prepare_batch", {})
    n = (await act(c, "outreach.list"))[0]
    assert n["subject"] == "A book for you, Asha" and "Day 2" not in n["body"] and "with my compliments" in n["body"]


async def test_book_get_says_what_each_notes_link_opens():
    c, ws = await office_owner()
    await act(c, "book.save", {"title": "The Founder's Exit", "link": "https://example.com/book"})
    b = await act(c, "book.get", {})
    assert b["each_note_links_to"] == "the web link" and b["own_note"] is False
    await act(c, "book.save", {"link": "", "note_body": NOTE})
    await get_db().workspaces.update_one({"_id": ws["id"]}, {"$set": {"book.upload_id": "file1"}})
    b = await act(c, "book.get", {})
    assert b["each_note_links_to"] == "the uploaded file" and b["own_note"] is True
