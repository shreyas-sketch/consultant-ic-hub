"""Parts 4-6 on one real client (app/demo/journey.py): ten weeks in, then finished."""
from app.core.util import now
from app.db import get_db
from tests.conftest import act, client
from tests.test_consultants_office import NOTES, approve, office_jobs, office_owner, pending
from tests.test_core_loop import blk


async def signed_and_paid(c):
    pub = client()
    r = await act(c, "prospects.add_after_meeting", {"name": "Aniket Rao", "phone": "9821033399", "email": "aniket@example.in",
                                                     "company": "Titan Works", "source": "Website", "notes": NOTES})
    pid = r["project"]["id"]
    await office_jobs()
    props = await pending(c, "files.send", pid)
    await approve(c, props[0])
    await office_jobs()
    f = await act(c, "files.get", {"id": props[0]["args"]["id"]})
    v = (await pub.get(f"/api/public/f/{f['token']}")).json()
    _, svc = blk(v, "services")
    lvl1 = next(i for i in svc["items"] if i.get("level") == 1)
    assert (await pub.post(f"/api/public/f/{f['token']}/select", json={"block_id": svc["id"], "picks": {lvl1["id"]: 1}})).status_code == 200
    _, con = blk(v, "contract")
    await pub.post(f"/api/public/f/{f['token']}/otp")
    assert (await pub.post(f"/api/public/f/{f['token']}/sign", json={"block_id": con["id"], "name": "Aniket Rao", "method": "typed", "code": "000000"})).status_code == 200
    inv = blk((await pub.get(f"/api/public/f/{f['token']}")).json(), "invoice")[1]["invoice"]
    for it in inv["schedule"]:
        await act(c, "payments.confirm", {"invoice_id": inv["id"], "item_id": it["id"]})
    await office_jobs()
    return pid


async def test_ten_weeks_in_then_finished_on_one_real_client():
    from app.demo.journey import client_journey
    c, ws = await office_owner()
    pid = await signed_and_paid(c)
    before = (await get_db().projects.find_one({"_id": pid}))["created_at"]
    out = await client_journey(ws["id"], ws["owner_id"], pid, "ten-weeks")
    pr = await act(c, "projects.get", {"id": pid})
    assert (before - (await get_db().projects.find_one({"_id": pid}))["created_at"]).days == 70 and out["moved_records"] > 5
    # 18: the plan and three measures from week one.
    plan = await act(c, "plans.get", {"project_id": pid})
    assert plan["status"] in ("approved", "published") and plan["start"] == "2026-09-28"
    ms = await act(c, "measures.list", {"project_id": pid})
    ms = ms.get("items", ms) if isinstance(ms, dict) else ms
    assert len(ms) == 3 and {m["baseline"] for m in ms} == {62, 48, 35}
    # 19: nine updates sent; this week's waits.
    ups = await get_db().updates.find({"project_id": pid}).to_list(None)
    assert sorted(u["status"] for u in ups).count("sent") == 9 and [u["status"] for u in ups].count("draft") == 1
    waiting = {a["action"] for a in await pending(c, project_id=pid)}
    assert {"updates.send", "files.send"} <= waiting
    # 20: meetings, promises (yours due Monday, with its alert).
    assert await get_db().notes.count_documents({"project_id": pid, "kind": "meeting", "text": {"$regex": "^Review meeting"}}) == 3
    assert await get_db().alerts.find_one({"project_id": pid, "kind": "promise_due"})
    # 22: the further problems.  23-24: the next level and its fee in the forecast.
    fs = await act(c, "findings.list", {"project_id": pid})
    rounds = fs.get("items", fs) if isinstance(fs, dict) else fs
    assert len([i for r in rounds for i in r["items"]]) == 3 and all(i["source"]["kind"] == "note" for r in rounds for i in r["items"])
    assert pr["journey"]["step"] == "delivery"
    l2 = await get_db().projects.find_one({"_id": out["level_2_project"]})
    assert l2["value_paise"] == 90000000 or l2["value_paise"] > 0
    # Nothing was sent to the client by loading it.
    assert not await get_db().messages.count_documents({"project_id": pid, "direction": "out", "created_at": {"$gte": now().replace(hour=0)}, "actor": {"$ne": "user"}, "kind": "update"})
    # Finished: the case study in his numbers, ready to publish.
    cs = await client_journey(ws["id"], ws["owner_id"], pid, "finished")
    latest = {m["name"][:5]: m["latest"] for m in await act(c, "measures.list", {"project_id": pid})}
    assert latest == {"Hours": 24, "Time ": 5, "Enqui": 91}, latest
    row = await get_db().case_studies.find_one({"_id": cs["case_study"]})
    assert "62 to 24 hours" in " ".join(row.get("result_lines") or []) and row.get("status") != "published"
    assert (await act(c, "projects.get", {"id": pid}))["journey"]["step"] == "proof"


