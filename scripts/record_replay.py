"""Record the call 3 demo for the replay at /an/ (the backup shown if a live step fails).

    cd backend && python ../scripts/record_replay.py          # http://localhost:8766

Runs the real app on an in-memory database with every outside service faked (nothing is sent),
with the clock at Friday 4 December 2026, 7:50 pm IST. The screens are loaded with the same
loader as live. Every /api call is recorded with the stage it was made in:

    POST /api/_rec/setup                 owner login + Screens 2-4 (and the Screen 1 phone, free)
    POST /api/_rec/login {who}           sign this browser in as "owner"
    POST /api/_rec/stage {screen, name, auto_ms?}   what is recorded from now on belongs to this stage
    POST /api/_rec/jobs                  run the worker once (events, agents)
    POST /api/_rec/dump {path}           write the recording

Only the replay's own data is recorded: made-up people, our own demo addresses.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ["QA_MODE"] = "true"
os.environ["RUN_JOBS"] = "false"
os.environ.setdefault("APP_URL", "https://consultantsoffice.ai")
os.environ["QA_SEED"] = "false"
os.environ["BOOK_NOTES_VIA_RESEND"] = "true"     # as on the live site for the call
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

from app.core import util  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
TARGET = datetime(2026, 12, 4, 19, 50, tzinfo=IST)
BASE = TARGET - datetime.now(timezone.utc)


def _reset():
    util._clock_offset = BASE


util.reset_clock = _reset
_reset()

from fastapi import Request  # noqa: E402
from app.main import app  # noqa: E402
import app.domain.authority.book as _book  # noqa: E402

_book.through_resend = lambda: True      # book notes go as on the live site (here every send is a stand-in)

OWNER_PHONE, NEW_PHONE = "+919800000001", "+919800000002"
CLIENT = {"email": "vikram.sharma@demo.consultantsoffice.ai", "phone": "+919876543210"}
CURRENT = {"ws": ""}
REC = {"entries": [], "stage": {"screen": "0", "name": "start"}, "events": [], "started": datetime.now(timezone.utc).isoformat()}


class Recorder:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/") or scope["path"].startswith("/api/_rec"):
            return await self.inner(scope, receive, send)
        body = b""
        more = True
        msgs = []
        while more:
            m = await receive()
            msgs.append(m)
            body += m.get("body", b"")
            more = m.get("more_body", False)
        it = iter(msgs)

        async def recv():
            try:
                return next(it)
            except StopIteration:
                return {"type": "http.disconnect"}
        out = {"status": 0, "body": b"", "headers": []}

        async def snd(m):
            if m["type"] == "http.response.start":
                out["status"] = m["status"]
                out["headers"] = m.get("headers", [])
            elif m["type"] == "http.response.body":
                out["body"] += m.get("body", b"")
            await send(m)
        await self.inner(scope, recv, snd)
        hdr = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        rh = dict((k.decode().lower(), v.decode()) for k, v in out["headers"])
        if "json" not in rh.get("content-type", ""):
            return
        if rh.get("content-encoding") == "gzip":
            import gzip
            out["body"] = gzip.decompress(out["body"])
        try:
            req = json.loads(body) if body else None
        except ValueError:
            req = None
        try:
            resp = json.loads(out["body"]) if out["body"] else None
        except ValueError:
            return
        path = scope["path"] + (("?" + scope["query_string"].decode()) if scope.get("query_string") else "")
        REC["entries"].append({"i": len(REC["entries"]), **REC["stage"], "ws": hdr.get("x-workspace") or CURRENT["ws"], "method": scope["method"], "path": path,
                               "body": req, "status": out["status"], "resp": resp})


_inner = app.build_middleware_stack


def _wrapped():
    return Recorder(_inner())


app.build_middleware_stack = _wrapped


@app.post("/api/_rec/setup")
async def rec_setup():
    from app.auth import login_phone
    from app.db import get_db
    from app.demo import load as L
    from app import domain
    domain.load()
    db = get_db()
    for phone, name in ((OWNER_PHONE, "Akshat Dani"), (NEW_PHONE, "")):
        if not await db.invites.find_one({"phone": phone}):
            await db.invites.insert_one({"_id": util.new_id(), "phone": phone, "name": name, "note": "replay", "status": "invited", "created_at": util.now(), "via": "admin"})
    owner = await login_phone(OWNER_PHONE)
    await db.users.update_one({"_id": owner["_id"]}, {"$set": {"name": "Akshat Dani"}})
    owner = await db.users.find_one({"_id": owner["_id"]})
    out = {}
    first = await db.workspaces.find_one({"owner_id": owner["_id"], "demo_screen": None})
    if first:
        await db.workspaces.update_one({"_id": first["_id"]}, {"$set": {"name": "Shukla Operations Advisory (TEST)", "onboarded": True}})
    for n in (2, 3, 4):
        ws, made = await L.screen_practice(owner, n, "Akshat Dani Consulting")
        if made:
            await L.load(f"screen{n}", ws["_id"], owner["_id"], "demo.consultantsoffice.ai", client=CLIENT)
            _reset()
        ws = await db.workspaces.find_one({"_id": ws["_id"]})
        form = await db.lead_forms.find_one({"workspace_id": ws["_id"]})
        st = await db.session_types.find_one({"workspace_id": ws["_id"], "key": "discovery"})
        out[n] = {"ws": ws["_id"], "slug": ws["slug"], "form": form and form["slug"], "book": st and st["slug"]}
    return {"owner": owner["_id"], "screens": out, "now": util.now().isoformat()}


@app.post("/api/_rec/login")
async def rec_login(body: dict, request: Request):
    from fastapi.responses import JSONResponse
    from app.auth import default_workspace, login_phone, start_session
    phone = OWNER_PHONE if body.get("who", "owner") == "owner" else NEW_PHONE
    user = await login_phone(phone)
    r = JSONResponse({"ok": True})
    await start_session(r, user, body.get("ws") or await default_workspace(user))
    return r


@app.get("/api/_rec/as")
async def rec_as(who: str = "owner", ws: str = "", next: str = "/"):
    """Sign the recording browser in (who=owner|new|none) and open `next`."""
    from fastapi.responses import RedirectResponse
    from app.auth import default_workspace, login_phone, start_session
    from app.auth.sessions import ACCESS_COOKIE, REFRESH_COOKIE
    r = RedirectResponse(next, status_code=302)
    if who == "none":
        CURRENT["ws"] = ""
        r.delete_cookie(ACCESS_COOKIE, path="/")
        r.delete_cookie(REFRESH_COOKIE, path="/")
        return r
    user = await login_phone(OWNER_PHONE if who == "owner" else NEW_PHONE)
    ws = ws or await default_workspace(user) or ""
    CURRENT["ws"] = ws if isinstance(ws, str) else (ws or {}).get("_id", "")
    await start_session(r, user, ws or None)
    return r


@app.post("/api/_rec/stage")
async def rec_stage(body: dict):
    REC["stage"] = {"screen": str(body["screen"]), "name": body["name"]}
    REC["events"].append({"at": len(REC["entries"]), "screen": str(body["screen"]), "name": body["name"], "auto_ms": body.get("auto_ms"),
                          "after": body.get("after"), "delay_ms": body.get("delay_ms"),
                          "clock": util.now().isoformat()})
    return {"ok": True, "stage": REC["stage"], "entries": len(REC["entries"])}


@app.post("/api/_rec/jobs")
async def rec_jobs():
    from app.automations.engine import dispatch, tick
    for _ in range(4):
        await dispatch()
        await tick()
    return {"ok": True}


@app.post("/api/_rec/clock")
async def rec_clock(body: dict):
    util._clock_offset += timedelta(seconds=float(body.get("seconds", 0)))
    return {"now": util.now().isoformat()}


@app.post("/api/_rec/eval")
async def rec_eval(body: dict):
    """Small read-only lookups for the recording script (ids to click)."""
    from app.db import get_db
    db = get_db()
    coll, q = body["coll"], body.get("q") or {}
    rows = await db[coll].find(q).to_list(body.get("limit", 20))
    return json.loads(json.dumps(rows, default=str))


def slim(entries):
    """Drop answers already recorded identically earlier in the same stage (the replay picks the latest anyway)."""
    seen, out = {}, []
    for e in reversed(entries):
        k = (e["screen"], e["name"], e["ws"], e["method"], e["path"], json.dumps(e["body"], sort_keys=True, default=str))
        if k in seen and (e["method"] == "GET" or e["path"].endswith((".get", ".list", ".search", ".overview", ".suggested", ".followups", "/me"))
                          or "/api/a/" not in e["path"] or e["path"].split(".")[-1] in ("questions", "preview", "meta", "status", "settings")):
            continue
        seen[k] = 1
        out.append(e)
    return list(reversed(out))


@app.post("/api/_rec/dump")
async def rec_dump(body: dict):
    path = body.get("path") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "public", "an", "replay.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    entries = slim(REC["entries"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"recorded_at": util.now().isoformat(), "entries": entries, "events": REC["events"]}, f, ensure_ascii=False, default=str,
                  separators=(",", ":"))
    return {"ok": True, "entries": len(REC["entries"]), "path": os.path.realpath(path), "bytes": os.path.getsize(path)}


# The recorder's own routes go before the page catch-all.
app.router.routes.sort(key=lambda r: 0 if getattr(r, "path", "").startswith("/api/_rec") else 1)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8766")), log_level="warning")
