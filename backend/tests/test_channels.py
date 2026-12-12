"""Every channel into one hub: the consultant's own WhatsApp (Unipile), Instagram DMs and mail (Composio).
A new enquiry becomes a lead the Lead Manager answers on the channel it came in on; a client's message lands on their thread."""
from conftest import act, client, login
from app.core.context import system_ctx
from app.db import get_db
from app.domain.sales.hub import intake
from app.integrations import composio, composio_channels
from test_consultants_office import approve, office_jobs, office_owner, pending


async def _own_whatsapp(c):
    ws = await act(c, "workspace.get")
    r = await c.get("/api/connect/whatsapp_own/start")
    url = r.json()["url"]
    assert "/api/connect/whatsapp_own/callback?account_id=" in url and "state=" in url
    back = await c.get(url[url.index("/api/"):])
    assert back.status_code in (302, 307) and "connected=whatsapp" in back.headers["location"]
    assert "connect=failed" in (await c.get(url[url.index("/api/"):])).headers["location"]      # the state is single use
    conn = await get_db().connections.find_one({"workspace_id": ws["id"], "provider": "whatsapp_own"})
    assert conn and conn["via"] == "unipile"
    return ws, conn


def wa(conn, mid, text, phone="919811100001", name="Ravi Kulkarni", **extra):
    chat = extra.pop("chat_id", f"{phone}@s.whatsapp.net")
    return {"id": "evt_" + mid, "type": "message.new", "account_id": conn["unipile_account_id"], "account_provider": "whatsapp",
            "payload": {"id": mid, "object": "Message", "chat_id": chat, "sender_id": f"{phone}@s.whatsapp.net", "text": text,
                        "is_sender": extra.pop("is_sender", False), "sender": {"id": f"{phone}@s.whatsapp.net", "display_name": name}}}


async def hook(body):
    """Unipile posts the event; the worker sorts it a few seconds later (jobs.j_inbound)."""
    from app.workers.jobs import j_inbound
    r = (await client().post("/api/hooks/unipile/event", json=body)).json()
    await j_inbound()
    return r


async def test_a_whatsapp_enquiry_to_the_consultants_number_is_answered_from_that_number():
    c, _ = await office_owner("+919822200501")
    ws, conn = await _own_whatsapp(c)
    await hook(wa(conn, "m1", "Hi, we run 3 clinics and collections take 90 days. Can we talk?"))
    pr = await get_db().projects.find_one({"workspace_id": ws["id"], "via": "inbox"})
    assert pr and pr["reply_route"] == {"chat_id": "919811100001@s.whatsapp.net", "channel": "whatsapp"}
    await hook(wa(conn, "m1", "same again"))
    assert await get_db().projects.count_documents({"workspace_id": ws["id"], "via": "inbox"}) == 1
    await office_jobs()
    ap = [a for a in await pending(c, "messages.send") if a["project_id"] == pr["_id"]]
    assert ap and ap[0]["args"]["channel"] == "whatsapp" and "wa_template" not in ap[0]["args"]      # free text, from their own number
    await approve(c, ap[0])
    m = await get_db().messages.find_one({"project_id": pr["_id"], "direction": "out", "channel": "whatsapp"})
    assert m["status"] in ("sent", "delivered") and m["via"] == "whatsapp_own"


async def test_own_messages_groups_and_unknown_numbers_are_left_alone():
    c, _ = await office_owner("+919822200502")
    ws, conn = await _own_whatsapp(c)
    assert (await hook(wa(conn, "m2", "Sent by me", is_sender=True))).get("own")
    assert (await hook(wa(conn, "m3", "hello all", chat_id="12036302@g.us"))).get("group")
    assert (await hook(dict(wa(conn, "m4", "hi"), account_id="someone-else")))["matched"] == 0
    assert await get_db().projects.count_documents({"workspace_id": ws["id"], "via": "inbox"}) == 0


