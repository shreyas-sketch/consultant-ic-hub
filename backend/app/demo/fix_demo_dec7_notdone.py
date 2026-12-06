"""Fourth data fix for Chirag's (Grayscope) practice on Monday 7 December 2026, the day of the 8 pm demo.

    python -m app.demo.fix_demo_dec7_notdone --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_notdone --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent, nothing is approved, no employee runs. Running it again finds nothing left to change.

What it sets or fixes:
 24  a monthly enquiry target of 5 (Settings › Office), so outcome 5 has a target to be measured against
 34  the Mumbai General Counsel Summit is organised by Achromic Point (it said "added by you")
 50  Meridian Housing Finance's monthly review moves from Mon 7 Dec 3:30 pm (past by the demo) to Thu 10 Dec 2:30 pm,
     the first free slot that day (3:30 pm would run into the 4 pm kickoff); "the review on 7 Dec" reads "10 Dec"
"""
import argparse
import asyncio
from datetime import datetime, timedelta

from app.core.util import IST, now
from app.demo.fix_demo_dec7 import walk

TARGET = 5
SUMMIT, ORGANISER = "Mumbai General Counsel Summit", "Achromic Point"
MERIDIAN = "Enterprise Legal Partner - Meridian Housing Finance"
REVIEW_FROM, REVIEW_TO = datetime(2026, 12, 7, 15, 30, tzinfo=IST), datetime(2026, 12, 10, 14, 30, tzinfo=IST)
TEXT_SKIP = {"audit_log"}


def review_day(s):
    return s.replace("the review on 7 Dec", "the review on 10 Dec").replace("review on Monday 7 Dec", "review on Thursday 10 Dec")


class NotDone:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def set(self, coll, _id, changes, what):
        self.note(what)
        if self.apply:
            await self.db[coll].update_one({"_id": _id, "workspace_id": self.wid}, {"$set": dict(changes, updated_at=now())})

    async def run(self):
        from app.db import TENANT_COLLECTIONS
        db, wid = self.db, self.wid

        # 24: the monthly enquiry target
        cur = await db.workspaces.find_one({"_id": wid}) or {}
        if not int(((cur.get("settings") or {}).get("enquiry_target_month") or 0)):
            self.note(f"monthly enquiry target set to {TARGET}")
            if self.apply:
                await db.workspaces.update_one({"_id": wid}, {"$set": {"settings.enquiry_target_month": TARGET, "updated_at": now()}})

        # 34: the organiser
        async for o in db.opportunities.find({"workspace_id": wid, "name": SUMMIT, "deleted_at": None}):
            if not (o.get("organiser") or "").strip():
                await self.set("opportunities", o["_id"], {"organiser": ORGANISER}, f"{SUMMIT} organiser set")

        # 50: Meridian's review is not in the past at 8 pm
        p = await db.projects.find_one({"workspace_id": wid, "name": MERIDIAN})
        if not p:
            return
        async for s in db.sessions.find({"workspace_id": wid, "project_id": p["_id"], "status": "booked",
                                         "start": {"$gte": REVIEW_FROM - timedelta(minutes=1), "$lt": REVIEW_FROM + timedelta(minutes=1)}}):
            length = (s["end"] - s["start"]) if s.get("end") else timedelta(minutes=45)
            await self.set("sessions", s["_id"], {"start": REVIEW_TO, "end": REVIEW_TO + length}, "Meridian review moved to Thu 10 Dec 2:30 pm")
        for coll in [c for c in TENANT_COLLECTIONS if c not in TEXT_SKIP]:
            flt = {"workspace_id": wid}
            flt["_id" if coll == "projects" else "project_id"] = p["_id"]
            async for d in db[coll].find(flt):
                ch = {}
                for k, v in d.items():
                    if k in ("_id", "workspace_id", "created_at", "updated_at"):
                        continue
                    nv, c = walk(v, review_day)
                    if c:
                        ch[k] = nv
                if ch:
                    await self.set(coll, d["_id"], ch, f"Meridian text says 10 Dec ({coll})")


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
    f = NotDone(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
