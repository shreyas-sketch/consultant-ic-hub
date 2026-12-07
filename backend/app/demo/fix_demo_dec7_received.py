"""Seventh demo data fix for Chirag's (Grayscope) practice on Monday 7 December 2026: "Received this financial year" reads
₹1,12,00,000 (₹1.12 Cr), not ₹94,50,000.

    python -m app.demo.fix_demo_dec7_received --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_received --confirm <practice address> --apply    # writes the changes

The figure is not stored: it is every payment in the ledger since 1 April. So the ₹17,50,000 between the two is added as
real, paid work, through the same invoice and payment code the app uses (app.demo.load does the same), so the dashboard,
Payments, Reports, the forecast and each client's page all agree:

  each of the five Enterprise Legal Partner clients bought a one-off build of custom compliance playbooks (₹3,50,000),
  invoiced and paid in full on a date inside their time as a client, between May and September 2026.

No client, project or level is added, so client counts, the journey and "on track" do not move. Each project's value goes up
by what it paid, so no client has paid more than its value. While it writes, events are stored as already handled
(LOADING_HISTORY), so no automation, message or alert runs for these payments: nothing is sent to anyone.

It writes only when the year's received figure is exactly ₹94,50,000 (what it was on 7 Dec) and refuses otherwise, and it
skips any invoice it already made. Running it again finds nothing left to change.
"""
import argparse
import asyncio
from datetime import datetime, timedelta

from app.core.util import IST, inr

FROM_PAISE, TO_PAISE = 9_450_000_00, 11_200_000_00
FEE_PAISE = 3_50_000_00
ELP = "Enterprise Legal Partner - "
# (client, the playbooks, invoice sent, paid): each date inside the client's time at Enterprise Legal Partner.
PLAN = [
    ("Vertex Securities", "SEBI circulars for a broking house", "2026-05-11", "2026-05-20"),
    ("Meridian Housing Finance", "NHB and RBI directions for housing finance", "2026-06-08", "2026-06-18"),
    ("Apex Agri Credit", "RBI rules for agri and MSME lending", "2026-07-13", "2026-07-22"),
    ("Vantage Capital Legal", "SEBI and MCA filings for a fund house", "2026-08-10", "2026-08-19"),
    ("Silverline Payments", "RBI payment aggregator directions", "2026-09-14", "2026-09-23"),
]
assert len(PLAN) * FEE_PAISE == TO_PAISE - FROM_PAISE


def title_for(what):
    return f"Custom compliance playbooks: {what}"


def day(s, hour):
    return datetime.fromisoformat(s).replace(hour=hour, tzinfo=IST)


async def received_this_fy(db, wid):
    from app.core.util import now
    t = now().astimezone(IST)
    fy_start = datetime(t.year if t.month >= 4 else t.year - 1, 4, 1, tzinfo=IST)
    total = 0
    async for r in db.ledger.find({"workspace_id": wid, "deleted_at": None, "type": {"$in": ["payment", "refund"]},
                                   "created_at": {"$gte": fy_start}}):
        total += r["amount_paise"] if r["type"] == "payment" else -r["amount_paise"]
    return total


class Received:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}
        self.before = self.after = None

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def run(self):
        from app.core import events, util
        from app.core.context import Ctx
        from app.domain.billing import money as M
        db, wid = self.db, self.wid
        self.before = await received_this_fy(db, wid)
        todo = []
        for client, what, sent, paid in PLAN:
            p = await db.projects.find_one({"workspace_id": wid, "name": ELP + client, "deleted_at": None})
            if not p:
                raise SystemExit(f"No project “{ELP + client}” in this practice.")
            if await db.invoices.find_one({"workspace_id": wid, "project_id": p["_id"], "title": title_for(what), "deleted_at": None}):
                continue
            todo.append((p, what, sent, paid))
        if not todo:
            self.after = self.before
            return
        if self.before != FROM_PAISE:
            raise SystemExit(f"Received this financial year is {inr(self.before)}, not {inr(FROM_PAISE)}: "
                             "it has changed since 7 Dec, so nothing was written. Look again before adding anything.")
        ws = await db.workspaces.find_one({"_id": wid})
        for p, what, sent, paid in todo:
            # The invoice as the app makes it, checked before anything is written: its one payment must be exactly the fee.
            probe = {"lines": [{"name": title_for(what), "qty": 1, "price_paise": FEE_PAISE}], "discount": None, "service_charge": None,
                     "promo": None, "gst": {"enabled": bool((ws.get("invoice") or {}).get("gst_enabled")),
                                            "rate_bp": (ws.get("invoice") or {}).get("tax_rate_bp", 1800), "mode": "intra"},
                     "schedule": [{"id": "p1", "label": "Full payment", "pct": 100, "due": {"type": "date", "date": day(paid, 10)}}],
                     "tds_expected": False}
            M.compute(probe, ws)
            if probe["schedule"][0]["amount_paise"] != FEE_PAISE:
                raise SystemExit(f"An invoice of {inr(FEE_PAISE)} would ask for {inr(probe['schedule'][0]['amount_paise'])} "
                                 "(tax or charges are on), so nothing was written.")
            self.note(f"paid invoice added ({inr(FEE_PAISE)} each)")
        if not self.apply:
            self.after = self.before + len(todo) * FEE_PAISE
            return

        ctx = Ctx(ws_id=wid, user_id=ws.get("owner_id"), role="owner")
        events.LOADING_HISTORY = True
        try:
            for p, what, sent, paid in todo:
                util.reset_clock()
                util.advance_clock(seconds=(day(sent, 11) - util.now()).total_seconds())
                sched = [{"id": "p1", "label": "Full payment", "pct": 100, "due": {"type": "date", "date": day(paid, 10)}}]
                inv = await M.new_invoice(ctx, p, [{"name": title_for(what), "qty": 1, "price_paise": FEE_PAISE}], sched, title_for(what))
                await M.assign_number(ctx, inv)
                inv.update({"status": "sent", "sent_at": util.now()})
                await M.save_invoice(ctx, inv)
                util.reset_clock()
                util.advance_clock(seconds=(day(paid, 15) - util.now()).total_seconds())
                await M.confirm_payment(ctx, await ctx.data.invoices.get(inv["_id"]), "p1", method="bank")
                util.reset_clock()
                await db.projects.update_one({"_id": p["_id"]}, {"$inc": {"value_paise": FEE_PAISE}, "$set": {"updated_at": util.now()}})
        finally:
            events.LOADING_HISTORY = False
            util.reset_clock()
        self.after = await received_this_fy(db, wid)
        if self.after != TO_PAISE:
            raise SystemExit(f"Received this financial year is now {inr(self.after)}, not {inr(TO_PAISE)}. Look at the ledger.")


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
    f = Received(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print(f"  Received this financial year: {inr(f.before)} → {inr(f.after)}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