async def test_a_clients_message_lands_on_their_thread_not_a_new_lead():
    c, _ = await office_owner("+919822200503")
    ws, conn = await _own_whatsapp(c)
    out = await act(c, "leads.create", {"name": "Meera Shah", "phone": "+919811100009", "message": "Need help"})
    pid = out.get("project_id") or out["project"]["id"]
    await hook(wa(conn, "m5", "Sharing the numbers now", phone="919811100009"))
    assert await get_db().messages.find_one({"project_id": pid, "direction": "in", "body_text": "Sharing the numbers now"})


async def test_a_lead_who_writes_again_to_book_a_call_gets_a_reply_in_approvals():
    c, _ = await office_owner("+919822200506")
    ws, conn = await _own_whatsapp(c)
    await hook(wa(conn, "m6", "Hi, we run 3 clinics and collections take 90 days. Can we talk?", phone="919811100011"))
    pr = await get_db().projects.find_one({"workspace_id": ws["id"], "via": "inbox"})
    await office_jobs()
    first = [a for a in await pending(c, "messages.send") if a["project_id"] == pr["_id"]]
    assert len(first) == 1
    # Later, before anyone answered, they write again asking for a call: it used to sit on the thread with no reply.
    await hook(wa(conn, "m7", "Following up, can we book a call this week to discuss your fees?", phone="919811100011"))
    assert await get_db().projects.count_documents({"workspace_id": ws["id"], "via": "inbox"}) == 1
    await office_jobs()
    now_waiting = [a for a in await pending(c, "messages.send") if a["project_id"] == pr["_id"]]
    assert len(now_waiting) == 1 and now_waiting[0]["id"] != first[0]["id"]      # the new reply replaced the older one
    assert now_waiting[0]["args"]["channel"] == "whatsapp" and now_waiting[0]["why"] == "They wrote again"
    old = await get_db().approvals.find_one({"_id": first[0]["id"]})
    assert old["status"] == "skipped" and old["replaced_by"] == now_waiting[0]["id"]
    # A plain thank-you is not about working together: nothing new is drafted, and the project says why.
    await hook(wa(conn, "m8", "ok thx 👍", phone="919811100011"))
    await office_jobs()
    assert [a["id"] for a in await pending(c, "messages.send") if a["project_id"] == pr["_id"]] == [now_waiting[0]["id"]]
    assert await get_db().activity.find_one({"project_id": pr["_id"], "text": {"$regex": "^Lead Manager read their new message: not about"}})


async def test_a_disconnected_whatsapp_tells_the_consultant():
    c, _ = await office_owner("+919822200504")
    ws, conn = await _own_whatsapp(c)
    await hook({"type": "account.status.disconnected", "account_id": conn["unipile_account_id"], "payload": {"timestamp": "2026-12-08T10:00:00Z"}})
    assert (await get_db().connections.find_one({"_id": conn["_id"]}))["status"] == "disconnected"
    assert await get_db().notifications.find_one({"workspace_id": ws["id"], "kind": "connection"})


async def test_instagram_and_email_enquiries_and_newsletters():
    c, _ = await office_owner("+919822200505")
    ws = await act(c, "workspace.get")
    ctx = system_ctx(ws["id"])
    news = await intake(ctx, "email", "e1", "This week's offers, unsubscribe below", name="Shop", email="news@shop.example", subject="Big sale")
    assert news.get("suggested")
    mail = await intake(ctx, "email", "e2", "We'd like a proposal for our sales team.", name="Anil", email="anil@firm.example", subject="Enquiry")
    assert mail.get("lead")
    ig = await intake(ctx, "instagram", "ig1", "Loved your post. How do you work with clinics?", name="dr.rao", ig_id="ig_123",
                      route={"conversation_id": "conv_1"})
    assert ig.get("lead")
    contact = await get_db().contacts.find_one({"workspace_id": ws["id"], "ig_id": "ig_123"})
    assert contact
    await get_db().connections.insert_one({"_id": "ig_conn", "workspace_id": ws["id"], "user_id": None, "provider": "instagram", "deleted_at": None})
    await office_jobs()
    ap = [a for a in await pending(c, "messages.send") if a["project_id"] == ig["lead"]]
    assert ap and ap[0]["args"]["channel"] == "instagram" and ap[0]["args"]["body"].startswith("Hi")
    await approve(c, ap[0])
    m = await get_db().messages.find_one({"project_id": ig["lead"], "direction": "out", "channel": "instagram"})
    assert m["to"] == "ig_123" and m["status"] in ("sent", "delivered")


