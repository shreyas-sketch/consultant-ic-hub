"""The one AI helper. Every model call in the product goes through here.

- A queue per worker (LLM_MAX_CONCURRENCY) with a wait limit; when full the
  caller gets "Busy, try again in a minute". Background work (`background()`: jobs, research runs) waits longer.
- Rate limits (429), overloads (529), server errors and dropped connections are tried again with backoff, honouring
  retry-after; the slot is given up while waiting, so one throttled call doesn't hold up the others.
- Fake mode returns the caller's canned answer, so every screen works in QA.
- Every call returns token counts and the cost in paise for metering.
Model names live in settings (and Admin > Settings), never in code.
"""
import asyncio
import contextvars
import json
import logging
import os
import random
import re
from contextlib import contextmanager

import httpx

from app.core import settings
from app.db import get_db
from app.core.util import AppError

log = logging.getLogger("app.llm")
_sem = asyncio.Semaphore(settings.LLM_MAX_CONCURRENCY)
_client = None


def _http():
    """One connection pool per process (a new TLS handshake for every model turn is slow under load)."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(120, connect=10),
                                    # as many connections as slots, or calls holding a slot would queue again for one
                                    limits=httpx.Limits(max_connections=settings.LLM_MAX_CONCURRENCY + 20, max_keepalive_connections=40))
    return _client


async def _fake_latency():
    """FAKE_LLM_LATENCY="20-40" makes fake answers take real-model time, so a load test sees real queues."""
    spec = os.getenv("FAKE_LLM_LATENCY")
    if spec:
        lo, _, hi = spec.partition("-")
        await asyncio.sleep(random.uniform(float(lo), float(hi or lo)))
_background = contextvars.ContextVar("llm_background", default=False)
RETRY_STATUS = {408, 429, 500, 502, 503, 504, 529}
RETRY_MAX_SECONDS = 30


def in_background() -> bool:
    return _background.get()


@contextmanager
def background():
    """Calls made inside are background work: they queue longer for a slot and retry more (see the settings)."""
    token = _background.set(True)
    try:
        yield
    finally:
        _background.reset(token)


def _pause(attempt, retry_after=None):
    try:
        asked = float(retry_after) if retry_after else 0
    except ValueError:
        asked = 0
    base = asked or settings.LLM_RETRY_BASE_SECONDS * (2 ** attempt)
    return min(base, RETRY_MAX_SECONDS) * random.uniform(1.0, 1.25)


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
                await asyncio.wait_for(_sem.acquire(), timeout=settings.LLM_BACKGROUND_WAIT_SECONDS if _background.get() else settings.LLM_WAIT_SECONDS)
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
    bg = _background.get()
    retries = settings.LLM_RETRIES if bg else 1
    # Current models think before answering and the thinking counts against max_tokens: leave room for it.
    body = {"model": model, "max_tokens": max_tokens + 4000, "system": system, "messages": msgs}
    if cache:            # an employee's tool loop resends tools, system and earlier turns each step: cache them
        body["cache_control"] = {"type": "ephemeral"}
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
    for attempt in range(retries + 1):
        try:
            await asyncio.wait_for(_sem.acquire(), timeout=settings.LLM_BACKGROUND_WAIT_SECONDS if bg else settings.LLM_WAIT_SECONDS)
        except asyncio.TimeoutError:
            raise AppError("busy", "Busy, try again in a minute.", 503)
        retry_after = None
        try:
            r = await _http().post("https://api.anthropic.com/v1/messages", json=body, headers=headers, timeout=timeout)
            if r.status_code in RETRY_STATUS and attempt < retries:
                retry_after = r.headers.get("retry-after")
                log.info("ai busy, trying again", extra={"fields": {"status": r.status_code, "model": model, "attempt": attempt + 1}})
            elif r.status_code >= 300:
                log.warning("ai refused", extra={"fields": {"status": r.status_code, "model": model, "reply": r.text[:300]}})
                raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
            else:
                j = r.json()
                return {"content": j["content"], "usage": j.get("usage", {}), "cost_paise": cost_paise(j.get("usage", {}), price),
                        "stop_reason": j.get("stop_reason"), "model": model}
        except httpx.TransportError as e:          # unreachable, or (in background work) too slow: try again
            if attempt >= retries or (not bg and isinstance(e, httpx.TimeoutException)):     # a person has waited long enough
                log.warning("ai call failed", extra={"fields": {"model": model, "error": type(e).__name__}})
                raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
            log.info("ai unreachable, trying again", extra={"fields": {"model": model, "error": type(e).__name__, "attempt": attempt + 1}})
        except (httpx.HTTPError, ValueError, KeyError) as e:      # an unreadable reply
            log.warning("ai call failed", extra={"fields": {"model": model, "error": type(e).__name__}})
            raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
        finally:
            _sem.release()
        await asyncio.sleep(_pause(attempt, retry_after))       # the slot is free for others meanwhile
    raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)


async def stream_messages(size, system, msgs, tools=None, max_tokens=2000, fake=None, timeout=240, on_event=None):
    """messages(), streamed: the same result, and on_event(kind, data) is awaited as the turn unfolds, so a person can watch it work:
    ("search", {"query"}) when a web search starts, ("results", {"urls": [(url, title)]}) when it returns, ("tool", {"name", "input"})
    for a tool of ours, ("text", {"delta"}) as the answer is written. Fake mode replays messages()' fake answer as events."""
    async def emit(kind, data):
        if on_event:
            try:
                await on_event(kind, data)
            except Exception:               # watching never breaks the work
                log.warning("stream event failed", exc_info=True)
    if not live():
        res = await messages(size, system, msgs, tools=tools, max_tokens=max_tokens, fake=fake, timeout=timeout)
        for b in res["content"]:
            if b.get("type") == "text":
                await emit("text", {"delta": b.get("text", "")})
            elif b.get("type") == "tool_use":
                await emit("tool", {"name": b.get("name"), "input": b.get("input") or {}})
        return res
    model, price = await model_for(size)
    body = {"model": model, "max_tokens": max_tokens + 4000, "system": system, "messages": msgs, "stream": True}
    if tools:
        body["tools"] = tools
    headers = {"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"}
    if model in _FALLBACK_MODELS:
        body["fallbacks"] = "default"
        headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
    try:
        await asyncio.wait_for(_sem.acquire(), timeout=settings.LLM_WAIT_SECONDS)
    except asyncio.TimeoutError:
        raise AppError("busy", "Busy, try again in a minute.", 503)
    blocks, partial, usage, stop = {}, {}, {}, None
    try:
        async with _http().stream("POST", "https://api.anthropic.com/v1/messages", json=body, headers=headers, timeout=timeout) as r:
            if r.status_code >= 300:
                text = (await r.aread()).decode("utf-8", "replace")
                log.warning("ai refused", extra={"fields": {"status": r.status_code, "model": model, "reply": text[:300]}})
                raise AppError("busy" if r.status_code in RETRY_STATUS else "ai_failed", "The AI could not answer right now. Please try again.", 502)
            async for line in r.aiter_lines():
                if not line.startswith("data:"):
                    continue
                try:
                    ev = json.loads(line[5:].strip())
                except ValueError:
                    continue
                t = ev.get("type")
                if t == "message_start":
                    usage.update((ev.get("message") or {}).get("usage") or {})
                elif t == "content_block_start":
                    i, b = ev["index"], dict(ev.get("content_block") or {})
                    blocks[i] = b
                    if b.get("type") in ("tool_use", "server_tool_use"):
                        partial[i] = ""
                    if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):
                        await emit("results", {"urls": [(x.get("url"), x.get("title")) for x in b["content"] if x.get("url")]})
                elif t == "content_block_delta":
                    i, d = ev["index"], ev.get("delta") or {}
                    b = blocks.setdefault(i, {})
                    dt = d.get("type")
                    if dt == "text_delta":
                        b["text"] = b.get("text", "") + d.get("text", "")
                        await emit("text", {"delta": d.get("text", "")})
                    elif dt == "input_json_delta":
                        partial[i] = partial.get(i, "") + d.get("partial_json", "")
                    elif dt == "thinking_delta":
                        b["thinking"] = b.get("thinking", "") + d.get("thinking", "")
                    elif dt == "signature_delta":
                        b["signature"] = b.get("signature", "") + d.get("signature", "")
                    elif dt == "citations_delta":
                        if not isinstance(b.get("citations"), list):
                            b["citations"] = []
                        b["citations"].append(d.get("citation"))
                elif t == "content_block_stop":
                    i = ev["index"]
                    b = blocks.get(i) or {}
                    if i in partial:
                        try:
                            b["input"] = json.loads(partial.pop(i) or "{}")
                        except ValueError:
                            b["input"] = {}
                        if b.get("type") == "server_tool_use" and b.get("name") == "web_search":
                            await emit("search", {"query": str((b.get("input") or {}).get("query") or "")})
                        elif b.get("type") == "tool_use":
                            await emit("tool", {"name": b.get("name"), "input": b.get("input") or {}})
                elif t == "message_delta":
                    stop = (ev.get("delta") or {}).get("stop_reason") or stop
                    usage.update(ev.get("usage") or {})
                elif t == "error":
                    raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
    except httpx.HTTPError as e:
        log.warning("ai stream failed", extra={"fields": {"model": model, "error": type(e).__name__}})
        raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
    finally:
        _sem.release()
    content = [blocks[i] for i in sorted(blocks)]
    return {"content": content, "usage": usage, "cost_paise": cost_paise(usage, price), "stop_reason": stop, "model": model}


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


