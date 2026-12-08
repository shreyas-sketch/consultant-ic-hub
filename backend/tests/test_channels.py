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
    assert "fake-link" in r.json()["url"]
    hook = await client().get(r.json()["url"].replace("http://test", "").split("/api/hooks")[1].join(["/api/hooks", ""]))
    assert hook.status_code in (302, 307)
    conn = await get_db().connections.find_one({"workspace_id": ws["id"], "provider": "whatsapp_own"})
    assert conn and conn["via"] == "unipile"
    return ws, conn


def wa(conn, mid, text, phone="919811100001", name="Ravi Kulkarni", **extra):
    return {"event": "message_received", "account_type": "WHATSAPP", "account_id": conn["unipile_account_id"], "chat_id": "chat_" + phone,
            "message_id": mid, "message": text, "sender": {"attendee_provider_id": f"{phone}@s.whatsapp.net", "attendee_name": name},
            "account_info": {"user_id": "919800000000@s.whatsapp.net"}, **extra}


async def test_a_whatsapp_enquiry_to_the_consultants_number_is_answered_from_that_number():
    c, _ = await office_owner("+919822200501")
    ws, conn = await _own_whatsapp(c)
    h = client()
    r = (await h.post("/api/hooks/unipile/message", json=wa(conn, "m1", "Hi, we run 3 clinics and collections take 90 days. Can we talk?"))).json()
    assert r.get("lead")
    pr = await get_db().projects.find_one({"_id": r["lead"]})
    assert pr["reply_route"] == {"chat_id": "chat_919811100001", "channel": "whatsapp"}
    assert (await h.post("/api/hooks/unipile/message", json=wa(conn, "m1", "same again"))).json().get("skipped") == "seen"
    await office_jobs()
    ap = [a for a in await pending(c, "messages.send") if a["project_id"] == pr["_id"]]
    assert ap and ap[0]["args"]["channel"] == "whatsapp" and "wa_template" not in ap[0]["args"]      # free text, from their own number
    await approve(c, ap[0])
    m = await get_db().messages.find_one({"project_id": pr["_id"], "direction": "out", "channel": "whatsapp"})
    assert m["status"] in ("sent", "delivered") and m["via"] == "whatsapp_own"


async def test_own_messages_groups_and_unknown_numbers_are_left_alone():
    c, _ = await office_owner("+919822200502")
    ws, conn = await _own_whatsapp(c)
    h = client()
    mine = wa(conn, "m2", "Sent by me", phone="919800000000")
    assert (await h.post("/api/hooks/unipile/message", json=mine)).json().get("own")
    assert (await h.post("/api/hooks/unipile/message", json=wa(conn, "m3", "hello all", is_group=True))).json().get("group")
    assert (await h.post("/api/hooks/unipile/message", json=dict(wa(conn, "m4", "hi"), account_id="someone-else"))).json()["matched"] == 0
    assert await get_db().projects.count_documents({"workspace_id": ws["id"], "via": "inbox"}) == 0


async def test_a_clients_message_lands_on_their_thread_not_a_new_lead():
    c, _ = await office_owner("+919822200503")
    ws, conn = await _own_whatsapp(c)
    out = await act(c, "leads.create", {"name": "Meera Shah", "phone": "+919811100009", "message": "Need help"})
    pid = out.get("project_id") or out["project"]["id"]
    r = (await client().post("/api/hooks/unipile/message", json=wa(conn, "m5", "Sharing the numbers now", phone="919811100009"))).json()
    assert r["filed"] == pid
    assert await get_db().messages.find_one({"project_id": pid, "direction": "in", "body_text": "Sharing the numbers now"})


async def test_a_disconnected_whatsapp_tells_the_consultant():
    c, _ = await office_owner("+919822200504")
    ws, conn = await _own_whatsapp(c)
    await client().post("/api/hooks/unipile/status", json={"AccountStatus": {"account_id": conn["unipile_account_id"], "message": "CREDENTIALS"}})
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
    assert (await client().post("/api/hooks/unipile/message", json={})).status_code == 401
    assert (await client().post("/api/hooks/unipile/account", json={})).status_code == 401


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
