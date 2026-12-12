"""Event readiness (docs/EVENT_READINESS.md): employees never report work they didn't do, model-written client messages
are checked, the model sees the parts of a project that matter, and calls are written up once."""
from app.db import get_db
from tests.test_consultants_office import act, office_owner


def _live(monkeypatch, turns):
    """A live-looking model that plays `turns` (lists of content blocks) in order."""
    from app.agents import runtime
    seen = []

    async def messages(size, system, msgs, tools=None, fake=None, cache=False, **k):
        seen.append({"msgs": msgs, "tools": tools, "cache": cache})
        blocks = turns.pop(0) if turns else [{"type": "text", "text": "Done."}]
        return {"content": blocks, "usage": {"input_tokens": 10, "output_tokens": 5}, "cost_paise": 1,
                "stop_reason": "tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn"}
    monkeypatch.setattr(runtime.llm, "live", lambda: True)
    monkeypatch.setattr(runtime.llm, "messages", messages)
    return seen


async def _project(c):
    return await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})


async def test_a_model_run_that_ends_without_words_never_claims_the_plans_work(monkeypatch):
    c, ws = await office_owner()
    pr = await _project(c)
    _live(monkeypatch, [[{"type": "thinking", "thinking": ""}]])       # an answer with nothing to say
    r = await act(c, "agents.run", {"agent": "engagement", "project_id": pr["id"], "instruction": "Draft the plan"})
    run = await get_db().agent_runs.find_one({"_id": r["run_id"]})
    assert run["status"] == "partial" and "Drafted" not in run["summary"] and "Nothing was changed" in run["summary"]


async def test_a_refusal_is_said_plainly(monkeypatch):
    c, ws = await office_owner()
    pr = await _project(c)
    from app.agents import runtime

    async def refuse(*a, **k):
        return {"content": [], "usage": {}, "cost_paise": 0, "stop_reason": "refusal"}
    monkeypatch.setattr(runtime.llm, "live", lambda: True)
    monkeypatch.setattr(runtime.llm, "messages", refuse)
    r = await act(c, "agents.run", {"agent": "engagement", "project_id": pr["id"], "instruction": "Draft the plan"})
    assert r["status"] == "failed" and "another way" in r["summary"]


async def test_a_message_the_model_wrote_is_checked_before_it_is_queued(monkeypatch):
    c, ws = await office_owner()
    pr = await _project(c)
    bad = {"project_id": pr["id"], "channel": "email", "subject": "Next steps",
           "body": "<p>Hi Asha,</p><p>Our fee is ₹9,99,999. See https://example-scam.com for details.</p><p>Best, Priya</p>"}
    good = dict(bad, body="<p>Hi Asha,</p><p>Thank you for the call. I'll send the plan this week.</p><p>Best, Priya</p>")
    from app.domain.registry import ACTIONS
    tool = ACTIONS["messages.send"].tool_name
    seen = _live(monkeypatch, [[{"type": "tool_use", "id": "t1", "name": tool, "input": bad}],
                               [{"type": "tool_use", "id": "t2", "name": tool, "input": good}],
                               [{"type": "text", "text": "Queued a short note for your OK."}]])
    r0 = await act(c, "agents.run", {"agent": "followup", "project_id": pr["id"], "instruction": "Write to Asha about next steps"})
    first = next(x for m in seen[-1]["msgs"] if m["role"] == "user" and isinstance(m["content"], list)
                 for x in m["content"] if x.get("tool_use_id") == "t1")
    assert first.get("is_error") and "example-scam.com" in first["content"] and "9,99,999" in first["content"]
    assert len(r0["approvals"]) == 1          # only the corrected message waits for the OK
    assert seen[0]["cache"] is True           # the employee loop asks for its prompt to be cached


async def test_amounts_from_the_levels_and_own_links_are_allowed():
    from app.agents import runtime
    from app.core.context import system_ctx
    from app.core.util import inr
    from app.domain.revenue.levels import practice_levels
    from app.domain.documents.merge import client_base
    c, ws = await office_owner()
    pr = await _project(c)
    w = await get_db().workspaces.find_one({"_id": ws["id"]}) if ws.get("id") else await get_db().workspaces.find_one({})
    ctx = system_ctx(w["_id"])
    fee = inr(practice_levels(w)[0]["fee_paise"])
    body = f"<p>Hi Asha,</p><p>Level 1 is {fee}. Sign here: {client_base(w)}/f/abc</p><p>Best, Priya</p>"
    assert await runtime.check_client_text(ctx, "messages.send", {"project_id": pr["id"], "body": body}) == []


