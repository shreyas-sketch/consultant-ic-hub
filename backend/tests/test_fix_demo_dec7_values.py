"""The ninth demo data fix (app.demo.fix_demo_dec7_values): values back to the level's ₹18 L, Meridian never paid more than its
value, and the year's received figure stays ₹1,12,00,000."""
from datetime import datetime

from app.core.util import IST
from app.demo.fix_demo_dec7_received import ELP, Received, TO_PAISE, received_this_fy
from app.demo.fix_demo_dec7_values import LEVEL_VALUE, Values
from tests.test_fix_demo_dec7_received import seed


async def test_values_go_back_and_meridian_pays_no_more_than_its_value():
    db, ws, projects = await seed()
    await Received(db, ws, apply=True).run()
    # Meridian had already paid ₹15,00,000 of its ₹18,00,000 before the playbooks.
    mer = next(p for p in projects if p["name"] == ELP + "Meridian Housing Finance")
    await db.ledger.insert_one({"_id": "m", "workspace_id": ws["_id"], "key": "pay:m", "type": "payment", "amount_paise": 15_00_000_00,
                                "project_id": mer["_id"], "created_at": datetime(2026, 3, 1, tzinfo=IST), "deleted_at": None})

    dry = Values(db, ws, apply=False)
    await dry.run()
    assert dry.counts
    for p in projects:                                                         # the dry run wrote nothing
        assert (await db.projects.find_one({"_id": p["_id"]}))["value_paise"] == LEVEL_VALUE + 3_50_000_00

    before = await received_this_fy(db, ws["_id"])
    await Values(db, ws, apply=True).run()
    assert await received_this_fy(db, ws["_id"]) == before
    for p in projects:
        assert (await db.projects.find_one({"_id": p["_id"]}))["value_paise"] == LEVEL_VALUE
    paid = {}
    async for r in db.ledger.find({"type": "payment"}):
        paid[r["project_id"]] = paid.get(r["project_id"], 0) + r["amount_paise"]
    assert paid[mer["_id"]] == LEVEL_VALUE                                     # ₹15 L + ₹3 L: exactly its value
    inv = await db.invoices.find_one({"project_id": mer["_id"]})
    s = inv["schedule"][0]
    assert inv["totals"]["total"] == s["amount_paise"] == s["paid_paise"] == 3_00_000_00 and s["status"] == "paid" and s.get("paid_at")
    assert (await db.payments.find_one({"invoice_id": inv["_id"]}))["amount_paise"] == 3_00_000_00

    again = Values(db, ws, apply=True)
    await again.run()
    assert again.counts == {}


async def test_the_year_stays_at_one_point_one_two_crore():
    db, ws, _ = await seed()
    await Received(db, ws, apply=True).run()
    await Values(db, ws, apply=True).run()
    assert await received_this_fy(db, ws["_id"]) == TO_PAISE
