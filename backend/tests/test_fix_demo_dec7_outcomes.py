"""The twelfth demo data fix (app.demo.fix_demo_dec7_outcomes): Pilots end at realistic readings, and their case studies say so."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_outcomes import ENDS, Outcomes
from app.demo.fix_demo_dec7_pilots import CITES, HOURS


def test_three_reach_both_seven_one_six_neither():
    from app.demo.fix_demo_dec7_pilots import PROFILES
    both = one = none = 0
    for company, (h_end, p_end) in ENDS.items():
        h0, h1, _ = PROFILES[company]
        hits = (h_end <= h1) + (p_end >= 100)
        both, one, none = both + (hits == 2), one + (hits == 1), none + (hits == 0)
    assert (both, one, none) == (3, 7, 6)


async def test_dry_run_writes_nothing_and_apply_ends_each_pilot_once():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope"}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 4, 1, tzinfo=IST), "deleted_at": None}, **k)
    p = doc(name="Pilot - Krishnan Law Office")
    await db.projects.insert_one(p)
    await db.measures.insert_many([
        doc(project_id=p["_id"], name=HOURS, kind="number", baseline=4.5, target=2, achieved=True,
            updates=[{"date": "2026-04-16", "value": 3.5}, {"date": "2026-04-30", "value": 2}]),
        doc(project_id=p["_id"], name=CITES, kind="percent", baseline=30, target=100, achieved=True,
            updates=[{"date": "2026-04-16", "value": 65}, {"date": "2026-04-30", "value": 100}])])
    await db.updates.insert_one(doc(project_id=p["_id"], key=new_id(),
                                    text="Where we stand: Hours of research per matter at 2 (target 2); Filings with every citation checked at 100% (target 100%).",
                                    measures=[{"name": HOURS, "latest": 2, "target": 2}, {"name": CITES, "latest": "100%", "target": "100%"}]))
    await db.case_studies.insert_one(doc(project_id=p["_id"], title="A solo practice went from 30% to 100% of filings with every citation checked",
                                         headline="2 of 2 measures reached their target.", result_lines=["x"]))

    dry = Outcomes(db, ws, apply=False)
    await dry.run()
    assert dry.counts and (await db.case_studies.find_one({}))["headline"] == "2 of 2 measures reached their target."

    await Outcomes(db, ws, apply=True).run()
    h = await db.measures.find_one({"name": HOURS})
    assert h["updates"][-1]["value"] == 2.5 and h["achieved"] is False and h["updates"][0]["value"] == 3.5
    up = await db.updates.find_one({})
    assert "at 2.5 (target 2)" in up["text"] and "at 92% (target 100%)" in up["text"]
    assert up["measures"] == [{"name": HOURS, "latest": 2.5, "target": 2}, {"name": CITES, "latest": "92%", "target": "100%"}]
    cs = await db.case_studies.find_one({})
    assert cs["headline"] == "0 of 2 measures reached their target."
    assert cs["result_lines"] == ["Hours of research per matter: 4.5 at the start, 2.5 now, against a target of 2 (80% of the way).",
                                  "Filings with every citation checked: 30% at the start, 92% now, against a target of 100% (89% of the way)."]
    assert "from 30% to 92% of filings" in cs["title"]

    again = Outcomes(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