async def test_composio_mail_and_calendar_read_their_tools_answers(monkeypatch):
    calls = []

    async def execute(slug, user, account, args, what="LinkedIn"):
        calls.append((slug, account, args))
        if slug == "GMAIL_FETCH_EMAILS":
            return {"messages": [{"messageId": "g1", "threadId": "t1", "sender": "Anil Rao <anil@firm.example>", "subject": "Enquiry",
                                  "preview": {"body": "Can we talk about a proposal?"}}]}
        if slug == "GOOGLECALENDAR_FREE_BUSY_QUERY":
            return {"calendars": {"primary": {"busy": [{"start": "2026-12-10T05:30:00Z", "end": "2026-12-10T06:30:00Z"}]}}}
        return {"id": "x1"}
    monkeypatch.setattr(composio, "execute", execute)
    conn = {"provider": "gmail", "via": "composio", "composio_user": "u", "composio_account_id": "mail_acc", "composio_cal_account_id": "cal_acc"}
    from datetime import datetime, timezone
    mail = await composio_channels.new_mail(conn, datetime(2026, 12, 9, tzinfo=timezone.utc))
    assert mail == [{"id": "g1", "thread_id": "t1", "from": "anil@firm.example", "from_name": "Anil Rao", "subject": "Enquiry",
                     "snippet": "Can we talk about a proposal?"}]
    busy = await composio_channels.busy(conn, datetime(2026, 12, 10, tzinfo=timezone.utc), datetime(2026, 12, 11, tzinfo=timezone.utc))
    assert len(busy) == 1 and calls[-1][1] == "cal_acc"                       # the calendar uses its own Composio account
    r = await composio_channels.send_email(conn, "a@b.example", "Hi", "<p>Hello</p>")
    assert r["status"] == "sent" and calls[-1][0] == "GMAIL_SEND_EMAIL" and calls[-1][2]["recipient_email"] == "a@b.example"


async def test_webhooks_need_the_secret(monkeypatch):
    from app.core import settings
    monkeypatch.setattr(settings, "HOOK_SECRET", "s3cret-hook")
    assert (await client().post("/api/hooks/unipile/event", json={})).status_code == 401


async def test_the_notetakers_transcript_is_written_up_when_recall_says_it_is_ready(monkeypatch):
    import asyncio
    from app.agents.runtime import run_agent
    from app.core.util import now
    from app.integrations import vendors
    c, _ = await office_owner("+919822200506")
    out = await act(c, "leads.create", {"name": "Kiran Rao", "email": "kiran@firm.example", "message": "Need help with collections"})
    pid = out.get("project_id") or out["project"]["id"]
    ws_id = (await get_db().projects.find_one({"_id": pid}))["workspace_id"]
    await get_db().sessions.insert_one({"_id": "s-recall", "workspace_id": ws_id, "project_id": pid, "title": "Call", "start": now(), "end": now(),
                                        "status": "confirmed", "notetaker": {"status": "scheduled", "bot_id": "bot-1"}})
    ready = {"text": ""}

    async def transcript(bot):
        return ready["text"]
    monkeypatch.setattr(vendors, "meetbot_transcript", transcript)
    r = await run_agent(ws_id, "meeting", trigger={"kind": "event", "event": "session.ended", "payload": {"session_id": "s-recall"}}, project_id=pid)
    assert "on its way" in r["summary"]                                     # no 'add your notes' task while Recall is working
    assert not await get_db().tasks.find_one({"workspace_id": ws_id, "title": {"$regex": "Add your notes"}})
    ready["text"] = "Kiran Rao: We lose 40 days on collections.\nAsha: Could you share the aging report by Friday?"
    body = {"event": "transcript.done", "data": {"bot": {"id": "bot-1", "metadata": {}}, "transcript": {"id": "t1"}}}
    assert (await client().post("/api/hooks/meetbot", json=body)).status_code == 200
    for _ in range(50):
        await asyncio.sleep(0.02)
        if await get_db().meeting_notes.find_one({"project_id": pid}):
            break
    assert await get_db().meeting_notes.find_one({"project_id": pid})
    await client().post("/api/hooks/meetbot", json=body)                    # Recall retries: written up once
    assert (await get_db().sessions.find_one({"_id": "s-recall"}))["notetaker"]["written"] is True


