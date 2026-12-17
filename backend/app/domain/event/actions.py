"""The participant's side of the event: the list of 13, a form that saves as they type, Create, Regenerate, edit, versions.

Every action is internal (nothing leaves the Office) and agent_ok=False: no employee can call them.
"""
from typing import Any, Optional

from app.core.util import AppError, aware, now
from app.domain.event import engine, journey
from app.domain.event.features import BY_KEY, DAYS, DEFAULT_TACTICS, FEATURES, public
from app.domain.event.mode import is_event, office_locked, open_days, settings, writes_left
from app.domain.registry import STAFF, P, action

# Who in the team does each piece (their page and the Brain show the work).
BY_AGENT = {"origin_story": "content_strategist", "client_brief": "research", "meeting_brief": "meeting", "diagnostic": "engagement",
            "proposal": "proposal", "fee_sheet": "proposal", "engagement_plan": "engagement", "profile_pack": "book_pr",
            "negotiation": "proposal", "retainer": "client_growth", "findings": "reporting", "outlook": "research", "ninety_days": "daily_brief"}
STALE_MINUTES = 12      # a run that has said nothing for this long is reported as stopped, so Try again shows


def _feature(key: str) -> dict:
    f = BY_KEY.get(key)
    if not f:
        raise AppError("not_found", "That event feature isn't here.", 404)
    return f


async def _open_day(f, ctx=None) -> bool:
    days = open_days(await ctx.ws() if ctx else None, await settings())
    return days is None or f["day"] in days


async def _reconcile(ctx, d):
    """A run that ended without updating the document (a restart, a crash) must not leave it "Writing" for ever."""
    if not d or d.get("status") != "writing" or not d.get("run_id"):
        return d
    run = await ctx.data.research_runs.get(d["run_id"])
    if run and run.get("status") == "running" and (now() - aware(run.get("updated_at") or run["started_at"])).total_seconds() < STALE_MINUTES * 60:
        return d
    if run and run.get("status") == "done" and d.get("versions"):
        return d
    # The document may have been finished between reading it and reading its run: look again before calling it failed.
    fresh = await ctx.data.event_docs.get(d["_id"])
    if not fresh or fresh.get("status") != "writing" or fresh.get("run_id") != d["run_id"]:
        return fresh or d
    fix = {"status": "failed", "error": (run or {}).get("summary") or "The writing stopped. Please try again."}
    if run and run.get("status") == "running":
        await ctx.data.research_runs.update({"_id": run["_id"]}, {"status": "failed", "summary": fix["error"], "claimed_until": None})
    await ctx.data.event_docs.update({"_id": d["_id"], "status": "writing", "run_id": d["run_id"]}, fix)
    return d | fix


def _row(f, d, open_day) -> dict:
    d = d or {}
    v = engine.current(d)
    status = d.get("status") or ("draft" if engine._filled(d.get("inputs")) else "not_started")
    return {"key": f["key"], "n": f["n"], "day": f["day"], "by": f["by"], "name": f["name"], "purpose": f["purpose"], "status": status,
            "open": open_day, "updated_at": d.get("updated_at"), "ready_at": d.get("ready_at"), "versions": len(d.get("versions") or []),
            "placeholders": len(v.get("placeholders") or []), "private": bool(f.get("private")), "cover": v.get("cover"),
            "doc": f["doc"], "outputs": [o["title"] for o in f["outputs"]], "deck": any(o["layout"] == "deck" for o in f["outputs"])}


async def for_chat(ctx) -> dict | None:
    """How far their event work is, for "Ask the brain": it has no tools for it, and answered "what have I finished" from the
    office's speaking list. None for a practice that isn't at the event."""
    if not is_event(await ctx.ws()):
        return None
    docs = {d["feature"]: d for d in await ctx.data.event_docs.find({}, projection={"versions.outputs": 0, "versions.sources": 0})}
    rows = [_row(f, docs.get(f["key"]), True) for f in FEATURES]
    left = [r for r in rows if r["status"] != "ready"]
    return {"what it is": f"The {len(rows)} documents the consultant writes at the four-day event, on the page \"1.5Cr Consultant Blueprint\". Not speaking, talks or other events.",
            "finished": [r["name"] for r in rows if r["status"] == "ready"],
            "started, not finished": [r["name"] for r in left if r["status"] != "not_started"],
            "next": f"{left[0]['name']} (Day {left[0]['day']})" if left else "All done",
            "what you can do": "Say how far they are. You can't open, write or change these documents, so never say what is in one or missing from it "
                               "(the Client Brief is about their dream client, not the practice's own brief). For that, send them to \"1.5Cr Consultant Blueprint\"."}


