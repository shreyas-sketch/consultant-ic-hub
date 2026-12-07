"""Fifth demo data fix for Chirag's (Grayscope) practice on Monday 7 December 2026: his book, and the book notes already gone out.

    python -m app.demo.fix_demo_dec7_book --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_book --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent, nothing is approved, no employee runs. Running it again finds nothing left to change.

What it sets (item 26 in the fix list):
 - the book, when none is saved: "Check Every Citation", with its line (the PDF itself is uploaded on the Book page)
 - everyone in the pipeline (open, not yet booked) goes on the book target list, with why they're on it
 - each of them has this month's book note on record as sent on Tue 1 Dec 2026: most have opened the book and a few replied
   (their reply is the enquiry already in the pipeline). These are records only; no email is sent.

The pipeline contacts have no email address. Each gets one at a ".example" domain, which is reserved and can never be
delivered to, so no real person can ever be written to from this demo list.
"""
import argparse
import asyncio
import re
from datetime import datetime, timedelta

from app.core.util import IST, month_key, new_id, now, token

TITLE = "Check Every Citation"
BLURB = ("A short, practical guide for advocates and in-house teams on using AI for research and drafting, "
         "and checking every authority before it reaches the Bench")
SENT = datetime(2026, 12, 1, 10, 30, tzinfo=IST)
OPENED_EVERY, REPLIED_EVERY = 3, 5     # of every 3 notes, 2 were opened; of every 5, 1 replied (and was opened)


def demo_email(name, company):
    local = ".".join(re.sub(r"[^a-z]", "", w) for w in (name or "").lower().split()) or "hello"
    domain = re.sub(r"[^a-z0-9]", "", (company or "").lower()) or "client"
    return f"{local}@{domain}.example"


class Book:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def run(self):
        from app.domain.authority.book import book_of, note_for
        db, wid = self.db, self.wid
        ws = await db.workspaces.find_one({"_id": wid}) or self.ws

        book = dict(book_of(ws))
        if not book.get("title"):
            book.update(title=TITLE, blurb=book.get("blurb") or BLURB)
            self.note(f"book saved: {TITLE}")
            if self.apply:
                await db.workspaces.update_one({"_id": wid}, {"$set": {"book": book, "updated_at": now()}})

        mk = month_key(SENT)
        flt = {"workspace_id": wid, "deleted_at": None, "booked": {"$ne": True}, "archived": {"$ne": True}}
        i = 0
        async for p in db.projects.find(flt, sort=[("created_at", 1)]):
            cid = (p.get("contact_ids") or [None])[0]
            c = cid and await db.contacts.find_one({"_id": cid, "workspace_id": wid, "deleted_at": None})
            if not c or c.get("opt_out"):
                continue
            i += 1
            ch = {}
            if not c.get("email"):
                ch["email"] = demo_email(c.get("name"), c.get("company"))
            if not c.get("is_target"):
                ch["is_target"] = True
                ch["target_why"] = c.get("target_why") or f"In the pipeline: {p['name']}"
            if ch:
                self.note("pipeline contact put on the book target list")
                if self.apply:
                    await db.contacts.update_one({"_id": c["_id"]}, {"$set": dict(ch, updated_at=now())})
            c = dict(c, **ch)

            if await db.outreach.find_one({"workspace_id": wid, "contact_id": c["_id"], "month": mk}):
                continue
            replied = i % REPLIED_EVERY == 0
            opened = replied or i % OPENED_EVERY != 0
            sent_at = SENT + timedelta(minutes=2 * i)
            subject, body = note_for(ws, book, c)
            doc = {"_id": new_id(), "workspace_id": wid, "contact_id": c["_id"], "name": c["name"], "email": c["email"],
                   "company": c.get("company"), "month": mk, "key": f"{wid}:{c['_id']}:{mk}",
                   "status": "replied" if replied else "opened" if opened else "sent",
                   "subject": subject, "body": body, "token": token(18), "drafted_by": "agent:book_pr",
                   "sent_at": sent_at, "opened_at": sent_at + timedelta(hours=5 + i) if opened else None,
                   "replied_at": sent_at + timedelta(days=1, hours=i % 6) if replied else None,
                   "lead_project_id": p["_id"] if replied else None,
                   "created_at": SENT - timedelta(hours=2), "updated_at": now(), "deleted_at": None}
            self.note(f"book note on record ({doc['status']})")
            if self.apply:
                await db.outreach.insert_one(doc)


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
    f = Book(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
