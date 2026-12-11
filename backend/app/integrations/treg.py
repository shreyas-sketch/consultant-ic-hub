"""treg.to: one pay-per-call gateway to business data, social search and image models.

Every call goes through call() (treg's integration guide: one wrapper, tag in code, never from a model's arguments):
- tagged `X-Treg-Meta: customer=<workspace>, feature=<what it was for>, env=<staging|production>`, so treg's ledger
  (GET /orgs/<org>/usage/by-tag?key=customer) can be matched against ours;
- capped per call (`X-Treg-Route-Max-Cost`) and per practice per month (limit `research_cost_cap_paise`), checked
  before the call;
- recorded per practice in `tool_usage` (treg's call id, cost in micro-USD, what we bill in paise) and on the monthly
  `usage` meter (`research_cost_paise`), next to the AI budget.

treg's own refusals are read from the body, never shown as is: team-level ones (balance, top-up link) would leak our
account; a practice's own cap is explained in plain words. Fake mode (QA, tests, no token) returns the caller's
canned answer and charges nothing.
"""
import asyncio
import logging
import random

import httpx

from app.core import limits, settings
from app.core.util import AppError, now

log = logging.getLogger("app.treg")
BASE = "https://treg.to"

# A practice's own allowance at treg: safe to explain. Anything else at team level (balance, platform caps) is ours.
_TAG_LIMITS = {"tag_spend_cap_reached", "tag_blocked"}
_RETRY_STATUS = {408, 429, 500, 502, 503, 504}
_sem = asyncio.Semaphore(settings.TREG_MAX_CONCURRENCY)


def _pause(attempt, retry_after=None):
    try:
        asked = float(retry_after) if retry_after else 0
    except ValueError:
        asked = 0
    return min(asked or settings.TREG_RETRY_BASE_SECONDS * (2 ** attempt), 30) * random.uniform(1.0, 1.25)


def live() -> bool:
    return settings.vendor_mode("treg") == "live" and bool(settings.TREG_TOKEN)


def to_paise(cost_micro: int) -> int:
    """treg bills micro-USD at cost; we bill the practice in paise, with our markup."""
    inr = cost_micro / 1_000_000 * settings.USD_TO_INR
    return round(inr * 100 * (1 + settings.TREG_MARKUP_PCT / 100))


def _ascii(v: str) -> str:
    """HTTP headers take ASCII only. A key built from a person's name ("Régis Delayat", "Vice-président") becomes a
    stable fingerprint of itself, so the same lookup still gets the same key (staging, 8 Dec: one accented name stopped
    a practice's whole book flow)."""
    import hashlib
    return v if v.isascii() else "u-" + hashlib.sha256(v.encode()).hexdigest()[:48]


async def research_budget(ws_id) -> dict:
    cap = await limits.value(ws_id, "research_cost_cap_paise", await limits._ws_created(ws_id))
    spent = (await limits.usage(ws_id)).get("research_cost_paise", 0)
    pct = 0 if not cap else round(100 * spent / cap)
    return {"cap_paise": cap, "spent_paise": spent, "pct": pct, "calls": (await limits.usage(ws_id)).get("research_calls", 0),
            "state": "ok" if pct < 80 else ("warning" if pct < 100 else "reached")}


async def _record(ws_id, endpoint, feature, cost_micro, call_id, ok, served_by="", fake=False, user_id=None):
    from app.db.tenant import Data
    billed = to_paise(cost_micro)
    await Data(ws_id).tool_usage.insert({"vendor": "treg", "endpoint": endpoint, "feature": feature, "cost_micro": cost_micro,
                                         "billed_paise": billed, "call_id": call_id, "ok": ok, "served_by": served_by,
                                         "fake": fake, "user_id": user_id, "at": now()})
    incs = {"research_calls": 1, "research_cost_micro": cost_micro, "research_cost_paise": billed}
    await limits._inc(ws_id, incs)
    return billed


async def call(ws_id: str, endpoint: str, body: dict = None, *, feature: str, fake=None, query: dict = None, method="POST",
               max_cost_usd: float = 0.25, idem: str = None, user_id: str = None, trace=None, ask: str = "", preview=None, lane: str = "",
               route: dict = None) -> dict:
    """{"output": ..., "cost_micro": int, "billed_paise": int, "call_id": str}. `fake` is the answer in fake mode.
    With a `trace` (research_runs.Trace) the lookup is shown live: `ask` is what was asked in plain words, and
    `preview(output)` turns the answer into cards for the screen. `route`: treg's X-Treg-Route-* options, e.g.
    {"Strict-Filters": "1"} (skip providers that take a filter only as a hint)."""
    if not feature.startswith("event"):
        # An event practice in practice mode spends nothing on lookups outside its event documents (domain/event/mode.py).
        from app.domain.event.mode import LOCKED_LINE, office_live
        if not await office_live(ws_id):
            raise AppError("practice_mode", LOCKED_LINE, 409)
    if trace is None:
        return await _call(ws_id, endpoint, body, feature=feature, fake=fake, query=query, method=method, max_cost_usd=max_cost_usd,
                           idem=idem, user_id=user_id, route=route)
    from app.domain.authority.research_runs import TOOL_LABELS
    sid = await trace.step("call", TOOL_LABELS.get(endpoint, endpoint), tool=TOOL_LABELS.get(endpoint, endpoint), endpoint=endpoint, query=ask[:200])
    try:
        r = await _call(ws_id, endpoint, body, feature=feature, fake=fake, query=query, method=method, max_cost_usd=max_cost_usd,
                        idem=idem, user_id=user_id, route=route)
    except AppError as e:
        await trace.end(sid, status="failed", error=e.message)
        raise
    await trace.end(sid, provider="test mode" if r.get("fake") else (r.get("served_by") or "").split(".")[0], cost_micro=r["cost_micro"])
    if preview:
        try:
            items = preview(r["output"])
        except Exception:
            items = []
        if items:
            await trace.found(f"{len(items)} found", items, lane=lane)
    return r


