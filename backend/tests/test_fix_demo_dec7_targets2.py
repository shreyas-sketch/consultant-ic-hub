"""The fourteenth demo data fix (app.demo.fix_demo_dec7_targets2): citation targets of 65-85%, today 10 points below."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_pilots import CITES, HOURS
from app.demo.fix_demo_dec7_targets2 import GAP, TARGETS, Targets2


def test_targets_are_between_65_and_85():
    assert all(65 <= t <= 85 for t in TARGETS.values()) and len(set(TARGETS.values())) > 3


async def test_apply_once():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope"}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 4, 1, tzinfo=IST), "deleted_at": None}, **k)
    p = doc(name="Pilot - Narmada Cements")
    await db.projects.insert_one(p)
    await db.measures.insert_many([
        doc(project_id=p["_id"], name=HOURS, kind="number", baseline=10, target=5, achieved=False, updates=[{"date": "2026-03-01", "value": 5.5}]),
        doc(project_id=p["_id"], name=CITES, kind="percent", baseline=15, target=95, achieved=True,
            updates=[{"date": "2026-02-20", "value": 43}, {"date": "2026-02-27", "value": 72}, {"date": "2026-03-01", "value": 96}])])
    await db.updates.insert_one(doc(project_id=p["_id"], key=new_id(), text="Filings with every citation checked at 72% (target 95%). On 6 May.",
                                    measures=[{"name": CITES, "latest": "72%", "target": "95%"}]))
    await db.case_studies.insert_one(doc(project_id=p["_id"], title="An in-house legal team now checks the authorities in 96% of what goes out",
                                         headline="x", result_lines=[]))
    await Targets2(db, ws, apply=True).run()
    c = await db.measures.find_one({"name": CITES})
    vals = [u["value"] for u in c["updates"]]
    assert c["target"] == TARGETS["Narmada Cements"] and vals[-1] == c["target"] - GAP and vals == sorted(vals) and c["achieved"] is False
    up = await db.updates.find_one({})
    assert f"(target {c['target']}%)" in up["text"] and "On 6 May." in up["text"] and up["measures"][0]["target"] == f"{c['target']}%"
    cs = await db.case_studies.find_one({})
    assert f"in {c['target'] - GAP}% of what goes out" in cs["title"] and cs["headline"] == "0 of 2 measures reached their target."
    again = Targets2(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
