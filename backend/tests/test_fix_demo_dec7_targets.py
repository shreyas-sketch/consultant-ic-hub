"""The thirteenth demo data fix (app.demo.fix_demo_dec7_targets): citation targets below 100%, everywhere, once."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_pilots import CITES, HOURS
from app.demo.fix_demo_dec7_targets import CITE, Targets, text_fn


def test_mix_and_text():
    assert all(90 <= t <= 95 for t, _ in CITE.values())
    assert sum(1 for t, e in CITE.values() if e >= t) == 6
    f = text_fn(100, 95, 96)
    assert f("Filings with every citation checked at 100% (target 100%).") == "Filings with every citation checked at 96% (target 95%)."
    assert f("filings with every citation checked at 43% (target 100%)") == "filings with every citation checked at 43% (target 95%)"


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
        doc(project_id=p["_id"], name=CITES, kind="percent", baseline=15, target=100, achieved=True,
            updates=[{"date": "2026-02-20", "value": 43}, {"date": "2026-03-01", "value": 100}])])
    await db.updates.insert_one(doc(project_id=p["_id"], key=new_id(), text="Filings with every citation checked at 43% (target 100%).",
                                    measures=[{"name": CITES, "latest": "43%", "target": "100%"}]))
    await db.case_studies.insert_one(doc(project_id=p["_id"], title="An in-house legal team checks every authority before it goes out",
                                         headline="x", result_lines=[]))
    await Targets(db, ws, apply=True).run()
    c = await db.measures.find_one({"name": CITES})
    assert c["target"] == 95 and c["updates"][-1]["value"] == 96 and c["achieved"] is True
    up = await db.updates.find_one({})
    assert up["text"] == "Filings with every citation checked at 43% (target 95%)." and up["measures"][0]["target"] == "95%"
    cs = await db.case_studies.find_one({})
    assert "96% of what goes out" in cs["title"] and cs["headline"] == "1 of 2 measures reached their target."
    assert cs["result_lines"][1] == "Filings with every citation checked: 15% at the start, 96% now, against a target of 95% (101% of the way)."
    again = Targets(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
