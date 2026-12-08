"""brain.get: what the office's brain knows, counted, for the Brain screen. Counts only, and only for those who see the whole practice."""
from tests.conftest import act, login


async def test_brain_counts_what_the_practice_holds_and_grows_with_it():
    c = await login("+919811117001")
    b = await act(c, "brain.get")
    keys = [a["key"] for a in b["areas"]]
    assert keys == ["services", "packages", "clients", "tone", "calendar", "notes", "results", "money"]
    clients = next(a for a in b["areas"] if a["key"] == "clients")
    before = clients["count"]
    await act(c, "projects.create", {"name": "Brain test project", "contact": {"name": "Asha", "phone": "9800000123"}})
    b2 = await act(c, "brain.get")
    clients2 = next(a for a in b2["areas"] if a["key"] == "clients")
    assert clients2["count"] == before + 1 and clients2["extra"]["contacts"] >= 1
    assert b2["total"] == sum(a["count"] for a in b2["areas"]) and b2["learned_at"]
    tone = next(a for a in b2["areas"] if a["key"] == "tone")
    assert tone["count"] <= tone["of"]
    # counts and labels only: no amounts and no client names
    text = str(b2)
    assert "paise" not in text and "Asha" not in text and "Brain test project" not in text


async def test_brain_is_for_those_who_see_the_whole_practice():
    owner = await login("+919811117002")
    await act(owner, "team.add", {"phone": "9811117003", "name": "Kabir", "role": "member"})
    m = await login("+919811117003", invited=False)
    me = (await m.get("/api/auth/me")).json()
    await m.post("/api/auth/switch", json={"workspace_id": next(w["id"] for w in me["workspaces"] if w["role"] == "member")})
    r = await m.post("/api/a/brain.get", json={})
    assert r.status_code == 403
