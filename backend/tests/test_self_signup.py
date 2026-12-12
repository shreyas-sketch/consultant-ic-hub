"""Self sign-up (/signup): name and mobile number, the same WhatsApp code as login, then the dashboard."""
import asyncio

from conftest import act, client, invite, login
from app.core import settings
from app.core.util import advance_clock
from app.db import get_db

PHONE = "+919822233301"


async def signup(c, phone=PHONE, name="Asha Rao", status=200):
    r = await c.post("/api/auth/signup/request", json={"phone": phone, "name": name})
    if r.status_code != 200:
        assert r.status_code == status, r.text
        return r
    r = await c.post("/api/auth/signup/verify", json={"phone": phone, "code": "000000", "name": name})
    assert r.status_code == status, r.text
    return r


async def test_a_new_number_signs_up_and_lands_on_a_ready_practice():
    c = client()
    r = await signup(c)
    assert r.json()["new"] is True
    me = (await c.get("/api/auth/me")).json()
    assert me["user"]["name"] == "Asha Rao"
    [ws] = me["workspaces"]
    assert ws["role"] == "owner" and ws["onboarded"] is False      # starts at the setup: brief upload, then kick-off
    assert "Asha Rao" in ws["name"]
    q = await act(c, "onboarding.questions")
    assert q["answers"] == {}
    inv = await get_db().invites.find_one({"phone": PHONE})
    assert inv["via"] == "signup" and inv["status"] == "joined"     # shows in Admin › Invites


async def test_the_code_goes_out_exactly_like_a_login_code():
    c = client()
    await c.post("/api/auth/signup/request", json={"phone": PHONE, "name": "Asha Rao"})
    await invite("+919822233302")
    await c.post("/api/auth/otp/request", json={"phone": "+919822233302"})
    logs = await get_db().vendor_log.find({"payload.to": {"$in": [PHONE, "+919822233302"]}}).to_list(None)
    shape = {x["payload"]["to"]: (x["kind"], x["payload"].get("template")) for x in logs}
    assert shape[PHONE] == shape["+919822233302"] == ("whatsapp", "otp_login")      # the same AiSensy campaign


async def test_after_signing_up_the_normal_login_works():
    await signup(client())
    advance_clock(seconds=31)
    await login(PHONE, invited=False)


async def test_a_wrong_code_creates_nothing():
    c = client()
    await c.post("/api/auth/signup/request", json={"phone": PHONE, "name": "Asha Rao"})
    settings_qa, settings.QA_MODE = settings.QA_MODE, False      # 000000 only works in QA mode
    try:
        r = await c.post("/api/auth/signup/verify", json={"phone": PHONE, "code": "123", "name": "Asha Rao"})
    finally:
        settings.QA_MODE = settings_qa
    assert r.status_code == 400
    assert not await get_db().users.find_one({"phone": PHONE})
    assert not await get_db().invites.find_one({"phone": PHONE})


async def test_name_is_needed_for_a_new_number():
    r = await client().post("/api/auth/signup/request", json={"phone": PHONE, "name": "  "})
    assert r.status_code == 400 and "name" in r.json()["error"]["message"]


async def test_someone_already_with_an_account_just_logs_in():
    c = await login(PHONE, "Asha Rao")
    ws_before = (await c.get("/api/auth/me")).json()["workspaces"]
    advance_clock(seconds=31)
    c2 = client()
    r = await signup(c2, name="")
    assert r.json()["new"] is False
    assert (await c2.get("/api/auth/me")).json()["workspaces"] == ws_before    # no second practice


async def test_removed_access_stays_removed():
    await signup(client())
    await get_db().invites.update_one({"phone": PHONE}, {"$set": {"status": "removed"}})
    r = await signup(client(), status=403)
    assert r.json()["error"]["code"] == "access_removed"
    await get_db().users.update_one({"phone": PHONE}, {"$set": {"access_removed": True}})
    await get_db().invites.delete_one({"phone": PHONE})
    r = await signup(client(), status=403)
    assert r.json()["error"]["code"] == "access_removed"


async def test_sign_up_can_be_switched_off(monkeypatch):
    monkeypatch.setattr(settings, "SIGNUP_OPEN", False)
    r = await signup(client(), status=403)
    assert r.json()["error"]["code"] == "signup_closed"
    assert (await client().get("/api/health")).json()["signup"] is False


async def test_codes_to_new_numbers_are_capped_per_hour_but_invited_people_still_get_theirs(monkeypatch):
    monkeypatch.setattr(settings, "SIGNUP_CODES_PER_HOUR", 2)
    c = client()
    for i in range(2):
        r = await c.post("/api/auth/signup/request", json={"phone": f"+91982223340{i}", "name": "X"})
        assert r.status_code == 200, r.text
    r = await c.post("/api/auth/signup/request", json={"phone": "+919822233409", "name": "X"})
    assert r.status_code == 429
    await invite("+919822233408")
    r = await c.post("/api/auth/signup/request", json={"phone": "+919822233408", "name": "X"})
    assert r.status_code == 200


