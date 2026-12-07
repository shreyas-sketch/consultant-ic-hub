"""The eighth demo data fix (app.demo.fix_demo_dec7_plans): plans for each level, milestones on their own days, ticked up to today."""
from datetime import date, datetime

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7_plans import PLAYBOOKS, Plans, build

LEVELS = [{"n": 1, "name": "Pilot", "gets": "30 days for up to 5 lawyers"},
          {"n": 2, "name": "Firm Rollout", "gets": "one year for up to 25 lawyers"},
          {"n": 3, "name": "Enterprise Legal Partner", "gets": "the Grayscope Bulletin and custom playbooks"}]


def test_each_milestone_falls_inside_its_phase_and_past_ones_are_ticked():
    phases, scope = build(2, date(2026, 7, 13), date(2027, 7, 13), date(2026, 12, 7), levels=LEVELS)
    ms = [m for ph in phases for m in ph["milestones"]]
    assert ms[0]["title"].startswith("Kickoff") and ms[0]["due"] == "2026-07-13" and ms[0]["done"]
    assert [m["due"] for m in ms] == sorted(m["due"] for m in ms)
    assert all(m["done"] == (m["due"] <= "2026-12-07") for m in ms)
    assert all(ph["start"] <= m["due"] <= ph["end"] for ph in phases for m in ph["milestones"])
    assert scope == "Level 2 · Firm Rollout — one year for up to 25 lawyers"


def test_playbooks_milestone_is_on_the_day_they_were_paid_for():
    phases, _ = build(3, date(2026, 3, 1), date(2027, 3, 1), date(2026, 12, 7), playbooks_day=date(2026, 8, 19), levels=LEVELS)
    home = [ph for ph in phases if any(m["title"] == PLAYBOOKS for m in ph["milestones"])]
    assert len(home) == 1 and home[0]["start"] <= "2026-08-19" <= home[0]["end"]
    assert next(m for m in home[0]["milestones"] if m["title"] == PLAYBOOKS) == {"title": PLAYBOOKS, "due": "2026-08-19", "done": True}


async def test_dry_run_writes_nothing_and_apply_rewrites_each_plan_once():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope", "levels": LEVELS}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 7, 1, tzinfo=IST), "deleted_at": None}, **k)
    elp, pilot = doc(name="Enterprise Legal Partner - Vertex Securities", level=3), doc(name="Pilot - Das Legal Services", level=1)
    await db.projects.insert_many([elp, pilot])
    generic = [{"name": "Diagnose", "start": "2026-05-01", "end": "2026-07-13",
                "milestones": [{"title": "Kickoff call and access to numbers", "due": "2026-07-13", "done": True}]}]
    a = doc(project_id=elp["_id"], status="approved", start="2026-05-01", end="2027-05-01", phases=generic, scope=None,
            sources=[{"label": "Note, 5 Dec 2026"}])
    b = doc(project_id=pilot["_id"], status="draft", start="2026-11-18", end="2026-12-18", phases=generic, scope="Level 1 · Pilot",
            sources=[{"label": "Meeting notes, 10 Nov 2026"}])
    await db.plans.insert_many([a, b])
    await db.invoices.insert_one(doc(project_id=elp["_id"], title="Custom compliance playbooks: SEBI circulars",
                                     schedule=[{"id": "p1", "status": "paid", "paid_at": datetime(2026, 5, 20, 15, tzinfo=IST)}]))

    dry = Plans(db, ws, apply=False)
    await dry.run()
    assert dry.counts and (await db.plans.find_one({"_id": a["_id"]}))["phases"] == generic

    await Plans(db, ws, apply=True).run()
    pa, pb = await db.plans.find_one({"_id": a["_id"]}), await db.plans.find_one({"_id": b["_id"]})
    assert pa["phases"][0]["name"] == "Onboarding" and pa["scope"].startswith("Level 3 · Enterprise Legal Partner")
    assert pa["sources"] == [] and pa["status"] == "approved" and pa["start"] == "2026-05-01"
    assert any(m == {"title": PLAYBOOKS, "due": "2026-05-20", "done": True} for ph in pa["phases"] for m in ph["milestones"])
    assert pb["phases"][0]["name"] == "Set up" and pb["scope"] == "Level 1 · Pilot" and pb["sources"] and pb["status"] == "draft"

    again = Plans(db, ws, apply=True)
    await again.run()
    assert again.counts == {}


async def test_plans_already_rewritten_get_the_new_wording_once():
    from app.demo.fix_demo_dec7_plans import MARK
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope", "levels": LEVELS}
    await db.workspaces.insert_one(ws)
    old = [{"name": "Casebooks", "start": "2026-08-18", "end": "2026-12-06",
            "milestones": [{"title": "Every live matter in a casebook", "due": "2026-12-06", "done": True},
                           {"title": "Team training done", "due": "2026-09-24", "done": True}]}]
    pid = new_id()
    await db.plans.insert_one({"_id": pid, "workspace_id": wid, "project_id": new_id(), "status": "approved", "template": MARK,
                               "phases": old, "deleted_at": None})
    await Plans(db, ws, apply=True).run()
    titles = [m["title"] for m in (await db.plans.find_one({"_id": pid}))["phases"][0]["milestones"]]
    assert titles == ["Casebooks in use on live matters", "Team training done"]
    again = Plans(db, ws, apply=True)
    await again.run()
    assert again.counts == {}
