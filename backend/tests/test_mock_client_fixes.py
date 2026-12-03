"""Found by running ten mock clients on the live site."""
import re

from app.db import get_db
from tests.test_consultants_office import act, office_owner


async def test_client_update_leaves_out_an_employees_internal_todos():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    await act(c, "tasks.create", {"title": "Hiring scorecard", "project_id": pr["id"]})
    t = await act(c, "tasks.create", {"title": "Send proposal, about 4 lakh budget", "project_id": pr["id"]})
    await get_db().tasks.update_one({"_id": t["id"]}, {"$set": {"created_by": "agent:meeting"}})
    u = await act(c, "updates.draft", {"project_id": pr["id"]})
    assert "Hiring scorecard" in u["text"] and "4 lakh" not in u["text"]


def test_how_long_it_takes_today_is_not_a_deadline():
    from app.domain.success.delivery import TIME
    assert not re.search(TIME, "Dispatch takes 9 days, they want 4.", re.I)
    assert re.search(TIME, "Wants to reach 60 crore in 18 months.", re.I).group(0) == "in 18 months"


async def test_a_finding_without_a_label_still_names_its_source():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    await act(c, "notes.add", {"project_id": pr["id"], "text": "Customers call every day about their orders."})
    src = (await act(c, "research.sources", {"project_id": pr["id"]}))[0]
    f = await act(c, "findings.save", {"project_id": pr["id"], "items": [
        {"problem": "Customers chase", "evidence": "Customers call every day", "source": {"kind": src["kind"], "id": src["id"]}, "level": 2}]})
    assert f["items"][0]["source"]["label"] == src["label"] != ""
