"""The Research Analyst's first job after the brief: twenty target companies, each with the named decision-makers.

Consultants start with no leads, so this list is how they get them. From the Practice Brief (segments, buyers,
company size, where) Claude plans the searches: an exact industry, one country each, the brief's size bands. A
company database that honours all three answers them (quickenrich through treg), so the companies are in the
consultant's market and size band, with their real size, place and a line about them. Claude keeps the ones that fit
(fit 50 or more, one line why), then the buyers at each are found by title, preferring people based where the
consultant works. Consultants start with no leads, so the people found go straight onto the Book and PR Manager's
target list: their work email is looked up (about $0.001 each) and only a verified one is kept, so a book note never
bounces off the consultant's own inbox. The Book and PR Manager then writes each of them a note with the book and an
enquiry link, which waits for the consultant's OK (one tap for the batch, or none on Auto). "Find more" asks the next
page of the same searches, and new ones.

Checked live on staging (8 Dec 2026): treg's routed company search went to a free provider that ignores the country,
so a consultant for India and Canada got insurers in Peru, Italy and the US, with no size or place to judge them by.
"""
import asyncio
import json
import logging
import os
import re
from app.core import limits, settings
from app.core.util import AppError, clean, now
from app.domain.registry import ADMINS, STAFF, P, action
from app.integrations import llm, treg

log = logging.getLogger("app.research")

N = 20
MIN_FIT = 50          # a company Claude scores below this is left off: fewer, real leads rather than padding
ROWS = 10             # companies asked per search: the price dial (about $0.005 a company)
MAX_SEARCHES = 5
WIDEN_BELOW = 5        # fewer new companies than this on a repeat run: plan searches in new places, once
# The company database's size bands, exactly as it takes them (checked live).
SIZES = ["20 - 99", "100 - 249", "250 - 499", "500 - 999", "1000 - 4999", "5000 - 9999", ">10000"]
_BANDS = [(20, 99), (100, 249), (250, 499), (500, 999), (1000, 4999), (5000, 9999), (10000, 10 ** 9)]
COUNTRIES = {"india": ["IN"], "canada": ["CA"], "united states": ["US"], "usa": ["US"], "us": ["US"], "america": ["US"],
             "united kingdom": ["GB"], "uk": ["GB"], "england": ["GB"], "singapore": ["SG"], "uae": ["AE"], "dubai": ["AE"],
             "united arab emirates": ["AE"], "saudi arabia": ["SA"], "australia": ["AU"], "germany": ["DE"], "malaysia": ["MY"],
             "indonesia": ["ID"], "south-east asia": ["SG", "MY", "ID"], "southeast asia": ["SG", "MY", "ID"], "gcc": ["AE", "SA"],
             "middle east": ["AE", "SA"], "europe": ["GB", "DE"], "netherlands": ["NL"], "france": ["FR"], "japan": ["JP"]}


def _first(row: dict, *keys):
    for k in keys:
        v = row.get(k)
        if v not in (None, "", [], {}):
            return v
    return ""


def _domain(v: str) -> str:
    """The company's web domain from whatever a provider gives: a URL, a bare domain, or a domain with something glued on
    (staging, 9 Dec: "cooperenergy.com.auexternal", which the email finders refuse)."""
    v = str(v or "").lower().strip()
    v = re.sub(r"^[a-z]+://", "", v)
    v = re.split(r"[/\\?#:,;|\s]", v, maxsplit=1)[0].removeprefix("www.").strip(".")
    m = re.match(r"^(.+\.(?:com|co|org|net|gov|edu|ac|or|ne|go)\.[a-z]{2})[a-z]+$", v)    # a country domain with a word stuck on
    return m.group(1) if m else v


def company_row(r: dict) -> dict:
    """treg's providers answer in their own shapes: read the common fields from any of them."""
    size = _first(r, "employee_count", "company_size", "employees", "size", "headcount", "employees_range")
    loc = _first(r, "location", "hq", "headquarters")
    if isinstance(loc, dict):
        loc = ", ".join(str(x) for x in loc.values() if x)
    country = str(_first(r, "country_code", "country", "hq_country")).strip()
    if not loc:
        loc = ", ".join(str(x) for x in (r.get("city"), country) if x)
    about = _first(r, "description", "short_description", "tagline")
    if not about and isinstance(r.get("services"), list):
        about = ", ".join(str(x) for x in r["services"][:6])
    return {"name": str(_first(r, "name", "company_name", "organization", "company"))[:120],
            "domain": _domain(_first(r, "domain", "url", "website_url", "website", "email_domain")),
            "industry": str(_first(r, "industry", "industries", "sector"))[:120], "size": str(size)[:60], "location": str(loc)[:120],
            "country": country.upper() if len(country) == 2 else "", "about": str(about)[:220],
            "linkedin": str(_first(r, "linkedin_url", "linkedin"))[:300]}


def person_row(r: dict) -> dict:
    name, title = str(_first(r, "name", "full_name")).strip(), str(_first(r, "title", "job_title", "headline")).strip()
    if not title and re.search(r"\s[-–|]\s", name):        # some providers put the headline in the name: "Ryan Davis - Sr. Driller at X"
        name, title = [x.strip() for x in re.split(r"\s[-–|]\s", name, maxsplit=1)]
    return {"name": name[:120], "title": title[:160], "linkedin": str(_first(r, "profile_url", "linkedin_url", "linkedin"))[:300],
            "location": str(_first(r, "location", "city"))[:120] if not isinstance(r.get("location"), dict) else ""}


