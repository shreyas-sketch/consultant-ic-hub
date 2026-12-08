"""The Research Analyst's first job after the brief: twenty target companies, each with the named decision-makers.

From the Practice Brief (who they serve, the buyers, company size, where) it searches companies through treg.to, has
Claude keep the twenty that fit the niche best (with one line why), then finds the buyers at each by title. Nothing
is sent to anyone. A work email is looked up only when the consultant adds a person to their targets, so they pay for
the people they choose, not for every row.
"""
import asyncio
import json
import re
from app.core import limits
from app.core.util import AppError, clean, now
from app.domain.registry import ADMINS, STAFF, P, action
from app.integrations import llm, treg

N = 20


def _first(row: dict, *keys):
    for k in keys:
        v = row.get(k)
        if v not in (None, "", [], {}):
            return v
    return ""


def _domain(v: str) -> str:
    v = str(v or "").lower().strip()
    v = re.sub(r"^https?://", "", v)
    return v.split("/")[0].removeprefix("www.")


def company_row(r: dict) -> dict:
    """treg's providers answer in their own shapes: read the common fields from any of them."""
    size = _first(r, "employees", "employee_count", "size", "headcount", "employees_range", "company_size")
    loc = _first(r, "location", "hq", "headquarters", "country", "city")
    if isinstance(loc, dict):
        loc = ", ".join(str(x) for x in loc.values() if x)
    return {"name": str(_first(r, "name", "organization", "company_name", "company"))[:120],
            "domain": _domain(_first(r, "domain", "website", "website_url", "url")),
            "industry": str(_first(r, "industry", "industries", "sector"))[:120], "size": str(size)[:60], "location": str(loc)[:120]}


def person_row(r: dict) -> dict:
    name, title = str(_first(r, "name", "full_name")).strip(), str(_first(r, "title", "job_title", "headline")).strip()
    if not title and re.search(r"\s[-–|]\s", name):        # some providers put the headline in the name: "Ryan Davis - Sr. Driller at X"
        name, title = [x.strip() for x in re.split(r"\s[-–|]\s", name, maxsplit=1)]
    return {"name": name[:120], "title": title[:160], "linkedin": str(_first(r, "profile_url", "linkedin_url", "linkedin"))[:300],
            "location": str(_first(r, "location", "city"))[:120] if not isinstance(r.get("location"), dict) else ""}


def short_title(t: str) -> str:
    return re.split(r"\s*[(;,]", t or "")[0].strip()[:80]


def queries(brief: dict) -> list:
    """Rule-based searches, one per segment: the fallback when the AI is off ('Banks and NBFCs in India')."""
    w = brief.get("who") or {}
    where = next((l for l in w.get("locations") or [] if l), "India")
    size = w.get("company_size") or ""
    segs = [s["name"] for s in (w.get("segments") or []) if s.get("name")][:3] or [brief.get("headline") or brief.get("positioning") or "companies"]
    segs = [re.split(r",|\s+especially\s+|\s+running\s+|\s+that\s+|\s+whose\s+", s)[0].strip() for s in segs]
    return [{"segment": s, "q": f"{s} in {where}" + (f" with {size}" if re.search(r"\d", size) else ""),
             "country": "IN" if "india" in where.lower() else ""} for s in segs]


Q_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["queries"], "properties": {"queries": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["segment", "q", "country"],
    "properties": {"segment": {"type": "string"}, "q": {"type": "string"}, "country": {"type": "string"}}}}}}


async def search_queries(ctx, brief: dict, before: list = ()) -> list:
    """Two or three short company searches a business database understands, written from the brief by Claude.
    `before`: searches already run for this practice; new ones look elsewhere, so "Find more" finds new companies."""
    fake = {"queries": queries(brief)}
    again = ("\nThese searches were already run for this consultant: write different ones (another segment from the brief, "
             "a neighbouring industry that has the same problem, another city or region they serve, another company size), "
             "so that new companies come up.") if before else ""
    data, res = await llm.complete_json(
        "large", "You write searches for a company database, to find the companies an independent consultant should approach. "
                 "Write 2 or 3 searches, one per client segment, best segment first. Each q is a short plain description of the kind of "
                 "company, as a database would describe it (industry, type, place, size words), under 12 words, e.g. 'mid-size "
                 "insurance companies in India'. country is the ISO code to filter on ('IN'), or '' for several countries. segment "
                 "is the segment's short name." + again,
        f"<brief>{json.dumps({k: brief.get(k) for k in ('positioning', 'headline', 'who')}, ensure_ascii=False)}</brief>"
        + (f"\n<already_searched>{json.dumps(list(before)[-12:], ensure_ascii=False)}</already_searched>" if before else ""),
        fake, max_tokens=800, schema=Q_SCHEMA, effort="low")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    qs = [q for q in (data or fake).get("queries") or [] if str(q.get("q") or "").strip()][:3]
    return [{"segment": q["segment"][:80], "q": q["q"][:120], "country": q["country"].upper()[:2] if len(q.get("country") or "") == 2 else ""}
            for q in qs] or queries(brief)