@action("event.list", "read", roles=STAFF, agent_ok=False, desc="My Event Work: the 13 features, by day, with each one's state.")
async def event_list(ctx, p):
    ws = await ctx.ws()
    cfg = await settings()
    days = open_days(ws, cfg)                    # their own days, when an admin set them, else everyone's
    docs = {d["feature"]: d for d in await ctx.data.event_docs.find({}, projection={"versions.outputs": 0, "versions.sources": 0})}
    rows = []
    for f in FEATURES:
        d = await _reconcile(ctx, docs.get(f["key"]))
        rows.append(_row(f, d, days is None or f["day"] in days))
    dream = engine.dream_client(docs)
    return {"days": [{"n": n, "label": DAYS[n]} for n in DAYS], "features": rows, "event": bool((ws.get("event") or {}).get("on")),
            "office_locked": await office_locked(ws, cfg), "dream_client": {k: dream.get(k) for k in ("company", "role", "person", "problem") if dream.get(k)},
            "ready": sum(1 for r in rows if r["status"] == "ready"), "levels_ready": levels_ready(ws),
            "levels_suggested": any(lv.get("suggested") for lv in ws.get("levels") or []),
            "needs_levels": [f["name"] for f in FEATURES if f.get("levels")]}


@action("event.journey", "read", roles=STAFF, agent_ok=False, desc="My client journey: the 13 documents as one road, what is lit, and its stored lines.")
async def event_journey(ctx, p):
    return await journey.read(ctx)


class SawIn(P):
    lit: list[str]


@action("event.journey_seen", "internal", SawIn, roles=STAFF, agent_ok=False, desc="Remember what they have seen lit on their journey, so only new lights move.")
async def event_journey_seen(ctx, p: SawIn):
    return await journey.saw(ctx, p.lit)


def levels_ready(ws) -> bool:
    """Whether the practice has its levels and fees: the Proposal, Fee Sheet and Negotiation Sheet use them exactly."""
    from app.domain.revenue.levels import practice_levels
    return any(lv.get("fee_paise") for lv in practice_levels(ws))


class KeyIn(P):
    key: str


def _version_out(v: dict) -> dict:
    return {k: v.get(k) for k in ("n", "outputs", "sources", "placeholders", "confirm", "notes", "instruction", "made_at", "rev", "cover", "by")}


@action("event.get", "read", KeyIn, roles=STAFF, agent_ok=False, desc="One event feature: its form, what the Office already knows, and the document.")
async def event_get(ctx, p: KeyIn):
    f = _feature(p.key)
    d = await _reconcile(ctx, await ctx.data.event_docs.find_one({"feature": f["key"]}))
    k = await engine.known(ctx)
    docs = await engine.docs_by_key(ctx)
    inputs = dict((d or {}).get("inputs") or {})
    for fld in f["fields"]:
        if fld.get("prefill") and not engine._filled(inputs.get(fld["key"])):
            inputs[fld["key"]] = engine.prefill(fld["prefill"], k)
    cfg = await settings()
    knows = _knows(f, k, docs)
    if k["brain"]:
        knows.insert(0, {"label": "Your Brain", "value": "Anything you leave empty, or answer in a line, is filled from the documents you uploaded.", "edit": "/event"})
    elif is_event(await ctx.ws()):
        knows.insert(0, {"label": "Your Brain", "value": "Upload the documents you brought, one or both, and the boxes are filled for you", "edit": "/event", "missing": True})
    v = engine.current(d)
    return {"feature": public(f), "inputs": inputs, "status": _row(f, d, await _open_day(f, ctx))["status"], "questions": (d or {}).get("questions") or [],
            "brain": k["brain"], "filled": (d or {}).get("filled") or {},
            "questions_hint": (d or {}).get("questions_hint") or "", "error": (d or {}).get("error") or "", "run_id": (d or {}).get("run_id"), "knows": knows,
            "tactics": cfg.get("tactics") or DEFAULT_TACTICS, "open": await _open_day(f, ctx),
            "writes_left": writes_left(await ctx.ws(), cfg, f["key"], d),
            "version": _version_out(v) if v else None, "versions": [{"n": x["n"], "made_at": x.get("made_at"), "instruction": x.get("instruction")}
                                                                    for x in (d or {}).get("versions") or []],
            "practice": {x: k.get(x) for x in ("name", "practice", "email", "phone", "website")}, "updated_at": (d or {}).get("updated_at")}


