"""The third demo data fix (app.demo.fix_demo_dec7_partly): a dry run writes nothing, --apply fixes each item once."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_partly import Partly, whole_gaps


def test_whole_gaps_rounds_only_the_gap_count():
    assert whole_gaps("open compliance gaps from 40 to 13.6), then") == "open compliance gaps from 40 to 14), then"
    assert whole_gaps("Open compliance gaps 21.3 (target 5); turnaround 2.5 days") == "Open compliance gaps 21 (target 5); turnaround 2.5 days"
    assert whole_gaps("Matters run in casebooks: 89.6%") == "Matters run in casebooks: 89.6%"


async def seed():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope"}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 12, 1, tzinfo=IST), "deleted_at": None}, **k)
    zen, rm, mehra, mer = (doc(name="Firm Rollout - Zenith Microfinance"), doc(name="Firm Rollout - Rao & Menon LLP"),
                           doc(name="Firm Rollout - Mehra & Associates"),
                           doc(name="Enterprise Legal Partner - Meridian Housing Finance",
                               growth={"due": True, "note": "open compliance gaps from 40 to 13.6), then ask"}))
    await db.projects.insert_many([zen, rm, mehra, mer])
    for p in (zen, rm):
        short = p["name"].split(" - ")[1]
        await db.messages.insert_one(doc(project_id=p["_id"], idempotency_key=f"n{short}", actor="agent:client_growth", direction="out",
                                         subject=f"The next level for {short}: Enterprise Legal Partner"))
        await db.client_files.insert_one(doc(project_id=p["_id"], title="Next level: Enterprise Legal Partner", status="viewed", token=new_id()))
        await db.activity.insert_one(doc(project_id=p["_id"], text="Client Growth Manager: Next-level proposal sent: Level 3"))
        await db.agent_runs.insert_one(doc(project_id=p["_id"], agent="client_growth", summary="Next-level proposal drafted"))
    await db.messages.insert_one(doc(project_id=zen["_id"], idempotency_key="u", actor="agent:reporting", direction="out", subject="Weekly update"))
    await db.client_files.insert_one(doc(project_id=zen["_id"], title="Proposal: three ways to work together", status="completed", token=new_id()))
    await db.invoices.insert_one(doc(project_id=mehra["_id"], title="Firm Support retainer - December",
                                     lines=[{"description": "Firm Support retainer - December"}]))
    return db, ws, zen, rm, mehra, mer


async def test_dry_run_writes_nothing_and_apply_fixes_each_item_once():
    db, ws, zen, rm, mehra, mer = await seed()
    dry = Partly(db, ws, apply=False)
    await dry.run()
    assert dry.counts and await db.messages.count_documents({"deleted_at": None}) == 3

    await Partly(db, ws, apply=True).run()
    gone = lambda coll, pid: db[coll].count_documents({"project_id": pid, "deleted_at": {"$ne": None}})   # noqa: E731
    for coll in ("messages", "client_files", "activity", "agent_runs"):
        assert await gone(coll, zen["_id"]) == 1          # Zenith's next-level email, proposal, line and run: taken away
        assert await gone(coll, rm["_id"]) == 0           # Rao & Menon keeps its own
    assert (await db.messages.find_one({"idempotency_key": "u"}))["deleted_at"] is None
    assert (await db.client_files.find_one({"title": "Proposal: three ways to work together"}))["deleted_at"] is None
    assert (await db.projects.find_one({"_id": mer["_id"]}))["growth"]["note"] == "open compliance gaps from 40 to 14), then ask"
    inv = await db.invoices.find_one({})
    assert inv["title"] == "Firm Rollout support retainer - December" and inv["lines"][0]["description"].startswith("Firm Rollout support")

    again = Partly(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
