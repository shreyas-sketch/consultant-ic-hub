"""Event documents as pages and PDFs, and the Event room for Akshat's team and the coaches.

Participant side (their own practice, from the session): the preview page, the PDF, My Practice Book.
Event room (/api/event-room): people with an event role on their login (host or coach) or the product team. It reads
across event practices, so every route checks the role and returns only the fields listed here; a coach can look,
only a host can change anything.
"""
import os
import re
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from app.api.deps import get_ctx
from app.auth import current, norm_phone
from app.core.context import system_ctx
from app.core.util import AppError, aware, month_key, new_id, now
from app.db import get_db
from app.domain.event import engine, render
from app.domain.event.features import BY_KEY, DEFAULT_TACTICS, FEATURES
from app.domain.event.mode import write_once
from app.services.uploads import content_disposition

router = APIRouter(tags=["event"])

# The previews may show the participant's own pictures, from our own links only.
CSP = "default-src 'none'; img-src 'self' data:; font-src 'self' data:; style-src 'unsafe-inline'"


def _feature(key):
    if key not in BY_KEY:
        raise AppError("not_found", "That event feature isn't here.", 404)
    return BY_KEY[key]


@router.get("/api/event/fonts/{name}")
async def font(name: str):
    if not re.fullmatch(r"[a-z]+-\d{3}-(normal|italic)\.ttf", name):
        raise AppError("not_found", "Not found.", 404)
    path = os.path.join(render.FONT_DIR, name)
    if not os.path.exists(path):
        raise AppError("not_found", "Not found.", 404)
    return FileResponse(path, media_type="font/ttf", headers={"Cache-Control": "public, max-age=604800"})


async def _preview(ctx, key, n=None, part=None):
    f = _feature(key)
    if part and part not in (f.get("parts") or {}):
        raise AppError("invalid", "That part doesn't exist.", 400)
    page = await render.build(ctx, key, "screen", n, part)
    if not page:
        raise AppError("not_found", "There's no document yet.", 404)
    return HTMLResponse(page, headers={"Content-Security-Policy": CSP, "Cache-Control": "no-store"})


async def _pdf(ctx, key, n=None, inline=False, part=None):
    """The PDF of the current (or given) version, made once per edit and kept (domain/event/pdfs.py); or one shareable
    part of it on its own (the origin kit's one-page story)."""
    from app.domain.event import pdfs
    f = _feature(key)
    if part and part not in (f.get("parts") or {}):
        raise AppError("not_found", "Not found.", 404)
    data, v = await pdfs.pdf_bytes(ctx, key, n, part)
    if not v:
        raise AppError("not_found", "There's no document yet.", 404)
    name = pdfs.filename(await engine.known(ctx), key, part)
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": content_disposition("inline" if inline else "attachment", name), "Cache-Control": "no-store"})


async def _book(ctx, inline=False):
    """My Practice Book, made once for each set of document versions and kept (domain/event/pdfs.py)."""
    from app.domain.event import pdfs
    data = await pdfs.book_bytes(ctx)
    if not data:
        raise AppError("not_found", "Make your first document, then your book is ready.", 404)
    k = await engine.known(ctx)
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": content_disposition("inline" if inline else "attachment", f"{render.slug(k.get('name'))}-practice-book.pdf")})


@router.get("/api/event/doc/{key}/preview")
async def doc_preview(key: str, n: Optional[int] = None, part: Optional[str] = None, ctx=Depends(get_ctx)):
    return await _preview(ctx, key, n, part)


@router.get("/api/event/doc/{key}/pdf")
async def doc_pdf(key: str, n: Optional[int] = None, inline: bool = False, part: Optional[str] = None, ctx=Depends(get_ctx)):
    return await _pdf(ctx, key, n, inline, part)


@router.get("/api/event/book")
async def book_pdf(inline: bool = False, ctx=Depends(get_ctx)):
    return await _book(ctx, inline)


