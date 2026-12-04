"""Serves the built screens and the client-domain check. Mounted last.

- Hashed assets under /assets are cached for a year (immutable); HTML is never cached.
- Paths are resolved and confined to the build folder (no `..` escapes).
- Client pages (/c/<practice>/..., a practice subdomain, or a custom domain) get the small client bundle.
- The bare domain (/) shows the public sales page (landing.html) to visitors without a session;
  anyone signed in gets the app. /welcome always shows the sales page.
"""
import os
from functools import lru_cache

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse

from app.auth.sessions import ACCESS_COOKIE, REFRESH_COOKIE
from app.core import settings
from app.core.util import AppError
from app.services.domains import slug_for_host

FRONTEND = os.path.realpath(os.getenv("FRONTEND_DIST") or os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "frontend", "dist"))

router = APIRouter(tags=["frontend"])
NO_CACHE = {"Cache-Control": "no-cache"}
IMMUTABLE = {"Cache-Control": "public, max-age=31536000, immutable"}


@router.get("/api/public/domain-check")
async def domain_check(domain: str):
    """For a TLS proxy's on-demand certificates: 200 only for domains we serve."""
    if await slug_for_host(domain):
        return {"ok": True}
    raise AppError("not_found", "Unknown domain.", 404)


def _inside_build(path: str):
    full = os.path.realpath(os.path.join(FRONTEND, path))
    if full != FRONTEND and not full.startswith(FRONTEND + os.sep):
        return None
    return full if os.path.isfile(full) else None


@lru_cache(maxsize=4)
def _html(page: str, mtime: float) -> str:
    with open(os.path.join(FRONTEND, page), encoding="utf-8") as f:
        return f.read()


def _signed_in(request: Request) -> bool:
    """A session cookie is present. Only picks which page to send; the app still checks the session."""
    return bool(request.cookies.get(ACCESS_COOKIE) or request.cookies.get(REFRESH_COOKIE))


@router.get("/{path:path}", include_in_schema=False)
async def spa(path: str, request: Request):
    if path.startswith(("api/", "mcp")):
        raise AppError("not_found", "Not found.", 404)
    f = _inside_build(path) if path else None
    if f:
        headers = IMMUTABLE if path.startswith("assets/") else NO_CACHE if path.endswith(".html") else {"Cache-Control": "public, max-age=3600"}
        return FileResponse(f, headers=headers)
    host_slug = await slug_for_host(request.headers.get("host", ""))
    if path == "an" or path.startswith("an/"):
        # The replay of the demo (/an/...): the same screens, answered from a recording in the browser.
        page = "client.html" if path.startswith("an/c/") else "index.html"
        idx = os.path.join(FRONTEND, page)
        if not os.path.isfile(idx):
            raise AppError("not_found", "Not found.", 404)
        html = _html(page, os.path.getmtime(idx)).replace("<head>", '<head><meta name="robots" content="noindex">', 1)
        return HTMLResponse(html, headers=NO_CACHE)
    if host_slug or path.startswith("c/"):
        page = "client.html"
    elif path in ("welcome", "welcome/") or (path == "" and not _signed_in(request)):
        page = "landing.html" if os.path.isfile(os.path.join(FRONTEND, "landing.html")) else "index.html"
    else:
        page = "index.html"
    idx = os.path.join(FRONTEND, page)
    if not os.path.isfile(idx):
        return HTMLResponse(f"<h1>{settings.BRAND_NAME}</h1><p>The frontend isn't built yet. Run <code>npm run build</code> in frontend/.</p>",
                            status_code=503)
    html = _html(page, os.path.getmtime(idx))
    if host_slug:
        html = html.replace("<head>", f"<head><script>window.__SLUG__={host_slug!r}</script>", 1)
    return HTMLResponse(html, headers=NO_CACHE)
