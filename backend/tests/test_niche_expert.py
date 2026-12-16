"""The Niche Expert: only an admin and the accounts an admin switches on; the expert reads a participant's niche and work, never
changes it; the conversation is kept per person and participant. Made-up data only."""
from app.core import settings
from app.db import get_db
from app.domain.event import expert
from tests.conftest import login
from tests.test_event_work import _make, _participant


async def _task(c, ws_id, message):
    """Start a task and watch it to the end, as the screen does."""
    import asyncio
    r = await c.post("/api/expert/ask", json={"ws_id": ws_id, "message": message})
    assert r.status_code == 200, r.text
    rid = r.json()["run_id"]
    for _ in range(300):
        st = (await c.get(f"/api/expert/run/{rid}")).json()
        if st["status"] != "running":
            return st
        await asyncio.sleep(0.02)
    raise AssertionError("the task never finished")


async def test_a_participant_never_reaches_the_expert():
    c, ws = await _participant()
    assert (await c.get("/api/auth/me")).json()["user"]["niche_expert"] is False
    assert (await c.get("/api/expert/participants")).status_code == 403
    assert (await c.post("/api/expert/ask", json={"ws_id": ws["_id"], "message": "Hello"})).status_code == 403


async def test_the_admin_picks_a_participant_and_the_expert_knows_their_niche(monkeypatch):
    c, ws = await _participant()
    await _make(c, "origin_story")
    monkeypatch.setattr(settings, "ADMIN_PHONES", ["+919800000900"])
    admin = await login("+919800000900", "Admin")
    assert (await admin.get("/api/auth/me")).json()["user"]["niche_expert"] is True
    ps = (await admin.get("/api/expert/participants")).json()["participants"]
    me = next(p for p in ps if p["id"] == ws["_id"])
    assert me["name"] == "Meera Iyer" and me["niche"] and me["documents"] == 1
    chat = (await admin.get(f"/api/expert/chat/{ws['_id']}")).json()
    assert chat["messages"] == [] and chat["who"]["name"] == "Meera Iyer" and chat["who"]["documents"] == 1
    kn = await expert.knowledge(ws["_id"])
    sysp = expert.system(kn)
    assert "Meera Iyer" in sysp and "Origin Story" in sysp and "web search" in sysp and "personal phone number" in sysp
    assert "₹" in sysp and "plus GST" in sysp and "meera@iyerops.in" in sysp           # her own fees and contacts, for a ready draft
    st = await _task(admin, ws["_id"], "Find me five leads in Pune.")
    assert st["status"] == "done" and "Find me five leads" in st["answer"]
    kinds = [x["kind"] for x in st["steps"]]
    assert kinds[:2] == ["read", "plan"] and "write" in kinds and kinds[-1] == "done" and all(x["state"] == "done" for x in st["steps"])
    assert 2 <= len(st["plan"]) <= 5 and st["started"]                                       # it says its plan before it starts
    assert "1 event document" in st["steps"][0]["detail"]
    chat = (await admin.get(f"/api/expert/chat/{ws['_id']}")).json()
    assert [m["role"] for m in chat["messages"]] == ["user", "assistant"] and chat["messages"][1]["steps"][0]["kind"] == "read"
    assert chat["messages"][1]["plan"] and chat["messages"][1]["started"] and chat["messages"][1]["took"] >= 0
    assert (await c.get(f"/api/expert/run/x")).status_code == 403                            # a participant never watches one
    before = await get_db().event_docs.count_documents({"workspace_id": ws["_id"]})
    assert before == 1                                                     # read, never changed
    assert (await admin.post(f"/api/expert/clear/{ws['_id']}")).status_code == 200
    assert (await admin.get(f"/api/expert/chat/{ws['_id']}")).json()["messages"] == []


async def test_the_admin_switches_it_on_for_one_account(monkeypatch):
    c, ws = await _participant(phone="+919800002500", name="Speaker")
    monkeypatch.setattr(settings, "ADMIN_PHONES", ["+919800000900"])
    admin = await login("+919800000900", "Admin")
    row = next(r for r in (await admin.get("/api/admin/office-access")).json()["rows"] if r["id"] == ws["_id"])
    assert row["expert"] is False
    assert (await admin.post(f"/api/admin/expert-access/{row['owner_id']}", json={"open": True})).status_code == 200
    assert (await c.get("/api/auth/me")).json()["user"]["niche_expert"] is True
    assert (await c.get("/api/expert/participants")).status_code == 200
    log = await get_db().admin_changes.find_one({"what": {"$regex": "^Niche Expert"}})
    assert log and log["new"] == "on"
    assert (await c.post(f"/api/admin/expert-access/{row['owner_id']}", json={"open": False})).status_code == 403     # only an admin switches it


async def test_an_account_outside_the_event_is_never_read():
    from app.core.util import AppError
    c = await login("+919800000333", "Not in the event")
    ws = await get_db().workspaces.find_one({})
    try:
        await expert.knowledge(ws["_id"])
        assert False
    except AppError as e:
        assert e.code == "not_found"


