"""treg.to: every call tagged per practice, metered and capped; the target list and the team's first work after the brief."""
import pytest

from conftest import act, login, run_jobs, run_research
from app.core import limits, settings
from app.core.util import AppError
from app.db import get_db
from app.integrations import treg
from test_brief import model, onboarded


class Resp:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._b, self.headers = status, body or {}, headers or {}

    def json(self):
        return self._b


def http(monkeypatch, resp):
    """treg live, with the HTTP answer canned; returns what was sent."""
    sent = []
    monkeypatch.setattr(treg, "live", lambda: True)
    monkeypatch.setattr(settings, "TREG_TOKEN", "tok_test")

    class C:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def request(self, method, url, params=None, json=None, headers=None):
            sent.append({"method": method, "url": url, "json": json, "headers": headers})
            return resp

        get = None
    monkeypatch.setattr(treg.httpx, "AsyncClient", C)
    return sent


async def _ws(phone="+919822200401"):
    c = await login(phone, "Asha Rao")
    return c, (await act(c, "workspace.get"))["id"]


async def test_fake_mode_records_the_call_and_charges_nothing():
    c, ws = await _ws()
    r = await treg.call(ws, "treg.companies.search", {"q": "x"}, feature="target_list", fake={"companies": []})
    assert r["fake"] and r["billed_paise"] == 0
    row = await get_db().tool_usage.find_one({"workspace_id": ws})
    assert row["feature"] == "target_list" and row["fake"] and (await limits.usage(ws))["research_calls"] == 1


async def test_a_live_call_is_tagged_with_the_practice_and_billed_in_paise(monkeypatch):
    c, ws = await _ws("+919822200402")
    monkeypatch.setattr(settings, "TREG_MARKUP_PCT", 20.0)
    sent = http(monkeypatch, Resp(200, {"output": {"people": [{"name": "A"}]}}, {"X-Treg-Cost-Micro": "2000", "X-Treg-Call-Id": "call_1"}))
    r = await treg.call(ws, "treg.people.search", {"company_domain": "x.com"}, feature="target_list", max_cost_usd=0.05, idem="k1")
    h = sent[0]["headers"]
    assert h["X-Treg-Token"] == "tok_test" and f"customer={ws}" in h["X-Treg-Meta"] and "feature=target_list" in h["X-Treg-Meta"]
    assert h["X-Treg-Route-Max-Cost"] == "0.0500" and h["Idempotency-Key"] == "k1" and "Authorization" not in h
    assert r["output"]["people"][0]["name"] == "A" and r["cost_micro"] == 2000
    assert r["billed_paise"] == round(2000 / 1e6 * settings.USD_TO_INR * 100 * 1.2)        # $0.002 at ₹85, plus 20%
    row = await get_db().tool_usage.find_one({"workspace_id": ws, "call_id": "call_1"})
    assert row["cost_micro"] == 2000 and row["billed_paise"] == r["billed_paise"]
    u = await limits.usage(ws)
    assert u["research_cost_micro"] == 2000 and u["research_cost_paise"] == r["billed_paise"]


async def test_treg_refusals_are_explained_without_leaking_our_account(monkeypatch):
    c, ws = await _ws("+919822200403")
    http(monkeypatch, Resp(429, {"error": "tag_spend_cap_reached", "dim": "customer"}, {"X-Treg-Error": "1"}))
    with pytest.raises(AppError) as e:
        await treg.call(ws, "treg.people.search", {}, feature="target_list")
    assert e.value.code == "limit"
    http(monkeypatch, Resp(402, {"error": "insufficient_balance", "balance_micro": 5, "topup_url": "https://treg.to/topup"}, {"X-Treg-Error": "1"}))
    with pytest.raises(AppError) as e:
        await treg.call(ws, "treg.people.search", {}, feature="target_list")
    assert e.value.code == "research_failed" and "balance" not in e.value.message and "treg" not in e.value.message.lower()


async def test_the_monthly_allowance_stops_calls_before_they_are_made(monkeypatch):
    c, ws = await _ws("+919822200404")
    await limits._inc(ws, {"research_cost_paise": 60000})            # over the ₹500 default
    sent = http(monkeypatch, Resp(200, {}))
    with pytest.raises(AppError) as e:
        await treg.call(ws, "treg.people.search", {}, feature="target_list")
    assert e.value.code == "limit" and not sent
    b = (await act(c, "workspace.get"))["research_budget"]
    assert b["state"] == "reached"


async def test_target_list_from_the_brief_puts_the_people_on_the_book_list(monkeypatch):
    """Consultants start with no leads: everyone found goes onto the Book and PR list by itself, with a work email."""
    c, *_ = await onboarded(monkeypatch, phone="+919822200405")
    out = await act(c, "prospects.build")
    assert out["rows"] and all(r["domain"] and r["people"] for r in out["rows"])
    assert out["queries"][0] == "Oilfield services companies in India" and out["titles"] == ["Head of delivery"]
    lst = (await act(c, "prospects.latest"))["list"]
    people = [p for r in lst["rows"] for p in r["people"]]
    assert all(p["contact_id"] and p["email"] for p in people) and lst["on_book_list"] == len(people)
    t = await act(c, "targets.list")
    assert t["total"] == len(people) and lst["rows"][0]["name"] in {x["company"] for x in t["items"]}
    r = await act(c, "prospects.add_target", {"list_id": lst["id"], "row": 0, "person": 0})
    assert r["added"] and r["contact_id"] == people[0]["contact_id"]     # already on it: no second lookup, no second charge
    other = await login("+919822200499", "Other")
    await act(other, "prospects.add_target", {"list_id": lst["id"], "row": 0, "person": 0}, status=404)
    assert (await act(other, "prospects.latest"))["list"] is None
    u = await act(c, "research.usage")
    assert u["calls"] >= 3 and {x["feature"] for x in u["recent"]} >= {"target_list", "email_find"}


