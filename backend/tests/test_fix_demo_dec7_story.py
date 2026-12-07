"""The tenth demo data fix (app.demo.fix_demo_dec7_story) and the dashboard's "From N clients": shown only when it adds up."""
from datetime import datetime

import pytest

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_received import TO_PAISE
from app.demo.fix_demo_dec7_story import STORY, WEBSITES, Story
from tests.conftest import act
from tests.test_consultants_office import office_owner


def test_the_fifteen_add_up_to_the_year():
    assert len(STORY) == 15
    assert sum(st["paise"] for _, steps in STORY for st in steps) == TO_PAISE


async def seed(received=TO_PAISE):
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope", "settings": {}}
    await db.workspaces.insert_one(ws)
    for company, _ in STORY:
        await db.contacts.insert_one({"_id": new_id(), "workspace_id": wid, "name": f"Someone at {company}", "company": company,
                                      "deleted_at": None})
    for name in WEBSITES:
        await db.opportunities.insert_one({"_id": new_id(), "workspace_id": wid, "name": name, "url": "", "deleted_at": None})
    await db.ledger.insert_one({"_id": new_id(), "workspace_id": wid, "key": "pay:x", "type": "payment", "amount_paise": received,
                                "project_id": new_id(), "created_at": datetime(2026, 6, 1, tzinfo=IST), "deleted_at": None})
    return db, ws


async def test_dry_run_writes_nothing_and_apply_saves_once():
    db, ws = await seed()
    dry = Story(db, ws, apply=False)
    await dry.run()
    assert dry.counts and not (await db.workspaces.find_one({"_id": ws["_id"]}))["settings"]
    await Story(db, ws, apply=True).run()
    story = (await db.workspaces.find_one({"_id": ws["_id"]}))["settings"]["revenue_story"]["clients"]
    assert len(story) == 15 and story[0]["contact"] == "Someone at Kestrel Payments"
    assert {o["name"]: o["website"] async for o in db.opportunities.find({})} == WEBSITES
    again = Story(db, ws, apply=True)
    await again.run()
    assert again.counts == {}


async def test_it_refuses_when_the_year_does_not_add_up():
    db, ws = await seed(received=TO_PAISE - 100)
    with pytest.raises(SystemExit):
        await Story(db, ws, apply=True).run()


async def test_dashboard_shows_from_n_clients_only_when_it_matches_received():
    c, ws = await office_owner()
    story = {"clients": [{"name": "Kestrel Payments", "contact": "Ishaan", "steps": [{"label": "Pilot", "level": 1, "paise": 0}]}]}
    await get_db().workspaces.update_one({"_id": ws["id"]}, {"$set": {"settings.revenue_story": story}})
    d = await act(c, "dashboard.get")
    assert d["goal"]["received_paise"] == 0 and d["goal"]["earned_from"]["clients"][0]["name"] == "Kestrel Payments"
    # The levels count the same clients: each level they took (here one Pilot), on the dashboard and on Levels and growth.
    assert d["levels"]["seats"] == {"1": 1, "2": 0, "3": 0} and d["levels"]["paying"]["names"]["1"] == ["Kestrel Payments"]
    g = await act(c, "growth.list")
    assert g["seats"] == d["levels"]["seats"] and g["paying"]["count"] == 1
    story["clients"][0]["steps"][0]["paise"] = 7_500_000                         # no longer adds up to what was received
    await get_db().workspaces.update_one({"_id": ws["id"]}, {"$set": {"settings.revenue_story": story}})
    d = await act(c, "dashboard.get")
    assert d["goal"]["earned_from"] is None and d["levels"]["paying"] is None     # back to every client at each level
