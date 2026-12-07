"""Sixth demo data fix for Chirag's (Grayscope) practice on Monday 7 December 2026: the Book and PR Manager's own record
of the December book batch (part 5, fix_demo_dec7_book, put the notes on record but not the employee's work).

    python -m app.demo.fix_demo_dec7_book_runs --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_book_runs --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent, nothing is approved, no employee runs. Running it again finds nothing left to change.

What it adds: two entries in the Book and PR Manager's work on Tue 1 Dec 2026, so Employees shows "2 runs" and not "0 runs":
 - 10:00 IST  wrote this month's book notes, one for each person on the list
 - 10:28 IST  sent the batch after your OK (the notes went at 10:30, as part 5 records them)
Like every loaded entry (app.demo.load), each is marked `loaded`, so it can always be told apart from a real run.
"""
import argparse
import asyncio
from datetime import datetime

from app.core.util import IST, month_key, new_id, now

DAY = datetime(2026, 12, 1, tzinfo=IST)
WROTE_AT, SENT_AT = DAY.replace(hour=10), DAY.replace(hour=10, minute=28)
DRAFT_COST_PAISE = 214      # what writing 19 short notes costs on the small model, in line with the other employees' runs


def summaries(n):
    s = "s" if n != 1 else ""
    return (f"Wrote {n} personal book note{s} for December, one for each person on your list. The batch waited for your OK.",
            f"Sent the December book batch to {n} {'people' if n != 1 else 'person'} after your OK.")


class BookRuns:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def run(self):
        from app.core.engines import employee_engine
        db, wid = self.db, self.wid
        n = await db.outreach.count_documents({"workspace_id": wid, "month": month_key(DAY), "deleted_at": None,
                                               "status": {"$in": ["sent", "opened", "replied"]}})
        if not n:
            return
        wrote, sent = summaries(n)
        for summary, at, cost, tool in ((wrote, WROTE_AT, DRAFT_COST_PAISE, "outreach.prepare_batch"),
                                        (sent, SENT_AT, 0, "outreach.send_batch")):
            if await db.agent_runs.find_one({"workspace_id": wid, "agent": "book_pr", "summary": summary, "deleted_at": None}):
                continue
            self.note("Book and PR Manager entry added")
            if self.apply:
                await db.agent_runs.insert_one({
                    "_id": new_id(), "workspace_id": wid, "agent": "book_pr", "engine": employee_engine("book_pr"),
                    "trigger": {"kind": "loaded"}, "loaded": True, "project_id": None, "instruction": "",
                    "tool_calls": [{"tool": tool, "input": {"month": month_key(DAY)}, "verdict": "allow", "result": ""}],
                    "summary": summary, "tokens_in": 0, "tokens_out": 0, "cost_paise": cost, "status": "done",
                    "autonomy": "draft", "approvals": [], "suggestions": [], "user_id": None, "model_size": None,
                    "created_at": at, "updated_at": now(), "deleted_at": None})


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--confirm", required=True, help="the practice's address (its slug), e.g. chirag-practice")
    ap.add_argument("--apply", action="store_true", help="write the changes (without it, only print them)")
    a = ap.parse_args()
    from app.db import get_db
    db = get_db()
    ws = await db.workspaces.find_one({"slug": a.confirm})
    if not ws:
        raise SystemExit(f"No practice at “{a.confirm}”.")
    print(f"{'Fixing' if a.apply else 'Dry run for'} “{ws['name']}” at “{ws['slug']}”…")
    f = BookRuns(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