def short_title(t: str) -> str:
    return re.split(r"\s*[(;,]", t or "")[0].strip()[:80]


def sizes_for(text: str) -> list:
    """The size bands a brief's 'company size' covers ('1,000–5,000 employees' -> ['1000 - 4999']); [] if it gives no numbers."""
    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text or "")]
    if not nums:
        return []
    lo, hi = min(nums), (max(nums) if len(nums) > 1 else 10 ** 9)
    if re.search(r"\+|or more|above|over", text or "") and len(nums) == 1:
        hi = 10 ** 9
    return [SIZES[i] for i, (a, b) in enumerate(_BANDS) if a < hi and b >= lo]


def countries_for(brief: dict) -> list:
    """[(ISO code, the place as the brief names it)] for the brief's locations; India if it names none we know."""
    out = []
    for place in (brief.get("who") or {}).get("locations") or []:
        for name, codes in COUNTRIES.items():
            if re.search(rf"\b{re.escape(name)}\b", place.lower()):
                out += [(c, place) for c in codes if c not in [x for x, _ in out]]
    return out or [("IN", "India")]


def queries(brief: dict) -> dict:
    """Rule-based searches, one per segment and country: the fallback when the AI is off."""
    w = brief.get("who") or {}
    segs = [s["name"] for s in (w.get("segments") or []) if s.get("name")][:3] or [brief.get("headline") or brief.get("positioning") or "companies"]
    segs = [re.split(r",|\s+especially\s+|\s+running\s+|\s+that\s+|\s+whose\s+", s)[0].strip() for s in segs]
    out = [{"segment": s, "industry": "", "country": cc, "q": f"{s} in {place}"} for s in segs for cc, place in countries_for(brief)[:2]]
    return {"searches": out[:MAX_SEARCHES], "sizes": sizes_for(w.get("company_size") or "")}


Q_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["searches", "sizes"], "properties": {
    "sizes": {"type": "array", "items": {"type": "string", "enum": SIZES}},
    "searches": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["segment", "industry", "country", "q"],
                                            "properties": {"segment": {"type": "string"}, "industry": {"type": "string"},
                                                           "country": {"type": "string"}, "q": {"type": "string"}}}}}}


async def search_queries(ctx, brief: dict, before: list = (), dry: bool = False) -> dict:
    """{"searches": [{segment, industry, country, q}], "sizes": [band]}: the company searches, planned from the brief by
    Claude. `before`: searches already run for this practice; new ones look elsewhere as well ("Find more")."""
    fake = queries(brief)
    again = ("\nThese searches were already run for this consultant (they will be paged further anyway): add different ones "
             "where the brief allows (another segment, a neighbouring industry with the same problem, another country they serve).") if before else ""
    if dry:
        again += ("\nThose searches have run dry: they now return only companies already found. Write only different ones: a "
                  "neighbouring industry whose companies have the same problem, the next company size up or down, or another "
                  "country the consultant could serve. Never repeat an industry and country already searched.")
    data, res = await llm.complete_json(
        "large", "You plan searches in a company database, to find the companies an independent consultant should approach. "
                 f"Write one search per client segment and country they serve, best segment and main country first, at most {MAX_SEARCHES}. "
                 "Each search: segment, the segment's short name; industry, the companies' LinkedIn industry exactly as LinkedIn names "
                 "it today (for example Banking, Insurance, Financial Services, Retail, Manufacturing, Motor Vehicle Manufacturing, "
                 "Oil and Gas, IT Services and IT Consulting, Hospitals and Health Care); country, one ISO 3166 two-letter code (for "
                 "a region such as South-East Asia, a search for each of its main countries); q, the same search in plain words, "
                 "under 12 words. sizes: the company size bands, from the list, that match who they serve; none if the brief "
                 "doesn't say." + again,
        f"<brief>{json.dumps({k: brief.get(k) for k in ('positioning', 'headline', 'who')}, ensure_ascii=False)}</brief>"
        + (f"\n<already_searched>{json.dumps(list(before)[-12:], ensure_ascii=False)}</already_searched>" if before else ""),
        fake, max_tokens=1200, schema=Q_SCHEMA, effort="low")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    d = data or fake
    out = []
    for s in d.get("searches") or []:
        cc = str(s.get("country") or "").strip().upper()
        if not (s.get("q") or s.get("industry")):
            continue
        out.append({"segment": str(s.get("segment") or "")[:80], "industry": str(s.get("industry") or "").strip()[:80],
                    "country": cc if len(cc) == 2 else "", "q": str(s.get("q") or "")[:120]})
    sizes = [x for x in d.get("sizes") or [] if x in SIZES]
    return {"searches": out[:MAX_SEARCHES] or fake["searches"], "sizes": sizes}


def _key(s, sizes):
    """One search, for paging it further next time (a plain-words search when it has no industry)."""
    return f"{(s['industry'] or s['q']).lower()}|{s['country']}|{','.join(sizes)}"