# ---------------- the Event room ----------------

async def staff(request: Request, response: Response):
    user, _ = await current(request, response)
    role = "host" if user.get("is_admin") or user.get("staff") else user.get("event_role")
    if role not in ("host", "coach"):
        raise AppError("forbidden", "The Event room is for the event team.", 403)
    return {"user": user, "role": role, "group": user.get("event_group") or ""}


async def host(who=Depends(staff)):
    if who["role"] != "host":
        raise AppError("forbidden", "Only the event hosts can change this.", 403)
    return who


async def _participant(ws_id: str) -> dict:
    ws = await get_db().workspaces.find_one({"_id": ws_id, "event.on": True})
    if not ws:
        raise AppError("not_found", "That participant isn't in the event.", 404)
    return ws


def _ctx_for(ws) -> object:
    ctx = system_ctx(ws["_id"])
    ctx._ws = ws
    return ctx


STUCK = {"needs_more": 3, "writing": 4}      # minutes before a coach is asked to walk over


@router.get("/api/event-room/me")
async def room_me(who=Depends(staff)):
    from app.domain.event.mode import settings
    cfg = await settings()
    return {"role": who["role"], "group": who["group"], "name": who["user"].get("name") or "",
            "features": [{"key": f["key"], "n": f["n"], "name": f["name"], "day": f["day"], "by": f["by"]} for f in FEATURES],
            "settings": {"unlocked_days": cfg.get("unlocked_days"), "tactics": cfg.get("tactics") or DEFAULT_TACTICS,
                         "office_unlocked_all": bool(cfg.get("office_unlocked_all")), "shortlist": cfg.get("shortlist") or [],
                         "write_once": write_once(cfg)}}


@router.get("/api/event-room/grid")
async def room_grid(group: str = "", who=Depends(staff)):
    """Participants down the side, the 13 features across, and who needs help now."""
    db = get_db()
    from app.domain.event.mode import settings, unlocked_days
    cfg = await settings()
    days = unlocked_days(cfg)
    f_ = {"event.on": True}
    if group:
        f_["event.group"] = group
    wss = await db.workspaces.find(f_, {"name": 1, "profile.consultant_name": 1, "profile.practice_name": 1, "event": 1, "owner_id": 1,
                                        "levels": 1}).to_list(500)
    ids = [w["_id"] for w in wss]
    rows = await db.event_docs.find({"workspace_id": {"$in": ids}, "deleted_at": None},
                                    {"workspace_id": 1, "feature": 1, "status": 1, "updated_at": 1, "started_at": 1, "ready_at": 1, "error": 1,
                                     "questions": 1, "current": 1}).to_list(10000)
    by = {}
    for r in rows:
        by.setdefault(r["workspace_id"], {})[r["feature"]] = r
    t = now()
    out, help_ = [], []
    groups = sorted({(w.get("event") or {}).get("group") or "" for w in await db.workspaces.find({"event.on": True}, {"event.group": 1}).to_list(500)} - {""})
    for w in wss:
        name = (w.get("profile") or {}).get("consultant_name") or w.get("name")
        cells = {}
        for f in FEATURES:
            r = by.get(w["_id"], {}).get(f["key"]) or {}
            st = r.get("status") or ("draft" if r else "not_started")
            cells[f["key"]] = {"status": st, "at": r.get("updated_at")}
            age = (t - aware(r["updated_at"])).total_seconds() / 60 if r.get("updated_at") else 0
            why = None
            if st == "failed":
                why = "Writing failed"
            elif st == "needs_more" and age >= STUCK["needs_more"]:
                why = "Asked for more, no answer yet"
            elif st == "writing" and r.get("started_at") and (t - aware(r["started_at"])).total_seconds() / 60 >= STUCK["writing"]:
                why = "Writing for a long time"
            if why:
                help_.append({"ws_id": w["_id"], "name": name, "group": (w.get("event") or {}).get("group") or "", "feature": f["key"],
                              "feature_name": f["name"], "why": why, "since": r.get("updated_at")})
        out.append({"ws_id": w["_id"], "name": name, "practice": (w.get("profile") or {}).get("practice_name") or "",
                    "group": (w.get("event") or {}).get("group") or "", "office_unlocked": bool((w.get("event") or {}).get("office_unlocked")),
                    "cells": cells, "ready": sum(1 for c in cells.values() if c["status"] == "ready")})
    # No levels and fees: the Proposal, Fee Sheet and Negotiation Sheet will stop and ask. Worth fixing before Day 2.
    from app.domain.event.actions import levels_ready
    for w in wss:
        if not levels_ready(w):
            help_.append({"ws_id": w["_id"], "name": (w.get("profile") or {}).get("consultant_name") or w.get("name"),
                          "group": (w.get("event") or {}).get("group") or "", "feature": "proposal", "feature_name": "Settings › Levels",
                          "why": "No levels and fees yet (the Proposal needs them)", "since": None})
    # Not started on the latest open feature: worth a nudge once its session is on.
    open_fs = [f for f in FEATURES if days is None or f["day"] in days]
    if open_fs and days is not None:
        latest = open_fs[-1]
        for r in out:
            if r["cells"][latest["key"]]["status"] == "not_started":
                help_.append({"ws_id": r["ws_id"], "name": r["name"], "group": r["group"], "feature": latest["key"], "feature_name": latest["name"],
                              "why": "Not started yet", "since": None})
    mine = who["group"]
    low = ("Not started yet", "No levels and fees yet (the Proposal needs them)")
    help_.sort(key=lambda h: (h["group"] != mine, h["why"] in low, aware(h["since"]) if h["since"] else t))
    out.sort(key=lambda r: r["name"].lower())
    return {"participants": out, "help": help_[:40], "groups": groups, "role": who["role"]}


