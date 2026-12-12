"""One card per person, from the first WhatsApp to the call write-up and the proposal (staging test, 9 Dec 2026)."""
from datetime import timedelta

from app.core.context import system_ctx
from app.core.util import IST, now
from app.db import get_db
from tests.conftest import act, client
from tests.test_consultants_office import office_owner


async def _wa_lead(ctx, ref="m1", chat="lid-1"):
    from app.domain.sales import hub
    return await hub.intake(ctx, "whatsapp", ref, "Hi, I'd like help with my sales. What are your fees?", name="",
                            phone="", route={"chat_id": chat})


async def _setup():
    c, ws = await office_owner()
    w = await get_db().workspaces.find_one({"slug": ws["slug"]}) if ws.get("slug") else await get_db().workspaces.find_one({})
    await get_db().connections.insert_one({"_id": "wa-own", "workspace_id": w["_id"], "provider": "whatsapp_own", "status": "ok",
                                           "unipile_account_id": "acc", "created_at": now() - timedelta(days=3), "deleted_at": None})
    return c, w, system_ctx(w["_id"])


async def test_a_second_whatsapp_from_the_same_hidden_number_lands_on_the_same_card():
    c, w, ctx = await _setup()
    first = await _wa_lead(ctx, "m1")
    again = await _wa_lead(ctx, "m2")
    assert first.get("lead") and again.get("filed") == first["lead"]
    assert await get_db().projects.count_documents({"workspace_id": w["_id"]}) == 1


async def _book(ws_slug, st, body):
    pub = client()
    day = now().astimezone(IST).replace(hour=0, minute=0) + timedelta(days=2)
    slot = (await pub.get(f"/api/public/{ws_slug}/book/{st['slug']}/slots", params={"date_from": day.isoformat()})).json()[0]
    return await pub.post(f"/api/public/{ws_slug}/book/{st['slug']}", json=dict(body, start=slot))


async def test_the_booking_link_in_our_reply_books_onto_that_enquiry_and_confirms_in_their_chat():
    from app.domain.documents.merge import build
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    pr = await ctx.data.projects.get(pid)
    link = (await build(ctx, pr))["booking.link"]
    assert "?r=" in link and pid not in link
    r = link.split("?r=")[1]
    st = next(t for t in await act(c, "session_types.list") if t["key"] == "discovery")
    await get_db().connections.insert_one({"_id": "gm", "workspace_id": w["_id"], "provider": "gmail", "user_id": st["host_ids"][0],
                                           "account": "me@practice.in", "deleted_at": None})     # the calendar that makes the Meet link
    got = (await client().get(f"/api/public/{w['slug']}/book/{st['slug']}", params={"r": r})).json()
    assert got["known"] is not None
    res = await _book(w["slug"], st, {"contact": {"name": "Meera Iyer", "phone": "9833077001", "email": "meera@firm.in"}, "r": r})
    assert res.status_code == 200, res.text
    assert await get_db().projects.count_documents({"workspace_id": w["_id"]}) == 1      # no second card
    s = await get_db().sessions.find_one({"project_id": pid})
    assert s and s["meet_link"] and res.json()["session"]["meet_link"] == s["meet_link"]
    contact = await ctx.data.contacts.get(pr["contact_ids"][0])
    assert contact["email"] == "meera@firm.in" and contact["phone"]
    wa = await get_db().messages.find_one({"project_id": pid, "channel": "whatsapp", "kind": "booking"})
    assert wa and wa["status"] != "failed" and s["meet_link"] in (wa.get("body_text") or " ".join(map(str, wa.get("wa_params") or [])))
    assert "whatsapp" in res.json()["session"]["confirmations"]