async def test_a_made_up_client_ten_weeks_in_from_the_enquiry():
    from app.demo.journey import mock_client
    c, ws = await office_owner()
    out = await mock_client(ws["id"], ws["owner_id"])
    pid = out["project"]
    pr = await act(c, "projects.get", {"id": pid})
    assert pr["name"] == "Rahul Kapoor — Kapoor Distribution" and pr["journey"]["step"] == "delivery" and pr["booked"]
    assert pr["created_at"].startswith("2026-09-24")
    # Before week one: the reply, the call, the proposal signed by both, the paid invoice.
    st = await act(c, "contracts.status", {"project_id": pid})
    assert st[0]["waiting_for"] == [] and sorted(s["role"] for s in st[0]["signed"]) == ["client", "consultant"]
    assert [i["status"] for i in pr["invoices"]] == ["paid"]
    assert await get_db().sessions.count_documents({"project_id": pid, "status": "completed"}) == 1
    assert await get_db().messages.find_one({"project_id": pid, "subject": "Re: your enquiry, Rahul"})
    # Steps 18-22.
    plan = await act(c, "plans.get", {"project_id": pid})
    assert plan["start"] == "2026-09-28"
    assert len(await act(c, "measures.list", {"project_id": pid})) == 3
    assert {a["action"] for a in await pending(c, project_id=pid)} == {"updates.send"}      # no Level 2 unless asked
    assert await get_db().alerts.find_one({"project_id": pid, "kind": "promise_due"})
    rounds = await act(c, "findings.list", {"project_id": pid})
    assert len([i for r in rounds for i in r["items"]]) == 3
    # His email is Resend's test address: approving the update reaches no one real.
    assert pr["contacts"][0]["email"].endswith("@resend.dev")
    try:
        await mock_client(ws["id"], ws["owner_id"])
        raise AssertionError("added twice")
    except SystemExit:
        pass


async def test_the_next_level_runs_on_its_own_after_ten_weeks():
    from app.demo.journey import client_journey, mock_client
    c, ws = await office_owner()
    pid = (await mock_client(ws["id"], ws["owner_id"]))["project"]
    out = await client_journey(ws["id"], ws["owner_id"], pid, "next-level")
    # 23: the moment, the words, and the Level 2 proposal waiting for your OK.
    pr = await act(c, "projects.get", {"id": pid})
    assert pr["growth"]["due"]
    assert any(n["text"].startswith("How to raise the next level") for n in pr["notes"])
    props = [a for a in await pending(c, "files.send", pid) if a["employee"] == "Client Growth Manager"]
    assert len(props) == 1 and out["fee"] > 0
    # 24: its fee in the forecast, January and March.
    l2 = await get_db().projects.find_one({"_id": out["level_2_project"]})
    assert l2["value_paise"] == out["fee"] and [s["month"] for s in l2["revenue_spread"]] == ["2027-01", "2027-03"]
    # The next level is not a new enquiry: enquiry sources still show only Rahul's, from the book in September.
    m = await act(c, "enquiries.monthly", {"months": 4})
    assert {r["month"]: r["by_source"] for r in m["months"]}["2026-09"] == {"Book": 1}
    assert sum(r["by_source"].get("Book", 0) for r in m["months"]) == 1
    # Next problems quote the meeting once, without a second pair of quotation marks.
    items = [i for r in await act(c, "findings.list", {"project_id": pid}) for i in r["items"]]
    assert all("“" not in i["evidence"] for i in items)
    try:
        await client_journey(ws["id"], ws["owner_id"], pid, "next-level")
        raise AssertionError("loaded twice")
    except SystemExit:
        pass