def test_the_model_reads_notes_and_tasks_even_on_a_long_project():
    from app.agents.runtime import for_model
    big = {"_id": "p1", "name": "X", "stage": {"name": "Lead"}, "contacts": [{"name": "Asha"}],
           "activity": [{"text": "x" * 300} for _ in range(150)],
           "notes": [{"text": "The client's budget is tight this quarter."}], "tasks": [{"title": "Send the audit", "done": False}]}
    seen = for_model("projects.get", big)
    assert seen["notes"][0]["text"].startswith("The client's budget") and seen["open_tasks"][0]["title"] == "Send the audit"
    assert len(seen["recent_activity"]) == 15


async def test_a_call_with_nothing_to_read_is_never_written_up_by_the_model(monkeypatch):
    """After a call the plan decides (round 2, 10 Dec): with nothing to read it adds an "add your notes" task and never calls
    the AI; with a transcript, Claude writes it up from the transcript (defs.write_up_call), and only then."""
    from app.agents import defs
    from app.agents.defs import _meeting_scripted, meeting_plan
    from app.core.context import system_ctx
    assert _meeting_scripted({"event": "session.ended", "payload": {}}, [])
    assert _meeting_scripted({"event": "session.ended", "payload": {"transcript": "Asha: hello"}}, [])
    assert _meeting_scripted({"event": "session.starting"}, [])
    asked = []

    async def write_up(ctx, pr, transcript):
        asked.append(transcript)
        return None
    monkeypatch.setattr(defs, "write_up_call", write_up)
    ctx = system_ctx("ws-nothing")
    pr = await ctx.data.projects.insert({"name": "Asha", "contact_ids": []})
    calls, summary = await meeting_plan(ctx, {}, {"event": "session.ended", "payload": {}}, "", pr["_id"], None)
    assert [c[0] for c in calls] == ["tasks.create"] and not asked
    await meeting_plan(ctx, {}, {"event": "session.ended", "payload": {"transcript": "Asha: we need help"}}, "", pr["_id"], None)
    assert asked == ["Asha: we need help"]


async def test_a_new_enquiry_reply_never_prints_an_empty_booking_link(monkeypatch):
    from app.agents import defs
    c, ws = await office_owner()
    pr = await _project(c)
    await get_db().session_types.delete_many({})                     # no booking page, no slots
    from app.core.context import system_ctx
    w = await get_db().workspaces.find_one({})
    calls, _ = await defs.lead_plan(system_ctx(w["_id"]), {}, {"kind": "automation"}, "", pr["id"], None)
    body = next(a for n, a in calls if n == "messages.send")["body"]
    assert "here: </p>" not in body and "here: <" not in body and "short call" in body


# ---------------- the system under many practices at once ----------------

async def _events(ws_id, rows):
    from app.core.util import new_id, now
    from datetime import timedelta
    t0 = now()
    docs = [{"_id": new_id(), "workspace_id": ws_id, "project_id": p, "type": typ, "payload": {}, "processed": False,
             "lease_until": None, "created_at": t0 + timedelta(milliseconds=i)} for i, (p, typ) in enumerate(rows)]
    await get_db().events.insert_many(docs)
    return docs


async def test_a_failing_event_is_retried_then_put_aside_and_never_blocks_the_others(monkeypatch):
    from datetime import timedelta
    from app.automations import engine
    from app.core.util import now
    done = []

    async def handle(ev):
        if ev["type"] == "boom":
            raise RuntimeError("broken")
        done.append(ev["_id"])
    monkeypatch.setattr(engine, "handle_event", handle)
    bad, good1, good2 = await _events("ws-x", [("p1", "boom"), ("p2", "ok"), (None, "ok")])
    await engine.dispatch()
    assert set(done) == {good1["_id"], good2["_id"]}
    b = await get_db().events.find_one({"_id": bad["_id"]})
    assert b["tries"] == 1 and not b["processed"] and b["lease_until"] is not None
    for _ in range(2):
        await get_db().events.update_one({"_id": bad["_id"]}, {"$set": {"lease_until": now() - timedelta(seconds=1)}})
        await engine.dispatch()
    b = await get_db().events.find_one({"_id": bad["_id"]})
    assert b["tries"] == 3 and b["processed"] and b["failed"]


