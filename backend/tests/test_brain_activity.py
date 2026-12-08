"""The brain's live activity: employees starting, handing work on and finishing, as the Brain on Home plays it."""
from tests.conftest import act, login


async def _ws_id(c):
    me = (await c.get("/api/auth/me")).json()
    return me["current"]


async def test_a_run_records_started_and_its_end_and_a_handoff_when_another_employee_set_it_off():
    from app.agents.activity import caused_by
    from app.agents.runtime import run_agent
    c = await login("+919811117101")
    ws = await _ws_id(c)
    pr = await act(c, "projects.create", {"name": "Handoff test", "contact": {"name": "Ravi", "phone": "9800000456"}})
    pid = pr["project"]["id"] if "project" in pr else pr["id"]
    with caused_by("agent:lead"):          # as the dispatcher does while handling the Lead Manager's event
        await run_agent(ws, "followup", trigger={"kind": "by_hand"}, project_id=pid, instruction="Nudge them about the call.")
    out = await act(c, "brain.activity", {})
    mine = [e for e in out["events"] if e["project_id"] == pid]
    kinds = [(e["kind"], e["agent"], e.get("to")) for e in reversed(mine)]   # oldest first
    assert kinds[0] == ("handoff", "lead", "followup")
    assert kinds[1] == ("started", "followup", None)
    assert kinds[-1][0] in ("finished", "needs_approval", "failed") and kinds[-1][1] == "followup"
    assert all(e["project_name"] == "Handoff test" for e in mine)
    assert "followup" not in out["working"]          # it finished
    # after the cursor: only what came since the screen last asked
    again = await act(c, "brain.activity", {"after": out["cursor"]})
    assert again["events"] == [] and again["cursor"] == out["cursor"]
    await act(c, "brain.record", {"kind": "started", "agent": "proposal", "project_id": pid})
    newer = await act(c, "brain.activity", {"after": out["cursor"]})
    assert [e["kind"] for e in newer["events"]] == ["started"] and newer["cursor"] > out["cursor"]


async def test_a_run_started_from_inside_another_run_is_a_handoff_and_nothing_leaks_after():
    from app.agents.activity import current_cause
    from app.agents.runtime import run_agent
    c = await login("+919811117102")
    ws = await _ws_id(c)
    await run_agent(ws, "daily_brief", trigger={"kind": "by_hand"}, handed_from="research")
    assert current_cause() is None                      # the mark is gone once the run is over
    out = await act(c, "brain.activity", {})
    assert ("handoff", "research", "daily_brief") in [(e["kind"], e["agent"], e.get("to")) for e in out["events"]]


async def test_outside_agents_report_through_brain_record_and_bad_reports_are_refused():
    c = await login("+919811117103")
    r = await act(c, "brain.record", {"kind": "started", "agent": "proposal", "summary": "Drafting from the call notes"})
    assert r["id"]
    await act(c, "brain.record", {"kind": "handoff", "agent": "proposal", "to": "followup", "summary": "Chase in three days"})
    out = await act(c, "brain.activity", {})
    assert out["events"][0]["kind"] == "handoff" and out["events"][0]["source"] == "external"
    assert "proposal" in out["working"]
    bad = await c.post("/api/a/brain.record", json={"kind": "danced", "agent": "proposal"})
    assert bad.status_code == 400
    bad = await c.post("/api/a/brain.record", json={"kind": "handoff", "agent": "proposal"})
    assert bad.status_code == 400
    bad = await c.post("/api/a/brain.record", json={"kind": "started", "agent": "nobody"})
    assert bad.status_code == 400