async def test_a_booking_link_from_another_practice_never_reaches_this_one():
    c, w, ctx = await _setup()
    other = system_ctx("someone-else")
    await other.data.projects.insert({"name": "Theirs", "contact_ids": ["x"], "book_token": "tok-other"})
    st = next(t for t in await act(c, "session_types.list") if t["key"] == "discovery")
    res = await _book(w["slug"], st, {"contact": {"name": "Asha", "phone": "9833077002"}, "r": "tok-other"})
    assert res.status_code == 200, res.text
    s = await get_db().sessions.find_one({"workspace_id": w["_id"]})
    assert s and (await get_db().projects.find_one({"_id": s["project_id"]}))["workspace_id"] == w["_id"]
    assert (await get_db().projects.find_one({"book_token": "tok-other"}))["name"] == "Theirs"


async def test_a_call_is_always_written_up_with_its_transcript_and_then_the_proposal_starts(monkeypatch):
    from app.agents import defs
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    sid = "sess-1"
    await ctx.data.sessions.insert({"_id": sid, "project_id": pid, "type_key": "discovery", "start": now() - timedelta(hours=1),
                                    "end": now() - timedelta(minutes=30), "status": "booked", "contact_id": "x",
                                    "notetaker": {"bot_id": "b1", "written": True, "transcript": "Client: We need a sales playbook.\nConsultant: I'll send the proposal today."}})
    run = {"_id": "run-1", "project_id": pid, "tool_calls": [],                 # the model ended without saving notes
           "trigger": {"kind": "event", "event": "session.ended", "payload": {"session_id": sid}}}
    await defs.meeting_after(ctx, run, None)
    await defs.meeting_after(ctx, run, None)        # a retry never writes it twice
    mn = await ctx.data.meeting_notes.find({"session_id": sid})
    assert len(mn) == 1 and "sales playbook" in mn[0]["transcript"]
    assert await ctx.data.notes.find_one({"project_id": pid, "kind": "call"})
    ev = await get_db().events.find_one({"type": "meeting.written_up", "project_id": pid})
    assert ev and ev["payload"]["type_key"] == "discovery"
    out = await act(c, "sessions.recording", {"id": sid})
    assert "sales playbook" in out["transcript"]


async def test_the_proposal_is_never_drafted_from_the_enquiry_while_the_call_is_unwritten(monkeypatch):
    """Pressed during or right after the call: never a proposal from the enquiry. While the call is on it waits (said
    plainly, not handed to the model); once the recording is in, the call is written up first and the proposal follows."""
    from app.agents.defs import _proposal_scripted, proposal_plan
    from app.integrations import vendors
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    await ctx.data.sessions.insert({"_id": "sess-2", "project_id": pid, "type_key": "discovery", "start": now() - timedelta(minutes=10),
                                    "end": now() + timedelta(minutes=20), "status": "booked", "notetaker": {"bot_id": "b2"}})

    async def in_call(bot_id):
        return {"code": "in_call_recording", "sub_code": None, "since": None, "recorded": True}
    monkeypatch.setattr(vendors, "meetbot_state", in_call)
    calls, summary = await proposal_plan(ctx, {}, {}, "", pid, None)
    assert calls == [[]] and "still going" in summary and _proposal_scripted({}, calls)
    assert not await ctx.data.meeting_notes.find_one({"session_id": "sess-2"})

    async def done(bot_id):
        return {"code": "done", "sub_code": None, "since": None, "recorded": True}
    monkeypatch.setattr(vendors, "meetbot_state", done)
    calls, summary = await proposal_plan(ctx, {}, {}, "", pid, None)
    assert calls == [[]] and "Wrote up the call" in summary
    s = await ctx.data.sessions.get("sess-2")
    assert s["notetaker"]["written"] and s["ended_emitted"] and s["status"] == "completed"           # ended now, not at 20 min
    assert await ctx.data.meeting_notes.find_one({"session_id": "sess-2"})
    assert await get_db().events.find_one({"type": "meeting.written_up", "project_id": pid})          # the proposal follows from this


