"""The sixth demo data fix (app.demo.fix_demo_dec7_book_runs): a dry run writes nothing, --apply adds the two entries once."""
from datetime import datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_book_runs import BookRuns


async def test_dry_run_writes_nothing_and_apply_adds_two_entries_once():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope"}
    await db.workspaces.insert_one(ws)
    sent = datetime(2026, 12, 1, 10, 30, tzinfo=IST)
    await db.outreach.insert_many([{"_id": new_id(), "workspace_id": wid, "month": "2026-12", "status": s, "sent_at": sent,
                                    "token": new_id(), "key": new_id(), "deleted_at": None}
                                   for s in ("sent", "opened", "replied")])

    dry = BookRuns(db, ws, apply=False)
    await dry.run()
    assert dry.counts and await db.agent_runs.count_documents({}) == 0

    await BookRuns(db, ws, apply=True).run()
    runs = [r async for r in db.agent_runs.find({"agent": "book_pr"}, sort=[("created_at", 1)])]
    assert len(runs) == 2 and all(r["loaded"] and r["status"] == "done" for r in runs)
    assert runs[0]["summary"].startswith("Wrote 3 personal book notes") and runs[1]["summary"].startswith("Sent the December book batch to 3 people")

    again = BookRuns(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
