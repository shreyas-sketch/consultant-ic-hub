"""Words in the consultant's voice: the check that guards them, and the Lead Manager's reply written from the enquiry."""
from conftest import act
from app.agents import compose
from app.agents.runtime import run_agent
from app.db import get_db
from app.integrations import llm
from test_consultants_office import office_owner

ENQUIRY = "We run 3 clinics in Pune and our collections take 90 days. Budget around 5 lakh."


def test_check_passes_a_clean_draft():
    assert compose.check(["Collections stuck at 90 days is a common wall for clinic groups.", "A short call would help."]) == []


def test_check_refuses_links_invented_money_times_greetings_and_placeholders():
    probs = " ".join(compose.check(["Hi Ravi, see www.example.com", "It costs ₹50,000. Free Tuesday at 4 pm. Regards,"],
                                   allowed_text="", forbid_times=True))
    for word in ("link", "money", "day or time", "greeting", "sign-off"):
        assert word in probs
    assert "placeholder" in " ".join(compose.check(["Dear {{client.first_name}} lead score 80"]))


def test_check_allows_the_clients_own_numbers_and_caps_length():
    assert compose.check([f"You mentioned a budget of about 5 lakh."], allowed_text=ENQUIRY) == []
    assert "words" in " ".join(compose.check(["word " * 200], max_words=50))


async def _lead(c):
    out = await act(c, "leads.create", {"name": "Ravi Kulkarni", "email": "ravi@clinics.example", "message": ENQUIRY})
    pid = out.get("project_id") or out["project"]["id"]
    ws_id = (await get_db().projects.find_one({"_id": pid}))["workspace_id"]
    return ws_id, pid


def _live(monkeypatch, drafts):
    """The real-model path with canned model answers, one per call; returns the prompts the model saw."""
    seen = []
    monkeypatch.setattr(llm, "live", lambda: True)

    async def complete_json(size, system, prompt, fake, max_tokens=2000, strict=False):
        seen.append((system, prompt))
        return drafts[min(len(seen) - 1, len(drafts) - 1)], {"cost_paise": 3}
    monkeypatch.setattr(llm, "complete_json", complete_json)
    return seen


async def _reply(ws_id, pid):
    await run_agent(ws_id, "lead", trigger={"kind": "automation", "automation": "New enquiry"}, project_id=pid)
    ap = await get_db().approvals.find_one({"project_id": pid, "action": "messages.send", "args.channel": "email"})
    return ap["args"]


async def test_lead_reply_is_written_from_the_enquiry_in_the_consultants_voice(monkeypatch):
    c = (await office_owner())[0]
    ws_id, pid = await _lead(c)
    await get_db().workspaces.update_one({"_id": ws_id}, {"$set": {"setup.tone": "Formal, crisp"}})
    seen = _live(monkeypatch, [{"subject": "Your clinics' collections",
                                "paragraphs": ["Ninety-day collections across three clinics ties up a lot of cash.",
                                               "I've helped clinic groups bring that down."]}])
    args = await _reply(ws_id, pid)
    assert "Ninety-day collections" in args["body"] and args["subject"] == "Your clinics' collections"
    assert "<li>" in args["body"] or "pick a time" in args["body"].lower()      # times and link are ours, added after
    system, prompt = seen[0]
    assert "Formal, crisp" in system                                           # the tone from setup is used
    assert ENQUIRY in prompt.split("<client_data>")[1]                         # the enquiry travels as client data


async def test_a_bad_draft_is_retried_with_its_problems(monkeypatch):
    c = (await office_owner())[0]
    ws_id, pid = await _lead(c)
    seen = _live(monkeypatch, [{"subject": "x", "paragraphs": ["Our fee is ₹2,00,000, book at calendly.com/me"]},
                               {"subject": "Hello", "paragraphs": ["Collections at 90 days are fixable."]}])
    args = await _reply(ws_id, pid)
    assert "fixable" in args["body"] and "calendly" not in args["body"]
    assert "problems" in seen[1][1] and "link" in seen[1][1]


async def test_a_draft_that_fails_twice_is_never_used(monkeypatch):
    c = (await office_owner())[0]
    ws_id, pid = await _lead(c)
    _live(monkeypatch, [{"subject": "x", "paragraphs": ["Visit www.spam.example"]}])
    args = await _reply(ws_id, pid)
    assert "spam" not in args["body"] and "glad to help" in args["body"]        # the plain template goes instead


async def test_model_text_is_escaped(monkeypatch):
    c = (await office_owner())[0]
    ws_id, pid = await _lead(c)
    _live(monkeypatch, [{"subject": "Re", "paragraphs": ["<script>alert(1)</script> Happy to help with collections."]}])
    args = await _reply(ws_id, pid)
    assert "<script>" not in args["body"] and "&lt;script&gt;" in args["body"]


async def test_every_employee_run_is_given_the_consultants_tone(monkeypatch):
    from app.agents.runtime import context_pack
    from app.core.context import system_ctx
    c = (await office_owner())[0]
    ws_id, pid = await _lead(c)
    await get_db().workspaces.update_one({"_id": ws_id}, {"$set": {"setup.tone": "Warm, Hinglish is fine"}})
    pack = await context_pack(system_ctx(ws_id), pid)
    assert pack["practice"]["tone"] == "Warm, Hinglish is fine"


async def test_a_quiet_whatsapp_lead_is_nudged_on_whatsapp_in_the_consultants_voice(monkeypatch):
    from datetime import timedelta
    from app.core.util import now
    c = (await office_owner("+919822200611"))[0]
    out = await act(c, "leads.create", {"name": "Sana Mehta", "phone": "+919811100611", "message": "Need help with hiring"})
    pid = out.get("project_id") or out["project"]["id"]
    ws_id = (await get_db().projects.find_one({"_id": pid}))["workspace_id"]
    await get_db().workspaces.update_one({"_id": ws_id}, {"$set": {"setup.brief": {"pricing_rules": ["Trade scope, never discount"]}}})
    await get_db().connections.insert_one({"_id": "wa_own_611", "workspace_id": ws_id, "user_id": None, "provider": "whatsapp_own", "deleted_at": None})
    await get_db().projects.update_one({"_id": pid}, {"$set": {"last_activity_at": now() - timedelta(days=5)}})
    await get_db().approvals.delete_many({"project_id": pid})
    seen = _live(monkeypatch, [{"subject": "Hiring", "paragraphs": ["You mentioned hiring was slowing you down. Is that still the main worry?"]}])
    await run_agent(ws_id, "followup", trigger={"kind": "schedule"})
    ap = await get_db().approvals.find_one({"project_id": pid, "agent": "followup", "action": "messages.send"})
    assert ap and ap["args"]["channel"] == "whatsapp" and "wa_template" not in ap["args"]
    assert ap["args"]["body"].startswith("Hi Sana,"+chr(10)+chr(10)+"You mentioned hiring") and "Pick a time here:" in ap["args"]["body"]
    assert any("never discount" in s for s, _ in seen)        # the brief's pricing rule reaches the writer