@router.get("/api/event-room/doc/{ws_id}/{key}/preview")
async def room_preview(ws_id: str, key: str, who=Depends(staff)):
    ws = await _participant(ws_id)
    page = await render.build(_ctx_for(ws), key, "pdf")       # inline pictures: the room's login can't open the participant's links
    if not page:
        raise AppError("not_found", "There's no document yet.", 404)
    return HTMLResponse(page, headers={"Content-Security-Policy": CSP, "Cache-Control": "no-store"})


@router.get("/api/event-room/doc/{ws_id}/{key}/pdf")
async def room_pdf(ws_id: str, key: str, who=Depends(staff)):
    return await _pdf(_ctx_for(await _participant(ws_id)), key)


@router.get("/api/event-room/book/{ws_id}")
async def room_book(ws_id: str, who=Depends(host)):
    return await _book(_ctx_for(await _participant(ws_id)))


@router.get("/api/event-room/search")
async def room_search(q: str = "", who=Depends(staff)):
    """Find a participant by name for the presenter, with the documents they have ready."""
    db = get_db()
    f_ = {"event.on": True}
    if q.strip():
        rx = {"$regex": re.escape(q.strip()), "$options": "i"}
        f_["$or"] = [{"profile.consultant_name": rx}, {"name": rx}, {"profile.practice_name": rx}]
    wss = await db.workspaces.find(f_, {"name": 1, "profile": 1}).limit(300).to_list(300)
    ready = await db.event_docs.find({"workspace_id": {"$in": [w["_id"] for w in wss]}, "deleted_at": None, "current": {"$ne": None}},
                                     {"workspace_id": 1, "feature": 1}).to_list(2000)
    by = {}
    for r in ready:
        by.setdefault(r["workspace_id"], []).append(r["feature"])
    order = [f["key"] for f in FEATURES]
    return [{"ws_id": w["_id"], "name": (w.get("profile") or {}).get("consultant_name") or w["name"], "practice": (w.get("profile") or {}).get("practice_name") or "",
             "ready": sorted(by.get(w["_id"], []), key=order.index)} for w in wss]


