from app.db import get_db
from tests.conftest import act, login


async def test_each_practice_greets_by_its_own_name():
    c = await login("+919800000411", "Asha Rao")
    me = (await c.get("/api/auth/me")).json()
    first = me["current"]
    assert me["display_name"] == "Asha Rao"
    await act(c, "workspace.update", {"profile": {"consultant_name": "Meera Nair"}})
    assert (await c.get("/api/auth/me")).json()["display_name"] == "Meera Nair"
    # A second practice under the same login keeps its own name; the first is unchanged.
    db = get_db()
    from app.domain.workspace.workspace import create_workspace
    user = await db.users.find_one({"phone": "+919800000411"})
    ws2 = await create_workspace(user, "Second Practice")
    ws2_id = ws2["_id"] if isinstance(ws2, dict) else ws2
    await db.workspaces.update_one({"_id": ws2_id}, {"$set": {"profile.consultant_name": "Kabir Sen"}})
    await c.post("/api/auth/switch", json={"workspace_id": ws2_id})
    assert (await c.get("/api/auth/me")).json()["display_name"] == "Kabir Sen"
    assert (await c.get("/api/auth/me", headers={"X-Workspace": first})).json()["display_name"] == "Meera Nair"
    assert (await c.get("/api/auth/me")).json()["user"]["name"] == "Asha Rao"


async def test_a_member_is_called_by_their_own_name():
    owner = await login("+919800000412", "Owner Person")
    ws_id = (await owner.get("/api/auth/me")).json()["current"]
    db = get_db()
    other = await login("+919800000413", "Ravi Kulkarni")
    u = await db.users.find_one({"phone": "+919800000413"})
    from app.core.util import new_id, now
    await db.memberships.insert_one({"_id": new_id(), "workspace_id": ws_id, "user_id": u["_id"], "role": "member", "active": True, "created_at": now()})
    await other.post("/api/auth/switch", json={"workspace_id": ws_id})
    assert (await other.get("/api/auth/me")).json()["display_name"] == "Ravi Kulkarni"