def _knows(f, k, docs) -> list:
    """The side panel: what this feature will use without retyping, each with where to change it."""
    out = []
    reads = f.get("reads") or []
    if "profile" in reads:
        out.append({"label": "You", "value": " · ".join(x for x in (k.get("name"), k.get("practice")) if x) or "Add your name and practice", "edit": "/settings/profile"})
        if k.get("niche") or k.get("ideal_client"):
            out.append({"label": "Your niche", "value": k.get("niche") or k.get("ideal_client"), "edit": "/settings/brief"})
        if k.get("framework"):
            out.append({"label": "Your framework", "value": k["framework"] + (": " + ", ".join(k["framework_stages"]) if k.get("framework_stages") else ""),
                        "edit": "/settings/brief"})
    if f.get("levels") or "levels" in reads:
        lv = [x for x in k.get("levels") or [] if x.get("fee")]
        out.append({"label": "Your three levels", "value": "; ".join(f"{x['name']}: {x['fee']}" for x in lv) or "Not set yet: add them to continue",
                    "edit": "/settings/levels", "missing": not lv})
    if "dream_client" in reads:
        dc = engine.dream_client(docs)
        out.append({"label": "Your dream client", "value": (dc.get("company") or "Not named yet") + (f" · {dc['role']}" if dc.get("role") else ""),
                    "edit": "/event/client_brief", "missing": not dc.get("company")})
    for key in [x for x in reads if x in BY_KEY]:
        d = docs.get(key)
        out.append({"label": BY_KEY[key]["name"], "value": "Ready" if engine.current(d) else "Not made yet", "edit": f"/event/{key}",
                    "missing": not engine.current(d)})
    if "all" in reads:
        n = sum(1 for x in FEATURES if engine.current(docs.get(x["key"])) and x["key"] != f["key"])
        out.append({"label": "Everything you made this week", "value": f"{n} documents", "edit": "/event"})
    return out


class SaveIn(P):
    key: str
    inputs: dict
    at: Optional[str] = None    # the browser's time of the edit: an older copy (replayed after a reconnect) never wins


def _clean_inputs(f, inputs: dict) -> dict:
    out = {}
    for fld in f["fields"]:
        v = inputs.get(fld["key"])
        if v is None:
            continue
        if isinstance(v, str):
            out[fld["key"]] = v[:4000]
        elif isinstance(v, list):
            out[fld["key"]] = [(x[:1500] if isinstance(x, str) else {kk: (str(vv)[:1500] if vv is not None else "") for kk, vv in (x or {}).items()}
                                if isinstance(x, dict) else x) for x in v[:16]]
        elif isinstance(v, (int, float)):
            out[fld["key"]] = v
        elif isinstance(v, dict) and fld["type"] == "dials":      # only the dials' own keys, and only their own settings
            allowed = {d["key"]: {o[0] for o in d["options"]} for d in fld.get("dials") or []}
            out[fld["key"]] = {kk: vv for kk, vv in v.items() if kk in allowed and vv in allowed[kk]}
    return out