async def test_without_a_webhook_the_job_writes_the_call_up_when_the_transcript_is_ready(monkeypatch):
    from app.core.util import now
    from app.integrations import vendors
    from app.workers.jobs import j_notetaker
    c, _ = await office_owner("+919822200507")
    out = await act(c, "leads.create", {"name": "Lata Iyer", "email": "lata@firm.example", "message": "Delivery help"})
    pid = out.get("project_id") or out["project"]["id"]
    ws_id = (await get_db().projects.find_one({"_id": pid}))["workspace_id"]
    await get_db().sessions.insert_one({"_id": "s-poll", "workspace_id": ws_id, "project_id": pid, "title": "Call", "start": now(), "end": now(),
                                        "status": "confirmed", "notetaker": {"status": "scheduled", "bot_id": "bot-2"}})
    ready = {"text": ""}

    async def transcript(bot):
        return ready["text"]
    monkeypatch.setattr(vendors, "meetbot_transcript", transcript)
    assert await j_notetaker() == 0                                         # not ready yet: asked again in 2 minutes
    ready["text"] = "Lata Iyer: Our releases slip every quarter.\nAsha: Could you send the last three release plans?"
    assert await j_notetaker() == 1 and await j_notetaker() == 0            # written up once
    assert await get_db().meeting_notes.find_one({"project_id": pid})


async def test_booking_tool_notices_are_not_enquiries():
    c, _ = await office_owner("+919822200508")
    ws = await act(c, "workspace.get")
    r = await intake(system_ctx(ws["id"]), "email", "e9", "A new event has been scheduled. Invitee: Sibin P Benson",
                     name="Calendly", email="notifications@calendly.com", subject="New Event: Sibin P Benson")
    assert r.get("suggested") and not r.get("lead")


def test_a_handle_gets_a_plain_hello():
    from app.agents.defs import chat_hello
    assert chat_hello("Meera") == "Hi Meera," and chat_hello("abhyankar_shreyas") == "Hi,"


async def test_a_whatsapp_message_the_webhook_missed_is_picked_up_by_the_inbox_check(monkeypatch):
    from app.integrations import unipile
    from app.workers.jobs import j_inbox_finder
    c, _ = await office_owner("+919822200509")
    ws, conn = await _own_whatsapp(c)
    await get_db().connections.update_one({"_id": conn["_id"]}, {"$set": {"lead_finder": True}})
    seen = []

    async def recent(conn_, since):
        seen.append(since)
        return [{"id": "wm1", "chat_id": "abc@lid", "text": "Hi, can you help us cut our cloud bill? Can we talk?", "sender_id": "12345@lid",
                 "name": "Neha Joshi"}]
    monkeypatch.setattr(unipile, "recent_messages", recent)
    await j_inbox_finder()
    await j_inbox_finder()                                                   # the same message twice: one lead
    prs = await get_db().projects.find({"workspace_id": ws["id"], "via": "inbox"}).to_list(None)
    assert len(prs) == 1 and prs[0]["reply_route"] == {"chat_id": "abc@lid", "channel": "whatsapp"}
    await office_jobs()
    ap = [a for a in await pending(c, "messages.send") if a["project_id"] == prs[0]["_id"]]
    assert ap and ap[0]["args"]["channel"] == "whatsapp"
    await approve(c, ap[0])                                                  # no number (WhatsApp hid it): replied in their chat
    m = await get_db().messages.find_one({"project_id": prs[0]["_id"], "direction": "out", "channel": "whatsapp"})
    assert m["to"] == "abc@lid" and m["status"] in ("sent", "delivered")