async def test_the_team_starts_its_first_work_once_the_brief_is_confirmed(monkeypatch):
    c, *_ = await onboarded(monkeypatch, phone="+919822200406")
    from app.integrations import llm

    async def web(*a, **kw):          # the brief's model is canned here (llm.live is on): so is the web search
        return {"text": '{"opportunities": []}', "urls": set(), "searches": 0, "cost_paise": 0}
    monkeypatch.setattr(llm, "web_research", web)
    await run_jobs()
    # The target list, the content week, and the podcasts, events and exhibitions for the Speaking list, queued for the worker
    assert await run_research() == 3
    assert await get_db().research_runs.count_documents({"kind": "opportunities", "status": "done"}) == 1
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    runs = {r["agent"]: r for r in await get_db().agent_runs.find({"workspace_id": ws["_id"], "trigger.kind": {"$in": ["brief", "brief_kickoff", "research"]}}).to_list(None)}
    assert {"setup", "case_study", "research"} <= set(runs)
    cs = await get_db().case_studies.find({"workspace_id": ws["_id"], "source": "brief"}).to_list(None)
    assert len(cs) == 1 and cs[0]["status"] == "draft" and cs[0]["result_lines"] == ["~US$8M"]
    assert await get_db().prospect_lists.count_documents({"workspace_id": ws["_id"]}) == 1
    assert (await get_db().research_runs.find_one({"workspace_id": ws["_id"]}))["status"] == "done"   # watchable in the Research view
    await run_jobs()                                                  # runs once per practice
    assert await run_research() == 0
    assert await get_db().prospect_lists.count_documents({"workspace_id": ws["_id"]}) == 1


async def test_admin_sees_research_spend_per_practice(monkeypatch):
    c, ws = await _ws("+919822200407")
    await treg.call(ws, "treg.companies.search", {}, feature="target_list", fake={})
    admin = await login("+919899999991", "Staff")
    await get_db().users.update_one({"phone": "+919899999991"}, {"$set": {"is_admin": True}})
    r = (await admin.get("/api/admin/research-cost")).json()
    assert any(i["workspace_id"] == ws and i["calls"] == 1 for i in r["items"])
    assert "error" in r["treg_ledger"]                               # no org id in tests: says so instead of failing


async def test_research_is_shown_step_by_step_and_on_the_brain(monkeypatch):
    import asyncio
    c, *_ = await onboarded(monkeypatch, phone="+919822200408")
    rid = (await act(c, "prospects.start"))["run_id"]
    assert (await act(c, "research.run", {"id": rid}))["run"]["status"] == "running"   # queued: the worker does it, the screen polls
    await run_research()
    for _ in range(100):
        r = await act(c, "research.run", {"id": rid})
        if r["run"]["status"] != "running":
            break
        await asyncio.sleep(0.02)
    assert r["run"]["status"] == "done" and r["run"]["summary"].startswith("Found")
    kinds = [s["kind"] for s in r["steps"]]
    assert kinds[0] == "think" and "call" in kinds and kinds[-1] == "found"
    calls = [s for s in r["steps"] if s["kind"] == "call"]
    assert calls[0]["tool"] == "Company search" and calls[0]["status"] == "done" and calls[0]["query"]
    assert not {"provider", "endpoint", "ms", "cost_micro"} & set(calls[0]) and "cost_micro" not in r["run"]   # nothing internal reaches the screen
    cards = next(s for s in r["steps"] if s["kind"] == "found")["items"]
    assert cards[0]["title"] and cards[0]["image"].startswith("https://www.google.com/s2/favicons")
    later = await act(c, "research.run", {"id": rid, "after": r["cursor"]})
    assert later["steps"] == []                                       # nothing is sent twice once it's finished
    ev = await act(c, "brain.activity", {"limit": 10})
    assert {"started", "finished"} <= {e["kind"] for e in ev["events"] if e["agent"] == "research"}
    other = await login("+919822200498", "Other")
    await act(other, "research.run", {"id": rid}, status=404)


async def test_the_content_week_researches_writes_and_lands_as_drafts(monkeypatch):
    import asyncio
    c, *_ = await onboarded(monkeypatch, phone="+919822200409")
    rid = (await act(c, "content.studio_start"))["run_id"]
    await run_research()
    for _ in range(100):
        r = await act(c, "research.run", {"id": rid})
        if r["run"]["status"] != "running":
            break
        await asyncio.sleep(0.02)
    assert r["run"]["status"] == "done", r["run"]
    lanes = {s.get("lane") for s in r["steps"] if s["kind"] == "found"}
    assert {"posts", "videos", "drafts"} <= lanes
    tools = {s["tool"] for s in r["steps"] if s["kind"] == "call"}
    assert {"LinkedIn post search", "YouTube search"} <= tools
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    pieces = await get_db().content_pieces.find({"workspace_id": ws["_id"], "drafted_by": "agent:content_strategist"}).to_list(None)
    assert len(pieces) == 3 and all(p["status"] == "draft" and p["body"] for p in pieces)
    assert {"content_research"} <= {u["feature"] for u in await get_db().tool_usage.find({"workspace_id": ws["_id"]}).to_list(None)}


