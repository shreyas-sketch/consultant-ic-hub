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
        def __init__(self, timeout):
            sent["timeout"] = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json, headers):
            sent.update(body=json, headers=headers)
            return R()

    async def model_for(size):
        return "claude-opus-5-5", (34000, 170000)
    monkeypatch.setattr(llm, "live", lambda: True)
    monkeypatch.setattr(llm, "model_for", model_for)
    monkeypatch.setattr(llm.httpx, "AsyncClient", C)
    schema = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"], "additionalProperties": False}
    data, _ = await llm.complete_json("large", "sys", "hi", {}, schema=schema, effort="high", timeout=300)
    assert data == {"a": 1} and sent["timeout"] == 300
    assert sent["body"]["output_config"] == {"effort": "high", "format": {"type": "json_schema", "schema": schema}}
    assert sent["body"]["fallbacks"] == "default" and "server-side-fallback" in sent["headers"]["anthropic-beta"]
