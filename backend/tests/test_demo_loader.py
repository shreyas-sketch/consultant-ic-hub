"""The demo loader: each stage holds what the demo guide asks for, and nothing is left for the worker to act on."""
import pytest

from app.core import util
from app.db import get_db
from app.demo import load as L
from tests.conftest import login
from tests.test_consultants_office import act


async def loaded(stage, phone):
    c = await login(phone, "Akshat Dani")
    u = await get_db().users.find_one({"phone": phone})
    ws = await get_db().workspaces.find_one({"owner_id": u["_id"]})
    out = await L.load(stage, ws["_id"], u["_id"], "demo.example.com")
    util.reset_clock()
    util.advance_clock(seconds=(L.ist("2026-12-04 19:00") - util.now()).total_seconds())
    assert not await get_db().events.count_documents({"workspace_id": ws["_id"], "processed": False})
    assert not await get_db().outbound_queue.count_documents({"workspace_id": ws["_id"], "status": "pending"})
    async for m in get_db().contacts.find({"workspace_id": ws["_id"]}):
        assert m["email"].endswith("@demo.example.com") and not m.get("phone")
    return c, ws, u, out


async def test_stage_1():
    c, ws, *_ = await loaded(1, "+919822300001")
    rows = await act(c, "outreach.list", {"month": "2026-12"})
    assert len(rows) == 25 and all(r["status"] == "draft" for r in rows) and rows[0]["name"] == "Vikram Sharma"
    assert len({r["body"] for r in rows}) == 25 and all(r["company"] in r["body"] for r in rows)
    o = await act(c, "opportunities.list")
    assert len(o["items"]) == 3 and all(x["follow_up_on"] and x["pitch"] for x in o["items"])
    e = await act(c, "enquiries.monthly")
    assert e["pace"]["count"] == 0 and e["target"] == 6


async def test_stage_2_and_its_reset():
    c, ws, u, out = await loaded(2, "+919822300002")
    e = await act(c, "enquiries.monthly")
    f = {x["name"]: x for x in await act(c, "leads.followups")}
    assert f["Deccan Auto Components"]["sent"] == 3 and f["Deccan Auto Components"]["next_at"].startswith("2026-12-07")
    assert f["Kaveri Castings"]["call_at"].startswith("2026-12-08")
    rows = await act(c, "outreach.list", {"month": "2026-10"})
    assert len(rows) == 25 and sum(r["status"] == "replied" for r in rows) == 5 and sum(r["status"] in ("opened", "replied") for r in rows) == 14
    assert e["pace"]["by_source"] == {"Book": 1, "LinkedIn": 2, "Website": 1}
    assert await get_db().content_pieces.count_documents({"workspace_id": ws["_id"], "status": "posted"}) == 6
    assert not await get_db().client_files.count_documents({"workspace_id": ws["_id"]})
    with pytest.raises(SystemExit):
        await L.load(2, ws["_id"], u["_id"], "demo.example.com")
    with pytest.raises(SystemExit):
        await L.load(3, ws["_id"], u["_id"], "demo.example.com", reset=True)
    assert await L.load(2, ws["_id"], u["_id"], "demo.example.com", reset=True) == out


async def test_stage_3():
    c, ws, *_ = await loaded(3, "+919822300003")
    pr = await get_db().projects.find_one({"workspace_id": ws["_id"], "name": "Sharma Logistics"})
    assert pr["journey"]["step"] == "delivery" and pr["growth"]["due"]
    ms = {m["name"]: m for m in await act(c, "measures.list", {"project_id": pr["_id"]})}
    assert ms["On-time delivery"]["latest"] == 86 and ms["Detention charges per month"]["latest"] == 7_20_000_00
    ups = await act(c, "updates.list", {"project_id": pr["_id"]})
    assert sorted(x["status"] for x in ups) == ["draft"] + ["sent"] * 8
    fnd = await act(c, "findings.list", {"project_id": pr["_id"]})
    assert [i["level"] for i in fnd[0]["items"]] == [2, 2, 3]
    pl = await act(c, "promises.list", {"project_id": pr["_id"]})
    assert pl["client"] == 2 and any(x["title"].startswith("Send the cost sheet") and x["state"] == "due_soon" for x in pl["items"])
    inv = await get_db().invoices.find_one({"project_id": pr["_id"]})
    assert inv["status"] == "paid" and inv["totals"]["total"] == 4_00_000_00 and util.aware(inv["schedule"][0]["paid_at"]).astimezone(util.IST).date().isoformat() == "2026-09-28"
    q = await act(c, "forecast.by_quarter")
    assert next(x for x in q["quarters"] if x["months"] == "Jan–Mar")["pipeline_paise"] > 0


async def test_stage_4_adds_up():
    c, ws, *_ = await loaded(4, "+919822300004")
    d = await act(c, "dashboard.get")
    g = d["goal"]
    assert (g["goal_paise"], g["received_paise"], g["confirmed_paise"]) == (1_50_00_000_00, 1_32_50_000_00, 17_50_000_00)
    assert d["levels"]["seats"] == {"1": 12, "2": 7, "3": 3}
    assert len(d["clients"]) == 12
    # The counts come from the feed. How high they get is up to the employees, not the loader.
    assert d["work_week"]["done"] == len(d["feed"]) and d["work_week"]["needed_you"] == sum(1 for x in d["feed"] if x["waiting"])
    assert (await act(c, "enquiries.monthly"))["pace"]["count"] == 3
    cs = await get_db().case_studies.find_one({"workspace_id": ws["_id"]})
    assert cs["status"] == "published" and len(cs["result_lines"]) == 3


async def test_stage_2_waits_for_mark_step_complete_and_keeps_its_form():
    """The worker must leave the finished call alone: the proposal appears only when the button is pressed."""
    from app.workers.jobs import j_dispatch, j_sessions
    c, ws, u, _ = await loaded(2, "+919822300012")
    db = get_db()
    form = (await act(c, "lead_forms.list"))[0]
    assert form["live"] and form["link"]
    for _ in range(3):
        await j_sessions()
        await j_dispatch()
    pr = await db.projects.find_one({"workspace_id": ws["_id"], "name": "Sharma Logistics"})
    assert pr["journey"]["step"] == "first_meeting"
    assert not await db.client_files.count_documents({"project_id": pr["_id"]}) and not await db.tasks.count_documents({"project_id": pr["_id"]})
    await act(c, "journey.complete_step", {"project_id": pr["_id"], "step": "first_meeting"})
    for _ in range(3):
        await j_dispatch()
    assert (await db.projects.find_one({"_id": pr["_id"]}))["journey"]["step"] == "proposal"
    assert await db.approvals.count_documents({"project_id": pr["_id"], "status": "pending"}) == 1
    util.reset_clock()
    await L.load(2, ws["_id"], u["_id"], "demo.example.com", reset=True)
    assert [f["link"] for f in await act(c, "lead_forms.list")] == [form["link"]]      # a reset never changes the enquiry link


async def test_notes_show_no_placeholder():
    await loaded(1, "+919822300013")
    assert not await get_db().outreach.count_documents({"body": {"$regex": "\\{\\{"}})