async def test_find_more_runs_new_searches_and_shows_only_new_companies_as_new(monkeypatch):
    from app.domain.authority import prospecting
    c, *_ = await onboarded(monkeypatch, phone="+919822200410")
    asked = []
    real = prospecting.search_queries

    async def searches(ctx, brief, before=(), dry=False):
        asked.append(list(before))
        plan = await real(ctx, brief, before)
        if before:                                     # the AI, told what was already searched, writes another segment
            return {"searches": [{"segment": "Drilling contractors", "industry": "", "q": "Drilling contractors in India", "country": "IN"}],
                    "sizes": []}
        return plan
    monkeypatch.setattr(prospecting, "search_queries", searches)
    await act(c, "prospects.start")
    await run_research()
    first = (await act(c, "prospects.latest"))["list"]
    assert first["new"] == len(first["rows"]) > 0
    await act(c, "prospects.add_target", {"list_id": first["id"], "row": 0, "person": 0})
    await act(c, "prospects.start")
    await run_research()
    second = (await act(c, "prospects.latest"))["list"]
    assert asked[1] == first["queries"]                                  # the earlier searches were passed on, not run again
    new, old = second["rows"][:second["new"]], second["rows"][second["new"]:]
    assert new and not {r["domain"] for r in new} & {r["domain"] for r in first["rows"]}      # only companies not shown before
    assert [r["domain"] for r in old] == [r["domain"] for r in first["rows"]] and all(r["earlier"] for r in old)
    assert old[0]["people"][0].get("contact_id")                         # who they already added is kept
    # Nothing new at all: said plainly.
    monkeypatch.setattr(prospecting, "search_queries", lambda ctx, brief, before=(), dry=False: real(ctx, brief, ()))
    rid = (await act(c, "prospects.start"))["run_id"]
    await run_research()
    said = (await act(c, "research.run", {"id": rid}))["run"]["summary"]
    assert said.startswith("No new companies") and ("remembered" in said or "came back empty" in said), said


async def test_a_dry_repeat_run_looks_in_new_places_and_never_repicks_rejects(monkeypatch):
    """A repeat run whose searches give back only known companies widens once (dry=True) and finds new ones; companies
    the AI turned down are remembered and never offered to it again."""
    from app.domain.authority import prospecting
    c, *_ = await onboarded(monkeypatch, phone="+919822200411")
    plan = {"searches": [{"segment": "Refiners", "industry": "Oil and Gas", "q": "Refiners in India", "country": "IN"}], "sizes": []}
    wide = {"searches": [{"segment": "Pipeline operators", "industry": "Pipeline Transportation", "q": "Pipeline operators in India",
                          "country": "IN"}], "sizes": []}
    dry_calls = []

    async def searches(ctx, brief, before=(), dry=False):
        dry_calls.append(dry)
        return wide if dry else plan
    monkeypatch.setattr(prospecting, "search_queries", searches)

    async def same_page(ctx, s, sizes, page, trace, uid):       # the database keeps giving back the same companies
        return prospecting._fake_companies(s, 1)["companies"]
    monkeypatch.setattr(prospecting, "find_companies", same_page)
    offered = []
    real_pick = prospecting.pick

    async def pick(ctx, brief, cands):
        offered.append({x["domain"] for x in cands})
        kept = await real_pick(ctx, brief, cands)
        return kept[:3]                                          # the rest are a poor fit
    monkeypatch.setattr(prospecting, "pick", pick)
    await act(c, "prospects.start")
    await run_research()
    first = (await act(c, "prospects.latest"))["list"]
    assert first["new"] == 3 and dry_calls == [False]
    await act(c, "prospects.start")
    await run_research()
    second = (await act(c, "prospects.latest"))["list"]
    assert dry_calls[-1] is True                                 # ran dry, so it looked somewhere new
    assert second["new"] > 0 and all(r["domain"].startswith("pipeline") for r in second["rows"][:second["new"]])
    assert not offered[1] & offered[0]                           # neither the kept nor the turned-down companies came back


def test_size_bands_come_from_the_brief():
    from app.domain.authority.prospecting import sizes_for
    assert sizes_for("1,000–5,000 employees") == ["1000 - 4999"]
    assert sizes_for("200 to 2,000 people") == ["100 - 249", "250 - 499", "500 - 999", "1000 - 4999"]
    assert sizes_for("5,000+ employees") == ["5000 - 9999", ">10000"]
    assert sizes_for("mid-size") == []


