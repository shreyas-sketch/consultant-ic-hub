"""The eleventh demo data fix (app.demo.fix_demo_dec7_pilots): each finished Pilot gets its own numbers, everywhere."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_pilots import CITES, HOURS, PILOT_STEPS, Mapper, Pilots


def test_numbers_move_only_next_to_the_measure_and_dates_stay():
    mp = Mapper(10, 5, 15)
    assert mp.text("Hours of research per matter: 6 at the start, 3 now, against a target of 3 (100% of the way).") == \
        "Hours of research per matter: 10 at the start, 5 now, against a target of 5 (100% of the way)."
    assert mp.text("A solo practice went from 40% to 100% of filings with every citation checked") == \
        "A solo practice went from 15% to 100% of filings with every citation checked"
    assert mp.text("Where we stand: Hours of research per matter at 3.5 (target 3); Filings with every citation checked at 80% "
                   "(target 100%). Next on 6 May 2026. 8 matters moved.") == \
        "Where we stand: Hours of research per matter at 6 (target 5); Filings with every citation checked at 72% " \
        "(target 100%). Next on 6 May 2026. 8 matters moved."
    assert mp.text("Cut research from 6 to 3 hours a matter") == "Cut research from 10 to 5 hours a matter"
    assert mp.value(HOURS, "3.5") == "6" and mp.value(CITES, "80%") == "72%" and mp.value(HOURS, 2026) == 2026


async def seed():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope"}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 4, 1, tzinfo=IST), "deleted_at": None}, **k)
    out = {}
    for company in ("Narmada Cements", "Thakkar Legal", "Unlisted Co"):
        p = doc(name=f"Pilot - {company}")
        await db.projects.insert_one(p)
        await db.measures.insert_many([
            doc(project_id=p["_id"], name=HOURS, baseline=6, target=3, updates=[{"date": "2026-04-16", "value": 5}, {"date": "2026-04-30", "value": 3}]),
            doc(project_id=p["_id"], name=CITES, baseline=40, target=100, updates=[{"date": "2026-04-16", "value": 60}, {"date": "2026-04-30", "value": 100}])])
        await db.updates.insert_one(doc(project_id=p["_id"], key=new_id(), text="Where we stand: Hours of research per matter at 5 (target 3); "
                                        "Filings with every citation checked at 60% (target 100%).",
                                        measures=[{"name": HOURS, "latest": 5, "target": 3}, {"name": CITES, "latest": "60%", "target": "100%"}]))
        await db.case_studies.insert_one(doc(project_id=p["_id"], title="A firm went from 40% to 100% of filings with every citation checked",
                                             steps=["Kickoff call and access to numbers", "Mid-point review"]))
        out[company] = p
    return db, ws, out


async def test_dry_run_writes_nothing_and_apply_gives_each_pilot_its_own_numbers_once():
    db, ws, ps = await seed()
    dry = Pilots(db, ws, apply=False)
    await dry.run()
    assert dry.counts and (await db.measures.find_one({"project_id": ps["Narmada Cements"]["_id"], "name": HOURS}))["baseline"] == 6

    await Pilots(db, ws, apply=True).run()
    nar = ps["Narmada Cements"]["_id"]
    h = await db.measures.find_one({"project_id": nar, "name": HOURS})
    assert (h["baseline"], h["target"], [u["value"] for u in h["updates"]]) == (10, 5, [8.5, 5])
    assert (await db.measures.find_one({"project_id": nar, "name": CITES}))["baseline"] == 15
    up = await db.updates.find_one({"project_id": nar})
    assert "at 8.5 (target 5)" in up["text"] and "at 43% (target 100%)" in up["text"]
    assert up["measures"][0]["latest"] == 8.5 and up["measures"][1]["latest"] == "43%"
    cs = await db.case_studies.find_one({"project_id": nar})
    assert cs["title"].startswith("A firm went from 15% to 100%") and cs["steps"] == PILOT_STEPS
    thk = await db.case_studies.find_one({"project_id": ps["Thakkar Legal"]["_id"]})
    assert "from 40% to 100%" in thk["title"] and thk["steps"] == PILOT_STEPS              # keeps its numbers, new steps
    assert (await db.measures.find_one({"project_id": ps["Unlisted Co"]["_id"], "name": HOURS}))["baseline"] == 6

    again = Pilots(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