def _rows(out):
    out = out or {}
    rows = out.get("companies") if isinstance(out, dict) else None
    if rows is None and isinstance(out, dict):
        rows = out.get("data")
    return rows if isinstance(rows, list) else []


async def find_companies(ctx, s: dict, sizes: list, page: int, trace, uid) -> list:
    """One planned search. First the company database that honours industry, country and size together; if it doesn't
    know the industry (or finds nothing), treg's routed search on industry and country, keeping only providers that
    honour the country; last, the plain-words search."""
    ask = s["q"] or f"{s['industry']} companies in {s['country']}"
    common = dict(feature="target_list", user_id=uid, trace=trace, ask=ask, preview=_company_cards, lane="scanned")
    if s["industry"] and s["country"]:
        body = {"industry": {"include": [s["industry"]], "exclude": []}, "country_code": {"include": [s["country"]], "exclude": []},
                "per_page": ROWS, "page": page}
        if sizes:
            body["number_of_employees"] = {"include": sizes, "exclude": []}
        try:
            r = await treg.call(ctx.ws_id, "quickenrich.companies.search", body, fake=_fake_companies(s, page), max_cost_usd=0.1, **common)
            if _rows(r["output"]):
                return _rows(r["output"])
        except AppError as e:
            if e.code == "limit":
                raise
        try:                           # also on a later page: the database ran out, the routed search may know others
            r = await treg.call(ctx.ws_id, "treg.companies.search", {"industry": s["industry"], "country": s["country"], "limit": 15},
                                fake=_fake_companies(s), route={"Strict-Filters": "1"}, max_cost_usd=0.1, **common)
            if _rows(r["output"]):
                return _rows(r["output"])
        except AppError as e:
            if e.code == "limit":
                raise
    if not s["q"]:
        return []
    r = await treg.call(ctx.ws_id, "treg.companies.search", {"q": s["q"], **({"country": s["country"]} if s["country"] else {}), "limit": 15},
                        fake=_fake_companies(s), **common)
    return _rows(r["output"])


PICK_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["picks"], "properties": {"picks": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["i", "fit", "why"],
    "properties": {"i": {"type": "integer"}, "fit": {"type": "integer"}, "why": {"type": "string"}}}}}}


async def pick(ctx, brief: dict, cands: list) -> list:
    """Claude keeps the companies that fit the niche, best first, each with one plain line why. Never invents a company.
    Anything it scores under MIN_FIT is left off."""
    fake = {"picks": [{"i": i, "fit": 90 - 2 * i, "why": c.get("segment", "")} for i, c in enumerate(cands[:N])]}
    who = {k: (brief.get("who") or {}).get(k) for k in ("segments", "buyers", "company_size", "locations")}
    keep_apart = {"constraints": brief.get("constraints"), "never_claim": brief.get("never_claim"), "stop_saying": brief.get("stop_saying")}
    data, res = await llm.complete_json(
        "large", "You are a research analyst for an independent consultant. From a list of companies found in a company database, "
                 "keep the ones that fit the consultant's niche, best fit first, at most 20. For each give its index i, fit (0 to 100, "
                 "how well it fits the niche and how likely it is to buy this work) and one short line why it fits, from what is "
                 "listed and general knowledge of the company; no numbers you are not sure of. Size and location come from the "
                 "database: use them. Leave out companies outside the consultant's locations, clearly outside their size band, in "
                 "the wrong industry, or that are vendors or government bodies rather than buyers; and never the consultant's own "
                 "current or former employer or anyone the brief says they must keep separate from (see constraints and never_claim).",
        f"<niche>{json.dumps({'positioning': brief.get('positioning'), 'who': who, **keep_apart}, ensure_ascii=False)}</niche>\n"
        f"<companies>{json.dumps([dict(i=i, **{k: c[k] for k in ('name', 'domain', 'industry', 'size', 'location', 'about') if c.get(k)}) for i, c in enumerate(cands)], ensure_ascii=False)}</companies>",
        fake, max_tokens=3000, schema=PICK_SCHEMA, effort="medium")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    out, seen = [], set()
    for p in (data or fake).get("picks") or []:
        i = p.get("i")
        fit = max(0, min(100, int(p.get("fit") or 0)))
        if isinstance(i, int) and 0 <= i < len(cands) and i not in seen and fit >= MIN_FIT:
            seen.add(i)
            out.append(dict(cands[i], why=str(p.get("why") or "")[:200], fit=fit))
    return sorted(out, key=lambda c: -c["fit"])[:N]


PEOPLE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["keep"], "properties": {"keep": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["row", "person"],
    "properties": {"row": {"type": "integer"}, "person": {"type": "integer"}}}}}}