async def test_the_search_asks_for_the_market_and_size_band_and_keeps_only_real_fits(monkeypatch):
    """Live on staging the routed search ignored the country: an India-and-Canada consultant got Peru and Italy. Now the
    database that honours industry, country and size is asked first; a weak fit is left off; buyers are looked for in
    the consultant's country."""
    from app.domain.authority import prospecting
    from app.integrations import llm
    c, *_ = await onboarded(monkeypatch, phone="+919822200411")
    sent = []
    monkeypatch.setattr(treg, "live", lambda: True)
    monkeypatch.setattr(settings, "LEADS_VERIFIED_EMAILS", False)      # this test is about the routed email finder
    monkeypatch.setattr(settings, "TREG_TOKEN", "tok_test")

    class C:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def request(self, method, url, params=None, json=None, headers=None):
            ep = url.rsplit("/", 1)[-1]
            sent.append({"ep": ep, "json": json, "headers": headers})
            if ep == "quickenrich.companies.search" and json["industry"]["include"] == ["Insurance"]:
                return Resp(422, {"message": "not a valid industry"})            # it doesn't know this industry name
            if ep == "quickenrich.companies.search":
                n = 2 * (json["page"] - 1)
                return Resp(200, {"success": True, "data": [
                    {"company_name": f"Bank {k}", "url": f"bank{k}.in", "country_code": "IN", "city": "Mumbai", "industry": "Banking",
                     "employee_count": "1000 - 4999", "services": ["Retail banking"]} for k in (n + 1, n + 2)]}, {"X-Treg-Cost-Micro": "9600"})
            if ep == "treg.people.email.find":                                   # bank1's person: a guess that isn't verified
                return Resp(200, {"output": {"email": f"p@{json['domain']}", "verified": json["domain"] != "bank1.in"}, "_treg": {}})
            if ep == "treg.people.email.verify":                                 # ...and the check says it isn't good
                return Resp(200, {"output": {"valid": False, "status": "invalid"}, "_treg": {}})
            if ep == "treg.companies.search":
                return Resp(200, {"output": {"companies": [{"name": "Star Health", "website_url": "starhealth.in", "country": "IN",
                                                            "industry": "Insurance", "company_size": "10K-50K"}]}, "_treg": {}})
            return Resp(200, {"output": {"people": [{"name": f"P {json['company_domain']}", "title": json["title"], "location": "Mumbai, India"}]},
                              "_treg": {}}, {"X-Treg-Cost-Micro": "7000"})
    monkeypatch.setattr(treg.httpx, "AsyncClient", C)

    async def plan(ctx, brief, before=(), dry=False):
        return {"searches": [{"segment": "Banks", "industry": "Banking", "country": "IN", "q": "mid-size banks in India"},
                             {"segment": "Insurers", "industry": "Insurance", "country": "IN", "q": "mid-size insurers in India"}],
                "sizes": ["1000 - 4999"]}
    monkeypatch.setattr(prospecting, "search_queries", plan)
    real_cj = llm.complete_json

    async def cj(size, system, prompt, fake, schema=None, **kw):
        if schema is prospecting.PICK_SCHEMA:                                   # Star Health is too big: a weak fit
            return {"picks": [{"i": 0, "fit": 88, "why": "Mid-size Indian bank"}, {"i": 1, "fit": 70, "why": "Bank"},
                              {"i": 2, "fit": 30, "why": "Too large"}]}, {"cost_paise": 1}
        return await real_cj(size, system, prompt, fake, schema=schema, **kw)
    monkeypatch.setattr(llm, "complete_json", cj)
    out = await act(c, "prospects.build")
    qe = [s for s in sent if s["ep"] == "quickenrich.companies.search"]
    assert qe[0]["json"]["country_code"]["include"] == ["IN"] and qe[0]["json"]["number_of_employees"]["include"] == ["1000 - 4999"]
    strict = [s for s in sent if s["ep"] == "treg.companies.search"]
    assert strict[0]["json"] == {"industry": "Insurance", "country": "IN", "limit": 15}                # the fallback keeps industry and country
    assert strict[0]["headers"]["X-Treg-Route-Strict-Filters"] == "1"
    assert [r["domain"] for r in out["rows"]] == ["bank1.in", "bank2.in"]                              # the weak fit is left off
    assert out["rows"][0]["size"] == "1000 - 4999" and out["rows"][0]["location"] == "Mumbai, IN"
    people = [s for s in sent if s["ep"] == "treg.people.search"]
    assert people and all(p["json"]["country"] == "IN" for p in people)
    assert [p.get("email_missing") for r in out["rows"] for p in r["people"]][:1] == [True]           # only verified emails go on the list
    assert (await act(c, "targets.list"))["total"] == sum(1 for r in out["rows"] for p in r["people"] if p.get("contact_id")) >= 1
    sent.clear()
    await act(c, "prospects.build")                                                                   # Find more: the next page
    assert [s["json"]["page"] for s in sent if s["ep"] == "quickenrich.companies.search"] == [2, 2]


async def test_shortlist_to_book_note_to_enquiry(monkeypatch):
    """The HVC promise: the Research Analyst's people get a note with the book, written in the consultant's tone, with a
    link to write back. The enquiry through that link is a lead from the book, and the note counts as replied."""
    from app.integrations import llm
    from app.domain.authority import book as B
    c, *_ = await onboarded(monkeypatch, phone="+919822200412")
    out = await act(c, "prospects.build")
    from app.domain.authority.prospecting import _summary
    assert out["book"]["added"] and "Add your book on the Book page" in _summary(out)
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    assert not await get_db().events.find_one({"workspace_id": ws["_id"], "type": "outreach.due"})     # no book yet: nothing to send

    asked = []
    monkeypatch.setattr(llm, "live", lambda: False)                    # the employee's own turn runs on its plan; the notes are Claude's

    async def cj(size, system, prompt, fake, schema=None, **kw):
        if schema is not B.NOTE_SCHEMA:
            return fake, {"cost_paise": 0}
        assert "Tone: Formal" in system and "Write no link" in system                             # the tone they set
        asked.append(prompt)
        import re as _re
        n = len(_re.findall(r'"i":', prompt))
        return {"notes": [{"i": i, "subject": "A field guide for delivery heads", "body": f"Hi there,\n\nI'm Smita. Something for you at https://x.y\n\nWarmly,\nSmita"}
                          for i in range(n)]}, {"cost_paise": 1}
    monkeypatch.setattr(llm, "complete_json", cj)
    await act(c, "book.save", {"title": "Delivery Without Drama", "link": "https://example.com/book"})
    ev = await get_db().events.find_one({"workspace_id": ws["_id"], "type": "outreach.due"})
    assert ev                                                                                         # the book is in: notes are due
    from app.automations.engine import dispatch
    await dispatch()
    assert await run_research() >= 1                                    # the book flow runs in the worker
    notes = await get_db().outreach.find({"workspace_id": ws["_id"]}).to_list(None)
    assert notes and all(n["status"] == "draft" and n["subject"] == "A field guide for delivery heads" for n in notes)
    assert "https://x.y" not in notes[0]["body"] and asked                                            # no links of its own
    ap = await get_db().approvals.find_one({"workspace_id": ws["_id"], "action": "outreach.send_batch", "status": "pending"})
    assert ap                                                                                         # one OK for the batch

    o = notes[0]
    body = B._with_links(ws, o, ws.get("book") or {"title": "Delivery Without Drama"})
    assert f"/api/public/b/{o['token']}" in body and f"/api/public/e/{o['token']}" in body and "Write to Smita" in body
    r = await c.get(f"/api/public/e/{o['token']}", follow_redirects=False)
    assert r.status_code == 302 and f"utm_source=book&utm_content={o['token']}" in r.headers["location"]
    slug = r.headers["location"].split("/form/")[1].split("?")[0]
    who = (await c.get(f"/api/public/e/{o['token']}/who")).json()
    assert who["email"] == o["email"]
    sub = await c.post(f"/api/public/{ws['slug']}/form/{slug}/submit", json={
        "contact": {"name": who["name"], "email": who["email"]}, "answers": {"q_help": "Could we talk about our vendor reviews?"},
        "utm": {"utm_source": "book", "utm_content": o["token"]}})
    assert sub.status_code == 200, sub.text
    pid = sub.json()["project_id"]
    pr = await get_db().projects.find_one({"_id": pid})
    o2 = await get_db().outreach.find_one({"_id": o["_id"]})
    assert o2["status"] == "replied" and o2["lead_project_id"] == pid and o2["enquired"]
    assert pr["source"] == "Book"


