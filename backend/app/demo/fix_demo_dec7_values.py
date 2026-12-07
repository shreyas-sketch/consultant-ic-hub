"""Ninth demo data fix for Chirag's (Grayscope) practice, 7 December 2026: the pipeline's values agree with the money.

    python -m app.demo.fix_demo_dec7_values --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_values --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent. Running it again finds nothing left to change.

Part 7 (fix_demo_dec7_received) added a paid ₹3,50,000 "custom compliance playbooks" invoice for each Enterprise Legal
Partner client and raised each project's value by the same, so the pipeline showed them at "₹21.5 L a year" when the level
is ₹18 L a year (₹1,50,000 a month) and the playbooks were one-off work. This puts each value back to ₹18,00,000.

Meridian Housing Finance had already paid ₹15,00,000 of its ₹18,00,000, so with ₹3,50,000 of playbooks it would have
paid more than its value. Its playbooks invoice becomes ₹3,00,000 and Vertex Securities' (which had paid ₹10,50,000)
₹4,00,000: invoice, payment and ledger together. Received this financial year stays ₹1,12,00,000, and no client has
paid more than its value. It writes only when the figures are exactly as part 7 left them.
"""
import argparse
import asyncio

from app.core.util import inr, now
from app.demo.fix_demo_dec7_received import ELP, FEE_PAISE, PLAN, TO_PAISE, received_this_fy

LEVEL_VALUE = 18_00_000_00
MOVE = 50_000_00
FROM_CLIENT, TO_CLIENT = "Meridian Housing Finance", "Vertex Securities"


class Values:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def playbooks(self, project_id):
        return await self.db.invoices.find_one({"workspace_id": self.wid, "project_id": project_id, "deleted_at": None,
                                                "title": {"$regex": "^Custom compliance playbooks"}})

    async def reprice(self, inv, amount, ws):
        """One paid, single-payment invoice to a new amount: its line, totals and schedule, its payment and its ledger entry."""
        from app.domain.billing import money as M
        inv = dict(inv)
        inv["lines"] = [dict(inv["lines"][0], price_paise=amount)] + inv["lines"][1:]
        M.compute(inv, ws)
        s = inv["schedule"][0]
        if s["amount_paise"] != amount:
            raise SystemExit(f"The invoice would ask for {inr(s['amount_paise'])}, not {inr(amount)}: nothing was written.")
        s.update({"status": "paid", "paid_paise": amount})
        pay_id = f"{inv['_id']}:{s['id']}"
        if self.apply:
            await self.db.invoices.update_one({"_id": inv["_id"]}, {"$set": {"lines": inv["lines"], "totals": inv["totals"],
                                                                            "schedule": inv["schedule"], "updated_at": now()},
                                                                   "$inc": {"rev": 1}})
            await self.db.payments.update_one({"_id": pay_id}, {"$set": {"amount_paise": amount}})
            await self.db.ledger.update_one({"workspace_id": self.wid, "key": f"pay:{pay_id}"}, {"$set": {"amount_paise": amount}})

    async def run(self):
        db, wid = self.db, self.wid
        ws = await db.workspaces.find_one({"_id": wid}) or self.ws
        projects = {}
        for client, *_ in PLAN:
            p = await db.projects.find_one({"workspace_id": wid, "name": ELP + client, "deleted_at": None})
            inv = p and await self.playbooks(p["_id"])
            if not inv:
                raise SystemExit(f"“{ELP + client}” has no playbooks invoice: run fix_demo_dec7_received first.")
            projects[client] = (p, inv)

        # 1. The level's value, not the level plus the one-off work.
        for client, (p, _) in projects.items():
            if p.get("value_paise") == LEVEL_VALUE + FEE_PAISE:
                self.note("project value back to ₹18,00,000 (the level's yearly fee)")
                if self.apply:
                    await db.projects.update_one({"_id": p["_id"]}, {"$set": {"value_paise": LEVEL_VALUE, "updated_at": now()}})

        # 2. Meridian's playbooks to ₹3,00,000 and Vertex's to ₹4,00,000, so Meridian has not paid more than its value.
        (_, src), (_, dst) = projects[FROM_CLIENT], projects[TO_CLIENT]
        a, b = src["schedule"][0]["amount_paise"], dst["schedule"][0]["amount_paise"]
        if (a, b) == (FEE_PAISE - MOVE, FEE_PAISE + MOVE):
            return
        if (a, b) != (FEE_PAISE, FEE_PAISE):
            raise SystemExit(f"The playbooks invoices are {inr(a)} and {inr(b)}, not {inr(FEE_PAISE)} each: nothing was moved.")
        before = await received_this_fy(db, wid)
        if before != TO_PAISE:
            raise SystemExit(f"Received this financial year is {inr(before)}, not {inr(TO_PAISE)}: nothing was moved.")
        self.note(f"{FROM_CLIENT} playbooks {inr(FEE_PAISE)} → {inr(FEE_PAISE - MOVE)}")
        self.note(f"{TO_CLIENT} playbooks {inr(FEE_PAISE)} → {inr(FEE_PAISE + MOVE)}")
        await self.reprice(src, FEE_PAISE - MOVE, ws)
        await self.reprice(dst, FEE_PAISE + MOVE, ws)
        if self.apply and await received_this_fy(db, wid) != TO_PAISE:
            raise SystemExit("Received this financial year moved: look at the ledger.")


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
    f = Values(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print(f"  Received this financial year: {inr(await received_this_fy(db, ws['_id']))}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