@action("event.save_inputs", "internal", SaveIn, roles=STAFF, agent_ok=False, desc="Save what the participant has typed so far (autosave).")
async def event_save(ctx, p: SaveIn):
    f = _feature(p.key)
    d = await ctx.data.event_docs.find_one({"feature": f["key"]})
    if d and p.at and (d.get("saved_at_client") or "") > p.at:
        return {"ok": True, "stale": True}
    clean = _clean_inputs(f, p.inputs)
    status = (d or {}).get("status")
    ch = {"inputs": clean, "saved_at_client": p.at or ""}
    if (d or {}).get("filled"):                  # a box they changed is theirs now, no longer "from your Brain"
        before = _clean_inputs(f, d.get("inputs") or {})
        ch["filled"] = {a: b for a, b in d["filled"].items() if clean.get(a) == before.get(a)}
    if status in (None, "not_started", "draft"):
        ch["status"] = "draft"
    if d:
        await ctx.data.event_docs.update({"_id": d["_id"]}, ch)
    else:
        try:
            await ctx.data.event_docs.insert({"feature": f["key"], "versions": [], "current": None, **ch})
        except Exception:          # two saves raced to create it: the second one updates
            await ctx.data.event_docs.update({"feature": f["key"]}, ch)
    if f["key"] == "client_brief" and any(clean.get(x) != ((d or {}).get("inputs") or {}).get(x) for x in ("company", "role", "decides")):
        await journey.changed(ctx)               # another dream client: every line of their journey is written again
    return {"ok": True, "saved_at": now()}


class CreateIn(P):
    key: str
    inputs: Optional[dict] = None
    instruction: str = ""


@action("event.fill", "internal", CreateIn, roles=STAFF, agent_ok=False,
        desc="Fill the empty boxes of one form from the participant's Brain, for them to check. What they typed is kept.")
async def event_fill(ctx, p: CreateIn):
    from app.domain.event import autofill
    f = _feature(p.key)
    k = await engine.known(ctx)
    if not k["brain"]:
        raise AppError("no_brain", "Upload your Niche Recommendation or your Credibility Score in your Brain first.", 409)
    d = await ctx.data.event_docs.find_one({"feature": f["key"]})
    inputs = {**((d or {}).get("inputs") or {}), **_clean_inputs(f, p.inputs or {})}
    for fld in f["fields"]:
        if fld.get("prefill") and not engine._filled(inputs.get(fld["key"])):
            inputs[fld["key"]] = engine.prefill(fld["prefill"], k)
    out, how = await autofill.fill(ctx, f, inputs, k, await engine.docs_by_key(ctx), (await settings()).get("tactics") or DEFAULT_TACTICS)
    if how is None:
        raise AppError("busy", "Your Brain couldn't be read just now. Please try again in a moment.", 503)
    await event_save(ctx, SaveIn(key=f["key"], inputs=out))
    marks = {**((await ctx.data.event_docs.find_one({"feature": f["key"]}) or {}).get("filled") or {}), **how}
    await ctx.data.event_docs.update({"feature": f["key"]}, {"filled": marks})
    return {"inputs": out, "filled": marks}


async def _start(ctx, f, instruction=""):
    from app.domain.authority import research_runs
    if not await _open_day(f, ctx):
        raise AppError("locked", f"{f['name']} opens on Day {f['day']}.", 409)
    d = await ctx.data.event_docs.find_one({"feature": f["key"]})
    if d and d.get("status") == "writing":
        d = await _reconcile(ctx, d)
        if d.get("status") == "writing":
            return {"run_id": d["run_id"], "status": "writing"}
    if writes_left(await ctx.ws(), await settings(), f["key"], d) == 0:
        raise AppError("written_once", f"Your {f['doc']} is written, and it can be written once. You can still change any part of it with "
                                       "\"Edit the text\". If it needs writing again, ask your coach.", 409)
    if not d:
        d = await ctx.data.event_docs.insert({"feature": f["key"], "inputs": {}, "versions": [], "current": None})
    run_id = await research_runs.start(ctx, BY_AGENT[f["key"]], f"Writing your {f['doc']}", "event_doc", key=f["key"],
                                       extra={"instruction": instruction[:400]})
    await ctx.data.event_docs.update({"_id": d["_id"]}, {"status": "writing", "run_id": run_id, "error": "", "questions": [], "started_at": now()})
    return {"run_id": run_id, "status": "writing"}


@action("event.create", "internal", CreateIn, roles=STAFF, agent_ok=False, desc="Create my document: check the notes, write it, check it.")
async def event_create(ctx, p: CreateIn):
    f = _feature(p.key)
    if p.inputs is not None:
        await event_save(ctx, SaveIn(key=p.key, inputs=p.inputs, at=None))
    return await _start(ctx, f, p.instruction)


@action("event.regenerate", "internal", CreateIn, roles=STAFF, agent_ok=False,
        desc="Write the document again, with an optional instruction (\"make it shorter\"). The last three versions are kept.")