def test_a_work_email_must_be_at_the_company_the_person_was_found_at():
    """Cases from a live run (8 Dec): a company's other domains pass; a person's new employer does not."""
    from app.domain.authority.prospecting import same_company
    ok = [("vikas.deshmukh@suryodaybank.com", "suryoday.bank.in", "Suryoday Small Finance Bank Ltd"),
          ("goutam.datta@bajajlifeinsurance.com", "hr-bajajallianzlife.com", "Bajaj Allianz Life Insurance"),
          ("michael.dibden@canadalife.com", "canadavie.com", "Canada Vie"), ("dev.k@sliceit.com", "slicebank.com", "slice"),
          ("m.chandrasekaran@idbi.co.in", "idbifedral.com", "IDBI Fedral Llife Insurance Compan Limited"),
          ("amit@magmainsurance.com", "magmainsurance.com", "Magma General Insurance Limited")]
    moved = [("rick_dizazzo@manulife.com", "myctfs.com", "Canadian Tire Bank"),
             ("omprakash.seth@aubank.in", "idbifedral.com", "IDBI Fedral Llife Insurance Compan Limited"),
             ("cmongeon@oshawapower.ca", "canadavie.com", "Canada Vie")]
    assert all(same_company(e, {"domain": d, "name": n}) for e, d, n in ok)
    assert not any(same_company(e, {"domain": d, "name": n}) for e, d, n in moved)


async def test_people_whose_email_is_at_another_company_are_set_apart_unless_it_is_the_same_group(monkeypatch):
    """Live (8 Dec): a "Canadian Tire Bank" CIO's email was at manulife.com (moved), an Economical Insurance one at
    definityfinancial.com (its parent: the same company). Claude tells them apart; only the mover is left off."""
    from app.domain.authority import prospecting
    from app.integrations import llm
    c, *_ = await onboarded(monkeypatch, phone="+919822200413")
    real_lookup = prospecting.lookup_email
    odd = {0: ("a@parentgroup.com", True), 1: ("b@otherbank.com", True)}        # the first two companies' people

    async def lookup(ctx, company, person, trace=None):
        k = order.index(company["domain"]) if company["domain"] in order else -1
        return odd[k] if k in odd else await real_lookup(ctx, company, person, trace)
    order = []
    real_pick = prospecting.pick

    async def pick(ctx, brief, cands):
        out = await real_pick(ctx, brief, cands)
        order.extend(x["domain"] for x in out)
        return out
    monkeypatch.setattr(prospecting, "pick", pick)
    monkeypatch.setattr(prospecting, "lookup_email", lookup)
    asked = []
    real_cj = llm.complete_json

    async def cj(size, system, prompt, fake, schema=None, **kw):
        if schema is prospecting.SAME_SCHEMA:
            asked.append(prompt)
            return {"pairs": [{"i": 0, "same": True}, {"i": 1, "same": False}]}, {"cost_paise": 1}
        return await real_cj(size, system, prompt, fake, schema=schema, **kw)
    monkeypatch.setattr(llm, "complete_json", cj)
    out = await act(c, "prospects.build")
    assert len(asked) == 1 and "parentgroup.com" in asked[0] and "otherbank.com" in asked[0]          # one question for the list
    first, second = out["rows"][0]["people"][0], out["rows"][1]["people"][0]
    assert first["contact_id"] and first["email"] == "a@parentgroup.com"                              # same group: on the list
    assert second["moved"] and second["now_at"] == "otherbank.com" and not second.get("contact_id")   # moved: set apart
    assert out["book"]["moved"] == 1


async def test_lists_made_before_the_book_list_was_automatic_are_caught_up_when_the_book_goes_in(monkeypatch):
    """Staging, 8 Dec: two lists (searches that ran side by side) built before the change, so nobody was on the Book
    and PR list; the book went in, the Book and PR Manager looked at the empty list and stopped. Now the book alone
    starts the whole flow, in the worker, with no judgement call: both lists join, notes are drafted, the batch waits."""
    c, *_ = await onboarded(monkeypatch, phone="+919822200414")
    from app.automations.engine import dispatch
    from app.domain.authority import prospecting
    async def off(ctx, rows, trace=None):
        return {"added": 0, "no_email": 0, "moved": 0, "off": False, "full": False}
    real = prospecting.to_book_list
    monkeypatch.setattr(prospecting, "to_book_list", off)              # the old behaviour: the lists only
    await act(c, "prospects.build")
    await act(c, "prospects.build")
    assert (await act(c, "targets.list"))["total"] == 0
    monkeypatch.setattr(prospecting, "to_book_list", real)
    await act(c, "book.save", {"title": "The Catch-up Book", "link": "https://example.com/book"})
    ws = await get_db().workspaces.find_one({"book.title": "The Catch-up Book"})
    await dispatch()
    assert await run_research() >= 1
    lists = await get_db().prospect_lists.find({"workspace_id": ws["_id"]}).to_list(None)
    people = {(r["domain"], p["name"]) for lst in lists for r in lst["rows"] for p in r["people"]}
    assert all(p.get("contact_id") for lst in lists for r in lst["rows"] for p in r["people"])      # every list, every person
    assert (await act(c, "targets.list"))["total"] == len(people)
    notes = await get_db().outreach.find({"workspace_id": ws["_id"]}).to_list(None)
    assert len(notes) == len(people) and all(n["status"] == "draft" for n in notes)
    assert await get_db().approvals.find_one({"workspace_id": ws["_id"], "action": "outreach.send_batch", "status": "pending"})
    run = await get_db().research_runs.find_one({"workspace_id": ws["_id"], "kind": "book_notes"})
    assert run["status"] == "done" and "waiting for your OK" in run["summary"]
    # "Draft notes now" again: nobody new, nothing doubled, still one batch waiting.
    rid = (await act(c, "book.draft_notes"))["run_id"]
    await run_research()
    assert await get_db().outreach.count_documents({"workspace_id": ws["_id"]}) == len(notes)
    assert await get_db().approvals.count_documents({"workspace_id": ws["_id"], "action": "outreach.send_batch", "status": "pending"}) == 1
    assert (await get_db().research_runs.find_one({"_id": rid}))["status"] == "done"