async def test_a_team_invite_is_joined_not_turned_into_a_new_practice():
    owner = await login("+919822233311", "Priya Mehta")
    await act(owner, "team.add", {"phone": PHONE, "name": "Asha Rao", "role": "member"})
    c = client()
    await signup(c)
    me = (await c.get("/api/auth/me")).json()
    assert [w["role"] for w in me["workspaces"]] == ["member"]


async def test_the_same_code_verified_twice_at_once_makes_one_account():
    c = client()
    await c.post("/api/auth/signup/request", json={"phone": PHONE, "name": "Asha Rao"})
    settings_qa, settings.QA_MODE = settings.QA_MODE, False
    row = await get_db().otp_codes.find_one({"phone": PHONE})
    from app.core.security import hash_secret
    await get_db().otp_codes.update_one({"_id": row["_id"]}, {"$set": {"code_hash": hash_secret("424242")}})
    try:
        rs = await asyncio.gather(*[client().post("/api/auth/signup/verify", json={"phone": PHONE, "code": "424242", "name": "Asha Rao"})
                                    for _ in range(4)])
    finally:
        settings.QA_MODE = settings_qa
    assert sorted(r.status_code for r in rs)[0] == 200 and sum(r.status_code == 200 for r in rs) == 1
    assert await get_db().users.count_documents({"phone": PHONE}) == 1
    assert await get_db().workspaces.count_documents({}) == 1


async def test_a_number_typed_with_a_leading_zero_is_the_same_number():
    await signup(client(), phone="098222 33301")
    advance_clock(seconds=31)
    await signup(client(), phone="0091 98222 33301")
    advance_clock(seconds=31)
    r = await signup(client(), phone="+91 98222 33301")
    assert r.json()["new"] is False
    assert [u["phone"] for u in await get_db().users.find({}).to_list(None)] == [PHONE]


async def test_a_name_typed_at_sign_up_is_text_in_client_emails():
    from conftest import run_jobs
    evil = "<b>Evil</b><img src=x onerror=alert(1)>"
    c = client()
    await signup(c, name=evil)
    await act(c, "workspace.update", {"invoice": {"upi_id": "evil@okaxis"}, "theme": {"primary": '"><img src=y>'}})
    pr = await act(c, "projects.create", {"name": "Client", "contact": {"name": "Ravi K", "email": "ravi@k.in", "phone": "9811100099"}})
    await act(c, "payments.request", {"project_id": pr["id"], "amount_paise": 500000, "label": "Advance"})
    await act(c, "client_tasks.assign", {"project_id": pr["id"], "title": "<i>Send</i> the <script>x</script> deck",
                                          "details": "<a href=//evil>click</a>", "channel": "email"})
    await run_jobs()
    emails = await get_db().vendor_log.find({"kind": "email"}).to_list(None)
    assert len(emails) >= 2
    for m in emails:
        h = m["payload"]["html"]
        assert "<img src=x" not in h and "<img src=y" not in h and "<script>" not in h and "<a href=//evil>" not in h, h[:400]
    assert any("&lt;b&gt;Evil&lt;/b&gt;" in m["payload"]["html"] for m in emails)


async def test_a_number_added_to_admin_phones_later_becomes_admin_and_host(monkeypatch):
    c = client()
    await signup(c)
    assert (await c.get("/api/auth/me")).json()["user"]["is_admin"] is False
    monkeypatch.setattr(settings, "ADMIN_PHONES", [*settings.ADMIN_PHONES, PHONE])
    c2 = client()
    await c2.post("/api/auth/otp/request", json={"phone": PHONE})
    r = await c2.post("/api/auth/otp/verify", json={"phone": PHONE, "code": "000000"})
    assert r.status_code == 200, r.text
    u = (await c2.get("/api/auth/me")).json()["user"]
    assert u["is_admin"] is True and u["event_role"] == "host"


async def test_with_event_open_signup_a_new_practice_is_an_event_practice_with_its_office_locked(monkeypatch):
    monkeypatch.setattr(settings, "EVENT_OPEN_SIGNUP", True)
    c = client()
    await signup(c)
    [ws] = (await c.get("/api/auth/me")).json()["workspaces"]
    w = await get_db().workspaces.find_one({"_id": ws["id"]})
    assert w["event"] == {"on": True, "group": "", "office_unlocked": False}


async def test_without_it_a_new_practice_is_not_an_event_practice():
    c = client()
    await signup(c)
    [ws] = (await c.get("/api/auth/me")).json()["workspaces"]
    assert not (await get_db().workspaces.find_one({"_id": ws["id"]})).get("event")
