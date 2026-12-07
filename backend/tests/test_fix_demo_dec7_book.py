"""The fifth demo data fix (app.demo.fix_demo_dec7_book): a dry run writes nothing, --apply records each note once."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_book import Book, TITLE, demo_email


def test_demo_email_is_never_deliverable():
    assert demo_email("Tanvi Kapoor", "Orchid Hotels Group") == "tanvi.kapoor@orchidhotelsgroup.example"
    assert demo_email("Kabir Anand", "Anand & Co. Advocates").endswith("@anandcoadvocates.example")


async def seed():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope", "profile": {"consultant_name": "Chirag Jhumkhawala"}}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 12, 1, tzinfo=IST), "deleted_at": None}, **k)
    people = [doc(name=f"Person {n} Name", email="", company=f"Firm {n}") for n in range(6)]
    client = doc(name="Booked Client", email="", company="Booked Co")
    await db.contacts.insert_many(people + [client])
    await db.projects.insert_many([doc(name=f"Pilot - Firm {n}", contact_ids=[c["_id"]], booked=False, archived=False)
                                   for n, c in enumerate(people)]
                                  + [doc(name="Firm Rollout - Booked Co", contact_ids=[client["_id"]], booked=True, archived=False)])
    return db, ws, people, client


async def test_dry_run_writes_nothing_and_apply_records_each_note_once():
    db, ws, people, client = await seed()
    dry = Book(db, ws, apply=False)
    await dry.run()
    assert dry.counts and await db.outreach.count_documents({}) == 0
    assert not (await db.workspaces.find_one({"_id": ws["_id"]})).get("book")

    await Book(db, ws, apply=True).run()
    assert (await db.workspaces.find_one({"_id": ws["_id"]}))["book"]["title"] == TITLE
    notes = [o async for o in db.outreach.find({})]
    assert len(notes) == 6 and {o["month"] for o in notes} == {"2026-12"}
    assert all(o["email"].endswith(".example") and o["status"] in ("sent", "opened", "replied") for o in notes)
    assert any(o["status"] == "replied" and o["lead_project_id"] for o in notes)
    targets = [c async for c in db.contacts.find({"is_target": True})]
    assert len(targets) == 6 and client["_id"] not in {c["_id"] for c in targets}     # only the pipeline, not clients

    again = Book(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