async def test_pressing_find_while_a_search_runs_watches_that_search(monkeypatch):
    c, *_ = await onboarded(monkeypatch, phone="+919822200415")
    a = (await act(c, "prospects.start"))["run_id"]
    b = (await act(c, "prospects.start"))["run_id"]
    assert a == b


async def test_an_account_left_behind_catches_up_by_itself_with_no_button(monkeypatch):
    """Staging, 8 Dec: lists built before the change and a book saved before the flow was automatic. The sweep finds
    the work and does it: everyone onto the Book and PR list, the notes drafted, the batch up for one OK. Then nothing
    more to do: a second sweep starts nothing."""
    from app.domain.authority import prospecting
    from app.workers.jobs import j_book_sweep
    c, *_ = await onboarded(monkeypatch, phone="+919822200416")
    async def off(ctx, rows, trace=None):
        return {"added": 0, "no_email": 0, "moved": 0, "off": False, "full": False}
    real = prospecting.to_book_list
    monkeypatch.setattr(prospecting, "to_book_list", off)
    await act(c, "prospects.build")
    monkeypatch.setattr(prospecting, "book_notes_due", lambda ctx: _none())       # the old book.save: no flow started
    await act(c, "book.save", {"title": "The Left-behind Book", "link": "https://example.com/book"})
    monkeypatch.setattr(prospecting, "to_book_list", real)
    ws = await get_db().workspaces.find_one({"book.title": "The Left-behind Book"})
    assert await j_book_sweep() >= 1
    await run_research()
    assert await get_db().contacts.count_documents({"workspace_id": ws["_id"], "is_target": True}) > 0
    n = await get_db().outreach.count_documents({"workspace_id": ws["_id"], "status": "draft"})
    assert n == await get_db().contacts.count_documents({"workspace_id": ws["_id"], "is_target": True})
    assert await get_db().approvals.find_one({"workspace_id": ws["_id"], "action": "outreach.send_batch", "status": "pending"})
    from app.core.context import system_ctx
    from app.domain.authority.book import notes_due
    assert await notes_due(system_ctx(ws["_id"])) == ""                                # nothing left: the sweep leaves it alone


async def _none():
    return None


async def test_a_name_with_accents_does_not_stop_the_book_flow(monkeypatch):
    """Staging, 8-9 Dec: an accented name went into the lookup's request header, the request couldn't be built, and the
    whole run failed every fifteen minutes. Headers are ASCII now (the same name, the same key), and one person's
    failure never stops the others."""
    import httpx as real_httpx
    built = []

    class C:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def request(self, method, url, params=None, json=None, headers=None):
            real_httpx.Request(method, url, headers=headers)       # what httpx does first: fails on non-ASCII headers
            built.append(headers)
            return Resp(200, {"output": {"email": f"x@{json['domain']}", "verified": True}, "_treg": {}})
    monkeypatch.setattr(treg, "live", lambda: True)
    monkeypatch.setattr(settings, "LEADS_VERIFIED_EMAILS", False)      # this test is about the routed email finder
    monkeypatch.setattr(settings, "TREG_TOKEN", "tok_test")
    c, ws = await _ws("+919822200417")
    monkeypatch.setattr(treg.httpx, "AsyncClient", C)
    from app.core.context import system_ctx
    from app.domain.authority.prospecting import lookup_email
    ctx = system_ctx(ws)
    one = await lookup_email(ctx, {"domain": "promutuel.ca"}, {"name": "Régis Délayat", "linkedin": ""})
    again = await lookup_email(ctx, {"domain": "promutuel.ca"}, {"name": "Régis Délayat", "linkedin": ""})
    assert one[0] == "x@promutuel.ca" and all(h["Idempotency-Key"].isascii() for h in built)
    assert built[0]["Idempotency-Key"] == built[1]["Idempotency-Key"]                  # same person, same key: no second charge


async def test_one_failing_lookup_does_not_stop_the_others(monkeypatch):
    from app.domain.authority import prospecting
    c, *_ = await onboarded(monkeypatch, phone="+919822200418")
    real = prospecting.lookup_email

    async def flaky(ctx, company, person, trace=None):
        if person is first[0]:
            raise UnicodeEncodeError("ascii", "é", 0, 1, "not ascii")
        return await real(ctx, company, person, trace)
    first = []
    monkeypatch.setattr(prospecting, "lookup_email", flaky)
    orig = prospecting.to_book_list

    async def tbl(ctx, rows, trace=None):
        first.append(rows[0]["people"][0])
        return await orig(ctx, rows, trace)
    monkeypatch.setattr(prospecting, "to_book_list", tbl)
    out = await act(c, "prospects.build")
    people = [p for r in out["rows"] for p in r["people"]]
    assert people[0].get("email_missing") and sum(1 for p in people if p.get("contact_id")) == len(people) - 1


def test_a_short_form_of_muhammad_is_not_the_name_someone_goes_by():
    from app.domain.authority.book import greeting_name
    assert greeting_name("Mohd Rafek Mohd Abdul Wapat") == "Rafek"          # staging, 9 Dec: the note said "Hi Mohd"
    assert greeting_name("Md. Hasan Rahman") == "Hasan"
    assert greeting_name("Mohammed Al Farsi") == "Mohammed"                  # the full name is kept: many go by it
    assert greeting_name("Mohd") == "Mohd" and greeting_name("Dr Anita Rao") == "Dr Anita Rao"