PICK_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["picks"], "properties": {"picks": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["i", "fit", "why"],
    "properties": {"i": {"type": "integer"}, "fit": {"type": "integer"}, "why": {"type": "string"}}}}}}


async def pick(ctx, brief: dict, cands: list) -> list:
    """Claude keeps the companies that fit the niche, best first, each with one plain line why. Never invents a company."""
    fake = {"picks": [{"i": i, "fit": 90 - 3 * i, "why": c.get("segment", "")} for i, c in enumerate(cands[:N])]}
    who = {k: (brief.get("who") or {}).get(k) for k in ("segments", "buyers", "company_size", "locations")}
    keep_apart = {"constraints": brief.get("constraints"), "never_claim": brief.get("never_claim"), "stop_saying": brief.get("stop_saying")}
    data, res = await llm.complete_json(
        "large", "You are a research analyst for an independent consultant. From a list of companies found by a search, keep the ones "
                 "that fit the consultant's niche, best fit first, at most 20. For each give its index i, fit (0 to 100, how well it fits the "
                 "niche) and one short line why it fits, "
                 "from what is listed and general knowledge of the company; no numbers you are not sure of. Leave out companies that "
                 "do not fit (wrong industry, too small, a vendor rather than a buyer), and never the consultant's own current or former "
                 "employer or anyone the brief says they must keep separate from (see constraints and never_claim).",
        f"<niche>{json.dumps({'positioning': brief.get('positioning'), 'who': who, **keep_apart}, ensure_ascii=False)}</niche>\n"
        f"<companies>{json.dumps([dict(i=i, **{k: c[k] for k in ('name', 'domain', 'industry', 'size', 'location')}) for i, c in enumerate(cands)], ensure_ascii=False)}</companies>",
        fake, max_tokens=3000, schema=PICK_SCHEMA, effort="medium")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    out, seen = [], set()
    for p in (data or fake).get("picks") or []:
        i = p.get("i")
        if isinstance(i, int) and 0 <= i < len(cands) and i not in seen:
            seen.add(i)
            out.append(dict(cands[i], why=str(p.get("why") or "")[:200], fit=max(0, min(100, int(p.get("fit") or 0)))))
    return out[:N]


PEOPLE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["keep"], "properties": {"keep": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["row", "person"],
    "properties": {"row": {"type": "integer"}, "person": {"type": "integer"}}}}}}


async def keep_buyers(ctx, brief: dict, rows: list) -> list:
    """A title search also returns people who only share a word with the title. Claude keeps the ones whose role could
    plausibly buy or sponsor this consultant's work; everyone else is dropped (fewer, better names)."""
    listed = [{"row": i, "person": j, "company": r["name"], "title": p["title"]} for i, r in enumerate(rows) for j, p in enumerate(r["people"])]
    if not listed:
        return rows
    fake = {"keep": [{"row": x["row"], "person": x["person"]} for x in listed]}
    data, res = await llm.complete_json(
        "large", "You check a consultant's prospect list. Keep only the people whose job title shows they could buy, sponsor or lead the "
                 "work this consultant sells (the buyers listed in the brief, or a clearly senior equivalent). Drop individual contributors, "
                 "unrelated functions and unclear titles.",
        f"<brief>{json.dumps({'positioning': brief.get('positioning'), 'buyers': (brief.get('who') or {}).get('buyers')}, ensure_ascii=False)}</brief>\n"
        f"<people>{json.dumps(listed, ensure_ascii=False)}</people>", fake, max_tokens=2000, schema=PEOPLE_SCHEMA, effort="low")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    keep = {(k.get("row"), k.get("person")) for k in (data or fake).get("keep") or []}
    return [dict(r, people=[p for j, p in enumerate(r["people"]) if (i, j) in keep]) for i, r in enumerate(rows)]


def _fake_companies(q):
    base = re.sub(r"\W+", "", q["segment"].lower())[:10] or "co"
    return {"companies": [{"name": f"{q['segment']} company {k + 1}", "domain": f"{base}{k + 1}.example"} for k in range(8)]}


def _fake_people(domain, title):
    return {"people": [{"name": f"Test Person {domain.split('.')[0][-1:]}", "title": title, "profile_url": ""}]}


class _NoTrace:
    """Stands in when nobody is watching (tests, the sync action)."""
    async def step(self, *a, **k):
        return ""

    async def end(self, *a, **k):
        pass

    async def found(self, *a, **k):
        pass


