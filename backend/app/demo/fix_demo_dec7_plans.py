"""Eighth demo data fix for Chirag's (Grayscope) practice on Monday 7 December 2026: engagement plans that describe the work.

    python -m app.demo.fix_demo_dec7_plans --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_plans --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent, nothing is approved, no employee runs. Running it again finds nothing left to change.

Every plan on the Plan tab was the general template (Diagnose, Design, Implement, Review, "Kickoff call and access to
numbers", "Options and priorities agreed"), with every milestone on its phase's last day, no line saying what the client
bought, and "Drawn from: Note, 5 Dec 2026" on plans agreed in February or July. Each plan now has:
 - phases and milestones for what Grayscope delivers at the client's level (Pilot, Firm Rollout, Enterprise Legal Partner),
   each milestone on its own day inside the plan's own start and end dates (which do not change)
 - milestones up to today ticked, later ones not
 - the scope: the level and what it includes, from Settings › Levels
 - for Enterprise Legal Partner clients, "Custom compliance playbooks built" on the day that work was paid for
 - approved plans lose the "Drawn from" line that dated them after they were agreed; drafts keep their sources
Status (approved or draft), who can see it, and the measures of success are unchanged. Projects with no plan get none.
"""
import argparse
import asyncio
from datetime import date as Date
from datetime import timedelta

from app.core.util import IST, now

MARK = "grayscope-dec7"
PLAYBOOKS = "Custom compliance playbooks built"
# level: [(phase, starts at, ends at, [(milestone, falls at)])], as fractions of the plan from its start to its end.
TEMPLATES = {
    1: [("Set up", 0.0, 0.15, [("Kickoff and Grayscope workspace for up to 5 lawyers", 0.0), ("Onboarding session held", 0.1)]),
        ("Live matters", 0.15, 0.8, [("First matters researched and drafted in Grayscope", 0.3), ("Citation check in use on filings", 0.6)]),
        ("Review", 0.8, 1.0, [("Pilot results reviewed with the partners", 1.0)])],
    2: [("Set up", 0.0, 0.1, [("Kickoff and access for up to 25 lawyers", 0.0), ("Templates and precedents loaded", 0.08)]),
        ("Casebooks", 0.1, 0.4, [("Team training done", 0.2), ("Casebooks in use on live matters", 0.4)]),
        ("Contract review", 0.4, 0.75, [("Mid-point review", 0.5), ("Contract review and redlining in daily use", 0.65)]),
        ("Knowledge base", 0.75, 1.0, [("Firm knowledge base live", 0.85), ("Year-end results and renewal", 1.0)])],
    3: [("Onboarding", 0.0, 0.1, [("Kickoff and access to policies and contracts", 0.0), ("Policies and contracts loaded", 0.08)]),
        ("Bulletin", 0.1, 0.35, [("Grayscope Bulletin checking RBI, SEBI and MCA circulars", 0.2), (PLAYBOOKS, 0.3)]),
        ("Run", 0.35, 0.9, [("Half-year review", 0.5), ("Third-quarter review", 0.75)]),
        ("Year-end", 0.9, 1.0, [("Year-end results and renewal", 1.0)])],
}


def day_of(v):
    if not v:
        return None
    if hasattr(v, "astimezone"):
        return v.astimezone(IST).date()
    return Date.fromisoformat(str(v)[:10])


def build(level, start, end, today, playbooks_day=None, levels=None):
    """The plan's phases for this level, between its own start and end."""
    span = (end - start).days
    at = lambda f: start + timedelta(days=int(span * f))   # noqa: E731
    phases = [{"name": n, "start": at(a), "end": at(b), "milestones": [{"title": t, "due": at(f)} for t, f in ms]}
              for n, a, b, ms in TEMPLATES[level]]
    if playbooks_day and start <= playbooks_day <= end:
        # The playbooks were built when they were paid for: that day, in whichever phase it falls.
        m = next(m for ph in phases for m in ph["milestones"] if m["title"] == PLAYBOOKS)
        for ph in phases:
            ph["milestones"] = [x for x in ph["milestones"] if x is not m]
        m["due"] = playbooks_day
        home = next((ph for ph in phases if ph["start"] <= playbooks_day <= ph["end"]), phases[-1])
        home["milestones"].append(m)
    for ph in phases:
        ph["milestones"].sort(key=lambda m: m["due"])
        ph["start"], ph["end"] = ph["start"].isoformat(), ph["end"].isoformat()
        for m in ph["milestones"]:
            m["done"] = m["due"] <= today
            m["due"] = m["due"].isoformat()
    lv = next((x for x in levels or [] if x.get("n") == level), None)
    scope = f"Level {level} · {lv['name']} — {lv['gets']}" if lv and lv.get("gets") else None
    return phases, scope


# Milestones are ticked when their day has passed, so none claims a result the measures may not show (Bansal Gupta's
# casebooks are at 32%): the wording first used, and what replaces it.
RENAMED = {"Every live matter in a casebook": "Casebooks in use on live matters",
           "Citation check on every filing": "Citation check in use on filings"}


class Plans:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def run(self):
        db, wid = self.db, self.wid
        ws = await db.workspaces.find_one({"_id": wid}) or self.ws
        today = now().astimezone(IST).date()
        async for plan in db.plans.find({"workspace_id": wid, "deleted_at": None}):
            if plan.get("template") == MARK:
                phases = [dict(ph, milestones=[dict(m, title=RENAMED.get(m["title"], m["title"])) for m in ph.get("milestones", [])])
                          for ph in plan.get("phases", [])]
                if phases != plan.get("phases"):
                    self.note("milestone reworded")
                    if self.apply:
                        await db.plans.update_one({"_id": plan["_id"]}, {"$set": {"phases": phases, "updated_at": now()}})
                continue
            p = await db.projects.find_one({"_id": plan["project_id"], "workspace_id": wid, "deleted_at": None})
            start, end = day_of(plan.get("start")), day_of(plan.get("end"))
            try:
                level = int((p or {}).get("level") or plan.get("level") or 0)
            except (TypeError, ValueError):
                level = 0
            if not p or level not in TEMPLATES or not (start and end and end > start):
                self.note("plan left as it is (no level or no dates)")
                continue
            playbooks_day = None
            if level == 3:
                inv = await db.invoices.find_one({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None,
                                                  "title": {"$regex": "^Custom compliance playbooks"}})
                paid = [s for s in (inv or {}).get("schedule", []) if s.get("status") == "paid" and s.get("paid_at")]
                playbooks_day = day_of(paid[0]["paid_at"]) if paid else None
            phases, scope = build(level, start, end, today, playbooks_day, ws.get("levels"))
            ch = {"phases": phases, "template": MARK, "updated_at": now()}
            if scope and not plan.get("scope"):
                ch["scope"] = scope
            if plan.get("status") == "approved":
                ch["sources"] = []
            self.note(f"plan rewritten for its level ({plan.get('status')})")
            if self.apply:
                await db.plans.update_one({"_id": plan["_id"]}, {"$set": ch})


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
    f = Plans(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