async def test_the_note_preview_shows_the_links_added_when_it_is_sent(monkeypatch):
    c, *_ = await onboarded(monkeypatch, phone="+919822200419")
    await act(c, "prospects.build")
    await act(c, "book.save", {"title": "Delivery Without Drama", "link": "https://example.com/book"})
    await act(c, "outreach.prepare_batch", {})
    rows = await act(c, "outreach.list", {})
    assert rows and rows[0]["added"] == ["Read Delivery Without Drama", "Write to Smita if you'd like to talk about it.",
                                         "Don't want notes like this? Tell me and I won't write again."]


async def test_each_post_of_the_week_can_be_approved_or_skipped(monkeypatch):
    """Staging, 9 Dec: the three posts were drafts with nothing waiting for an OK, so "Approve in Approvals" led nowhere.
    Each post now waits in Needs your OK by itself, can be approved on the post too, and skipping either side skips both."""
    from app.core.context import system_ctx
    from app.domain.authority import content_studio
    from app.domain.authority.research_runs import Trace
    c, *_ = await onboarded(monkeypatch, phone="+919822200420")
    await act(c, "content.studio_start")
    await run_research()
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    items = (await act(c, "content.list", {"tab": "needs_ok"}))["items"]
    assert len(items) == 3 and all(i["approval_id"] for i in items)
    waiting = (await act(c, "approvals.list", {"status": "pending"}))
    waiting = waiting.get("items", waiting) if isinstance(waiting, dict) else waiting
    assert sum(1 for a in waiting if a["action"] == "content.publish") == 3

    one, two, three = items
    await act(c, "approvals.approve", {"id": one["approval_id"]})                       # in Needs your OK, or the post's Approve
    assert (await get_db().content_pieces.find_one({"_id": one["id"]}))["status"] == "ready_to_post"
    await act(c, "approvals.skip", {"id": two["approval_id"]})                          # skipped there: the post is skipped
    assert (await get_db().content_pieces.find_one({"_id": two["id"]}))["status"] == "skipped"
    await act(c, "content.update", {"id": three["id"], "skip": True})                   # skipped on the post: nothing waits
    assert (await get_db().approvals.find_one({"_id": three["approval_id"]}))["status"] == "skipped"

    # A run taken over by another worker (its first worker stopped) doesn't write, or ask, a second time.
    run = await get_db().research_runs.find_one({"workspace_id": ws["_id"], "kind": "content_week"})
    again = await content_studio.weekly_pack(system_ctx(ws["_id"]), Trace(system_ctx(ws["_id"]), run["_id"]))
    assert len(again["pieces"]) == 3
    assert await get_db().content_pieces.count_documents({"workspace_id": ws["_id"], "drafted_by": "agent:content_strategist"}) == 3
    assert await get_db().approvals.count_documents({"workspace_id": ws["_id"], "action": "content.publish"}) == 3


async def test_an_older_draft_with_nothing_waiting_can_still_be_approved_on_the_post(monkeypatch):
    c, *_ = await onboarded(monkeypatch, phone="+919822200421")
    d = await act(c, "content.draft", {})
    out = await act(c, "content.publish", {"id": d["id"]})
    assert out["status"] == "ready_to_post"


async def test_with_apollo_only_verified_emails_go_on_the_book_list_and_each_run_gives_eight(monkeypatch):
    """Staging, 9 Dec: 8 decision-makers found, 2 added; the email finder had no verified email for 5. With Apollo, only an
    email Apollo marks verified is used, details come with it, and a new list tops the Book list up to 8 people from the
    same companies (never in the 15-minute catch-up, which would spend again)."""
    from app.integrations import apollo
    from app.domain.authority import prospecting
    calls = []

    async def fake(path, body=None, params=None, **kw):
        calls.append((path, body))
        if path == "/findymail":
            return {"contact": None}
        if path == "/mixed_people/api_search":
            d = body["q_organization_domains_list"][0]
            assert body["contact_email_status"] == ["verified"] and ("person_titles" in body or "c_suite" in body["person_seniorities"])
            return {"people": [{"id": f"{d}:{i}", "first_name": f"Lead{i}", "title": "Director of Operations", "has_email": True} for i in range(3)]}
        out = []
        for det in body["details"]:
            if "id" in det:
                d, i = det["id"].rsplit(":", 1)
                out.append({"id": det["id"], "name": f"Lead{i} Kumar", "title": "Director of Operations", "email": f"lead{i}@{d}",
                            "email_status": "verified", "linkedin_url": f"https://www.linkedin.com/in/lead{i}", "city": "Pune",
                            "country": "India", "organization": {"name": "X", "primary_domain": d}})
            elif det["name"][-1] in "13579":
                out.append({"name": det["name"], "email": f"{det['name'].split()[0].lower()}@{det['domain']}", "email_status": "guessed",
                            "organization": {"primary_domain": det["domain"]}})                     # a guess: never used
            else:
                out.append({"name": det["name"], "email": f"{det['name'].split()[0].lower()}@{det['domain']}", "email_status": "verified",
                            "title": "COO", "organization": {"primary_domain": det["domain"]}})
        return {"matches": out, "credits_consumed": len(out)}
    monkeypatch.setattr(apollo, "live", lambda: True)
    monkeypatch.setattr(apollo, "_call", fake)
    c, *_ = await onboarded(monkeypatch, phone="+919822200422")
    out = await act(c, "prospects.build")
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    targets = await get_db().contacts.find({"workspace_id": ws["_id"], "is_target": True}).to_list(None)
    assert out["book"]["added"] == 8 and len(targets) == 8
    guessed = {d["name"] for path, b in calls if path == "/people/bulk_match" for d in b["details"] if "name" in d and d["name"][-1] in "13579"}
    assert guessed
    assert all(t["name"] not in guessed for t in targets)                                       # no guessed email went on
    assert all("@" in t["email"] for t in targets)
    assert not await get_db().tool_usage.find_one({"workspace_id": ws["_id"], "endpoint": {"$in": ["treg.people.email.find", "treg.people.email.verify"]}})
    assert any(p == "/findymail" for p, _ in calls)                                              # an unconfirmed match tries Findymail
    searches = sum(1 for p, _ in calls if p == "/mixed_people/api_search")
    await prospecting.sync_lists(__import__("app.core.context", fromlist=["system_ctx"]).system_ctx(ws["_id"]))
    assert sum(1 for p, _ in calls if p == "/mixed_people/api_search") == searches                # the catch-up doesn't search again


