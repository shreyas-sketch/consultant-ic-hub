"""Verified work emails for the people the Research Analyst finds, through treg (one token, billed per hit).

Why: a book note goes to a real person's inbox, so only an email the provider itself marks verified is used (a guessed
one bounces and hurts the sender). treg's catalog (checked 9 Dec 2026, treg.to/catalog/endpoints/<id>):
- apollo.people.search (Apollo People API Search, POST /mixed_people/api_search): free, no emails. Senior people at a
  company's domain whose email Apollo has verified (contact_email_status=verified). Gives Apollo person ids.
- apollo.people.bulk_enrich (POST /people/bulk_match, up to 10): name, title, LinkedIn, place, employer and the email
  with its status; about $0.026 per person matched, unmatched free.
- findymail.search.name: a deliverable work email from a name and domain, about $0.02, charged only on a hit (its
  `domain` can be an alias of the one asked for).
treg keeps the provider keys; every call is tagged, capped and recorded per practice (integrations/treg.py).
"""
import logging
import re

from app.core import settings
from app.integrations import treg

log = logging.getLogger("app.apollo")
SENIOR = ["owner", "founder", "c_suite", "partner", "vp", "head", "director"]
TOOLS = {"/mixed_people/api_search": "apollo.people.search", "/people/bulk_match": "apollo.people.bulk_enrich",
         "/findymail": "findymail.search.name"}


def live() -> bool:
    """On when treg is (a token, live mode) and LEADS_VERIFIED_EMAILS isn't switched off."""
    return treg.live() and settings.LEADS_VERIFIED_EMAILS


async def _call(path: str, body: dict = None, params=None, ws_id=None, user_id=None, trace=None, ask="") -> dict:
    """One call through treg; the path names the tool (TOOLS). The answer is the provider's, as it sent it."""
    r = await treg.call(ws_id, TOOLS[path], body or {}, query=params, feature="email_find", fake={}, user_id=user_id, trace=trace,
                        ask=ask, lane="people", max_cost_usd=0.5 if path == "/people/bulk_match" else 0.1)
    return r["output"] or {}


def domain_of(org: dict) -> str:
    d = (org or {}).get("primary_domain") or (org or {}).get("website_url") or ""
    d = re.sub(r"^https?://", "", str(d).lower()).split("/")[0]
    return d[4:] if d.startswith("www.") else d


def person(p: dict) -> dict:
    """What the list needs from Apollo's person: name, title, LinkedIn, place, current employer, and the email with
    its status. `verified` only when Apollo says so."""
    if not isinstance(p, dict):
        return {}
    org = p.get("organization") or {}
    email = str(p.get("email") or "").strip().lower()
    if "@" not in email or "email_not_unlocked" in email:
        email = ""
    name = str(p.get("name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x)).strip()
    place = ", ".join(x for x in (p.get("city"), p.get("country")) if x)
    return {"id": p.get("id") or "", "name": name[:120], "title": str(p.get("title") or p.get("headline") or "")[:160],
            "linkedin": str(p.get("linkedin_url") or "")[:300], "location": place[:120], "email": email,
            "verified": bool(email) and str(p.get("email_status") or "").lower() == "verified",
            "company": str(org.get("name") or p.get("organization_name") or "")[:120], "company_domain": domain_of(org)}


async def enrich(ws_id, details: list, user_id=None, trace=None) -> list:
    """Bulk People Enrichment, 10 at a time: one result per detail, in order ({} when Apollo found nobody)."""
    out = []
    for i in range(0, len(details), 10):
        part = details[i:i + 10]
        j = await _call("/people/bulk_match", {"details": part}, ws_id=ws_id, user_id=user_id, trace=trace,
                        ask=", ".join(d.get("name") or "a decision-maker" for d in part)[:150])
        matches = j.get("matches") or []
        out += [person(m) for m in matches] + [{}] * (len(part) - len(matches))
    return out


async def match(ws_id, name: str, domain: str, company: str = "", linkedin: str = "", user_id=None, trace=None) -> dict:
    d = {"name": name, "domain": domain}
    if company:
        d["organization_name"] = company
    if linkedin and "linkedin.com/in/" in linkedin:
        d["linkedin_url"] = linkedin
    return (await enrich(ws_id, [d], user_id, trace))[0]


async def candidates(ws_id, domain: str, titles=(), exclude=(), n: int = 6, user_id=None, trace=None) -> list:
    """Free: up to n people at `domain` whose email Apollo has verified, the consultant's buyer titles first, then senior
    roles, then managers (small companies have few "senior" people). [{id, name (first name only), title}]."""
    seen, out = {x.split()[0].lower() for x in exclude if x}, []
    tries = ([{"person_titles": list(titles)[:10]}] if titles else []) + [{"person_seniorities": SENIOR},
                                                                          {"person_seniorities": SENIOR + ["manager"]}]
    for f in tries:
        j = await _call("/mixed_people/api_search", {"q_organization_domains_list": [domain], "contact_email_status": ["verified"],
                                                     "page": 1, "per_page": 25, **f}, ws_id=ws_id, user_id=user_id, trace=trace,
                     ask=f"decision-makers at {domain}")
        for p in j.get("people") or []:
            first = str(p.get("first_name") or "").strip()
            if not p.get("id") or p.get("has_email") is False or first.lower() in seen or any(p["id"] == o["id"] for o in out):
                continue
            out.append({"id": p["id"], "name": first, "title": str(p.get("title") or "")[:160], "location": ""})
        if len(out) >= n:
            break
    return out[:n]


async def findymail(ws_id, name: str, domain: str, user_id=None, trace=None) -> str:
    """A deliverable work email for a name at a domain, or "" (a miss isn't charged)."""
    j = await _call("/findymail", {"name": name, "domain": domain}, ws_id=ws_id, user_id=user_id, trace=trace, ask=f"{name}'s work email")
    email = str(((j or {}).get("contact") or {}).get("email") or "").strip().lower()
    return email if "@" in email else ""