async def test_a_one_word_enquiry_is_not_given_a_low_score():
    from app.agents.defs import lead_plan
    c, w, ctx = await _setup()
    from app.domain.sales import hub
    pid = (await hub.intake(ctx, "whatsapp", "m9", "Hi", name="", phone="", route={"chat_id": "lid-9"}))["lead"]
    calls, summary = await lead_plan(ctx, {}, {"kind": "automation"}, "", pid, None)
    note = next(a for t, a in calls if t == "notes.add")["text"]
    assert note.startswith("Lead score") and "too early" in note and "/100" not in note
    assert "too early" in summary


async def test_a_draft_the_consultant_asked_for_replaces_the_one_waiting():
    from app.domain.workspace.approvals import create_approval
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    a1 = await create_approval(ctx, "messages.send", {"project_id": pid, "channel": "whatsapp", "body": "old"}, {"subject": "x"}, "t", project_id=pid)
    a2 = await create_approval(ctx, "messages.send", {"project_id": pid, "channel": "whatsapp", "body": "new"}, {"subject": "y"}, "t",
                               project_id=pid, replace_waiting=True)
    assert (await get_db().approvals.find_one({"_id": a1["_id"]}))["status"] == "skipped"
    assert (await get_db().approvals.find_one({"_id": a2["_id"]}))["status"] == "pending"
    assert a2["replaced"] == ["x"]          # what the employee is told it replaced, and nothing else


async def test_the_weekly_job_never_makes_a_second_set_of_posts_for_the_same_week(monkeypatch):
    from app.domain.authority import content_studio
    from app.domain.authority.content import week_of
    from app.workers import jobs
    c, w, ctx = await _setup()
    await get_db().workspaces.update_one({"_id": w["_id"]}, {"$set": {"setup.brief": {"positioning": "x"}}})
    await ctx.data.content_pieces.insert({"week": week_of(), "status": "draft", "title": "Made at kickoff", "body": "b"})
    started = []

    async def fake_start(cx, wait=False):
        started.append(cx.ws_id)
    monkeypatch.setattr(content_studio, "start", fake_start)
    await jobs.j_content_weekly()
    assert w["_id"] not in started


async def test_a_draft_for_a_different_file_is_never_withdrawn():
    from app.domain.workspace.approvals import create_approval
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    a1 = await create_approval(ctx, "files.send", {"id": "contract-1", "channel": "email"}, {"subject": "x"}, "t", project_id=pid)
    a2 = await create_approval(ctx, "files.send", {"id": "proposal-1", "channel": "email"}, {"subject": "y"}, "t", project_id=pid,
                               replace_waiting=True)
    for a in (a1, a2):
        assert (await get_db().approvals.find_one({"_id": a["_id"]}))["status"] == "pending"


async def test_notes_pasted_after_the_notetaker_failed_still_start_the_proposal():
    from app.agents import defs
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    await ctx.data.sessions.insert({"_id": "sess-3", "project_id": pid, "type_key": "discovery", "start": now() - timedelta(hours=2),
                                    "end": now() - timedelta(hours=1), "status": "booked", "notetaker": {"bot_id": "b3", "written": True, "gave_up": True}})
    await ctx.data.notes.insert({"project_id": pid, "kind": "meeting", "text": "They want a delivery playbook; budget about 3 lakh; decide by Friday."})
    run = {"_id": "run-3", "project_id": pid, "tool_calls": [{"tool": "notes.add", "input": {"text": "Summary: playbook, 3 lakh."}, "result": "{}"}],
           "trigger": {"kind": "upload", "event": "session.ended", "payload": {}}}
    await defs.meeting_after(ctx, run, None)
    mn = await ctx.data.meeting_notes.find_one({"session_id": "sess-3"})
    assert mn and "delivery playbook" in mn["transcript"]
    ev = await get_db().events.find_one({"type": "meeting.written_up", "project_id": pid})
    assert ev and ev["payload"]["type_key"] == "discovery"
    calls, summary = await defs.proposal_plan(ctx, {}, {}, "", pid, None)
    assert calls, summary            # the proposal is planned, not waiting


