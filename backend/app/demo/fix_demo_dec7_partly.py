"""Third data fix for Chirag's (Grayscope) practice before the demo on Monday 7 December 2026 (after fix_demo_dec7 and its follow-up).

    python -m app.demo.fix_demo_dec7_partly --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_partly --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent, nothing is approved, no employee runs. Running it again finds nothing left to change.
Nothing is deleted for good: what is taken away is soft-deleted (deleted_at set), so it can be brought back.

What it fixes (numbers are the items in the fix list):
 39  seven Firm Rollout clients far from their target (casebooks at 7% to 58%) were sent "The next level for ...: Enterprise
     Legal Partner" with a proposal. Their email, the "Next level" proposal, its activity lines and the employee's entries are
     taken away. Rao & Menon (90%) and Mehra & Associates (81%) keep theirs.
 40  "Open compliance gaps" are whole numbers in notes too ("open compliance gaps from 40 to 13.6" in the growth note)
 19  Mehra & Associates' ₹50,000 monthly invoice says what it is: "Firm Rollout support retainer", not "Firm Support retainer"
"""
import argparse
import asyncio
import re

from app.core.util import now
from app.demo.fix_demo_dec7 import walk

TOO_EARLY = ["Kapadia Desai Partners", "Spice Route Exports", "Zenith Microfinance", "Bansal Gupta & Co",
             "Northstar Insurance Brokers", "Hegde & Shenoy", "Tiwari Law Associates"]
NEXT_FILE = "Next level: Enterprise Legal Partner"
NEXT_WORDS = re.compile(r"Next-level proposal|Next level due|next level for", re.I)
GAPS = re.compile(r"(compliance gaps(?::|\s+from\s+\d+\s+to|\s+at)?\s*)(\d+\.\d+)", re.I)
TEXT_SKIP = {"audit_log"}


def whole_gaps(s):
    if "ompliance gaps" not in s:
        return s
    while True:
        n = GAPS.sub(lambda m: m.group(1) + str(int(float(m.group(2)) + 0.5)), s, count=1)
        if n == s:
            return s
        s = n


class Partly:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def hide(self, coll, flt, what):
        flt = dict(flt, workspace_id=self.wid, deleted_at=None)
        n = await self.db[coll].count_documents(flt)
        if n:
            self.note(what, n)
            if self.apply:
                await self.db[coll].update_many(flt, {"$set": {"deleted_at": now()}})

    async def text_pass(self, collections, fn, what, flt=None):
        for coll in collections:
            async for d in self.db[coll].find(dict(flt or {}, workspace_id=self.wid)):
                ch = {}
                for k, v in d.items():
                    if k in ("_id", "workspace_id", "created_at", "updated_at"):
                        continue
                    nv, c = walk(v, fn)
                    if c:
                        ch[k] = nv
                if ch:
                    self.note(f"{what} ({coll})")
                    if self.apply:
                        await self.db[coll].update_one({"_id": d["_id"]}, {"$set": dict(ch, updated_at=now())})

    async def run(self):
        from app.db import TENANT_COLLECTIONS
        db, wid = self.db, self.wid

        # 39: the next level was raised too early for these seven
        for name in TOO_EARLY:
            p = await db.projects.find_one({"workspace_id": wid, "name": f"Firm Rollout - {name}"})
            if not p:
                continue
            pid = p["_id"]
            await self.hide("messages", {"project_id": pid, "actor": "agent:client_growth", "subject": {"$regex": "^The next level for"}},
                            "next-level email taken away")
            await self.hide("client_files", {"project_id": pid, "title": NEXT_FILE}, "next-level proposal taken away")
            await self.hide("activity", {"project_id": pid, "text": {"$regex": NEXT_WORDS.pattern, "$options": "i"}},
                            "next-level activity line taken away")
            await self.hide("agent_runs", {"project_id": pid, "agent": "client_growth"}, "Client Growth Manager entry taken away")

        # 40: gaps are a count, in every note and text
        await self.text_pass([c for c in TENANT_COLLECTIONS if c not in TEXT_SKIP], whole_gaps, "whole-number gaps")

        # 19: the Mehra invoice says what it is for
        m = await db.projects.find_one({"workspace_id": wid, "name": "Firm Rollout - Mehra & Associates"})
        if m:
            await self.text_pass(["invoices", "ledger", "payments", "messages"],
                                 lambda s: s.replace("Firm Support retainer", "Firm Rollout support retainer"),
                                 "Mehra invoice labelled", {"project_id": m["_id"]})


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
    f = Partly(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