async def test_events_of_one_project_run_in_order_and_other_projects_run_alongside(monkeypatch):
    import asyncio
    from app.automations import engine
    order, running, most = [], {"p1": 0, "p2": 0}, {"p1": 0, "p2": 0, "both": 0}

    async def handle(ev):
        p = ev["project_id"]
        running[p] += 1
        most[p] = max(most[p], running[p])
        most["both"] = max(most["both"], running["p1"] + running["p2"])
        await asyncio.sleep(0.02)
        order.append((p, ev["type"]))
        running[p] -= 1
    monkeypatch.setattr(engine, "handle_event", handle)
    await _events("ws-y", [("p1", "a"), ("p1", "b"), ("p2", "a"), ("p1", "c"), ("p2", "b")])
    await engine.dispatch()
    assert [t for p, t in order if p == "p1"] == ["a", "b", "c"] and [t for p, t in order if p == "p2"] == ["a", "b"]
    assert most["p1"] == 1 and most["p2"] == 1 and most["both"] == 2


async def test_one_enquiry_per_message_even_when_webhook_and_poller_see_it_together(monkeypatch):
    import asyncio
    from app.core.context import system_ctx
    from app.domain.sales import hub
    c, ws = await office_owner()
    w = await get_db().workspaces.find_one({})
    ctx = system_ctx(w["_id"])
    out = await asyncio.gather(*(hub.intake(ctx, "whatsapp", "same-1", "Hi, can we talk about fees for a project?", name="Ravi",
                                            phone="+919811100009", route={"chat_id": "c1"}) for _ in range(3)))
    assert sum(1 for o in out if o.get("lead")) == 1 and sum(1 for o in out if o.get("skipped")) == 2


async def test_an_enquiry_the_ai_could_not_sort_is_tried_again_not_lost(monkeypatch):
    from app.core.context import system_ctx
    from app.core.util import AppError
    from app.domain.sales import hub
    c, ws = await office_owner()
    w = await get_db().workspaces.find_one({})
    ctx = system_ctx(w["_id"])
    real = hub.classify

    async def busy(*a, **k):
        raise AppError("busy", "Busy, try again in a minute.", 503)
    monkeypatch.setattr(hub, "classify", busy)
    import pytest
    with pytest.raises(AppError):
        await hub.intake(ctx, "email", "mail-1", "Can we discuss a project?", email="new@client.in", name="New")
    monkeypatch.setattr(hub, "classify", real)
    again = await hub.intake(ctx, "email", "mail-1", "Can we discuss a project?", email="new@client.in", name="New")
    assert again.get("lead") or again.get("suggested")


async def test_duplicates_are_cleared_before_a_unique_index_is_built():
    from app.db.indexes import _dedupe
    db = get_db()
    await db.scratch_seen.insert_many([{"_id": "a", "workspace_id": "w", "key": "k"}, {"_id": "b", "workspace_id": "w", "key": "k"},
                                       {"_id": "c", "workspace_id": "w", "key": "other"}])
    await _dedupe(db, "scratch_seen", ["workspace_id", "key"])
    assert sorted(d["_id"] for d in await db.scratch_seen.find({}).to_list(None)) == ["a", "c"]


async def test_the_kickoff_is_claimed_once_and_its_research_is_queued_once(monkeypatch):
    import asyncio
    from app.core.context import system_ctx
    from app.domain.workspace import kickoff as K
    c, ws = await office_owner()
    w = await get_db().workspaces.find_one({})
    await get_db().workspaces.update_one({"_id": w["_id"]}, {"$set": {"setup.brief": {"proof": [], "plan": {}, "first_actions": []}}})
    ctx = system_ctx(w["_id"])
    await asyncio.gather(K.kickoff(ctx, {}), K.kickoff(ctx, {}))
    assert await get_db().agent_runs.count_documents({"workspace_id": w["_id"], "trigger.kind": "brief_kickoff"}) == 1
    queued = await get_db().research_runs.count_documents({"workspace_id": w["_id"]})
    await K.kickoff(ctx, {})                         # handled again later: nothing new is started or paid for
    assert await get_db().research_runs.count_documents({"workspace_id": w["_id"]}) == queued and queued >= 1


def test_the_model_reads_rupees_never_paise():
    from app.agents.runtime import rupees
    seen = rupees({"overdue": [{"project": "Neel Shah", "amount_paise": 5000000, "paid_paise": 0}],
                   "invoices": [{"number": "INV/1", "totals": {"due": 7500000, "paid": 0}}], "count": 2})
    assert seen["overdue"][0]["amount"] == "₹50,000" and "amount_paise" not in seen["overdue"][0]
    assert seen["invoices"][0]["totals"]["due"] == "₹75,000" and seen["count"] == 2


async def test_leads_up_to_today_include_todays_leads():
    from app.core.util import IST, now
    c, ws = await office_owner()
    await act(c, "projects.create", {"name": "Today's lead", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    today = now().astimezone(IST).date().isoformat()
    r = await act(c, "projects.search", {"created_from": today, "created_to": today})
    assert any(i["name"] == "Today's lead" for i in r["items"])