async def test_the_book_sweep_stops_retrying_after_three_failures_in_a_row():
    from app.workers.jobs import _book_stuck
    c, w, ctx = await _setup()
    for i in range(3):
        await get_db().research_runs.insert_one({"_id": f"r{i}", "workspace_id": w["_id"], "kind": "book_notes", "status": "failed",
                                                 "started_at": now() - timedelta(minutes=30 - i), "finished_at": now() - timedelta(minutes=29 - i)})
    assert await _book_stuck(w["_id"]) and await _book_stuck(w["_id"])
    assert await get_db().notifications.count_documents({"workspace_id": w["_id"], "body": {"$regex": "Book and PR Manager"}}) == 1
    await get_db().research_runs.insert_one({"_id": "r9", "workspace_id": w["_id"], "kind": "book_notes", "status": "done",
                                             "started_at": now(), "finished_at": now()})
    assert not await _book_stuck(w["_id"])


async def test_the_proposal_shows_it_was_started_by_the_coordinator_after_the_call_notes():
    """Hand-offs are saved on the work itself: an event raised while an employee's work is handled carries that
    employee, and the run it sets off says who started it and why (Team page, Employee page, the client's relay)."""
    from app.agents import defs
    from app.agents.activity import caused_by
    from app.automations.engine import handle_event
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    sid = "sess-2"
    await ctx.data.sessions.insert({"_id": sid, "project_id": pid, "type_key": "discovery", "start": now() - timedelta(hours=1),
                                    "end": now() - timedelta(minutes=30), "status": "booked", "contact_id": "x",
                                    "notetaker": {"bot_id": "b2", "written": True, "transcript": "Client: We need a pricing review."}})
    run = {"_id": "run-2", "project_id": pid, "tool_calls": [], "trigger": {"kind": "event", "event": "session.ended", "payload": {"session_id": sid}}}
    with caused_by("meeting"):
        await defs.meeting_after(ctx, run, None)
    ev = await get_db().events.find_one({"type": "meeting.written_up", "project_id": pid})
    assert ev["actor"] == "agent:meeting"
    await handle_event(ev)
    prop = await ctx.data.agent_runs.find_one({"agent": "proposal", "project_id": pid})
    assert prop and prop["caused_by"] == "meeting" and prop["reason"] == "the call notes were ready", prop
    hand = await ctx.data.agent_events.find_one({"kind": "handoff", "to": "proposal"})
    assert hand and hand["agent"] == "meeting"
    runs = await act(c, "agents.list")
    shown = next(a for a in runs["agents"] if a["agent"] == "proposal")["runs"]
    assert shown and shown[0]["caused_by"] == "meeting"


async def test_the_system_or_a_person_is_never_shown_as_the_employee_who_handed_work_on():
    """Events raised by the system (a call's end, a journey move) or by a person start employees with no "Started by"."""
    from app.automations.engine import handle_event
    from app.core.events import emit
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    sid = "sess-3"
    await ctx.data.sessions.insert({"_id": sid, "project_id": pid, "type_key": "discovery", "start": now() - timedelta(hours=1),
                                    "end": now() - timedelta(minutes=30), "status": "completed", "contact_id": "x", "notetaker": {"status": "off"}})
    await emit(ctx, "session.ended", {"session_id": sid, "type_key": "discovery"}, pid)
    for ev in await get_db().events.find({"workspace_id": w["_id"], "processed": False}).to_list(None):
        await handle_event(ev)
    runs = await ctx.data.agent_runs.find({"project_id": pid})
    assert runs and all(r.get("caused_by") in (None, "meeting", "lead", "proposal", "followup") for r in runs), [r.get("caused_by") for r in runs]
    assert not await ctx.data.agent_events.find_one({"kind": "handoff", "agent": {"$in": ["system", "user", "client"]}})
    assert not await get_db().events.find_one({"actor": {"$in": ["agent:system", "agent:user", "agent:client"]}})


