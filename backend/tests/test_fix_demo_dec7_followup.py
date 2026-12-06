"""The follow-up demo data fix (app.demo.fix_demo_dec7_followup): a dry run writes nothing, --apply fixes each item once."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_followup import Followup, whole


def test_whole_rounds_plain_decimals_only():
    assert [whole("31.9"), whole("21.3"), whole("16"), whole("85.9%"), whole(None)] == ["32", "21", "16", "85.9%", None]


async def seed():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope"}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 11, 1, tzinfo=IST), "deleted_at": None}, **k)
    apex = doc(name="Enterprise Legal Partner - Apex Agri Credit", type="Enterprise Legal Partner", level=3)
    rm = doc(name="Firm Rollout - Rao & Menon LLP", type="Firm Rollout", level=2)
    await db.projects.insert_many([apex, rm])
    await db.updates.insert_many([
        doc(project_id=apex["_id"], key="u1", status="sent", text="Open compliance gaps: 27 (target 5).",
            measures=[{"name": "Circulars reviewed before their deadline", "latest": "72.3%", "target": "100%"},
                      {"name": "Open compliance gaps", "latest": "26.6", "target": "5"}]),
        doc(project_id=apex["_id"], key="u2", status="sent", measures=[{"name": "Open compliance gaps", "latest": "16", "target": "5"}]),
        doc(project_id=rm["_id"], key="u3", status="sent", measures=[{"name": "Matters run in casebooks", "latest": "89.6%", "target": "90%"}])])
    # As the account stands: this week's posts filed under W49 by the LinkedIn import, drafts at W52, W53 and 2027-W01.
    for wk, st, pl, key in (("2026-W49", "posted", "2026-12-04", f"{wid}:li:1"), ("2026-W49", "posted", "2026-12-06", f"{wid}:li:2"),
                            ("2026-W52", "draft", "2026-12-21", None), ("2026-W53", "draft", "2026-12-28", None),
                            ("2027-W01", "draft", "2027-01-04", None)):
        await db.content_pieces.insert_one(doc(week=wk, key=key or f"{wid}:{wk}", status=st, planned_for=pl, title=f"piece {wk}"))
    await db.messages.insert_many([
        doc(project_id=apex["_id"], idempotency_key="m1", direction="in", subject="Two new RBI circulars",
            body_text="Can they be added to the Bulletin before Monday's review?", body_html="<p>Can they be added to the Bulletin before Monday's review?</p>"),
        doc(project_id=rm["_id"], idempotency_key="m2", direction="in", body_text="See you before Monday's review.")])
    return db, ws, apex, rm


async def test_dry_run_writes_nothing_and_apply_fixes_each_item_once():
    db, ws, apex, rm = await seed()
    dry = Followup(db, ws, apply=False)
    await dry.run()
    assert dry.counts
    assert (await db.updates.find_one({"key": "u1"}))["measures"][1]["latest"] == "26.6"       # counted, not written

    await Followup(db, ws, apply=True).run()
    m = (await db.updates.find_one({"key": "u1"}))["measures"]
    assert [x["latest"] for x in m] == ["72.3%", "27"]                       # only the gap count is rounded
    assert (await db.updates.find_one({"key": "u2"}))["measures"][0]["latest"] == "16"
    assert (await db.updates.find_one({"key": "u3"}))["measures"][0]["latest"] == "89.6%"

    drafts = {c["week"]: c async for c in db.content_pieces.find({"status": "draft"})}
    assert set(drafts) == {"2026-W50", "2026-W51", "2026-W52"}
    assert drafts["2026-W50"]["title"] == "piece 2026-W52" and drafts["2026-W50"]["planned_for"] == "2026-12-07"
    assert drafts["2026-W52"]["title"] == "piece 2027-W01" and drafts["2026-W52"]["key"] == f"{ws['_id']}:2026-W52"
    assert await db.content_pieces.count_documents({"week": "2026-W49", "status": "posted"}) == 2   # posts stay where they went out

    am = await db.messages.find_one({"idempotency_key": "m1"})
    assert "before Thursday's review" in am["body_text"] and "before Thursday's review" in am["body_html"]
    assert (await db.messages.find_one({"idempotency_key": "m2"}))["body_text"] == "See you before Monday's review."   # other clients untouched

    again = Followup(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
