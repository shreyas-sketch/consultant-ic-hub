"""The fourth demo data fix (app.demo.fix_demo_dec7_notdone): a dry run writes nothing, --apply fixes each item once."""
from datetime import datetime, timedelta

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7 import ist
from app.demo.fix_demo_dec7_notdone import NotDone


async def seed():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope", "settings": {}}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 12, 1, tzinfo=IST), "deleted_at": None}, **k)
    mer = doc(name="Enterprise Legal Partner - Meridian Housing Finance",
              growth={"due": True, "note": "The renewal is drafted for the review on 7 Dec. Open with the work so far."})
    other = doc(name="Pilot - Kulkarni Legal", growth={"note": "Raise it at the review on 7 Dec."})
    await db.projects.insert_many([mer, other])
    await db.sessions.insert_many([
        doc(project_id=mer["_id"], status="booked", title="Monthly review: Meridian Housing Finance",
            start=datetime(2026, 12, 7, 15, 30, tzinfo=IST), end=datetime(2026, 12, 7, 16, 15, tzinfo=IST)),
        doc(project_id=mer["_id"], status="booked", title="Monthly review: Meridian Housing Finance",
            start=datetime(2027, 1, 4, 15, 30, tzinfo=IST), end=datetime(2027, 1, 4, 16, 15, tzinfo=IST))])
    await db.opportunities.insert_many([doc(name="Mumbai General Counsel Summit", organiser="", status="accepted"),
                                        doc(name="Bengaluru General Counsel Summit", organiser="Achromic Point", status="accepted"),
                                        doc(name="LawTech 2026", organiser="", status="accepted")])
    return db, ws, mer, other


async def test_dry_run_writes_nothing_and_apply_fixes_each_item_once():
    db, ws, mer, other = await seed()
    dry = NotDone(db, ws, apply=False)
    await dry.run()
    assert dry.counts and not (await db.workspaces.find_one({"_id": ws["_id"]}))["settings"]

    await NotDone(db, ws, apply=True).run()
    assert (await db.workspaces.find_one({"_id": ws["_id"]}))["settings"]["enquiry_target_month"] == 5
    org = {o["name"]: o["organiser"] async for o in db.opportunities.find({})}
    assert org == {"Mumbai General Counsel Summit": "Achromic Point", "Bengaluru General Counsel Summit": "Achromic Point", "LawTech 2026": ""}
    s = [x async for x in db.sessions.find({}, sort=[("start", 1)])]
    assert ist(s[0]["start"]) == datetime(2026, 12, 10, 14, 30, tzinfo=IST) and s[0]["end"] - s[0]["start"] == timedelta(minutes=45)
    assert ist(s[1]["start"]) == datetime(2027, 1, 4, 15, 30, tzinfo=IST)           # only the 7 Dec review moves
    assert (await db.projects.find_one({"_id": mer["_id"]}))["growth"]["note"].startswith("The renewal is drafted for the review on 10 Dec.")
    assert (await db.projects.find_one({"_id": other["_id"]}))["growth"]["note"] == "Raise it at the review on 7 Dec."   # other clients untouched

    again = NotDone(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