async def test_research_cut_off_by_a_restart_is_closed_not_left_working():
    from datetime import timedelta
    from app.core.util import now
    from app.workers.jobs import j_research_stale
    db = get_db()
    await db.research_runs.insert_one({"_id": "rr_old", "workspace_id": "w", "agent": "content_strategist", "status": "running",
                                       "started_at": now() - timedelta(minutes=30)})
    await db.research_steps.insert_one({"_id": "rs_old", "workspace_id": "w", "run_id": "rr_old", "seq": 1, "status": "running",
                                        "at": now() - timedelta(minutes=29)})
    await db.research_runs.insert_one({"_id": "rr_new", "workspace_id": "w", "agent": "research", "status": "running", "started_at": now()})
    assert await j_research_stale() == 1
    assert (await db.research_runs.find_one({"_id": "rr_old"}))["status"] == "failed"
    assert (await db.research_runs.find_one({"_id": "rr_new"}))["status"] == "running"


async def slow_work(ctx, trace):        # research work that never ends by itself (the runner tests below)
    import asyncio
    await trace.step("think", "Thinking slowly")
    await asyncio.sleep(3600)


def slow_summary(out):
    return "never"


async def test_research_runs_in_the_worker_and_a_cut_off_run_is_started_again_once(monkeypatch):
    from datetime import timedelta
    from app.core.context import system_ctx
    from app.core.util import now
    from app.domain.authority import research_runs
    from app.workers.jobs import j_research_stale
    from app.workers.research import drain
    db = get_db()
    ctx = system_ctx("w-runner")
    monkeypatch.setitem(research_runs.KINDS, "prospects", ("test_channels", "_quick", "_quick_summary"))
    rid = await research_runs.start(ctx, "research", "Finding targets", "prospects")
    run = await db.research_runs.find_one({"_id": rid})
    assert run["status"] == "running" and run["attempts"] == 0 and run["claimed_until"] is None    # queued, nothing done in the request
    # A worker took it, wrote a step, and died: its lease ran out.
    await db.research_runs.update_one({"_id": rid}, {"$set": {"attempts": 1, "claimed_by": "dead", "claimed_until": now() - timedelta(seconds=1)}})
    await db.research_steps.insert_one({"_id": "s1", "workspace_id": "w-runner", "run_id": rid, "seq": 1, "kind": "call", "label": "Company search",
                                        "status": "running", "at": now()})
    assert await drain("w2") == 1
    run = await db.research_runs.find_one({"_id": rid})
    assert run["status"] == "done" and run["summary"] == "quick" and run["attempts"] == 2 and run["claimed_until"] is None
    steps = await db.research_steps.find({"run_id": rid}).sort("seq", 1).to_list(None)
    assert [s["seq"] for s in steps] == [1, 2, 3] and steps[0]["status"] == "failed" and steps[0]["error"] == "Interrupted"
    assert steps[1]["label"].startswith("Picking this up again")
    # Out of attempts and its worker gone: closed at once, not left 'working'. A run a worker still holds is left alone.
    # (Each in its own practice: one practice runs one search of a kind at a time.)
    gone = await research_runs.start(system_ctx("w-gone"), "research", "Finding targets", "prospects")
    await db.research_runs.update_one({"_id": gone}, {"$set": {"attempts": 2, "claimed_by": "dead", "claimed_until": now() - timedelta(seconds=1)}})
    held = await research_runs.start(system_ctx("w-held"), "research", "Finding targets", "prospects")
    await db.research_runs.update_one({"_id": held}, {"$set": {"attempts": 1, "claimed_by": "alive", "claimed_until": now() + timedelta(seconds=60),
                                                               "started_at": now() - timedelta(minutes=40)}})
    assert await drain("w3") == 0 and await j_research_stale() == 1
    assert (await db.research_runs.find_one({"_id": gone}))["status"] == "failed"
    assert (await db.research_runs.find_one({"_id": held}))["status"] == "running"


async def _quick(ctx, trace):
    await trace.step("think", "Quick look", status="done")
    return {}


def _quick_summary(out):
    return "quick"


