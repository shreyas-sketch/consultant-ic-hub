"""Outcome 13: one view of every open promise, on both sides, with due dates.

You promised: open team tasks on client projects and open plan milestones.
The client promised: open client tasks. A promise of yours that falls due within
a day raises one alert (in the app, the brief and on WhatsApp).
"""
from datetime import datetime, timedelta
from typing import Optional

from app.core.util import IST, aware, clean, now
from app.domain import perm
from app.domain.registry import P, action

SOON = timedelta(hours=24)


def soon_until():
    """Due within a day; on Friday and Saturday, anything up to the end of Monday (nobody should learn of it on Monday morning)."""
    t = now().astimezone(IST)
    if t.weekday() in (4, 5):
        return t.replace(hour=23, minute=59, second=59, microsecond=0) + timedelta(days=7 - t.weekday())
    return now() + SOON


def _state(due):
    if not due:
        return "no_date"
    d = aware(due)
    if d < now():
        return "overdue"
    if d < soon_until():
        return "due_soon"
    return "open"


class ListIn(P):
    project_id: Optional[str] = None
    side: str = "all"     # all | you | client


@action("promises.list", "read", ListIn, desc="Every open promise on both sides, with due dates: what you promised and what the client promised.")
async def promises_list(ctx, p: ListIn):
    vis = perm.visible_filter(ctx)
    pf = dict(vis, archived=False)
    if p.project_id:
        await perm.project(ctx, p.project_id)
        pf["_id"] = p.project_id
    projects = {x["_id"]: x for x in await ctx.data.projects.find(pf, projection={"name": 1, "journey": 1})}
    pids = list(projects)
    rows = []
    if p.side in ("all", "you"):
        q = {"project_id": {"$in": pids}, "done": False, "audience": {"$ne": "client"}}
        if ctx.role in ("member", "collaborator"):
            q["assignee_id"] = ctx.user_id
        for t in await ctx.data.tasks.find(q, sort=[("due_at", 1)], limit=500):
            rows.append({"side": "you", "kind": "task", "id": t["_id"], "title": t["title"], "project_id": t["project_id"],
                         "project": projects[t["project_id"]]["name"], "due_at": clean(t).get("due_at"), "state": _state(t.get("due_at"))})
        for pl in await ctx.data.plans.find({"project_id": {"$in": pids}, "status": "approved"}):
            for i, ph in enumerate(pl.get("phases", [])):
                for j, m in enumerate(ph.get("milestones", [])):
                    if m.get("done"):
                        continue
                    due = aware(datetime.fromisoformat(m["due"] + "T18:00:00+05:30")) if m.get("due") else None
                    rows.append({"side": "you", "kind": "milestone", "id": f"{pl['_id']}:{i}:{j}", "title": m["title"],
                                 "project_id": pl["project_id"], "project": projects[pl["project_id"]]["name"],
                                 "due_at": due.isoformat() if due else None, "state": _state(due), "phase": i, "index": j})
    if p.side in ("all", "client"):
        for t in await ctx.data.tasks.find({"project_id": {"$in": pids}, "done": False, "audience": "client"}, sort=[("due_at", 1)], limit=500):
            rows.append({"side": "client", "kind": "client_task", "id": t["_id"], "title": t["title"], "project_id": t["project_id"],
                         "project": projects[t["project_id"]]["name"], "due_at": clean(t).get("due_at"), "state": _state(t.get("due_at"))})
    order = {"overdue": 0, "due_soon": 1, "open": 2, "no_date": 3}
    rows.sort(key=lambda r: (order[r["state"]], r["due_at"] or "9999"))
    counts = {s: sum(1 for r in rows if r["state"] == s) for s in order}
    return {"items": rows, "counts": counts,
            "you": sum(1 for r in rows if r["side"] == "you"), "client": sum(1 for r in rows if r["side"] == "client")}


async def due_soon_promises(ctx):
    """Your open promises on live client projects that fall due within a day (for the alert sweep)."""
    pids = [x["_id"] for x in await ctx.data.projects.find({"archived": False}, projection={"_id": 1})]
    return await ctx.data.tasks.find({"project_id": {"$in": pids}, "done": False, "audience": {"$ne": "client"},
                                      "due_at": {"$gte": now(), "$lt": soon_until()}}, limit=200)