async def keep_buyers(ctx, brief: dict, rows: list) -> list:
    """A title search also returns people who only share a word with the title, or who run another region. Claude keeps
    at most two per company whose role could buy or sponsor this consultant's work, preferring people based where the
    consultant works; everyone else is dropped (fewer, better names)."""
    listed = [{"row": i, "person": j, "company": r["name"], "company_location": r.get("location"), "title": p["title"],
               "based_in": p.get("location")} for i, r in enumerate(rows) for j, p in enumerate(r["people"])]
    if not listed:
        return rows
    fake = {"keep": [{"row": x["row"], "person": x["person"]} for x in listed if x["person"] < 2]}
    who = brief.get("who") or {}
    data, res = await llm.complete_json(
        "large", "You check a consultant's prospect list. Keep only the people whose job title shows they could buy, sponsor or lead the "
                 "work this consultant sells (the buyers listed in the brief, or a clearly senior equivalent), at most two per company, "
                 "the best first. Prefer people based in the consultant's locations; drop someone who heads another region (for example "
                 "'CIO Latin America' for a consultant in India) or is based in another country when the company has someone where "
                 "the consultant works. Drop individual contributors, unrelated functions and unclear titles.",
        f"<brief>{json.dumps({'positioning': brief.get('positioning'), 'buyers': who.get('buyers'), 'locations': who.get('locations')}, ensure_ascii=False)}</brief>\n"
        f"<people>{json.dumps(listed, ensure_ascii=False)}</people>", fake, max_tokens=2000, schema=PEOPLE_SCHEMA, effort="low")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    keep = [(k.get("row"), k.get("person")) for k in (data or fake).get("keep") or []]
    out = []
    for i, r in enumerate(rows):
        js = [j for (ri, j) in keep if ri == i and isinstance(j, int) and 0 <= j < len(r["people"])]
        out.append(dict(r, people=[r["people"][j] for j in dict.fromkeys(js)][:2]))
    return out


_GENERIC = {"bank", "banks", "life", "insurance", "assurance", "financial", "finance", "group", "services", "service", "limited", "company",
            "india", "canada", "global", "holdings", "general", "capital", "the", "and", "corporation", "technologies", "solutions"}


def _label(domain: str) -> str:
    """'suryoday.bank.in' -> 'suryoday'; 'hr-bajajallianzlife.com' -> 'hrbajajallianzlife'."""
    return re.sub(r"[^a-z0-9]", "", (domain or "").lower().removeprefix("www.").split(".")[0])


def same_company(email: str, company: dict) -> bool:
    """Is this work email at the company we found the person at? People move on: a lookup by name can return their
    new employer's address (a Canadian Tire Bank CIO found at manulife.com), and a note about the wrong company is
    worse than none. Allows a company's other domains (suryodaybank.com for suryoday.bank.in, canadalife.com for
    canadavie.com, bajajlifeinsurance.com for Bajaj Allianz Life)."""
    dom = email.rsplit("@", 1)[-1].lower()
    if dom == company["domain"] or dom.endswith("." + company["domain"]) or company["domain"].endswith("." + dom):
        return True
    a, b = _label(dom), _label(company["domain"])
    if len(os.path.commonprefix([a, b])) >= 4:
        return True
    words = [w for w in re.findall(r"[a-z0-9]+", (company.get("name") or "").lower()) if len(w) >= 4 and w not in _GENERIC]
    return any(w in a for w in words)


SAME_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["pairs"], "properties": {"pairs": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["i", "same"], "properties": {"i": {"type": "integer"}, "same": {"type": "boolean"}}}}}}


async def same_org(ctx, pairs: list) -> set:
    """For email domains that don't look like the company's: which are the same organisation anyway (its parent, a
    subsidiary, a former name or brand: Economical Insurance at definityfinancial.com, IIFL at indiainfoline.com)?
    Claude knows company groups; the rest have moved to another employer. Returns the indexes that are the same."""
    if not pairs:
        return set()
    data, res = await llm.complete_json(
        "large", "For each pair, say whether the email domain belongs to the same organisation as the company: the company itself, "
                 "its parent group, a subsidiary, a former or new name, or one of its brands. Answer false when the domain is a "
                 "different employer, even in the same industry or the same city. When you don't know, answer false.",
        json.dumps([{"i": i, "company": c.get("name"), "company_website": c.get("domain"), "email_domain": d} for i, (c, d) in enumerate(pairs)],
                   ensure_ascii=False), {"pairs": []}, max_tokens=60 * len(pairs) + 200, schema=SAME_SCHEMA, effort="low")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    return {p["i"] for p in (data or {}).get("pairs") or [] if p.get("same") is True and isinstance(p.get("i"), int)}


async def lookup_email(ctx, company: dict, person: dict, trace=None) -> tuple:
    """(email, verified by the finder) for this person, or ("", False). With verified emails on (apollo.live): Apollo's
    match by name and company first, used only when Apollo marks the email verified, which also fills in the person's
    title, LinkedIn and place; then Findymail, which returns only deliverable emails. Anything else counts as none."""
    from app.integrations import apollo
    if apollo.live():
        uid = getattr(ctx, "user_id", None)
        m = await apollo.match(ctx.ws_id, person["name"], company["domain"], company.get("name", ""), person.get("linkedin", ""), uid, trace)
        for k in ("title", "linkedin", "location"):
            if m.get(k) and not person.get(k):
                person[k] = m[k]
        if m.get("verified"):
            return m["email"], True
        email = await apollo.findymail(ctx.ws_id, person["name"], company["domain"], uid, trace)
        return (email, True) if email else ("", False)
    first = person["name"].split()[0].lower() if person["name"] else "test"
    body = {"domain": company["domain"], "full_name": person["name"], **({"linkedin_url": person["linkedin"]} if person.get("linkedin") else {})}
    r = await treg.call(ctx.ws_id, "treg.people.email.find", body, feature="email_find", trace=trace, ask=f"{person['name']}'s work email",
                        fake={"email": f"{first}@{company['domain']}", "verified": True}, idem=f"email:{ctx.ws_id}:{company['domain']}:{person['name']}",
                        user_id=getattr(ctx, "user_id", None), lane="people", max_cost_usd=0.05)
    out = r["output"] or {}
    email = str(out.get("email") or "").strip().lower()
    return (email, out.get("verified") is True) if "@" in email else ("", False)


