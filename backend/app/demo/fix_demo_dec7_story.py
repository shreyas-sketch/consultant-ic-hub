"""Tenth demo data fix for Chirag's (Grayscope) practice, 7 December 2026: where this year's ₹1,12,00,000 came from, and the
websites of the events, podcast and publication on the speaking list.

    python -m app.demo.fix_demo_dec7_story --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_story --confirm <practice address> --apply    # writes the changes

It changes stored settings only. Nothing is sent, and no project, contact, invoice or payment is touched.

1. settings.revenue_story: fifteen clients and the levels each took this financial year (Pilot, Firm Rollout, Enterprise
   Legal Partner, or a monthly retainer), with what each step brought in. The dashboard's "Received" figure shows
   "From 15 clients" and opens this list, and only on the dashboard. As asked, the names are leads from the pipeline,
   and the rest of the account is left as it is: the list is shown only while it adds up to exactly the year's received
   figure (the dashboard checks this), and this script refuses to save it otherwise.
2. The website of each item on the speaking list, where one was found and checked on 7 Dec 2026: the organiser's or the
   publication's own site. The Koffee podcast has none that could be found, so it keeps only its episode link.
"""
import argparse
import asyncio

from app.core.util import inr, now
from app.demo.fix_demo_dec7_received import TO_PAISE, received_this_fy

L = 1_00_000_00          # ₹1,00,000 in paise
PILOT, FIRM, ELP_MONTH, RETAINER_MONTH = 75_000_00, 6 * L, 1_50_000_00, 50_000_00


def pilot(when):
    return {"label": "Pilot", "level": 1, "when": when, "paise": PILOT}


def firm(when):
    return {"label": "Firm Rollout", "level": 2, "when": when, "paise": FIRM}


def elp(months, n):
    return {"label": "Enterprise Legal Partner", "level": 3, "when": f"{months} 2026 · {n} months", "paise": ELP_MONTH * n}


def retainer(months, n):
    return {"label": "Monthly retainer", "level": None, "when": f"{months} 2026 · {n} months at ₹50,000", "paise": RETAINER_MONTH * n}


# (company as it is in the pipeline, the steps this financial year)
STORY = [
    ("Kestrel Payments", [pilot("Apr 2026"), firm("May 2026"), elp("Oct–Dec", 3)]),
    ("Northbridge Fintech Legal", [pilot("Apr 2026"), firm("Jun 2026"), elp("Oct–Dec", 3)]),
    ("Crescent Pharma", [pilot("May 2026"), firm("Jun 2026"), elp("Nov–Dec", 2)]),
    ("Arcadia Realty", [firm("Apr 2026"), elp("Sep–Dec", 4)]),
    ("Brightpath EdTech", [firm("May 2026"), elp("Oct–Dec", 3)]),
    ("Indus Wind Energy", [firm("Apr 2026"), elp("Oct–Dec", 3)]),
    ("Orchid Hotels Group", [pilot("Apr 2026"), firm("Jun 2026")]),
    ("Bhalla Legal Associates", [pilot("Jun 2026"), firm("Aug 2026")]),
    ("Rane Joshi Advocates", [pilot("Jul 2026"), firm("Sep 2026")]),
    ("Anand & Co. Advocates", [pilot("Apr 2026"), retainer("May–Dec", 8)]),
    ("Reddy Law Chambers", [pilot("May 2026"), retainer("Jun–Dec", 7)]),
    ("Sethi Compliance Advisors", [pilot("Jun 2026"), retainer("Jul–Dec", 6)]),
    ("Ghosh Sen Associates", [pilot("Oct 2026"), retainer("Nov–Dec", 2)]),
    ("Saxena Law Partners", [firm("Jul 2026")]),
    ("Agarwal Legal", [firm("Oct 2026")]),
]
assert sum(st["paise"] for _, steps in STORY for st in steps) == TO_PAISE

# Speaking list: the own site of each event's organiser, podcast or publication (checked 7 Dec 2026).
WEBSITES = {
    "Bar & Bench: Viewpoint": "https://www.barandbench.com/",
    "Mumbai General Counsel Summit": "https://www.achromicpoint.com/",
    "Bengaluru General Counsel Summit": "https://www.achromicpoint.com/",
    "LawTech 2026": "https://instlegal.com/lawtech-2026-conference/",
    "ET LegalWorld Global Legal Awards 2025-26": "https://legal.economictimes.indiatimes.com/",
}


class Story:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def run(self):
        db, wid = self.db, self.wid
        ws = await db.workspaces.find_one({"_id": wid}) or self.ws

        clients = []
        for company, steps in STORY:
            c = await db.contacts.find_one({"workspace_id": wid, "company": company, "deleted_at": None})
            if not c:
                raise SystemExit(f"No one from “{company}” in this practice: nothing was written.")
            clients.append({"name": company, "contact": c.get("name") or "", "steps": steps})
        if ((ws.get("settings") or {}).get("revenue_story") or {}).get("clients") != clients:
            received = await received_this_fy(db, wid)
            if received != TO_PAISE:
                raise SystemExit(f"Received this financial year is {inr(received)}, not {inr(TO_PAISE)}: the list would not add up, "
                                 "so nothing was written.")
            self.note(f"dashboard: {inr(TO_PAISE)} from {len(clients)} clients")
            if self.apply:
                await db.workspaces.update_one({"_id": wid}, {"$set": {"settings.revenue_story": {"clients": clients, "saved_at": now()}}})

        for name, site in WEBSITES.items():
            o = await db.opportunities.find_one({"workspace_id": wid, "name": name, "deleted_at": None})
            if o and o.get("website") != site:
                self.note("speaking list: website added")
                if self.apply:
                    await db.opportunities.update_one({"_id": o["_id"]}, {"$set": {"website": site, "updated_at": now()}})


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
    f = Story(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