async def event_regenerate(ctx, p: CreateIn):
    return await _start(ctx, _feature(p.key), p.instruction)


class EditIn(P):
    key: str
    output: str
    section: str
    value: Any


@action("event.edit_section", "internal", EditIn, roles=STAFF, agent_ok=False, desc="Change the text of one section of the current version.")
async def event_edit(ctx, p: EditIn):
    f = _feature(p.key)
    d = await ctx.data.event_docs.find_one({"feature": f["key"]})
    v = engine.current(d)
    if not v:
        raise AppError("not_found", "There's no document to edit yet.", 404)
    o = next((x for x in f["outputs"] if x["key"] == p.output), None)
    s = next((x for x in (o or {}).get("sections", []) if x["key"] == p.section), None)
    if not s or s.get("code"):
        raise AppError("invalid", "That part is set from your profile and can't be edited here.", 400)
    shape = engine.KIND_SCHEMA[s["kind"]]
    ok = isinstance(p.value, str) if shape.get("type") == "string" else isinstance(p.value, (list if shape.get("type") == "array" else dict))
    if not ok:
        raise AppError("invalid", "That edit isn't in the right shape.", 400)
    from app.domain.event import check
    import json
    if len(json.dumps(p.value, ensure_ascii=False)) > 20000:
        raise AppError("invalid", "That's too long for one section.", 400)
    # Change only this section of this version, on the server: a PDF being made, a new version landing, or an edit to
    # another section at the same moment can't undo it (nor this undo them).
    at = {"_id": d["_id"], "versions.n": v["n"]}
    edited = list(dict.fromkeys([*(v.get("edited") or []), f"{p.output}.{p.section}"]))      # what a rewrite keeps as theirs
    await ctx.data.event_docs.update(at, {f"versions.$.outputs.{p.output}.{p.section}": p.value, "versions.$.edited_at": now()})
    await ctx.data.event_docs.update(at, {"versions.$.edited": edited})
    await ctx.data.event_docs.update(at, {}, raw={"$inc": {"versions.$.rev": 1}})      # separate: mongomock misplaces a combined $inc
    d = await ctx.data.event_docs.find_one({"_id": d["_id"]})
    v = next((x for x in d.get("versions") or [] if x["n"] == v["n"]), None)
    if v is None:            # the version was dropped meanwhile (three newer ones landed)
        raise AppError("not_found", "That version isn't kept any more.", 404)
    await ctx.data.event_docs.update(at, {"versions.$.placeholders": check.placeholders(v.get("outputs") or {})})
    _book_changed(ctx)
    await journey.changed(ctx)
    return {"ok": True, "rev": v.get("rev") or 0}


def _book_changed(ctx):
    from app.core import settings as app_settings
    if app_settings.EVENT_PDF_PRERENDER:
        from app.domain.event.pdfs import prerender_book
        prerender_book(ctx.ws_id)


class RestoreIn(P):
    key: str
    n: int


@action("event.restore", "internal", RestoreIn, roles=STAFF, agent_ok=False, desc="Go back to one of the last three versions.")
async def event_restore(ctx, p: RestoreIn):
    f = _feature(p.key)
    d = await ctx.data.event_docs.find_one({"feature": f["key"]})
    if not d or not any(x["n"] == p.n for x in d.get("versions") or []):
        raise AppError("not_found", "That version isn't kept any more.", 404)
    await ctx.data.event_docs.update({"_id": d["_id"]}, {"current": p.n, "status": "ready"})
    _book_changed(ctx)
    await journey.changed(ctx)
    return {"ok": True}


class DreamIn(P):
    company: str
    website: str = ""
    place: str = ""
    role: str = ""
    person: str = ""
    problem: str = ""


@action("event.dream_client_save", "internal", DreamIn, roles=STAFF, agent_ok=False,
        desc="Save the dream client (a real company used for practice only; it is never contacted). Documents already made are not rewritten.")
async def dream_save(ctx, p: DreamIn):
    d = await ctx.data.event_docs.find_one({"feature": "client_brief"})
    inputs = dict((d or {}).get("inputs") or {})
    inputs.update({k: v.strip()[:1500] for k, v in p.model_dump().items()})
    await event_save(ctx, SaveIn(key="client_brief", inputs=inputs))
    return {"ok": True}