def _company_cards(out):
    rows = [company_row(r) for r in (out or {}).get("companies") or []]
    from app.domain.authority.research_runs import favicon
    return [{"title": c["name"], "sub": " · ".join(x for x in (c["domain"], c["industry"], c["size"], c["location"]) if x),
             "image": favicon(c["domain"]), "url": f"https://{c['domain']}" if c["domain"] else ""} for c in rows if c["name"]]


def _people_cards(company):
    def cards(out):
        rows = [person_row(r) for r in (out or {}).get("people") or []]
        return [{"title": p["name"], "sub": " · ".join(x for x in (p["title"], company) if x), "avatar": p["name"], "url": p["linkedin"]}
                for p in rows if p["name"]]
    return cards


async def build(ctx, trace=None) -> dict:
    from app.domain.authority.research_runs import favicon
    tr = trace or _NoTrace()
    ws = await ctx.ws()
    brief = (ws.get("setup") or {}).get("brief")
    if not brief:
        raise AppError("no_brief", "Upload your niche document first, so I know who to look for.", 409)
    # Earlier lists: their searches aren't run again and their companies aren't shown again as new ("Find more").
    earlier = await ctx.data.prospect_lists.find({}, sort=[("at", -1)], limit=10)
    before = [q for lst in reversed(earlier) for q in lst.get("queries") or []]
    shown = {r["domain"] for lst in earlier for r in lst.get("rows") or [] if r.get("domain")}
    sid = await tr.step("think", "Reading your brief and writing new company searches" if earlier else
                        "Reading your brief and writing the company searches")
    qs = await search_queries(ctx, brief, before)
    await tr.end(sid, chips=[q["q"] for q in qs])
    cands, seen = [], set(shown)
    uid = getattr(ctx, "user_id", None)
    for q in qs:
        r = await treg.call(ctx.ws_id, "treg.companies.search", {"q": q["q"], **({"country": q["country"]} if q["country"] else {}), "limit": 15},
                            feature="target_list", fake=_fake_companies(q), user_id=uid, trace=trace, ask=q["q"], preview=_company_cards,
                            lane="scanned")
        for row in (r["output"] or {}).get("companies") or []:
            c = company_row(row)
            if c["name"] and c["domain"] and c["domain"] not in seen:
                seen.add(c["domain"])
                cands.append(dict(c, segment=q["segment"]))
    sid = await tr.step("think", f"Checking which of {len(cands)} companies fit your niche")
    picked = await pick(ctx, brief, cands) if cands else []
    await tr.end(sid)
    await tr.found(f"{len(picked)} companies fit", [{"title": c["name"], "sub": c["why"], "image": favicon(c["domain"]),
                                                     "url": f"https://{c['domain']}", "badge": c.get("segment", ""), "score": c.get("fit")} for c in picked],
                   badge="shortlist", lane="shortlist")
    titles = [short_title(b) for b in (brief.get("who") or {}).get("buyers") or [] if short_title(b)][:2] or ["Chief Executive Officer"]
    sem = asyncio.Semaphore(5)

    async def people(c):
        async with sem:
            for t in titles:
                try:
                    r = await treg.call(ctx.ws_id, "treg.people.search", {"company_domain": c["domain"], "title": t, "limit": 2},
                                        feature="target_list", fake=_fake_people(c["domain"], t), user_id=uid, trace=trace,
                                        ask=f"{t} at {c['name']}", preview=_people_cards(c["name"]), lane="people")
                except AppError as e:
                    if e.code == "limit":
                        raise
                    continue
                ps = [person_row(x) for x in (r["output"] or {}).get("people") or []]
                ps = [p for p in ps if p["name"] and p["title"]][:2]       # a name with no role isn't a decision-maker
                if ps:
                    return ps
            return []
    found = await asyncio.gather(*(people(c) for c in picked))
    sid = await tr.step("think", "Keeping the people who could buy your work")
    rows = await keep_buyers(ctx, brief, [dict(c, people=ps) for c, ps in zip(picked, found)])
    await tr.end(sid)
    new = len(rows)
    if earlier:                   # the earlier companies stay on the list, after the new ones (and the people already added)
        kept = {r["domain"] for r in rows}
        for r in earlier[0].get("rows") or []:
            if r.get("domain") not in kept and len(rows) < 100:
                rows.append(dict(r, earlier=True))
                kept.add(r.get("domain"))
    lst = await ctx.data.prospect_lists.insert({"status": "ready", "rows": rows, "new": new, "queries": [q["q"] for q in qs], "titles": titles,
                                                "brief_version": (ws.get("setup") or {}).get("brief_version"), "at": now(), "by": uid})
    named = sum(1 for r in rows[:new] if r["people"])
    await tr.found(f"Your target list: {new} {'new ' if earlier else ''}companies, {named} with a named decision-maker",
                   [{"title": p["name"], "sub": f"{p['title']} · {r['name']}", "avatar": p["name"], "url": p["linkedin"],
                     "image": favicon(r["domain"])} for r in rows[:new] for p in r["people"]], badge="result", lane="result")
    if trace is None:
        await ctx.data.agent_runs.insert({"agent": "research", "trigger": {"kind": "brief"}, "status": "done", "tool_calls": [], "cost_paise": 0,
                                          "summary": f"Found {len(rows)} target companies from your brief, {named} with named decision-makers. "
                                                     "Review them in Authority › Book › Find targets.", "user_id": uid})
    return {"id": lst["_id"], "rows": rows, "new": new, "more": bool(earlier), "queries": lst["queries"], "titles": titles, "named": named}