async def test_after_a_later_client_call_the_followup_executive_drafts_the_recap_with_next_steps():
    from app.automations.engine import handle_event
    from app.core.events import emit
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    contact_id = (await ctx.data.projects.get(pid))["contact_ids"][0]
    await ctx.data.contacts.update({"_id": contact_id}, {"email": "client@firm.in", "first_name": "Ravi"})
    await ctx.data.projects.update({"_id": pid}, {"journey": {"step": "delivery", "status": "active", "steps": {}}})
    await ctx.data.sessions.insert({"_id": "sess-4", "project_id": pid, "type_key": "review", "start": now() - timedelta(hours=1),
                                    "end": now() - timedelta(minutes=30), "status": "completed", "contact_id": contact_id})
    await ctx.data.meeting_notes.insert({"project_id": pid, "session_id": "sess-4", "summary": "Next steps: Ravi shares the Q3 numbers by Friday."})
    await emit(ctx, "meeting.written_up", {"session_id": "sess-4", "type_key": "review"}, pid)
    ev = await get_db().events.find_one({"type": "meeting.written_up", "project_id": pid})
    await handle_event(ev)
    run = await ctx.data.agent_runs.find_one({"agent": "followup", "project_id": pid})
    assert run and run["reason"] == "the call notes were ready", run
    a = await ctx.data.approvals.find_one({"project_id": pid, "action": "messages.send", "agent": "followup"})
    assert a, run["summary"]
    assert not await ctx.data.agent_runs.find_one({"agent": "proposal", "project_id": pid})      # no proposal for a later call


def _call(outcome, **kw):
    return {"call": dict({"summary": "We talked about the sales team.", "decisions": [], "next_steps": [], "outcome_why": "",
                          "facts": {"problem": "Sales depend on the founder", "budget": "", "timeline": "", "decision_makers": "", "objections": ""},
                          "follow_up_on": "", "proposal_brief": "", "outcome": outcome}, **kw)}


async def _written_up(ctx, pid, sid, plan):
    from app.agents import defs
    from app.automations.engine import handle_event
    await ctx.data.sessions.insert({"_id": sid, "project_id": pid, "type_key": "discovery", "start": now() - timedelta(hours=1),
                                    "end": now() - timedelta(minutes=30), "status": "completed",
                                    "notetaker": {"bot_id": "b-" + sid, "written": True, "transcript": "Client: We need help with sales."}})
    run = {"_id": "run-" + sid, "project_id": pid, "tool_calls": [], "trigger": {"kind": "event", "event": "session.ended", "payload": {"session_id": sid}}}
    await defs.meeting_after(ctx, run, ([], "", plan))
    await handle_event(await get_db().events.find_one({"type": "meeting.written_up", "project_id": pid}))


async def test_a_not_now_call_gets_a_kind_note_and_a_check_back_date_never_a_proposal():
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    contact_id = (await ctx.data.projects.get(pid))["contact_ids"][0]
    await ctx.data.contacts.update({"_id": contact_id}, {"email": "ravi@firm.in", "first_name": "Ravi"})
    await _written_up(ctx, pid, "s-later", _call("follow_up_later", follow_up_on="2027-02-01", outcome_why="Let's revisit after Q4"))
    pr = await ctx.data.projects.get(pid)
    assert pr["follow_up_at"].strftime("%Y-%m-%d") == "2027-02-01" and pr["call_facts"]["outcome"] == "follow_up_later"
    assert not await ctx.data.agent_runs.find_one({"agent": "proposal", "project_id": pid})
    assert await ctx.data.approvals.find_one({"project_id": pid, "agent": "followup", "action": "messages.send"})
    mn = await ctx.data.meeting_notes.find_one({"session_id": "s-later"})
    assert mn["outcome"] == "follow_up_later" and mn["facts"]["problem"]


