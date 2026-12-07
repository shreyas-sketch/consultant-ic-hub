"""The seventh demo data fix (app.demo.fix_demo_dec7_received): a dry run writes nothing; --apply adds five paid invoices
once, so the year's received figure goes from ₹94,50,000 to ₹1,12,00,000; it refuses when the figure isn't ₹94,50,000."""
from datetime import datetime

import pytest

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_received import ELP, FEE_PAISE, FROM_PAISE, PLAN, TO_PAISE, Received, received_this_fy


async def seed(received=FROM_PAISE):
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope", "owner_id": new_id(), "invoice": {"prefix": "GS"},
          "settings": {}, "profile": {}}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 4, 1, tzinfo=IST), "deleted_at": None}, **k)
    projects = []
    for client, *_ in PLAN:
        c = doc(name=f"Someone at {client}", company=client, email="")
        await db.contacts.insert_one(c)
        p = doc(name=ELP + client, contact_ids=[c["_id"]], booked=True, value_paise=18_00_000_00, level=3)
        await db.projects.insert_one(p)
        projects.append(p)
    await db.ledger.insert_one(doc(key="pay:old", type="payment", amount_paise=received, project_id=projects[0]["_id"],
                                   created_at=datetime(2026, 4, 15, tzinfo=IST)))
    return db, ws, projects


async def test_dry_run_writes_nothing_and_apply_adds_five_paid_invoices_once():
    db, ws, projects = await seed()
    dry = Received(db, ws, apply=False)
    await dry.run()
    assert dry.counts and dry.after == TO_PAISE
    assert await db.invoices.count_documents({}) == 0 and await received_this_fy(db, ws["_id"]) == FROM_PAISE

    done = Received(db, ws, apply=True)
    await done.run()
    assert await received_this_fy(db, ws["_id"]) == TO_PAISE
    invs = [i async for i in db.invoices.find({})]
    assert len(invs) == 5 and all(i["status"] == "paid" and i["schedule"][0]["status"] == "paid" for i in invs)
    assert await db.payments.count_documents({}) == 5
    assert await db.events.count_documents({"processed": False}) == 0          # nothing for the worker to act on
    for p in projects:
        assert (await db.projects.find_one({"_id": p["_id"]}))["value_paise"] == 18_00_000_00 + FEE_PAISE

    again = Received(db, ws, apply=True)
    await again.run()
    assert again.counts == {} and await db.invoices.count_documents({}) == 5


async def test_it_refuses_when_the_figure_has_moved():
    db, ws, _ = await seed(received=FROM_PAISE + 100)
    with pytest.raises(SystemExit):
        await Received(db, ws, apply=True).run()
    assert await db.invoices.count_documents({}) == 0