async def verify_email(ctx, email: str, trace=None) -> bool:
    v = await treg.call(ctx.ws_id, "treg.people.email.verify", {"email": email}, feature="email_find", trace=trace, ask=f"check {email}",
                        fake={"valid": True, "status": "valid"}, idem=f"verify:{ctx.ws_id}:{email}", user_id=getattr(ctx, "user_id", None),
                        lane="people", max_cost_usd=0.02)
    ok = v["output"] or {}
    return ok.get("valid") is True and str(ok.get("status") or "valid").lower() == "valid"


async def find_email(ctx, company: dict, person: dict, trace=None) -> tuple:
    """(email, why_not) for one person: why_not is "", "none", "moved" or "unverified". A guess is never used: a cold
    note that bounces hurts the consultant's own inbox."""
    email, sure = await lookup_email(ctx, company, person, trace)
    if not email:
        return "", "none"
    if not same_company(email, company) and not await same_org(ctx, [(company, email.rsplit("@", 1)[1])]):
        return email, "moved"
    if sure or await verify_email(ctx, email, trace):
        return email, ""
    return "", "unverified"


def pending(p: dict) -> bool:
    """Not looked up yet: never checked, or (with verified emails on) marked "no email" by the older finder and not yet
    checked by the verified one (once each: staging, 9 Dec, 13 people with no email in Shreyas A practice's lists)."""
    from app.integrations import apollo
    if p.get("contact_id") or p.get("moved"):
        return False
    return not p.get("email_missing") or (apollo.live() and not p.get("verified_check"))


async def to_book_list(ctx, rows: list, trace=None) -> dict:
    """Everyone found goes onto the Book and PR Manager's target list by themselves, with a verified work email at
    their company (consultants have no time to add people one by one). People whose email is now at another employer
    are marked moved (the list shows them in a section of their own). Within the practice's target-list size;
    skipped when book outreach is off for this practice."""
    from app.domain.authority.book import add_target
    out = {"added": 0, "no_email": 0, "moved": 0, "off": False, "full": False}
    if not await limits.get(ctx, "book_outreach"):
        out["off"] = True
        return out
    cap = await limits.get(ctx, "book_targets")
    room = [None if cap is None else max(0, int(cap) - await ctx.data.contacts.count({"is_target": True}))]
    todo = [(c, p) for c in rows for p in c["people"] if pending(p)]
    sem = asyncio.Semaphore(5)

    from app.integrations import apollo
    verified_route = apollo.live()

    async def look(c, p):
        async with sem:
            try:
                got = await lookup_email(ctx, c, p, trace)
                if verified_route:
                    p["verified_check"] = True      # looked up by the verified route once, found or not (an error tries again)
                return got
            except AppError as e:
                if e.code == "limit":
                    raise
                return "", False
            except Exception:            # one person's lookup must never stop everyone else's
                log.exception("email lookup failed for %s at %s", p.get("name"), c.get("domain"))
                return "", False
    found = await asyncio.gather(*(look(c, p) for c, p in todo))
    # Domains that don't look like the company's: Claude knows which are the same group (one question for the list).
    odd = [k for k, (c, _p) in enumerate(todo) if found[k][0] and not same_company(found[k][0], c)]
    same = await same_org(ctx, [(todo[k][0], found[k][0].rsplit("@", 1)[1]) for k in odd])
    moved = {k for n, k in enumerate(odd) if n not in same}

    async def keep(k):
        (c, p), (email, sure) = todo[k], found[k]
        if not email:
            p["email_missing"] = True
            out["no_email"] += 1
            return
        if k in moved:                     # their email is at another employer now: no note about this company
            p.update(moved=True, now_at=email.rsplit("@", 1)[1])
            out["moved"] += 1
            return
        if not sure:
            async with sem:
                try:
                    sure = await verify_email(ctx, email, trace)
                except AppError as e:
                    if e.code == "limit":
                        raise
                except Exception:
                    log.exception("email check failed for %s", email)
            if not sure:
                p["email_missing"] = True
                out["no_email"] += 1
                return
        if room[0] is not None:
            if room[0] <= 0:
                out["full"] = True
                return
            room[0] -= 1
        try:
            contact, _ = await add_target(ctx, {"name": p["name"], "email": email, "company": c["name"], "role": p["title"],
                                                "why": c.get("why") or c.get("segment")})
        except AppError:
            p["email_missing"] = True
            return
        p.update(email=email, contact_id=contact["_id"])
        p.pop("email_missing", None)
        out["added"] += 1
    await asyncio.gather(*(keep(k) for k in range(len(todo))))
    return out


