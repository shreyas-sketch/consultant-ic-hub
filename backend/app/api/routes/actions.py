"""The one route the screens use for business logic: POST /api/a/<action>.

The same registry is used by automations, agents and the MCP connector, so the
role, read-only and money/cost rules are enforced in exactly one place.
"""
import json

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_ctx
from app.core.util import AppError
from app.domain.engagement.inbox import FAILED_SENDS
from app.domain.registry import call, registry_table

router = APIRouter(prefix="/api", tags=["actions"])

MAX_BODY = 12 * 1024 * 1024  # uploads arrive as data URLs (8 MB file ≈ 11 MB base64)


@router.post("/a/{name}")
async def run_action(name: str, request: Request, response: Response, ctx=Depends(get_ctx)):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        raise AppError("too_big", "That request is too large.", 413)
    raw = await request.body()
    if raw.strip() and "application/json" not in (request.headers.get("content-type") or "").lower():
        # A cross-site <form> can POST text/plain or form data without a preflight; only JSON is accepted here.
        raise AppError("bad_request", "Send the request as JSON.", 415)
    try:
        body = json.loads(raw) if raw.strip() else {}
    except Exception:
        body = {}
    request.state.action = name
    failed = []
    token = FAILED_SENDS.set(failed)
    try:
        out = await call(ctx, name, body if isinstance(body, dict) else {})
    finally:
        FAILED_SENDS.reset(token)
    if failed:
        # ASCII JSON so it is a valid header value; the screen shows these as warnings.
        response.headers["X-Send-Failures"] = json.dumps(
            [{"channel": f["channel"], "error": f["error"][:200]} for f in failed[:5]], ensure_ascii=True)
    return out


@router.get("/registry")
async def registry(ctx=Depends(get_ctx)):
    return registry_table()