def _summary(out):
    if out.get("more") and not out.get("new"):
        return "No new companies this time: the searches found only companies already on your list."
    return f"Found {out.get('new', len(out['rows']))} {'new ' if out.get('more') else ''}target companies, {out['named']} with a named decision-maker."


@action("prospects.build", "internal", roles=STAFF, agent_ok=False,
        desc="Find 20 target companies with named decision-makers from the Practice Brief (treg.to). Nothing is sent.")
async def prospects_build(ctx, p):
    return await build(ctx)


@action("prospects.start", "internal", roles=STAFF, agent_ok=False,
        desc="Start finding target companies in the background; watch it with research.run.")
async def prospects_start(ctx, p):
    from app.domain.authority.research_runs import start
    more = await ctx.data.prospect_lists.find_one({})
    rid = await start(ctx, "research", "Finding more target companies from your brief" if more else "Finding 20 target companies from your brief",
                      "prospects")
    return {"run_id": rid}


@action("prospects.latest", "read", roles=STAFF, desc="The latest target-company list.")
async def prospects_latest(ctx, p):
    lst = await ctx.data.prospect_lists.find_one({}, sort=[("at", -1)])
    if not lst:
        return {"list": None}
    return {"list": {"id": lst["_id"], "rows": lst["rows"], "new": lst.get("new", len(lst["rows"])), "queries": lst.get("queries"), "titles": lst.get("titles"),
                     "at": clean({"at": lst["at"]})["at"]}}


class AddIn(P):
    list_id: str
    row: int
    person: int


@action("prospects.add_target", "internal", AddIn, roles=STAFF, agent_ok=False,
        desc="Find this person's work email (treg.to) and add them to the target list.")
async def prospects_add_target(ctx, p: AddIn):
    from app.domain.authority.book import add_target
    lst = await ctx.data.prospect_lists.get(p.list_id)
    if not lst or not (0 <= p.row < len(lst["rows"])) or not (0 <= p.person < len(lst["rows"][p.row]["people"])):
        raise AppError("not_found", "That person isn't on the list any more.", 404)
    c, person = lst["rows"][p.row], lst["rows"][p.row]["people"][p.person]
    if person.get("contact_id"):
        return {"added": True, "email": person.get("email"), "contact_id": person["contact_id"]}
    first = person["name"].split()[0].lower() if person["name"] else "test"
    r = await treg.call(ctx.ws_id, "treg.people.email.find", {"domain": c["domain"], "full_name": person["name"]}, feature="email_find",
                        fake={"email": f"{first}@{c['domain']}", "confidence": 90}, idem=f"email:{ctx.ws_id}:{c['domain']}:{person['name']}",
                        user_id=getattr(ctx, "user_id", None))
    email = str((r["output"] or {}).get("email") or "").strip()
    if not email:
        person["email_missing"] = True
        await ctx.data.prospect_lists.update({"_id": lst["_id"]}, {"rows": lst["rows"]})
        return {"added": False, "message": f"No work email found for {person['name']}. You can still reach them on LinkedIn."}
    contact, _ = await add_target(ctx, {"name": person["name"], "email": email, "company": c["name"], "role": person["title"],
                                        "why": c.get("why") or c.get("segment")})
    person.update(email=email, contact_id=contact["_id"])
    await ctx.data.prospect_lists.update({"_id": lst["_id"]}, {"rows": lst["rows"]})
    return {"added": True, "email": email, "contact_id": contact["_id"]}


# ---------------- research spend, for the practice ----------------

@action("research.usage", "read", roles=ADMINS, agent_ok=False, desc="Research data (treg.to) used this month: allowance, spend and recent calls.")
async def research_usage(ctx, p):
    b = await treg.research_budget(ctx.ws_id)
    recent = await ctx.data.tool_usage.find({}, sort=[("at", -1)], limit=20)
    return dict(b, recent=[{"feature": r.get("feature"), "endpoint": r.get("endpoint"), "billed_paise": r.get("billed_paise"),
                            "ok": r.get("ok"), "at": r.get("at")} for r in recent])