async def top_up(ctx, rows: list, out: dict, trace=None):
    """With verified emails on: when this list gave the Book list fewer than BOOK_LEADS_PER_RUN people, add people at the
    same companies whose email Apollo has verified. Found free (the consultant's buyer titles first), checked by Claude
    as buyers like everyone else (keep_buyers), and only then revealed (paid), up to two a company."""
    from app.domain.authority.book import add_target
    from app.integrations import apollo
    if not apollo.live():
        return
    want = settings.BOOK_LEADS_PER_RUN - out.get("added", 0)
    if want <= 0 or out.get("off"):
        return
    cap = await limits.get(ctx, "book_targets")
    room = None if cap is None else max(0, int(cap) - await ctx.data.contacts.count({"is_target": True}))
    if room is not None:
        want = min(want, room)
    if want <= 0:
        return
    uid = getattr(ctx, "user_id", None)
    brief = ((await ctx.ws()).get("setup") or {}).get("brief") or {}
    titles = [short_title(b) for b in (brief.get("who") or {}).get("buyers") or [] if short_title(b)][:5]
    sid = await trace.step("think", "Finding more decision-makers with verified emails at these companies") if trace else ""
    have = {id(c): sum(1 for p in c["people"] if p.get("contact_id")) for c in rows}
    todo = sorted([c for c in rows if c.get("domain") and have[id(c)] < 2], key=lambda c: have[id(c)])
    sem = asyncio.Semaphore(4)

    async def look(c):
        async with sem:
            try:
                return await apollo.candidates(ctx.ws_id, c["domain"], titles, [p["name"] for p in c["people"]], user_id=uid, trace=trace)
            except AppError:
                return []                  # this company this time; the others carry on
    found = await asyncio.gather(*(look(c) for c in todo))
    kept = await keep_buyers(ctx, brief, [dict(c, people=f) for c, f in zip(todo, found)])
    ids = [(c, p["id"]) for c, k in zip(todo, kept) for p in k["people"][:2 - have[id(c)]]]
    try:
        got = await apollo.enrich(ctx.ws_id, [{"id": i} for _c, i in ids], uid, trace) if ids else []
    except AppError:
        got = []
    cards = []
    for (c, _i), g in zip(ids, got):
        if want <= 0:
            break
        if not g.get("verified") or not same_company(g["email"], c) or any(g["name"].lower() == p["name"].lower() for p in c["people"]):
            continue
        try:
            contact, _ = await add_target(ctx, {"name": g["name"], "email": g["email"], "company": c["name"], "role": g["title"],
                                                "why": c.get("why") or c.get("segment")})
        except AppError:
            continue
        c["people"].append({"name": g["name"], "title": g["title"], "linkedin": g["linkedin"], "location": g["location"],
                            "email": g["email"], "contact_id": contact["_id"], "verified": True})
        cards.append({"title": g["name"], "sub": f"{g['title']} · {c['name']}", "badge": "verified email"})
        out["added"] += 1
        want -= 1
    if trace:
        await trace.end(sid)
        if cards:
            await trace.found(f"{len(cards)} more decision-makers with verified emails", cards, lane="people")