async def test_a_call_that_asks_for_a_proposal_starts_the_proposal_even_on_a_later_call():
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    await ctx.data.projects.update({"_id": pid}, {"journey": {"step": "delivery", "status": "active", "steps": {}}})
    await _written_up(ctx, pid, "s-prop", _call("proposal", proposal_brief="Level 2, a sales playbook over 3 months"))
    run = await ctx.data.agent_runs.find_one({"agent": "proposal", "project_id": pid})
    assert run and run["reason"] == "the call notes were ready"


async def test_the_morning_check_back_comes_on_the_promised_day_and_not_as_a_went_quiet_nudge():
    from app.agents.defs import followup_plan
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    contact_id = (await ctx.data.projects.get(pid))["contact_ids"][0]
    await ctx.data.contacts.update({"_id": contact_id}, {"email": "ravi@firm.in", "first_name": "Ravi"})
    await ctx.data.projects.update({"_id": pid}, {"follow_up_at": now() + timedelta(days=20), "last_activity_at": now() - timedelta(days=10)})
    calls, _ = await followup_plan(ctx, {}, {"kind": "schedule"}, "", None, None)
    assert not [x for x in calls if x[1].get("project_id") == pid]                       # not before the day they asked for
    await ctx.data.projects.update({"_id": pid}, {"follow_up_at": now() - timedelta(hours=1)})
    calls, _ = await followup_plan(ctx, {}, {"kind": "schedule"}, "", None, None)
    assert [x for x in calls if x[1].get("project_id") == pid]
    assert (await ctx.data.projects.get(pid))["follow_up_at"] is None                    # once, as promised


async def test_with_no_levels_the_proposal_is_built_from_the_fees_said_on_the_call_and_never_invents_one():
    """Staging, 10 Dec: tiers offered on the call (Rs 1, 2 and 3 lakh), the client chose tier 2, and the practice had no
    levels. The proposal carries those options, the chosen one first, at the fees said; a fee nobody said is refused."""
    from app.agents.defs import _proposal_scripted, proposal_plan
    c, w, ctx = await _setup()
    await get_db().workspaces.update_one({"_id": w["_id"]}, {"$set": {"levels": []}})
    pid = (await _wa_lead(ctx))["lead"]
    opts = [{"name": "Tier 1", "fee_rupees": 100000, "what": "A roadmap", "weeks": 0, "chosen": False},
            {"name": "Tier 2", "fee_rupees": 200000, "what": "Roadmap and 8 weeks of support", "weeks": 8, "chosen": True},
            {"name": "Tier 3", "fee_rupees": 900000, "what": "Made up", "weeks": 0, "chosen": False}]           # nobody said 9 lakh
    await ctx.data.meeting_notes.insert({"project_id": pid, "session_id": "s-t", "summary": "Ritesh chose tier 2.", "facts": {"problem": "where to start"},
                                         "transcript": "Consultant: Tier 1 is 1 lakh, tier 2 is 2 lakhs, tier 3 is 3 lakhs.\nRitesh: Tier 2 suits me.",
                                         "options": opts, "outcome": "proposal"})
    rounds, summary = await proposal_plan(ctx, {}, {"kind": "event", "event": "meeting.written_up"}, "", pid, None)
    assert _proposal_scripted({}, rounds) and rounds[0][0][0] == "proposals.from_call"
    f = await act(c, "proposals.from_call", {"project_id": pid, "session_id": "s-t", "intro": "You want to know where to start."})
    items = next(b["items"] for pg in f["pages"] for b in pg["blocks"] if b["type"] == "services")
    assert [(i["name"], i["price_paise"]) for i in items] == [("Tier 2", 20000000), ("Tier 1", 10000000)]
    await ctx.data.meeting_notes.update({"session_id": "s-t"}, {"options": [dict(opts[2], chosen=True)]})
    await act(c, "proposals.from_call", {"project_id": pid, "session_id": "s-t"}, status=400)


