"""Apollo.io: verified work emails for the people the Research Analyst finds (VENDOR_APOLLO=live, APOLLO_API_KEY).

Why Apollo: a book note goes to a real person's inbox, so only an email Apollo itself marks "verified" is used (a
guessed one bounces and hurts the sender). Two calls (docs read 9 Dec 2026, https://docs.apollo.io/reference):
- People API Search, POST /api/v1/mixed_people/api_search: free, no emails; filtered to people at a company's domain,
  senior, whose email Apollo has verified (contact_email_status[]=verified). Gives Apollo person ids.
- Bulk People Enrichment, POST /api/v1/people/bulk_match (up to 10): name/title/email/LinkedIn/current employer for
  those ids, or for a name at a domain. 1 credit for each person it finds, none when it finds nobody.
Rate limits are per team and per endpoint (paid plans: enrichment 1,000 a minute, search 200 a minute); a 429 says
how long to wait (retry-after). The key is a header (x-api-key), never in a URL.
"""
import asyncio
import logging
import re

import httpx

from app.core import settings
from app.core.util import AppError, now

log = logging.getLogger("app.apollo")
BASE = "https://api.apollo.io/api/v1"
SENIOR = ["owner", "founder", "c_suite", "partner", "vp", "head", "director"]
_sem = None


def live() -> bool:
    return settings.vendor_mode("apollo") == "live" and bool(settings.APOLLO_API_KEY)


async def _call(path: str, body: dict = None, params=None) -> dict:
    global _sem
    if _sem is None:
        _sem = asyncio.Semaphore(settings.APOLLO_MAX_CONCURRENCY)
    headers = {"x-api-key": settings.APOLLO_API_KEY, "Content-Type": "application/json", "Cache-Control": "no-cache",
               "accept": "application/json"}
    r = None
    for wait in (2, 5, 10, None):
        try:
            async with _sem:
                async with httpx.AsyncClient(timeout=60) as c:
                    r = await c.post(BASE + path, json=body or {}, params=params, headers=headers)
        except httpx.HTTPError:
            if wait is None:
                raise AppError("vendor_failed", "The email finder couldn't be reached. It will try again.", 502)
            await asyncio.sleep(wait)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            if wait is None:
                break
            try:
                wait = min(60.0, float(r.headers.get("retry-after")))
            except (TypeError, ValueError):
                pass
            await asyncio.sleep(wait)
            continue
        break
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code >= 300:
        log.warning("apollo refused", extra={"fields": {"path": path, "status": r.status_code, "reply": str(j)[:300]}})
        if r.status_code in (401, 403):
            raise AppError("vendor_failed", "The email finder's key isn't accepted (or lacks this permission). Ask us to check it.", 502)
        raise AppError("vendor_failed", "The email finder didn't answer just now. It will try again.", 502)
    return j


async def _used(ws_id, endpoint, credits, user_id=None):
    """Credits used, kept with the practice's research usage (no money: Apollo is billed to us by plan)."""
    from app.db.tenant import Data
    try:
        await Data(ws_id).tool_usage.insert({"vendor": "apollo", "endpoint": endpoint, "feature": "email_find", "cost_micro": 0,
                                             "billed_paise": 0, "credits": credits, "ok": True, "user_id": user_id, "at": now()})
    except Exception:
        log.exception("apollo usage not recorded")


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


async def enrich(ws_id, details: list, user_id=None) -> list:
    """Bulk People Enrichment, 10 at a time: one result per detail, in order ({} when Apollo found nobody)."""
    out = []
    for i in range(0, len(details), 10):
        part = details[i:i + 10]
        j = await _call("/people/bulk_match", {"details": part}, params={"reveal_personal_emails": "false"})
        matches = j.get("matches") or []
        await _used(ws_id, "people/bulk_match", j.get("credits_consumed") or 0, user_id)
        out += [person(m) for m in matches] + [{}] * (len(part) - len(matches))
    return out


async def match(ws_id, name: str, domain: str, company: str = "", linkedin: str = "", user_id=None) -> dict:
    d = {"name": name, "domain": domain}
    if company:
        d["organization_name"] = company
    if linkedin and "linkedin.com/in/" in linkedin:
        d["linkedin_url"] = linkedin
    return (await enrich(ws_id, [d], user_id))[0]


async def senior_people(ws_id, domain: str, exclude=(), limit: int = 2, titles=None, user_id=None) -> list:
    """Up to `limit` senior people at `domain` with an email Apollo has verified, enriched (credits only for these)."""
    body = {"q_organization_domains_list": [domain], "person_seniorities": SENIOR, "contact_email_status": ["verified"],
            "page": 1, "per_page": 25}
    if titles:
        body["person_titles"] = titles[:10]
    j = await _call("/mixed_people/api_search", body)
    seen = {n.lower() for n in exclude}
    ids = []
    for p in j.get("people") or j.get("contacts") or []:
        first = str(p.get("first_name") or p.get("name") or "").lower()
        if any(s.split()[0] == first for s in seen if s) and first:
            continue                    # likely someone we already have
        if p.get("id"):
            ids.append(p["id"])
        if len(ids) >= limit * 2:       # a few spare: some may not enrich to a verified email at this domain
            break
    if not ids:
        return []
    got = await enrich(ws_id, [{"id": i} for i in ids], user_id)
    return [g for g in got if g.get("verified") and g["name"].lower() not in seen]      # the caller checks the email is at the company
