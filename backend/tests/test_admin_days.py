"""Admin › Days: lock and unlock the four days for every participant, or for one participant on their own. Made-up data."""
from app.core import settings
from app.db import get_db
from app.domain.event.sample import INPUTS
from tests.conftest import act, login
from tests.test_event_work import _participant


def _open(lst, day):
    return {f["key"]: f["open"] for f in lst["features"] if f["day"] == day}


async def test_days_are_locked_for_everyone_and_opened_for_one(monkeypatch):
    c, ws = await _participant()
    c2, ws2 = await _participant(phone="+919800000102", name="Ravi Shah")
    assert (await c.get("/api/admin/days")).status_code == 403                                  # never a participant
    monkeypatch.setattr(settings, "ADMIN_PHONES", ["+919800000900"])
    admin = await login("+919800000900", "Admin")
    d = (await admin.get("/api/admin/days")).json()
    assert d["everyone"] == [1, 2, 3, 4] and {r["id"] for r in d["rows"]} >= {ws["_id"], ws2["_id"]}

    assert (await admin.post("/api/admin/days", json={"days": [1]})).status_code == 200          # only Day 1 for everyone
    lst = await act(c, "event.list")
    assert all(_open(lst, 1).values()) and not any(_open(lst, 2).values())
    r = await c.post("/api/a/event.create", json={"key": "client_brief", "inputs": INPUTS["client_brief"]})
    assert r.status_code >= 400                                                                    # a locked day can't be written

    assert (await admin.post(f"/api/admin/days/{ws['_id']}", json={"days": [1, 2]})).status_code == 200      # Day 2 for one
    assert all(_open(await act(c, "event.list"), 2).values())
    assert not any(_open(await act(c2, "event.list"), 2).values())                               # everyone else still on Day 1
    row = next(x for x in (await admin.get("/api/admin/days")).json()["rows"] if x["id"] == ws["_id"])
    assert row["own"] == [1, 2] and row["open"] == [1, 2]

    assert (await admin.post(f"/api/admin/days/{ws['_id']}", json={"days": None})).status_code == 200        # back to everyone's
    assert not any(_open(await act(c, "event.list"), 2).values())
    assert (await admin.post("/api/admin/days", json={"days": [1, 2, 3, 4]})).status_code == 200
    assert all(_open(await act(c2, "event.list"), 4).values())
    assert (await get_db().admin_settings.find_one({"_id": "event"}))["unlocked_days"] is None              # every day: stored as "all"
    log = [x["what"] async for x in get_db().admin_changes.find({})]
    assert "Days open to everyone" in log and any(x.startswith("Days for") for x in log)


async def test_a_participants_own_days_survive_signing_in_again(monkeypatch):
    from app.auth.accounts import apply_event_invite
    c, ws = await _participant()
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"event.days": [1]}})
    u = await get_db().users.find_one({"phone": "+919800000101"})
    await apply_event_invite(u, {"role": "participant", "group": "A"})
    assert (await get_db().workspaces.find_one({"_id": ws["_id"]}))["event"]["days"] == [1]