async def test_people_the_older_finder_had_no_email_for_are_checked_once_by_the_verified_one(monkeypatch):
    """Staging, 9 Dec: 13 people on earlier lists were "no email". With verified emails on, each is looked up once more
    by the catch-up (no button), added when a verified email turns up, and never looked up a third time."""
    from app.core.context import system_ctx
    from app.domain.authority import book as B, prospecting
    from app.integrations import apollo
    c, *_ = await onboarded(monkeypatch, phone="+919822200423")
    await act(c, "prospects.build")                                       # the older finder (treg fake): emails found or not
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    lst = await get_db().prospect_lists.find_one({"workspace_id": ws["_id"]})
    people = [p for r in lst["rows"] for p in r["people"]]
    for p in people:                                                      # as on staging: the older finder found none
        p.pop("contact_id", None), p.pop("email", None)
        p["email_missing"] = True
    await get_db().prospect_lists.update_one({"_id": lst["_id"]}, {"$set": {"rows": lst["rows"]}})
    await get_db().contacts.delete_many({"workspace_id": ws["_id"]})
    ctx = system_ctx(ws["_id"])
    assert await B.notes_due(ctx) == ""                                   # verified route off: nothing to redo
    asked = []

    async def fake(path, body=None, params=None, **kw):
        if path == "/findymail":
            return {"contact": None}
        asked.extend(d["name"] for d in body["details"])
        return {"matches": [{"name": d["name"], "title": "COO", "email": f"{d['name'].split()[-1].lower()}@{d['domain']}",
                             "email_status": "verified", "organization": {"primary_domain": d["domain"]}} for d in body["details"]]}
    monkeypatch.setattr(apollo, "live", lambda: True)
    monkeypatch.setattr(apollo, "_call", fake)
    assert await B.notes_due(ctx) == "people to add"                      # the sweep sees them: no button needed
    out = await prospecting.sync_lists(ctx)
    assert out["added"] == len({(r["domain"], p["name"]) for r in lst["rows"] for p in r["people"]}) and asked
    n = len(asked)
    await prospecting.sync_lists(ctx)
    assert len(asked) == n and await B.notes_due(ctx) != "people to add"  # once only


def test_a_domain_with_a_word_stuck_on_is_repaired():
    """Staging, 9 Dec: the search gave "cooperenergy.com.auexternal"; the email finder refused it, so one person got no email."""
    from app.domain.authority.prospecting import _domain
    assert _domain("cooperenergy.com.auexternal") == "cooperenergy.com.au"
    assert _domain("https://www.cooperenergy.com.au/external?x=1") == "cooperenergy.com.au"
    for ok in ("inpex.co.jp", "sapuraenergy.com.my", "tts-asia.com", "abc.co.uk", "bank1.in"):
        assert _domain(ok) == ok


async def test_a_lookup_that_errors_is_tried_again_and_a_repaired_domain_is_looked_up_again(monkeypatch):
    from app.core.context import system_ctx
    from app.core.util import AppError
    from app.domain.authority import prospecting
    from app.integrations import apollo
    c, *_ = await onboarded(monkeypatch, phone="+919822200424")
    await act(c, "prospects.build")
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    lst = await get_db().prospect_lists.find_one({"workspace_id": ws["_id"]})
    r0 = lst["rows"][0]
    for r in lst["rows"]:
        for p in r["people"]:
            p.pop("contact_id", None), p.pop("email", None)
            p.update(email_missing=True, verified_check=True)                # all checked already...
    r0["domain"] = "acmeenergy.com.auexternal"                                # ...but this company's domain was read wrongly
    await get_db().prospect_lists.update_one({"_id": lst["_id"]}, {"$set": {"rows": lst["rows"]}})
    await get_db().contacts.delete_many({"workspace_id": ws["_id"]})
    asked, fail = [], [True]

    async def fake(path, body=None, params=None, **kw):
        if fail[0]:
            raise AppError("upstream", "refused")
        if path == "/findymail":
            return {"contact": None}
        asked.extend((d["name"], d["domain"]) for d in body["details"])
        return {"matches": [{"name": d["name"], "title": "COO", "email": f"x@{d['domain']}", "email_status": "verified",
                             "organization": {"primary_domain": d["domain"]}} for d in body["details"]]}
    monkeypatch.setattr(apollo, "live", lambda: True)
    monkeypatch.setattr(apollo, "_call", fake)
    ctx = system_ctx(ws["_id"])
    await prospecting.sync_lists(ctx)                                         # the finder errors: nobody is marked checked
    lst = await get_db().prospect_lists.find_one({"_id": lst["_id"]})
    assert lst["rows"][0]["domain"] == "acmeenergy.com.au"
    assert not any(p.get("verified_check") for p in lst["rows"][0]["people"])
    fail[0] = False
    out = await prospecting.sync_lists(ctx)                                   # next pass: looked up, at the right domain
    assert out["added"] >= 1 and all(d == lst["rows"][0]["domain"] for _n, d in asked)


def test_the_picture_prints_only_words_from_the_post_and_never_an_unstated_number():
    from app.domain.authority.content_studio import image_prompt
    p = {"body": "For 3 years revenue stayed flat.", "image_format": "stat card", "image_text": "3 years. Same revenue.", "image_prompt": "a flat line"}
    assert '"3 years. Same revenue."' in image_prompt(p)
    assert "No words or letters" in image_prompt(dict(p, image_text="Revenue up 40%"))          # 40 isn't in the post
    assert "Format: editorial illustration" in image_prompt(dict(p, image_format="meme"))