class SettingsIn(BaseModel):
    unlocked_days: Optional[list] = None        # [1, 2] ... ; ["all"] or null for every day
    all_days: Optional[bool] = None
    tactics: Optional[list] = None
    office_unlocked_all: Optional[bool] = None
    shortlist: Optional[list] = None            # [{ws_id, key}]
    write_once: Optional[list] = None           # feature keys a participant may write once only


@router.post("/api/event-room/settings")
async def room_settings(body: SettingsIn, who=Depends(host)):
    ch = {}
    if body.all_days:
        ch["unlocked_days"] = None
    elif body.unlocked_days is not None:
        ch["unlocked_days"] = sorted({int(x) for x in body.unlocked_days if str(x).isdigit() and 1 <= int(x) <= 4})
    if body.tactics is not None:
        ch["tactics"] = [str(x).strip()[:120] for x in body.tactics if str(x).strip()][:20]
    if body.office_unlocked_all is not None:
        ch["office_unlocked_all"] = bool(body.office_unlocked_all)
    if body.shortlist is not None:
        ch["shortlist"] = [{"ws_id": str(x.get("ws_id")), "key": str(x.get("key"))} for x in body.shortlist if isinstance(x, dict) and x.get("key") in BY_KEY][:60]
    if body.write_once is not None:
        ch["write_once"] = [k for k in dict.fromkeys(str(x) for x in body.write_once) if k in BY_KEY]
    ch["updated_at"] = now()
    ch["updated_by"] = who["user"]["_id"]
    await get_db().admin_settings.update_one({"_id": "event"}, {"$set": ch}, upsert=True)
    return {"ok": True}


class ParticipantIn(BaseModel):
    group: Optional[str] = None
    office_unlocked: Optional[bool] = None
    allow_rewrite: Optional[str] = None         # a feature key: let this participant write it one more time


@router.post("/api/event-room/participant/{ws_id}")
async def room_participant(ws_id: str, body: ParticipantIn, who=Depends(host)):
    await _participant(ws_id)
    ch = {}
    if body.group is not None:
        ch["event.group"] = body.group.strip()[:40]
    if body.office_unlocked is not None:
        ch["event.office_unlocked"] = bool(body.office_unlocked)
    inc = {}
    if body.allow_rewrite is not None:
        if body.allow_rewrite not in BY_KEY:
            raise AppError("invalid", "There is no such document.", 400)
        inc[f"event.extra_writes.{body.allow_rewrite}"] = 1
    if ch or inc:
        await get_db().workspaces.update_one({"_id": ws_id}, {k: v for k, v in (("$set", ch), ("$inc", inc)) if v})
    return {"ok": True}


@router.post("/api/event-room/clear-my-work")
async def room_clear_mine(who=Depends(host), ctx=Depends(get_ctx)):
    """A host's own practice: clear the event documents made while trying it out, so it starts the event at 0 of 13.
    Only the signed-in host's own workspace. Kept in the database (renamed and marked deleted), never shown again."""
    stamp = now().strftime("%Y%m%d%H%M%S")
    docs = await ctx.data.event_docs.find({}, projection={"feature": 1})
    for d in docs:
        await ctx.data.event_docs.update({"_id": d["_id"]}, {"feature": f"{d['feature']}#cleared-{stamp}", "cleared_feature": d["feature"],
                                                            "deleted_at": now()})
    await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$unset": {"event_book": ""}})
    return {"ok": True, "cleared": sorted(d["feature"] for d in docs)}


@router.post("/api/event-room/rerun/{ws_id}/{key}")
async def room_rerun(ws_id: str, key: str, who=Depends(host)):
    """Write a participant's document again (after a failure), as if they had pressed Try again."""
    from app.domain.event.actions import _start
    ws = await _participant(ws_id)
    return await _start(_ctx_for(ws), _feature(key))