async def test_leads_come_from_the_company_database_then_the_web(monkeypatch):
    """The expert asks the company database (treg.to) for companies; the lookup is charged to the asker's own practice, never the
    participant's, and returns companies only (no people or contacts)."""
    from app.integrations import llm
    c, ws = await _participant()
    monkeypatch.setattr(settings, "ADMIN_PHONES", ["+919800000900"])
    admin = await login("+919800000900", "Admin")
    seen, calls = {}, []
    real = llm.messages

    async def fake_messages(size, system, msgs, tools=None, **kw):
        if not tools:                                       # the plan, said before the work starts
            return {"content": [{"type": "text", "text": '{"plan": ["Search the company database", "Write the list"]}'}], "usage": {},
                    "cost_paise": 1, "stop_reason": "end_turn"}
        calls.append([t.get("name") for t in tools or []])
        if len(calls) == 1:
            return {"content": [{"type": "tool_use", "id": "t1", "name": "company_database_search",
                                 "input": {"industry": "Automotive", "country": "IN", "sizes": ["100 - 249"]}}],
                    "usage": {}, "cost_paise": 1, "stop_reason": "tool_use"}
        seen["result"] = msgs[-1]["content"][0]
        return {"content": [{"type": "text", "text": "Here are five companies from the company database."}], "usage": {}, "cost_paise": 1,
                "stop_reason": "end_turn"}
    monkeypatch.setattr(llm, "messages", fake_messages)
    r = await _task(admin, ws["_id"], "Find me five leads.")
    db_step = next(x for x in r["steps"] if x["kind"] == "db")
    assert db_step["detail"].startswith("Automotive") and "Found 5 companies" in db_step["label"] and db_step["items"][0]["title"] == "Test Automotive 1"
    assert "company_database_search" in calls[0] and "web_search" in calls[0]
    res = seen["result"]
    assert res["type"] == "tool_result" and res["tool_use_id"] == "t1" and "Test Automotive 1" in res["content"]
    assert "email" not in res["content"] and "people" not in res["content"]
    assert "https://test1.example" in r["sources"]
    admin_ws = (await get_db().memberships.find_one({"user_id": (await get_db().users.find_one({"phone": "+919800000900"}))["_id"]}))["workspace_id"]
    assert await get_db().tool_usage.count_documents({"workspace_id": admin_ws, "feature": "event_expert"}) >= 1
    assert await get_db().tool_usage.count_documents({"workspace_id": ws["_id"]}) == 0          # never the participant's
    monkeypatch.setattr(llm, "messages", real)


async def test_a_task_interrupted_by_a_restart_says_so():
    from datetime import timedelta
    from app.core.util import now
    await get_db().expert_runs.insert_one({"_id": "r1", "user_id": "u1", "ws_id": "w", "status": "running", "steps": [], "text": "",
                                           "created_at": now() - timedelta(minutes=10), "updated_at": now() - timedelta(minutes=10)})
    st = await expert.run_state("u1", "r1")
    assert st["status"] == "failed" and "interrupted" in st["error"]


async def test_every_event_practice_is_listed_with_its_brain_and_documents(monkeypatch):
    """Found on 16 Dec: the admin's own practice (with both Brain documents and all its event documents) was left off the list,
    and a practice with only its two Brain documents read "0 documents"."""
    from app.core.util import now
    c, ws = await _participant()
    await _make(c, "origin_story")
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"setup.brief_version": 1, "setup.credibility": {"headline": "x"}}})
    await get_db().event_docs.insert_one({"_id": "gone", "workspace_id": ws["_id"], "feature": "client_brief", "status": "ready",
                                          "versions": [{"n": 1}], "deleted_at": now()})                                # a cleared one never counts
    monkeypatch.setattr(settings, "ADMIN_PHONES", ["+919800000900"])
    admin = await login("+919800000900", "Admin")
    a_ws = await get_db().workspaces.find_one({"owner_id": (await get_db().users.find_one({"phone": "+919800000900"}))["_id"]})
    await get_db().workspaces.update_one({"_id": a_ws["_id"]}, {"$set": {"event": {"on": True, "group": "A", "office_unlocked": True},
                                                                         "setup.credibility": {"headline": "y"}}})
    ps = {p["id"]: p for p in (await admin.get("/api/expert/participants")).json()["participants"]}
    me = ps[ws["_id"]]
    assert me["niche_doc"] and me["cred_doc"] and me["brain"] and me["documents"] == 1 and me["of"] == 13
    assert a_ws["_id"] in ps and ps[a_ws["_id"]]["cred_doc"] and not ps[a_ws["_id"]]["niche_doc"]           # the admin's own practice too
    who = (await admin.get(f"/api/expert/chat/{ws['_id']}")).json()["who"]
    assert who["niche_doc"] and who["cred_doc"] and who["documents"] == 1