async def test_a_stopping_worker_hands_its_research_back_for_the_next_one(monkeypatch):
    import asyncio
    from app.core.context import system_ctx
    from app.domain.authority import research_runs
    from app.workers.research import Runner, drain
    db = get_db()
    monkeypatch.setitem(research_runs.KINDS, "prospects", ("test_channels", "slow_work", "slow_summary"))
    rid = await research_runs.start(system_ctx("w"), "research", "Finding targets", "prospects")
    r = Runner(concurrency=1, worker="w-old").start()
    for _ in range(100):
        if await db.research_steps.count_documents({"run_id": rid}):
            break
        await asyncio.sleep(0.01)
    assert (await db.research_runs.find_one({"_id": rid}))["claimed_by"] == "w-old"
    await r.stop(grace=0)
    run = await db.research_runs.find_one({"_id": rid})
    assert run["status"] == "running" and run["claimed_until"] is None and run["attempts"] == 1    # handed back, not failed
    monkeypatch.setitem(research_runs.KINDS, "prospects", ("test_channels", "_quick", "_quick_summary"))
    assert await drain("w-new") == 1                                                               # the next worker finishes it
    assert (await db.research_runs.find_one({"_id": rid}))["status"] == "done"


async def _composio_conn(c, provider="gmail"):
    from app.core.util import new_id, now
    ws = await act(c, "workspace.get")
    me = await get_db().memberships.find_one({"workspace_id": ws["id"], "role": "owner"})
    conn = {"_id": new_id(), "workspace_id": ws["id"], "user_id": me["user_id"], "provider": provider, "via": "composio",
            "composio_user": "u", "composio_account_id": f"acc_{provider}", "account": "smita@example.com", "lead_finder": True,
            "created_at": now(), "deleted_at": None}
    await get_db().connections.insert_one(conn)
    return ws, conn


async def test_a_revoked_gmail_shows_as_disconnected_and_the_consultant_is_told_once(monkeypatch):
    from app.core.util import AppError
    from app.workers.jobs import j_connection_health
    c, _ = await office_owner("+919822200510")
    ws, conn = await _composio_conn(c, "gmail")
    state = {"answer": ("EXPIRED", "u")}

    async def account(acc):
        a = state["answer"]
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(composio, "configured", lambda: True)
    monkeypatch.setattr(composio, "account", account)
    notes = lambda: get_db().notifications.count_documents({"workspace_id": ws["id"], "kind": "connection"})   # noqa: E731
    assert await j_connection_health() == 1
    row = next(x for x in await act(c, "connections.list") if x["provider"] == "gmail")
    assert row["ok"] is False and await notes() == 1
    assert "Gmail" in (await get_db().notifications.find_one({"workspace_id": ws["id"], "kind": "connection"}))["body"]
    assert await j_connection_health() == 0 and await notes() == 1                     # told once, not every 15 minutes
    state["answer"] = AppError("vendor_failed", "Composio couldn't be reached.", 502)  # can't tell: nothing changes
    assert await j_connection_health() == 0
    state["answer"] = ("ACTIVE", "u")                                                   # linked again on Google's side
    assert await j_connection_health() == 1
    assert next(x for x in await act(c, "connections.list") if x["provider"] == "gmail")["ok"] is True
    state["answer"] = AppError("vendor_failed", "Composio didn't accept the request (404).", 502, {"http_status": 404})
    assert await j_connection_health() == 1                                             # removed in Composio: disconnected
    assert (await get_db().connections.find_one({"_id": conn["_id"]}))["status"] == "disconnected"


async def test_the_inbox_check_marks_a_composio_account_that_needs_renewing(monkeypatch):
    from app.core.util import AppError
    from app.integrations import vendors
    from app.workers.jobs import j_inbox_finder
    c, _ = await office_owner("+919822200511")
    ws, conn = await _composio_conn(c, "instagram")
    monkeypatch.setattr(vendors, "mode", lambda name: "composio" if name == "instagram" else "fake")
    answers = {"err": True}

    async def threads(conn_):
        if answers["err"]:
            raise AppError("reconnect", "Your Instagram connection needs to be renewed. Reconnect it in Settings.", 401)
        return []
    monkeypatch.setattr(composio_channels, "instagram_threads", threads)
    await j_inbox_finder()
    assert (await get_db().connections.find_one({"_id": conn["_id"]}))["status"] == "disconnected"
    assert await get_db().notifications.find_one({"workspace_id": ws["id"], "kind": "connection"})
    answers["err"] = False
    await j_inbox_finder()                                                              # reads again: shown as connected
    assert (await get_db().connections.find_one({"_id": conn["_id"]}))["status"] == "ok"


