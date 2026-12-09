"""The one AI helper. Every model call in the product goes through here.

- A queue per worker (LLM_MAX_CONCURRENCY) with a wait limit; when full the
  caller gets "Busy, try again in a minute".
- Fake mode returns the caller's canned answer, so every screen works in QA.
- Every call returns token counts and the cost in paise for metering.
Model names live in settings (and Admin > Settings), never in code.
"""
import asyncio
import json
import logging
import os
import random
import re

import httpx

from app.core import settings
from app.db import get_db
from app.core.util import AppError

log = logging.getLogger("app.llm")
_sem = asyncio.Semaphore(settings.LLM_MAX_CONCURRENCY)
_client = None
RETRY_STATUS = (408, 409, 429, 500, 502, 503, 504, 529)     # busy or briefly down: worth another try
ATTEMPTS = 4


def _http():
    """One connection pool per process (a new TLS handshake for every model turn is slow under load)."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(120, connect=10), limits=httpx.Limits(max_connections=100, max_keepalive_connections=40))
    return _client


def _backoff(attempt, retry_after=None) -> float:
    try:
        if retry_after:
            return min(60.0, float(retry_after))
    except ValueError:
        pass
    return min(30.0, 2 ** attempt) * (0.5 + random.random())


async def _fake_latency():
    """FAKE_LLM_LATENCY="20-40" makes fake answers take real-model time, so a load test sees real queues."""
    spec = os.getenv("FAKE_LLM_LATENCY")
    if spec:
        lo, _, hi = spec.partition("-")
        await asyncio.sleep(random.uniform(float(lo), float(hi or lo)))


async def model_for(size: str) -> tuple:
    """(model name, (price_in, price_out) paise per million tokens)."""
    s = await get_db().admin_settings.find_one({"_id": "ai"}) or {}
    if size == "large":
        return s.get("model_large", settings.MODEL_LARGE), tuple(s.get("price_large", settings.PRICE_LARGE))
    return s.get("model_small", settings.MODEL_SMALL), tuple(s.get("price_small", settings.PRICE_SMALL))


def cost_paise(usage: dict, price: tuple) -> int:
    """Cached reads cost a twentieth of fresh input, cache writes a quarter more (Anthropic price list)."""
    fresh = usage.get("input_tokens", 0) + 1.25 * usage.get("cache_creation_input_tokens", 0) + 0.05 * usage.get("cache_read_input_tokens", 0)
    return round(fresh * price[0] / 1_000_000 + usage.get("output_tokens", 0) * price[1] / 1_000_000)


# Models that can retry a declined request on another model inside the same call.
_FALLBACK_MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2")


def live() -> bool:
    """True when calls reach the real model (otherwise every caller gets its canned answer)."""
    return settings.vendor_mode("ai") == "live" and bool(settings.ANTHROPIC_API_KEY)


async def messages(size, system, msgs, tools=None, max_tokens=2000, fake=None, effort=None, schema=None, timeout=120, cache=False):
    """One model turn. Returns {"content": [blocks], "usage": {...}, "cost_paise": int, "stop_reason": str}.

    `fake` is a function (msgs) -> list of content blocks, used in fake mode.
    `system` is a string, or a list of text blocks (mark the long, stable ones with cache_control to cache them).
    `effort` is low|medium|high|xhigh|max; `schema` makes the answer JSON that matches it.
    `cache=True` caches the prompt so far (tools, system, earlier turns): for an employee's tool loop, where each turn
    resends all of it. Busy (429/529) and brief outages are retried with backoff; a request the API rejects is not.
    """
    model, price = await model_for(size)
    if not live():
        if os.getenv("FAKE_LLM_LATENCY") or os.getenv("FAKE_LLM_FAIL_PCT"):
            # A load test: the fake call takes a real slot for real time, so "busy" and queues show up as they would live.
            try:
                await asyncio.wait_for(_sem.acquire(), timeout=settings.LLM_WAIT_SECONDS)
            except asyncio.TimeoutError:
                raise AppError("busy", "Busy, try again in a minute.", 503)
            try:
                await _fake_latency()
                if os.getenv("FAKE_LLM_FAIL_PCT") and random.random() * 100 < float(os.getenv("FAKE_LLM_FAIL_PCT")):
                    raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
            finally:
                _sem.release()
        blocks = fake(msgs) if fake else [{"type": "text", "text": "(fake AI answer)"}]
        usage = {"input_tokens": 600 + 40 * len(msgs), "output_tokens": 180}
        return {"content": blocks, "usage": usage, "cost_paise": cost_paise(usage, price),
                "stop_reason": "tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn",
                "model": f"fake:{model}"}
    # Current models think before answering and the thinking counts against max_tokens: leave room for it.
    body = {"model": model, "max_tokens": max_tokens + 4000, "system": system, "messages": msgs}
    if cache:
        body["cache_control"] = {"type": "ephemeral"}
    for attempt in range(ATTEMPTS):
        try:
            await asyncio.wait_for(_sem.acquire(), timeout=settings.LLM_WAIT_SECONDS)
        except asyncio.TimeoutError:
            raise AppError("busy", "Busy, try again in a minute.", 503)
        retry_after, slow = None, False
        try:
            r = await _post(body, model, tools, effort, schema, timeout)
            if r.status_code < 300:
                j = r.json()
                return {"content": j["content"], "usage": j.get("usage", {}), "cost_paise": cost_paise(j.get("usage", {}), price),
                        "stop_reason": j.get("stop_reason"), "model": model}
            log.warning("ai refused", extra={"fields": {"status": r.status_code, "model": model, "attempt": attempt + 1, "reply": r.text[:300]}})
            if r.status_code not in RETRY_STATUS:
                raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
            retry_after = r.headers.get("retry-after")
        except (httpx.HTTPError, ValueError, KeyError) as e:      # slow, unreachable or an unreadable reply
            log.warning("ai call failed", extra={"fields": {"model": model, "error": type(e).__name__, "attempt": attempt + 1}})
            slow = isinstance(e, httpx.TimeoutException)
        finally:
            _sem.release()
        if slow and attempt >= 1:          # a call that timed out twice won't do better a third time
            raise AppError("ai_failed", "The AI took too long to answer. Please try again.", 502)
        if attempt + 1 < ATTEMPTS:
            await asyncio.sleep(_backoff(attempt, retry_after))      # waiting never holds a slot another call could use
    raise AppError("ai_failed", "The AI is very busy right now. Please try again in a few minutes.", 502)


async def _post(body, model, tools, effort, schema, timeout):
    body = dict(body)
    if tools:
        body["tools"] = tools
    oc = {}
    if effort:
        oc["effort"] = effort
    if schema:
        oc["format"] = {"type": "json_schema", "schema": schema}
    if oc:
        body["output_config"] = oc
    headers = {"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"}
    if model in _FALLBACK_MODELS:       # a safety decline is retried on another model instead of failing
        body["fallbacks"] = "default"
        headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
    return await _http().post("https://api.anthropic.com/v1/messages", json=body, headers=headers, timeout=timeout)


def read_json(text: str):
    """The JSON object in a model's answer: bare, in a ``` block, or with a sentence around it. None if there isn't one."""
    text = (text or "").strip()
    m = re.search(r"\{.*\}", text, re.S)
    for t in (text, m.group(0) if m else ""):
        try:
            d = json.loads(t)
            if isinstance(d, dict):
                return d
        except ValueError:
            continue
    return None


async def complete_json(size, system, prompt, fake: dict, max_tokens=2000, strict=False, schema=None, effort=None, timeout=120):
    """Ask for JSON back. An unreadable answer gives `fake` (rule-based text the caller is happy to use), or with
    strict=True an empty dict, so the caller can say it failed instead of passing off canned text as the AI's.
    `prompt` is text or a list of content blocks (e.g. a PDF document block, then the instruction);
    with `schema` the model can only answer JSON of that shape."""
    if isinstance(system, str):
        system += "\nAnswer with JSON only."
    res = await messages(size, system, [{"role": "user", "content": prompt}], max_tokens=max_tokens,
                         fake=lambda m: [{"type": "text", "text": json.dumps(fake)}], effort=effort, schema=schema, timeout=timeout)
    data = read_json("".join(b.get("text", "") for b in res["content"] if b["type"] == "text"))
    if data is None:
        log.warning("ai answer wasn't JSON", extra={"fields": {"stop_reason": res.get("stop_reason"), "strict": strict}})
        data = {} if strict else fake
    return data, res