def _fake_companies(q, page=1):
    base = re.sub(r"\W+", "", q["segment"].lower())[:10] or "co"
    return {"companies": [{"name": f"{q['segment']} company {k + 1}", "domain": f"{base}{k + 1}.example", "country": q.get("country") or "IN",
                           "employee_count": "1000 - 4999"} for k in range(8 * (page - 1), 8 * page)]}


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
    rows = [company_row(r) for r in _rows(out)]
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
    # Earlier lists: their companies aren't shown again as new, and a search already run goes on to its next page.
    earlier = await ctx.data.prospect_lists.find({}, sort=[("at", -1)], limit=10)
    before = [q for lst in reversed(earlier) for q in lst.get("queries") or []]
    # Every company ever listed or turned down for this practice (not only the last 10 lists): never paid for twice.
    every = await ctx.data.prospect_lists.find({}, projection={"rows.domain": 1, "rejected": 1, "pages": 1})
    shown = {r["domain"] for lst in every for r in lst.get("rows") or [] if r.get("domain")}
    shown |= {d for lst in every for d in lst.get("rejected") or []}
    pages = {}
    for lst in every:
        for k, pg in (lst.get("pages") or {}).items():
            pages[k] = max(pages.get(k, 0), pg)
    sid = await tr.step("think", "Reading your brief and planning new company searches" if earlier else
                        "Reading your brief and planning the company searches")
    plan = await search_queries(ctx, brief, before)
    qs, sizes = plan["searches"], plan["sizes"]
    await tr.end(sid, chips=[q["q"] or q["industry"] for q in qs] + ([f"{', '.join(sizes)} employees"] if sizes else []))
    cands, seen = [], set(shown)
    uid = getattr(ctx, "user_id", None)
    used, tally = {}, {"found": 0, "already": 0}

    async def run(qs, sizes):
        for q in qs:
            k = _key(q, sizes)
            if k in used:
                continue
            used[k] = pages.get(k, 0) + 1
            for row in await find_companies(ctx, q, sizes, used[k], trace, uid):
                c = company_row(row)
                if not (c["name"] and c["domain"]):
                    continue
                tally["found"] += 1
                if c["domain"] in seen:
                    tally["already"] += (c["domain"] in shown)
                    continue
                seen.add(c["domain"])
                cands.append(dict(c, segment=q["segment"]))
    await run(qs, sizes)
    widened = []
    if earlier and len(cands) < WIDEN_BELOW:      # the usual searches have run dry: look somewhere new, once
        sid = await tr.step("think", "Those searches found only companies you already have; looking in new places")
        more = await search_queries(ctx, brief, before + [q["q"] or q["industry"] for q in qs], dry=True)
        widened = [q for q in more["searches"] if _key(q, more["sizes"]) not in used and _key(q, more["sizes"]) not in pages]
        await tr.end(sid, chips=[q["q"] or q["industry"] for q in widened])
        await run(widened, more["sizes"])
        qs = qs + widened
    sid = await tr.step("think", f"Checking which of {len(cands)} companies fit your niche")
    picked = await pick(ctx, brief, cands) if cands else []
    await tr.end(sid)
    kept_domains = {c["domain"] for c in picked}
    rejected = [c["domain"] for c in cands if c["domain"] not in kept_domains]
    await tr.found(f"{len(picked)} companies fit", [{"title": c["name"], "sub": c["why"], "image": favicon(c["domain"]),
                                                     "url": f"https://{c['domain']}", "badge": c.get("segment", ""), "score": c.get("fit")} for c in picked],
                   badge="shortlist", lane="shortlist")
    titles = [short_title(b) for b in (brief.get("who") or {}).get("buyers") or [] if short_title(b)][:3] or ["Chief Executive Officer"]
    targets = [q["country"] for q in qs if q["country"]]
    sem = asyncio.Semaphore(5)

    async def people(c):
        cc = c.get("country") if c.get("country") in targets else (targets[0] if targets else "")
        got, names = [], set()
        async with sem:
            for t in titles:
                try:
                    r = await treg.call(ctx.ws_id, "treg.people.search", {"company_domain": c["domain"], "title": t, "limit": 4,
                                                                         **({"country": cc} if cc else {})},
                                        feature="target_list", fake=_fake_people(c["domain"], t), user_id=uid, trace=trace,
                                        ask=f"{t} at {c['name']}", preview=_people_cards(c["name"]), lane="people", max_cost_usd=0.1)
                except AppError as e:
                    if e.code == "limit":
                        raise
                    continue
                for p in (person_row(x) for x in (r["output"] or {}).get("people") or []):
                    if p["name"] and p["title"] and p["name"] not in names:       # a name with no role isn't a decision-maker
                        names.add(p["name"])
                        got.append(p)
                if len(got) >= 2:
                    break
        return got[:6]
    found = await asyncio.gather(*(people(c) for c in picked))
    sid = await tr.step("think", "Keeping the people who could buy your work")
    rows = await keep_buyers(ctx, brief, [dict(c, people=ps) for c, ps in zip(picked, found)])
    await tr.end(sid)
    new = len(rows)
    sid = await tr.step("think", "Adding the people to your Book and PR list, with a verified work email each")
    book = await to_book_list(ctx, rows[:new], trace)
    await top_up(ctx, rows[:new], book, trace)      # a new list only: the 15-minute catch-up never searches (or spends) again
    await tr.end(sid)
    if earlier:                   # the earlier companies stay on the list, after the new ones (and the people already added)
        kept = {r["domain"] for r in rows}
        for r in earlier[0].get("rows") or []:
            if r.get("domain") not in kept and len(rows) < 100:
                rows.append(dict(r, earlier=True))
                kept.add(r.get("domain"))
    lst = await ctx.data.prospect_lists.insert({"status": "ready", "rows": rows, "new": new, "queries": [q["q"] or q["industry"] for q in qs],
                                                "pages": used, "sizes": sizes, "titles": titles, "book": book,
                                                "rejected": rejected, "tally": dict(tally, poor_fit=len(rejected)),
                                                "brief_version": (ws.get("setup") or {}).get("brief_version"), "at": now(), "by": uid})
    named = sum(1 for r in rows[:new] if r["people"])
    await tr.found(f"Your target list: {new} {'new ' if earlier else ''}companies, {named} with a named decision-maker",
                   [{"title": p["name"], "sub": f"{p['title']} · {r['name']}", "avatar": p["name"], "url": p["linkedin"],
                     "image": favicon(r["domain"])} for r in rows[:new] for p in r["people"]], badge="result", lane="result")
    if book["added"]:
        await book_notes_due(ctx)
    if trace is None:
        await ctx.data.agent_runs.insert({"agent": "research", "trigger": {"kind": "brief"}, "status": "done", "tool_calls": [], "cost_paise": 0,
                                          "summary": f"Found {new} target companies from your brief, {named} with named decision-makers. "
                                                     "Review them in Authority › Book › Find targets.", "user_id": uid})
    return {"id": lst["_id"], "rows": rows, "new": new, "more": bool(earlier), "queries": lst["queries"], "titles": titles, "named": named,
            "tally": dict(tally, poor_fit=len(rejected)), "searches": len(used),
            "book": book, "book_ready": book_ready(ws)}