def test_a_chat_reply_awaiting_approval_is_named_for_its_channel():
    from app.agents.runtime import preview_for
    assert preview_for("messages.send", {"channel": "instagram", "body": "Hi"})["subject"] == "Instagram message"
    assert preview_for("messages.send", {"channel": "whatsapp", "body": "Hi"})["subject"] == "WhatsApp message"
    assert preview_for("messages.send", {"channel": "whatsapp", "wa_template": "general_update"})["subject"] == "general_update"
    assert preview_for("messages.send", {"channel": "email", "subject": "Next steps"})["subject"] == "Next steps"


async def test_whatsapp_sends_from_one_number_are_spaced_across_processes():
    from app.integrations import unipile
    waits = [await unipile.send_slot("acc1") for _ in range(3)]     # three processes asking at once get three slots
    assert waits[0] == 0 and abs(waits[1] - unipile.GAP_S) < 1 and abs(waits[2] - 2 * unipile.GAP_S) < 1
    assert await unipile.send_slot("acc2") == 0                       # another number has its own pace


async def test_whatsapp_unlinks_at_unipile_relinks_as_the_same_account_and_explains_a_duplicate(monkeypatch):
    """Staging, 9 Dec: a number linked yesterday to one practice hung at "Connecting" when scanned for another: a
    disconnect here left it linked at Unipile, so the new link was a duplicate. Now a disconnect unlinks it there too,
    a dropped WhatsApp is linked again as the same account, and a duplicate is cleared or explained."""
    from app.integrations import unipile
    removed = []

    async def remove(acc):
        removed.append(acc)
        return True
    monkeypatch.setattr(unipile, "remove_account", remove)
    c, _ = await office_owner("+919822200530")
    ws, conn = await _own_whatsapp(c)
    acc = conn["unipile_account_id"]

    # It drops: "Link again" asks Unipile to link the same account, not a new one.
    await hook({"type": "account.status.disconnected", "account_id": acc, "payload": {}})
    url = (await c.get("/api/connect/whatsapp_own/start")).json()["url"]
    assert f"account_id={acc}" in url
    back = await c.get(url[url.index("/api/"):])
    assert "connected=whatsapp" in back.headers["location"] and removed == []           # the same account: nothing unlinked
    conn = await get_db().connections.find_one({"workspace_id": ws["id"], "provider": "whatsapp_own"})
    assert conn["unipile_account_id"] == acc and conn["status"] == "ok"

    # Another practice scans the same number: Unipile says it's a duplicate of this practice's account.
    other, _ = await office_owner("+919822200531")
    url = (await other.get("/api/connect/whatsapp_own/start")).json()["url"]
    state = url.split("state=")[1].split("&")[0]
    r = await other.get(f"/api/connect/whatsapp_own/callback?state={state}&error_type=api/already_exists&error_title=Already%20linked&error_detail={acc}")
    assert r.headers["location"].endswith("connect=failed&why=elsewhere")

    # Disconnected here: unlinked at Unipile too, so it can be linked anywhere again.
    await act(c, "connections.disconnect", {"id": conn["_id"]})
    assert removed == [acc]

    # A duplicate no practice holds (left at Unipile by an older disconnect) is cleared, and the consultant told to scan again.
    url = (await other.get("/api/connect/whatsapp_own/start")).json()["url"]
    state = url.split("state=")[1].split("&")[0]
    r = await other.get(f"/api/connect/whatsapp_own/callback?state={state}&error_type=api/already_exists&error_detail=acc_orphan1")
    assert r.headers["location"].endswith("why=cleared") and removed == [acc, "acc_orphan1"]