async def test_the_next_level_can_follow_the_finished_part():
    from app.demo.journey import client_journey, mock_client
    c, ws = await office_owner()
    pid = (await mock_client(ws["id"], ws["owner_id"]))["project"]
    await client_journey(ws["id"], ws["owner_id"], pid, "finished")
    out = await client_journey(ws["id"], ws["owner_id"], pid, "next-level")
    assert out["level_2_project"] and (await act(c, "projects.get", {"id": pid}))["growth"]["due"]
async def test_the_finished_case_study_has_nothing_left_to_check():
    from app.demo.journey import client_journey, mock_client
    c, ws = await office_owner()
    pid = (await mock_client(ws["id"], ws["owner_id"]))["project"]
    out = await client_journey(ws["id"], ws["owner_id"], pid, "finished")
    cs = await get_db().case_studies.find_one({"_id": out["case_study"]})
    assert cs["gaps"] == [] and cs["problem"]
    # Writing the problem in by hand takes its check off the list; the other check stays until it is answered.
    await get_db().case_studies.update_one({"_id": cs["_id"]}, {"$set": {"gaps": [
        "What problem did the client come with? Nothing in the notes says it plainly.",
        "There are no measured results yet. Add the client's numbers before publishing."]}})
    r = await act(c, "case_studies.update", {"id": cs["_id"], "problem": "Quotes took two days."})
    assert r["gaps"] == ["There are no measured results yet. Add the client's numbers before publishing."]
    r = await act(c, "case_studies.update", {"id": cs["_id"], "result_lines": ["Quotes: 48 to 5 hours"]})
    assert r["gaps"] == []


async def test_a_second_made_up_client_parts_4_to_6_with_her_own_name():
    from app.demo.journey import client_journey, mock_client
    c, ws = await office_owner()
    me = (await get_db().users.find_one({"_id": ws["owner_id"]}))["name"].split()[0]
    pid = (await mock_client(ws["id"], ws["owner_id"], next_level=True, who="neha"))["project"]
    pr = await act(c, "projects.get", {"id": pid})
    assert pr["name"] == "Neha Joshi — Joshi Industrial Supplies" and pr["source"] == "LinkedIn" and pr["journey"]["step"] == "delivery"
    enquiry = await get_db().notes.find_one({"project_id": pid, "kind": "enquiry"})
    assert enquiry["text"].startswith(f"Hello {me}, I saw your post on LinkedIn") and "Akshat" not in enquiry["text"]
    assert pr["contacts"][0]["email"].endswith("@resend.dev")
    assert await get_db().projects.find_one({"workspace_id": ws["id"], "name": "Joshi Industrial Supplies: Level 2"})
    await client_journey(ws["id"], ws["owner_id"], pid, "finished")
    assert (await act(c, "projects.get", {"id": pid}))["journey"]["step"] == "proof"
    m = await act(c, "enquiries.monthly", {"months": 4})
    assert {r["month"]: r["by_source"] for r in m["months"]}["2026-09"] == {"LinkedIn": 1}


async def test_a_made_up_client_needs_the_practices_levels():
    from app.demo.journey import mock_client
    c, ws = await office_owner()
    await get_db().workspaces.update_one({"_id": ws["id"]}, {"$set": {"levels": []}})
    try:
        await mock_client(ws["id"], ws["owner_id"], who="neha")
        raise AssertionError("loaded without levels")
    except SystemExit as e:
        assert "Level" in str(e)
    assert not await get_db().projects.count_documents({"workspace_id": ws["id"], "name": {"$regex": "^Neha"}})