async def _call(ws_id: str, endpoint: str, body: dict = None, *, feature: str, fake=None, query: dict = None, method="POST",
                max_cost_usd: float = 0.25, idem: str = None, user_id: str = None, route: dict = None) -> dict:
    b = await research_budget(ws_id)
    if b["cap_paise"] is not None and b["spent_paise"] >= b["cap_paise"]:
        raise AppError("limit", "This month's research allowance is used up. It resets on the 1st, or ask us to raise it.", 402,
                       {"key": "research_cost_cap_paise", "limit": b["cap_paise"], "used": b["spent_paise"]})
    if not live():
        out = fake if fake is not None else {}
        await _record(ws_id, endpoint, feature, 0, "", True, fake=True, user_id=user_id)
        return {"output": out, "cost_micro": 0, "billed_paise": 0, "call_id": "", "fake": True}
    meta = f"customer={ws_id},feature={feature},env={settings.ENVIRONMENT}"[:400]
    headers = {"X-Treg-Token": settings.TREG_TOKEN, "X-Treg-Meta": meta, "X-Treg-Route-Max-Cost": f"{max_cost_usd:.4f}"}
    if idem:
        headers["Idempotency-Key"] = _ascii(idem)[:200]
    for k, v in (route or {}).items():
        headers[f"X-Treg-Route-{k}"] = _ascii(str(v))
    for attempt in range(settings.TREG_RETRIES + 1):
        last = attempt >= settings.TREG_RETRIES
        try:
            async with _sem:
                async with httpx.AsyncClient(timeout=90) as c:
                    if method == "GET":
                        r = await c.get(f"{BASE}/call/{endpoint}", params=query or body or {}, headers=headers)
                    else:
                        r = await c.request(method, f"{BASE}/call/{endpoint}", params=query, json=body or {}, headers=headers)
        except httpx.HTTPError as e:
            log.warning("treg unreachable", extra={"fields": {"endpoint": endpoint, "error": type(e).__name__, "attempt": attempt + 1}})
            if last:
                raise AppError("research_failed", "Research isn't available right now. Please try again in a few minutes.", 502)
            await asyncio.sleep(_pause(attempt))
            continue
        cost = int(r.headers.get("X-Treg-Cost-Micro") or 0)
        call_id = r.headers.get("X-Treg-Call-Id", "")
        try:
            j = r.json()
        except ValueError:
            j = {}
        if r.status_code >= 400 or r.headers.get("X-Treg-Error"):
            err = j.get("error") if isinstance(j, dict) else ""
            err = err.get("code") or err.get("type") if isinstance(err, dict) else err
            code = str(err or r.headers.get("X-Treg-Error-Code") or r.status_code)
            await _record(ws_id, endpoint, feature, cost, call_id, False, user_id=user_id)
            log.warning("treg refused", extra={"fields": {"endpoint": endpoint, "status": r.status_code, "code": code, "call_id": call_id,
                                                         "attempt": attempt + 1}})
            if code in _TAG_LIMITS:
                raise AppError("limit", "Today's research allowance for your practice is used up. It resets at 5:30 am.", 402)
            if r.status_code in _RETRY_STATUS and not last:          # busy or briefly down: try again shortly
                await asyncio.sleep(_pause(attempt, r.headers.get("retry-after")))
                continue
            raise AppError("research_failed", "Research isn't available right now. Please try again in a few minutes.", 502)
        break
    served = r.headers.get("X-Treg-Served-By", "") or endpoint
    billed = await _record(ws_id, endpoint, feature, cost, call_id, True, served_by=served, user_id=user_id)
    # treg's own routed tools (treg.*) wrap the answer as {output, raw, _treg}; a provider's tool answers verbatim
    # (and may have its own "output" field, like an image task's result), so only unwrap the routed ones.
    out = j.get("output", j) if isinstance(j, dict) and (endpoint.startswith("treg.") or "_treg" in j) else j
    return {"output": out, "cost_micro": cost, "billed_paise": billed, "call_id": call_id, "fake": False, "served_by": served}


# ---------------- admin: treg's own ledger, for reconciliation and caps ----------------

async def _admin(method, path, body=None):
    if not (settings.TREG_TOKEN and settings.TREG_ORG_ID):
        raise AppError("not_configured", "Set TREG_TOKEN and TREG_ORG_ID to read treg's ledger.", 409)
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.request(method, f"{BASE}/orgs/{settings.TREG_ORG_ID}{path}", json=body, headers={"X-Treg-Token": settings.TREG_TOKEN})
    if r.status_code >= 400:
        log.warning("treg admin refused", extra={"fields": {"path": path, "status": r.status_code}})
        raise AppError("research_failed", f"treg answered {r.status_code}.", 502)
    try:
        return r.json()
    except ValueError:
        return {}


async def ledger_by_customer(days=30) -> dict:
    """treg's ledger per practice. attributed + unattributed == total; unattributed should stay 0."""
    return await _admin("GET", f"/usage/by-tag?key=customer&days={int(days)}")


async def set_daily_cap(usd: float, customer: str = None) -> dict:
    """A hard-ish daily cap at treg itself, for every practice (or one), on top of our monthly allowance."""
    path = "/budgets/customer" + (f"/{customer}" if customer else "")
    return await _admin("PUT", path, {"daily_cap_micro": int(usd * 1_000_000)})