async def test_with_no_levels_and_no_fee_said_the_automatic_proposal_says_what_is_missing():
    from app.agents.defs import _proposal_scripted, proposal_plan
    c, w, ctx = await _setup()
    await get_db().workspaces.update_one({"_id": w["_id"]}, {"$set": {"levels": []}})
    pid = (await _wa_lead(ctx))["lead"]
    rounds, summary = await proposal_plan(ctx, {}, {"kind": "event", "event": "meeting.written_up"}, "", pid, None)
    assert rounds == [[]] and _proposal_scripted({}, rounds) and "Settings › Levels" in summary


async def test_proposals_from_another_practices_call_are_not_reachable():
    c, w, ctx = await _setup()
    other = system_ctx("someone-else")
    theirs = await other.data.projects.insert({"name": "Theirs", "contact_ids": ["x"]})
    await other.data.meeting_notes.insert({"project_id": theirs["_id"], "transcript": "Fee is 2 lakhs.",
                                           "options": [{"name": "A", "fee_rupees": 200000, "what": "", "weeks": 0, "chosen": True}]})
    await act(c, "proposals.from_call", {"project_id": theirs["_id"]}, status=404)


async def test_a_left_behind_draft_never_blocks_the_proposal_but_one_waiting_for_the_ok_does():
    from app.agents.defs import _proposal_waiting
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    f = await ctx.data.client_files.insert({"project_id": pid, "title": "Proposal for Ritesh", "status": "draft", "kind": "file", "pages": []})
    assert await _proposal_waiting(ctx, await ctx.data.projects.get(pid)) is None
    await ctx.data.approvals.insert({"status": "pending", "action": "files.send", "args": {"id": f["_id"]}, "project_id": pid})
    from app.domain.journey.journey import is_proposal
    if is_proposal(f):
        assert (await _proposal_waiting(ctx, await ctx.data.projects.get(pid)))["_id"] == f["_id"]


async def test_a_proposal_reaches_a_whatsapp_lead_with_a_hidden_number_in_their_chat():
    """Staging, 10 Dec: the founder wants proposals on WhatsApp. A lead who wrote from WhatsApp with a hidden number
    (no phone, no email) gets the proposal link in that chat, on the consultant's own number."""
    from app.domain.revenue.levels import practice_levels
    c, w, ctx = await _setup()
    pid = (await _wa_lead(ctx))["lead"]
    assert len(practice_levels(await ctx.ws())) >= 3
    f = await act(c, "proposals.three_levels", {"project_id": pid, "intro": "You want a repeatable sales process."})
    await act(c, "files.send", {"id": f["id"], "channel": "both"})
    m = await get_db().messages.find_one({"project_id": pid, "channel": "whatsapp", "kind": "file"})
    assert m and m["status"] != "failed"


async def test_a_send_that_would_reach_no_one_is_refused_not_marked_sent():
    c, w, ctx = await _setup()
    contact = await ctx.data.contacts.insert({"name": "Nobody", "first_name": "No"})
    pr = await ctx.data.projects.insert({"name": "Nobody", "contact_ids": [contact["_id"]]})
    from app.domain.revenue.levels import practice_levels
    assert len(practice_levels(await ctx.ws())) >= 3
    f = await act(c, "proposals.three_levels", {"project_id": pr["_id"]})
    r = await act(c, "files.send", {"id": f["id"], "channel": "both"}, status=400)
    assert "no way to reach" in str(r)
    assert (await ctx.data.client_files.get(f["id"]))["status"] == "draft"


async def test_the_signed_in_notetaker_is_invited_to_the_meet_and_signs_in(monkeypatch):
    from app.core import settings
    from app.integrations import vendors
    assert vendors.calendar_guests(["a@x.in", ""], True) == ["a@x.in"]                    # off until it's set up
    monkeypatch.setattr(settings, "NOTETAKER_GUEST_EMAIL", "notetakers@bots.example")
    assert vendors.calendar_guests(["a@x.in"], True) == ["a@x.in", "notetakers@bots.example"]
    assert vendors.calendar_guests(["a@x.in"], False) == ["a@x.in"]                       # no Meet, no notetaker guest