async def sync_lists(ctx, trace=None) -> dict:
    """Everyone on the practice's recent target lists who was never looked up goes onto the Book and PR list now:
    lists built before this was automatic (staging, 8 Dec), two searches that ran side by side, people the list kept
    while it was full. Each person is looked up once, however many lists they are on; already-checked people cost nothing."""
    lists = await ctx.data.prospect_lists.find({}, sort=[("at", -1)], limit=10)
    seen, rows, copies = {}, {}, []
    for lst in lists:
        for r in lst.get("rows") or []:
            fixed = _domain(r.get("domain"))
            if r.get("domain") and fixed != r["domain"]:       # read wrongly before: its people are looked up again
                r["domain"] = fixed
                for p in r["people"]:
                    if not p.get("contact_id") and not p.get("moved"):
                        p.pop("verified_check", None)
            for p in r["people"]:
                k = (r.get("domain"), p.get("name"))
                if k in seen:
                    copies.append((k, p))
                    continue
                seen[k] = p
                if pending(p):
                    rows.setdefault(r.get("domain"), dict(r, people=[]))["people"].append(p)
    out = await to_book_list(ctx, list(rows.values()), trace) if rows else {"added": 0, "no_email": 0, "moved": 0, "off": False, "full": False}
    for k, p in copies:              # the same person on another list: same answer
        for f in ("contact_id", "email", "email_missing", "moved", "now_at", "verified_check", "title", "linkedin", "location"):
            if seen[k].get(f) is not None and (p.get(f) is None or f in ("verified_check", "contact_id", "email")):
                p[f] = seen[k][f]
        if p.get("contact_id"):
            p.pop("email_missing", None)
    for lst in lists:
        await ctx.data.prospect_lists.update({"_id": lst["_id"]}, {"rows": lst["rows"]})
    return out


async def sync_latest_list(ctx) -> dict:
    return await sync_lists(ctx)


def book_ready(ws) -> bool:
    b = (ws or {}).get("book") or {}
    return bool(b.get("title") and (b.get("link") or b.get("upload_id")))


async def book_notes_due(ctx):
    """New people on the target list and a book to send: the Book and PR Manager writes their notes (see book.notes_run)."""
    from app.core.events import emit
    if book_ready(await ctx.ws()):
        await emit(ctx, "outreach.due", {})


def _summary(out):
    if out.get("more") and not out.get("new"):
        t = out.get("tally") or {}
        if not t.get("found"):
            return f"No new companies this time: the {out.get('searches') or ''} searches came back empty. Try again next week, or add another market to your brief."
        bits = [f"{t['already']} already on your list or turned down before" if t.get("already") else "", f"{t['poor_fit']} not a good fit" if t.get("poor_fit") else ""]
        return (f"No new companies this time: the searches found {t['found']} companies, " + " and ".join(b for b in bits if b)
                + ". Those are remembered, so the next search looks elsewhere.")
    s = f"Found {out.get('new', len(out['rows']))} {'new ' if out.get('more') else ''}target companies, {out['named']} with a named decision-maker."
    b = out.get("book") or {}
    if b.get("added"):
        s += f" Added {b['added']} {'person' if b['added'] == 1 else 'people'} to your Book and PR list" + (
            ": your Book and PR Manager is writing each a note with your book." if out.get("book_ready")
            else ". Add your book on the Book page and each gets a note with it.")
    elif b.get("full"):
        s += " Your Book and PR list is full, so no one new was added."
    return s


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
                     "at": clean({"at": lst["at"]})["at"], "on_book_list": sum(1 for r in lst["rows"] for x in r["people"] if x.get("contact_id")),
                     "book_ready": book_ready(await ctx.ws())}}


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
    email, why = await find_email(ctx, c, person)
    if why == "moved":
        person.update(moved=True, now_at=email.rsplit("@", 1)[1])
        await ctx.data.prospect_lists.update({"_id": lst["_id"]}, {"rows": lst["rows"]})
        return {"added": False, "message": f"{person['name']} has moved to another company (their email is now at {email.rsplit('@', 1)[1]}), so I didn't add them."}
    if not email:
        person["email_missing"] = True
        await ctx.data.prospect_lists.update({"_id": lst["_id"]}, {"rows": lst["rows"]})
        return {"added": False, "message": f"No verified work email found for {person['name']}. You can still reach them on LinkedIn."}
    contact, _ = await add_target(ctx, {"name": person["name"], "email": email, "company": c["name"], "role": person["title"],
                                        "why": c.get("why") or c.get("segment")})
    person.update(email=email, contact_id=contact["_id"])
    await ctx.data.prospect_lists.update({"_id": lst["_id"]}, {"rows": lst["rows"]})
    await book_notes_due(ctx)
    return {"added": True, "email": email, "contact_id": contact["_id"]}


# ---------------- research spend, for the practice ----------------

@action("research.usage", "read", roles=ADMINS, agent_ok=False, desc="Research data (treg.to) used this month: allowance, spend and recent calls.")
async def research_usage(ctx, p):
    b = await treg.research_budget(ctx.ws_id)
    recent = await ctx.data.tool_usage.find({}, sort=[("at", -1)], limit=20)
    return dict(b, recent=[{"feature": r.get("feature"), "endpoint": r.get("endpoint"), "billed_paise": r.get("billed_paise"),
                            "ok": r.get("ok"), "at": r.get("at")} for r in recent])
