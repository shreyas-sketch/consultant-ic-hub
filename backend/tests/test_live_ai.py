"""What the real AI is given. The fake AI plays a script and never reads its prompt, so these check the prompt itself."""
from conftest import act
from app.core.util import now
from app.db import get_db
from app.integrations import llm
from test_consultants_office import office_owner

END = "Next call is Wednesday 9 Dec at 11 am, at unit 1 only."


def spy(monkeypatch):
    seen, real = [], llm.messages

    async def messages(size, system, msgs, **kw):
        seen.append("\n".join(m["content"] for m in msgs if isinstance(m["content"], str)))
        return await real(size, system, msgs, **kw)
    monkeypatch.setattr(llm, "messages", messages)
    return seen


async def lead(c):
    return await act(c, "leads.create", {"name": "Long Call", "phone": "9811100077", "email": "long@example.com"})


async def test_the_whole_transcript_reaches_the_ai_as_client_data(monkeypatch):
    c = (await office_owner())[0]
    out = await lead(c)
    pid = out.get("project_id") or out["project"]["id"]
    notes = "We talked about dispatch and stock. " * 400 + END      # about 14,000 characters
    seen = spy(monkeypatch)
    await act(c, "meetings.add_transcript", {"project_id": pid, "text": notes})
    prompt = seen[0]
    assert END in prompt
    assert END not in prompt.split("<client_data>")[0]                # client words stay inside the data section
    assert prompt.rfind("<client_data>") < prompt.index(END) < prompt.rfind("</client_data>")


async def test_a_notetaker_transcript_reaches_the_ai(monkeypatch):
    from app.agents.runtime import run_agent
    from app.integrations import vendors
    c = (await office_owner())[0]
    out = await lead(c)
    pid = out.get("project_id") or out["project"]["id"]
    db = get_db()
    ws_id = (await db.projects.find_one({"_id": pid}))["workspace_id"]
    await db.sessions.insert_one({"_id": "bot-session", "workspace_id": ws_id, "project_id": pid, "title": "Call", "start": now(),
                                  "end": now(), "status": "confirmed", "notetaker": {"status": "done", "bot_id": "b1"}})

    async def transcript(bot_id):
        assert bot_id == "b1"
        return "The client agreed to share the registers. " + END
    monkeypatch.setattr(vendors, "meetbot_transcript", transcript)
    seen = spy(monkeypatch)
    await run_agent(ws_id, "meeting", trigger={"kind": "event", "event": "session.ended", "payload": {"session_id": "bot-session"}}, project_id=pid)
    assert END in seen[0]


def test_run_summaries_lose_markdown_marks():
    from app.agents.runtime import plain
    assert plain("## Done\n- **Title:** Late dispatches, 5 * 4 = 20") == "Done\n- Title: Late dispatches, 5 * 4 = 20"
