"""Follow-up to app.demo.fix_demo_dec7: what was still wrong in Chirag's (Grayscope) practice on the evening of 6 December 2026.

    python -m app.demo.fix_demo_dec7_followup --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_followup --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent, nothing is approved, no employee runs. Running it again finds nothing left to change.

What it fixes:
 40b  "Open compliance gaps" are whole numbers in the figures listed under each weekly update too (the first fix changed the
      update's sentence, "Open compliance gaps: 32", but the figure beside it still read "31.9": it is stored apart from the name)
 27b  one content draft this week (week of 7 Dec) and one in each of the next two. The first fix skipped these moves because
      the weeks were still taken by the posts of 4 Dec; the LinkedIn import has since filed those posts under the week they went out
 49b  Naveen (Apex Agri Credit) asks for the circulars "before Thursday's review": the review moved from Monday to Thursday 10 Dec

(The morning brief that still said "Due 7 Dec" was rebuilt from the app on 6 Dec by running the Chief of Staff; it needs no fix here.)
"""
import argparse
import asyncio
import re
from datetime import date

from app.core.util import now

GAPS = re.compile(r"compliance gaps", re.I)
DRAFT_MOVES = [("2026-W52", "2026-W50"), ("2026-W53", "2026-W51"), ("2027-W01", "2026-W52")]   # in this order: each frees the next
APEX = "Enterprise Legal Partner - Apex Agri Credit"
OLD_DAY, NEW_DAY = "before Monday's review", "before Thursday's review"


def whole(label):
    """'31.9' -> '32'; anything that is not a plain decimal is left as it is."""
    s = str(label).strip()
    return str(int(float(s) + 0.5)) if re.fullmatch(r"\d+\.\d+", s) else label


def monday(wk):
    return date.fromisocalendar(int(wk[:4]), int(wk[6:]), 1)


class Followup:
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
        db, wid = self.db, self.wid

        # 40b: the figures under each update
        async for u in db.updates.find({"workspace_id": wid, "measures.name": {"$regex": "compliance gaps", "$options": "i"}}):
            ms = [dict(m, latest=whole(m.get("latest"))) if GAPS.search(m.get("name") or "") else m for m in u.get("measures") or []]
            if ms != u.get("measures"):
                await self.set("updates", u["_id"], {"measures": ms}, "whole-number gaps (figures under updates)")

        # 27b: drafts move up so one sits in each of the weeks of 7, 14 and 21 Dec. A week may hold posts; it takes a
        # draft only if it has none, and only if the week's own key is free.
        for frm, to in DRAFT_MOVES:
            d = await db.content_pieces.find_one({"workspace_id": wid, "week": frm, "status": {"$nin": ["posted", "skipped"]}})
            if not d:
                continue
            if await db.content_pieces.find_one({"workspace_id": wid, "week": to, "status": {"$nin": ["posted", "skipped"]}}):
                continue
            if await db.content_pieces.find_one({"workspace_id": wid, "key": f"{wid}:{to}"}):
                print(f"  content: {frm} stays, the key for {to} is taken")
                continue
            shift = monday(to) - monday(frm)
            pf = d.get("planned_for")
            if isinstance(pf, str):
                pf = (date.fromisoformat(pf[:10]) + shift).isoformat()
            elif pf is not None:
                pf = pf + shift
            await self.set("content_pieces", d["_id"], {"week": to, "key": f"{wid}:{to}", "planned_for": pf}, f"content draft moved {frm} -> {to}")
            print(f"  content: “{(d.get('title') or '')[:50]}” {frm} -> {to}")

        # 49b: the client's message names the day the review is now on
        apex = await db.projects.find_one({"workspace_id": wid, "name": APEX})
        if apex:
            async for m in db.messages.find({"workspace_id": wid, "project_id": apex["_id"],
                                             "$or": [{"body_text": {"$regex": OLD_DAY}}, {"body_html": {"$regex": OLD_DAY}}]}):
                ch = {k: m[k].replace(OLD_DAY, NEW_DAY) for k in ("body_text", "body_html") if isinstance(m.get(k), str) and OLD_DAY in m[k]}
                await self.set("messages", m["_id"], ch, "Apex message says Thursday's review")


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
    f = Followup(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
