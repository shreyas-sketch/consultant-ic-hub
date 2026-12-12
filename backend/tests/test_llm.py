"""The AI helper: cost metering with prompt caching, and the request it sends."""
from app.integrations import llm


def test_cached_tokens_cost_a_twentieth_and_cache_writes_a_quarter_more():
    price = (34000, 170000)          # Opus 5.5, paise per million tokens
    assert llm.cost_paise({"input_tokens": 1_000_000}, price) == 34000
    assert llm.cost_paise({"cache_read_input_tokens": 1_000_000}, price) == 1700
    assert llm.cost_paise({"cache_creation_input_tokens": 1_000_000}, price) == 42500
    assert llm.cost_paise({"output_tokens": 1_000_000}, price) == 170000


async def test_schema_effort_and_fallback_reach_the_request(monkeypatch):
    sent = {}

    class R:
        status_code = 200

        def json(self):
            return {"content": [{"type": "text", "text": '{"a": 1}'}], "usage": {"input_tokens": 10, "output_tokens": 5}, "stop_reason": "end_turn"}

    class C:
        async def post(self, url, json, headers, timeout):
            sent.update(body=json, headers=headers, timeout=timeout)
            return R()

    async def model_for(size):
        return "claude-opus-5-5", (34000, 170000)
    monkeypatch.setattr(llm, "live", lambda: True)
    monkeypatch.setattr(llm, "model_for", model_for)
    monkeypatch.setattr(llm, "_http", lambda: C())
    schema = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"], "additionalProperties": False}
    data, _ = await llm.complete_json("large", "sys", "hi", {}, schema=schema, effort="high", timeout=300)
    assert data == {"a": 1} and sent["timeout"] == 300
    assert sent["body"]["output_config"] == {"effort": "high", "format": {"type": "json_schema", "schema": schema}}
    assert sent["body"]["fallbacks"] == "default" and "server-side-fallback" in sent["headers"]["anthropic-beta"]


class _Seq:
    """A fake Anthropic that answers with the given status codes in turn (200 = a normal answer)."""
    def __init__(self, codes):
        self.codes, self.calls, self.bodies = list(codes), 0, []

    async def post(self, url, json, headers, timeout):
        self.calls += 1
        self.bodies.append(json)
        code = self.codes.pop(0)

        class R:
            status_code = code
            headers = {"retry-after": "0"}
            text = "busy"

            def json(self):
                return {"content": [{"type": "text", "text": "ok"}], "usage": {"input_tokens": 1, "output_tokens": 1}, "stop_reason": "end_turn"}
        return R()


async def _setup(monkeypatch, codes):
    s = _Seq(codes)

    async def model_for(size):
        return "claude-haiku-5-5", (850, 4250)
    monkeypatch.setattr(llm, "live", lambda: True)
    monkeypatch.setattr(llm, "model_for", model_for)
    monkeypatch.setattr(llm, "_http", lambda: s)
    monkeypatch.setattr(llm, "_pause", lambda attempt, ra=None: 0)
    return s


async def test_busy_answers_are_retried_then_succeed(monkeypatch):
    s = await _setup(monkeypatch, [429, 529, 200])
    with llm.background():                      # background work (jobs, research) retries; a person waiting gets one retry
        r = await llm.messages("small", "sys", [{"role": "user", "content": "hi"}])
    assert r["content"][0]["text"] == "ok" and s.calls == 3


async def test_a_rejected_request_is_not_retried(monkeypatch):
    import pytest
    from app.core.util import AppError
    s = await _setup(monkeypatch, [400, 200])
    with pytest.raises(AppError), llm.background():
        await llm.messages("small", "sys", [{"role": "user", "content": "hi"}])
    assert s.calls == 1


async def test_still_busy_after_every_try_fails_plainly(monkeypatch):
    import pytest
    from app.core.util import AppError
    tries = llm.settings.LLM_RETRIES + 1
    s = await _setup(monkeypatch, [529] * tries)
    with pytest.raises(AppError) as e, llm.background():
        await llm.messages("small", "sys", [{"role": "user", "content": "hi"}])
    assert s.calls == tries and "could not answer" in e.value.message.lower()
    assert llm._sem._value == llm.settings.LLM_MAX_CONCURRENCY       # every slot given back


async def test_an_employee_loop_asks_for_the_prompt_to_be_cached(monkeypatch):
    s = await _setup(monkeypatch, [200, 200])
    await llm.messages("small", "sys", [{"role": "user", "content": "hi"}], cache=True)
    await llm.messages("small", "sys", [{"role": "user", "content": "hi"}])
    assert s.bodies[0]["cache_control"] == {"type": "ephemeral"} and "cache_control" not in s.bodies[1]


async def test_a_person_waiting_gets_one_quick_retry_not_four(monkeypatch):
    import pytest
    from app.core.util import AppError
    s = await _setup(monkeypatch, [529, 529, 200])
    with pytest.raises(AppError):
        await llm.messages("small", "sys", [{"role": "user", "content": "hi"}])
    assert s.calls == 2
