"""The LinkedIn Client Blueprint (domain/event/blueprint.py).

/api/blueprint: viewing. The admin and the speaker see anyone's; a participant sees their own only once an admin opens it.
/api/admin/blueprints: adding, replacing, opening and removing (admins only).
"""
from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.api.deps import get_admin, get_ctx
from app.auth.sessions import current
from app.core.util import AppError
from app.domain.event import blueprint, expert

router = APIRouter()

# The landing page runs its own small scripts (its estimator) and loads its fonts; nothing else. As a sandbox with no origin of its
# own it can't reach the hub, its cookies or its pages, even if the address is opened on its own.
PAGE_CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com data:; img-src data: https:; form-action 'none'; base-uri 'none'; "
            "frame-ancestors 'self'; sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox")


async def _viewer(request: Request, response: Response, ws_id: str) -> dict:
    user, _ = await current(request, response)
    if not await blueprint.can_view(user, ws_id):
        raise AppError("forbidden", "This Blueprint is locked.", 403)
    return user


@router.get("/api/blueprint/mine")
async def mine(ctx=Depends(get_ctx)):
    """For the participant's own page: whether theirs exists and is open; the Blueprint itself only when it is."""
    b = await blueprint.get(ctx.ws_id)
    if not b:
        return {"exists": False, "open": False}
    if not (b["open"] or await expert.allowed(ctx.user)):
        return {"exists": True, "open": False, "name": b["name"]}
    return {"exists": True, "open": True, "blueprint": b}


@router.get("/api/blueprint/list")
async def listing(request: Request, response: Response):
    user, _ = await current(request, response)
    if not await expert.allowed(user):
        raise AppError("forbidden", "This is for the event team.", 403)
    return {"rows": [r for r in await blueprint.everyone() if r["has"]]}


@router.get("/api/blueprint/{ws_id}")
async def one(ws_id: str, request: Request, response: Response):
    await _viewer(request, response, ws_id)
    b = await blueprint.get(ws_id)
    if not b:
        raise AppError("not_found", "There's no Blueprint for that participant yet.", 404)
    return b


@router.get("/api/blueprint/{ws_id}/pdf")
async def pdf(ws_id: str, request: Request, response: Response, download: bool = False):
    await _viewer(request, response, ws_id)
    data = await blueprint.file(ws_id, "pdf")
    b = await blueprint.get(ws_id) or {}
    name = "LinkedIn Client Blueprint" + (f" - {b['name']}" if b.get("name") else "") + ".pdf"
    safe = "".join(ch for ch in name if ch.isalnum() or ch in " -._").strip()
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{safe}"',
        "Cache-Control": "private, max-age=600", "X-Content-Type-Options": "nosniff"})   # the screen adds ?v= when it changes


@router.get("/api/blueprint/{ws_id}/page")
async def page(ws_id: str, request: Request, response: Response):
    await _viewer(request, response, ws_id)
    html = (await blueprint.file(ws_id, "html")).decode("utf-8-sig", "replace")
    return HTMLResponse(blueprint.show_page(html), headers={"Content-Security-Policy": PAGE_CSP, "Cache-Control": "private, no-store",
                                                            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})


# ---------------- admin ----------------

admin = APIRouter(prefix="/api/admin/blueprints", dependencies=[Depends(get_admin)])


class FilesIn(BaseModel):
    pdf: Optional[str] = None           # data URLs, as every other upload in the hub
    html: Optional[str] = None


class OpenIn(BaseModel):
    open: bool


class ApplyIn(BaseModel):
    pairs: dict


def _data(url: Optional[str]) -> Optional[bytes]:
    import base64
    if not url:
        return None
    head, _, body = url.partition(",")
    if not head.startswith("data:") or ";base64" not in head:
        raise AppError("invalid", "Upload the file again.", 400)
    try:
        return base64.b64decode(body, validate=False)
    except Exception:
        raise AppError("invalid", "Upload the file again.", 400)


@admin.get("")
async def rows():
    return {"rows": await blueprint.everyone()}


@admin.post("/import")
async def import_zip(request: Request, who=Depends(get_admin)):
    """The zip as the request body (application/zip): what it holds, matched to participants. Nothing is saved yet."""
    if "zip" not in (request.headers.get("content-type") or "").lower():
        raise AppError("invalid", "Send the zip file.", 415)
    if int(request.headers.get("content-length") or 0) > blueprint.MAX_ZIP:
        raise AppError("too_large", "That zip is over 80 MB.", 413)
    return await blueprint.import_preview(await request.body(), who)


@admin.post("/import/{token}")
async def import_apply(token: str, body: ApplyIn, who=Depends(get_admin)):
    from app.api.routes.admin import change
    out = await blueprint.import_apply(token, body.pairs, who)
    await change(who, "LinkedIn Blueprints imported", "", f"{out['saved']} added")
    return out


@admin.post("/{ws_id}")
async def upload(ws_id: str, body: FilesIn, who=Depends(get_admin)):
    from app.api.routes.admin import change
    b = await blueprint.save(ws_id, who, _data(body.pdf), _data(body.html))
    await change(who, f"LinkedIn Blueprint for {b['name'] or ws_id}", "", "added")
    return b


@admin.post("/{ws_id}/ads")
async def rebuild_ads(ws_id: str, who=Depends(get_admin)):
    """Build the LinkedIn Ads view again (the worker picks it up within a minute)."""
    from app.db import get_db
    r = await get_db().linkedin_blueprints.update_one({"_id": ws_id, "pdf_key": {"$exists": True}}, {"$set": {"ads": {"status": "queued"}}})
    if not r.matched_count:
        raise AppError("not_found", "There's no Blueprint PDF for that participant.", 404)
    return {"ok": True}


@admin.post("/{ws_id}/open")
async def open_(ws_id: str, body: OpenIn, who=Depends(get_admin)):
    from app.api.routes.admin import change
    await blueprint.set_open(ws_id, body.open)
    b = await blueprint.get(ws_id) or {}
    await change(who, f"LinkedIn Blueprint for {b.get('name') or ws_id}", "", "open to the participant" if body.open else "locked")
    return {"ok": True}


@admin.delete("/{ws_id}")
async def delete(ws_id: str, who=Depends(get_admin)):
    from app.api.routes.admin import change
    b = await blueprint.get(ws_id) or {}
    await blueprint.remove(ws_id)
    await change(who, f"LinkedIn Blueprint for {b.get('name') or ws_id}", "", "removed")
    return {"ok": True}