# Claude's own web search (a server tool: it runs at Anthropic, no loop of ours). The basic version on purpose: it returns
# every result as a web_search_tool_result block with its URL, so callers can keep only what the search really found.
WEB_SEARCH_TOOL = "web_search_20250305"
# $10 per 1,000 searches (Anthropic price list), on top of the tokens.
WEB_SEARCH_PAISE = round(10 / 1000 * settings.USD_TO_INR * 100)


def _search_urls(blocks) -> set:
    urls = set()
    for b in blocks or []:
        if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):     # an error is an object, not a list
            urls.update(r.get("url") for r in b["content"] if r.get("url"))
        for c in b.get("citations") or []:
            if c.get("url"):
                urls.add(c["url"])
    return urls


async def web_research(size, system, prompt, max_searches=6, fake_text="", fake_urls=(), max_tokens=6000, timeout=300):
    """One piece of research with web search. Returns {"text": the final answer, "urls": every URL the searches returned,
    "searches": how many were run, "cost_paise": tokens and searches}. A long turn the API pauses (pause_turn) is
    resumed, at most three times. In fake mode, fake_text is the answer and fake_urls what the searches "found"."""
    tools = [{"type": WEB_SEARCH_TOOL, "name": "web_search", "max_uses": max_searches}]
    msgs = [{"role": "user", "content": prompt}]

    def fake(m):
        return [{"type": "web_search_tool_result", "tool_use_id": "fake", "content": [{"type": "web_search_result", "url": u, "title": u}
                                                                                     for u in fake_urls]},
                {"type": "text", "text": fake_text}]
    cost, searches, urls = 0, 0, set()
    for _ in range(4):
        res = await messages(size, system, msgs, tools=tools, max_tokens=max_tokens, fake=fake, timeout=timeout)
        n = int(((res.get("usage") or {}).get("server_tool_use") or {}).get("web_search_requests") or 0)
        if not live():
            n = 1 if fake_urls else 0
        searches += n
        cost += res["cost_paise"] + n * WEB_SEARCH_PAISE
        urls |= _search_urls(res["content"])
        if res.get("stop_reason") != "pause_turn":
            break
        msgs.append({"role": "assistant", "content": res["content"]})
    text = "".join(b.get("text", "") for b in res["content"] if b.get("type") == "text")
    return {"text": text, "urls": urls, "searches": searches, "cost_paise": cost, "stop_reason": res.get("stop_reason")}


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