class InviteRow(BaseModel):
    name: str = ""
    phone: str
    group: str = ""


class InviteIn(BaseModel):
    rows: list[InviteRow]
    role: str = "participant"        # participant | coach | host


@router.post("/api/event-room/invite")
async def room_invite(body: InviteIn, who=Depends(host)):
    """Invite participants (each gets an event practice when they first sign in), coaches or hosts, by phone."""
    if body.role not in ("participant", "coach", "host"):
        raise AppError("invalid", "Choose participant, coach or host.", 400)
    db = get_db()
    added, updated, bad = 0, 0, []
    for r in body.rows[:300]:
        try:
            phone = norm_phone(r.phone)
        except AppError:
            bad.append(r.phone)
            continue
        ev = {"role": body.role, "group": r.group.strip()[:40]}
        inv = await db.invites.find_one({"phone": phone})
        if inv:
            await db.invites.update_one({"_id": inv["_id"]}, {"$set": {"event": ev, **({"name": r.name.strip()[:80]} if r.name.strip() else {}),
                                                                       **({"status": "invited"} if inv.get("status") == "removed" else {})}})
            updated += 1
        else:
            await db.invites.insert_one({"_id": new_id(), "phone": phone, "name": r.name.strip()[:80], "note": "Gandhinagar event",
                                         "invited_by": who["user"].get("name") or who["user"]["phone"], "status": "invited", "created_at": now(),
                                         "via": "event", "event": ev})
            added += 1
        user = await db.users.find_one({"phone": phone})
        if user:          # already signed up: apply it now
            from app.auth.accounts import apply_event_invite
            await apply_event_invite(user, ev)
    return {"added": added, "updated": updated, "not_valid": bad}


class PhoneIn(BaseModel):
    old_phone: str
    new_phone: str


@router.post("/api/event-room/phone")
async def room_phone(body: PhoneIn, who=Depends(host)):
    """Sign-in help: a participant changed numbers or typed the wrong one. Their login moves to the new number."""
    db = get_db()
    old, new = norm_phone(body.old_phone), norm_phone(body.new_phone)
    if await db.users.find_one({"phone": new}):
        raise AppError("conflict", "That new number already has an account.", 409)
    u = await db.users.find_one({"phone": old})
    inv = await db.invites.find_one({"phone": old})
    if not u and not inv:
        raise AppError("not_found", "No one is signed up or invited with that number.", 404)
    if u:
        await db.users.update_one({"_id": u["_id"]}, {"$set": {"phone": new}})
    if inv:
        await db.invites.update_one({"_id": inv["_id"]}, {"$set": {"phone": new}})
    return {"ok": True}


@router.get("/api/event-room/spend")
async def room_spend(who=Depends(host)):
    """The event's runs and AI spend: every document written, and what the AI cost across event practices this month."""
    db = get_db()
    ids = [w["_id"] for w in await db.workspaces.find({"event.on": True}, {"_id": 1}).to_list(500)]
    runs = await db.research_runs.count_documents({"workspace_id": {"$in": ids}, "kind": "event_doc"})
    failed = await db.research_runs.count_documents({"workspace_id": {"$in": ids}, "kind": "event_doc", "status": "failed"})
    since = now() - timedelta(hours=1)
    last_hour = await db.research_runs.count_documents({"workspace_id": {"$in": ids}, "kind": "event_doc", "started_at": {"$gte": since}})
    usage = await db.usage.find({"workspace_id": {"$in": ids}, "month": month_key()}).to_list(1000)
    paise = sum(((u.get("counts") or {}).get("ai_cost_paise", 0)) for u in usage)
    ready = await db.event_docs.count_documents({"workspace_id": {"$in": ids}, "status": "ready", "deleted_at": None})
    return {"participants": len(ids), "runs": runs, "failed": failed, "last_hour": last_hour, "ready": ready, "ai_paise": paise}
