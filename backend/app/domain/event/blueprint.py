"""The LinkedIn Client Blueprint: one participant's plan for winning clients through their own LinkedIn network, made before the
event (their LinkedIn, Niche Recommendation, Credibility Code, onboarding and research), and the LinkedIn Ads landing page with it.

- An admin adds it for one participant (a PDF and the landing page's HTML), or imports the whole set from one zip (one folder per
  participant: "LinkedIn Client Blueprint - <name>.pdf" and "<name> - LinkedIn Ads Landing Page.html"), matched to participants
  by name and checked by the admin before anything is saved.
- Who sees it: an admin, and the accounts that can use the Niche Expert (the speaker), for any participant. The participant sees it
  locked, until an admin opens it for them; then they see their own, and only their own.
- The landing page is shown as it was made, in a sandbox: its own scripts run, nothing on our site is reachable from it, and it can
  load nothing but its fonts and images. Its file may carry the maker's notes and placeholders: it is never served to anyone else.
- The PDF's sections are read once, when it is added, to show the steps the work went through.
"""
import io
import logging
import re
import zipfile

from app.core.util import AppError, new_id, now
from app.db import get_db

log = logging.getLogger("app.event.blueprint")

MAX_PDF = 25 * 1024 * 1024
MAX_HTML = 3 * 1024 * 1024
MAX_ZIP = 80 * 1024 * 1024
MAX_UNZIPPED = 300 * 1024 * 1024
MAX_FILES = 500
PDF_RE = re.compile(r"linkedin client blueprint\s*-\s*(.+?)\.pdf$", re.I)
HTML_RE = re.compile(r"(.+?)\s*-\s*linkedin ads landing page\.html?$", re.I)
TITLES = ("ca", "dr", "mr", "mrs", "ms", "cma", "cs", "prof")


# ---------------- reading the PDF ----------------

def read_pdf(data: bytes) -> dict:
    """The cover line and each section (its number, label, title and opening line), page by page. {} when it can't be read:
    the blueprint is still shown, without its steps."""
    try:
        import pypdf
        r = pypdf.PdfReader(io.BytesIO(data))
        pages = [[ln.strip() for ln in (p.extract_text() or "").split("\n") if ln.strip()] for p in r.pages]
    except Exception:
        log.warning("blueprint PDF could not be read", exc_info=True)
        return {}
    out = {"pages": len(pages), "sections": [], "headline": "", "subtitle": ""}
    if pages and pages[0]:
        first = pages[0][1:] if "BLUEPRINT" in pages[0][0].upper() else pages[0]
        text = " ".join(first)
        sentences = re.split(r"(?<=[.!?])\s+", text)
        head, rest = [], []
        for s in sentences:
            (rest if (rest or s.startswith("A ") or len(" ".join(head + [s])) > 150) and head else head).append(s)
        out["headline"] = " ".join(head)[:160]
        out["subtitle"] = (rest[0] if rest else "")[:300]
    for i, lines in enumerate(pages):
        m = next((re.match(r"^(\d{1,2})\s*[·•]\s*(.+)$", ln) for ln in lines[:2] if re.match(r"^\d{1,2}\s*[·•]\s*\S", ln)), None)
        if not m:
            continue
        at = next(j for j, ln in enumerate(lines) if ln.startswith(m.group(0)))
        title = lines[at + 1] if at + 1 < len(lines) else ""
        body = " ".join(lines[at + 2: at + 6])
        line = re.split(r"(?<=[.!?])\s+", body)[0] if body else ""
        out["sections"].append({"page": i + 1, "n": int(m.group(1)), "label": m.group(2).strip()[:60], "title": title[:140], "line": line[:260]})
    return out


# ---------------- names ----------------

def _tokens(s: str) -> list:
    return [t for t in re.sub(r"[^a-z ]", " ", (s or "").lower()).split() if t not in TITLES and len(t) > 1]


def _same_word(a: str, b: str) -> bool:
    """One word, allowing a spelling with one letter more or less (Rohiit, Rohit)."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 4:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i + 1:]


def match(name: str, people: list) -> str:
    """The participant this name is, or "" when it isn't clear. The first name must agree, and any other name both carry
    (a surname alone is never enough: two people can share it)."""
    zt = _tokens(name)
    if not zt:
        return ""
    found = []
    for p in people:
        pt = _tokens(p["name"])
        if not pt or not _same_word(zt[0], pt[0]):
            continue
        rest_z, rest_p = zt[1:], pt[1:]
        shared = sum(1 for t in rest_p if any(_same_word(t, z) for z in rest_z))
        long_p = [t for t in rest_p if len(t) > 1]
        if long_p and not shared:
            continue                        # both have a surname, and they differ
        found.append((shared, p["id"]))
    if not found:
        return ""
    found.sort(key=lambda x: -x[0])
    if len(found) > 1 and found[0][0] == found[1][0]:
        return ""                           # two people fit as well: the admin chooses
    return found[0][1]


async def people() -> list:
    """Every event participant, by the name they go by."""
    db = get_db()
    out = []
    async for w in db.workspaces.find({"event.on": True}, {"name": 1, "owner_id": 1, "profile": 1}).sort("created_at", 1):
        u = await db.users.find_one({"_id": w["owner_id"]}, {"name": 1, "phone": 1}) or {}
        out.append({"id": w["_id"], "name": (w.get("profile") or {}).get("consultant_name") or u.get("name") or w.get("name") or "",
                    "practice": w.get("name") or "", "phone": (u.get("phone") or "")[-4:], "owner_id": w["owner_id"]})
    return out


# ---------------- saving ----------------

def _check_pdf(data: bytes):
    if not data or not data[:5] == b"%PDF-":
        raise AppError("invalid", "The Blueprint must be a PDF.", 400)
    if len(data) > MAX_PDF:
        raise AppError("too_large", "That PDF is over 25 MB.", 413)


def _check_html(data: bytes) -> str:
    if len(data) > MAX_HTML:
        raise AppError("too_large", "That landing page is over 3 MB.", 413)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AppError("invalid", "The landing page must be an HTML file (UTF-8).", 400)
    if not re.search(r"<(html|body|section|div)\b", text, re.I):
        raise AppError("invalid", "That file doesn't look like a web page.", 400)
    return text


async def save(ws_id: str, by: dict, pdf: bytes = None, html: bytes = None, name: str = "", coach: str = "") -> dict:
    """Add or replace one participant's Blueprint (the PDF, the landing page, or both). What was there is replaced."""
    from app.integrations import vendors
    db = get_db()
    w = await db.workspaces.find_one({"_id": ws_id, "event.on": True}, {"name": 1})
    if not w:
        raise AppError("not_found", "That account isn't in the event.", 404)
    if pdf is None and html is None:
        raise AppError("invalid", "Add the Blueprint PDF, the landing page, or both.", 400)
    old = await db.linkedin_blueprints.find_one({"_id": ws_id}) or {}
    ch = {"updated_at": now(), "updated_by": by["_id"]}
    if name:
        ch["name"] = name[:120]
    if coach:
        ch["coach"] = coach[:120]
    if pdf is not None:
        _check_pdf(pdf)
        ch.update({"pdf_key": await vendors.storage_put(ws_id, "linkedin-blueprint.pdf", pdf, "application/pdf", count=False),
                   "pdf_size": len(pdf), "read": read_pdf(pdf), "ads": {"status": "queued", "at": now()}})   # blueprint_ads builds the ads view
    if html is not None:
        _check_html(html)
        ch.update({"html_key": await vendors.storage_put(ws_id, "linkedin-landing-page.html", html, "text/html; charset=utf-8", count=False),
                   "html_size": len(html)})
    await db.linkedin_blueprints.update_one({"_id": ws_id}, {"$set": ch, "$setOnInsert": {"open": False, "created_at": now()}}, upsert=True)
    for k in ("pdf_key", "html_key"):
        if k in ch and old.get(k):
            try:
                await vendors.storage_delete(None, old[k])
            except Exception:
                log.warning("old blueprint file not removed", exc_info=True)
    return await get(ws_id)


async def remove(ws_id: str):
    from app.integrations import vendors
    db = get_db()
    old = await db.linkedin_blueprints.find_one({"_id": ws_id})
    if not old:
        raise AppError("not_found", "There's no Blueprint for that participant.", 404)
    await db.linkedin_blueprints.delete_one({"_id": ws_id})
    for k in ("pdf_key", "html_key"):
        if old.get(k):
            try:
                await vendors.storage_delete(None, old[k])
            except Exception:
                log.warning("blueprint file not removed", exc_info=True)


async def set_open(ws_id: str, on: bool):
    r = await get_db().linkedin_blueprints.update_one({"_id": ws_id}, {"$set": {"open": bool(on), "updated_at": now()}})
    if not r.matched_count:
        raise AppError("not_found", "There's no Blueprint for that participant.", 404)


# ---------------- reading ----------------

async def get(ws_id: str):
    b = await get_db().linkedin_blueprints.find_one({"_id": ws_id})
    if not b:
        return None
    return {"id": ws_id, "name": b.get("name") or "", "coach": b.get("coach") or "", "open": bool(b.get("open")),
            "pdf": bool(b.get("pdf_key")), "page": bool(b.get("html_key")), "read": b.get("read") or {},
            "ads": {"status": (b.get("ads") or {}).get("status") or "none", "view": (b.get("ads") or {}).get("view")},
            "updated_at": b.get("updated_at")}


async def can_view(user: dict, ws_id: str) -> bool:
    """The admin and the speaker see anyone's; a participant sees their own once it is opened for them."""
    from app.domain.event import expert
    if await expert.allowed(user):
        return True
    b = await get_db().linkedin_blueprints.find_one({"_id": ws_id}, {"open": 1})
    if not (b and b.get("open")):
        return False
    w = await get_db().workspaces.find_one({"_id": ws_id}, {"owner_id": 1})
    return bool(w and w.get("owner_id") == user["_id"])


async def file(ws_id: str, kind: str) -> bytes:
    from app.integrations import vendors
    b = await get_db().linkedin_blueprints.find_one({"_id": ws_id}) or {}
    key = b.get("pdf_key" if kind == "pdf" else "html_key")
    if not key:
        raise AppError("not_found", "That file isn't here.", 404)
    return await vendors.storage_get(key)


def show_page(html: str) -> str:
    """The landing page as it is shown in the hub: as made, with the places still to fill (a photo, the booking calendar, the form)
    quietly hidden instead of showing a broken picture or an empty frame."""
    hide = ("<style>img[src^='REPLACE'],iframe[src^='REPLACE'],img:not([src]),iframe:not([src])"
            "{display:none!important}</style>")
    return re.sub(r"</head>", hide + "</head>", html, count=1, flags=re.I) if re.search(r"</head>", html, re.I) else hide + html


async def everyone() -> list:
    """Every participant, with their Blueprint if they have one: the admin's table and the speaker's list."""
    rows = {b["_id"]: b async for b in get_db().linkedin_blueprints.find({})}
    out = []
    for p in await people():
        b = rows.get(p["id"]) or {}
        rd = b.get("read") or {}
        out.append({"id": p["id"], "name": p["name"], "practice": p["practice"], "phone": p["phone"], "has": bool(b),
                    "pdf": bool(b.get("pdf_key")), "page": bool(b.get("html_key")), "open": bool(b.get("open")),
                    "coach": b.get("coach") or "", "headline": rd.get("headline") or "", "sections": len(rd.get("sections") or []),
                    "ads": (b.get("ads") or {}).get("status") or ("none" if b else ""),
                    "updated_at": b.get("updated_at")})
    return out


# ---------------- importing the zip ----------------

def _unzip(data: bytes) -> dict:
    """{folder: {"name", "coach", "pdf": bytes, "html": bytes}} from the zip, reading only what is needed and refusing a zip that
    unpacks to far more than it says."""
    if len(data) > MAX_ZIP:
        raise AppError("too_large", "That zip is over 80 MB.", 413)
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise AppError("invalid", "That isn't a zip file.", 400)
    infos = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename and not i.filename.split("/")[-1].startswith(".")]
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_UNZIPPED:
        raise AppError("too_large", "That zip holds too much.", 413)
    out = {}
    for i in infos:
        parts = [p for p in i.filename.replace("\\", "/").split("/") if p and p not in (".", "..")]
        base = parts[-1] if parts else ""
        pm, hm = PDF_RE.search(base), HTML_RE.search(base)
        if not (pm or hm):
            continue
        folder = "/".join(parts[:-1]) or base
        row = out.setdefault(folder, {"name": (pm or hm).group(1).strip(), "coach": parts[-3] if len(parts) >= 3 else ""})
        limit = MAX_PDF if pm else MAX_HTML
        if i.file_size > limit:
            raise AppError("too_large", f"{base} is too large.", 413)
        row["pdf" if pm else "html"] = z.read(i)
    return out


async def import_preview(data: bytes, by: dict) -> dict:
    """What the zip holds, each folder with the participant it seems to be. Nothing is saved for anyone yet."""
    from app.integrations import vendors
    found = _unzip(data)
    if not found:
        raise AppError("invalid", "No Blueprints in that zip: it needs files named \"LinkedIn Client Blueprint - <name>.pdf\".", 400)
    ps = await people()
    taken = {b["_id"] async for b in get_db().linkedin_blueprints.find({}, {"_id": 1})}
    token = new_id()
    key = await vendors.storage_put("_imports", "blueprints-import.zip", data, "application/zip", count=False)
    await get_db().blueprint_imports.insert_one({"_id": token, "key": key, "by": by["_id"], "at": now()})
    rows = []
    for folder, r in sorted(found.items(), key=lambda x: x[1]["name"].lower()):
        m = match(r["name"], ps)
        rows.append({"folder": folder, "name": r["name"], "coach": r["coach"], "pdf": "pdf" in r, "page": "html" in r,
                     "match": m, "replaces": m in taken})
    return {"token": token, "rows": rows, "people": [{"id": p["id"], "name": p["name"], "phone": p["phone"]} for p in ps]}


async def import_apply(token: str, pairs: dict, by: dict) -> dict:
    """Save the folders the admin confirmed ({folder: participant id}); the others are left out."""
    from app.integrations import vendors
    db = get_db()
    imp = await db.blueprint_imports.find_one({"_id": token, "by": by["_id"]})
    if not imp:
        raise AppError("not_found", "That import has expired. Upload the zip again.", 404)
    found = _unzip(await vendors.storage_get(imp["key"]))
    ids = {p["id"] for p in await people()}
    chosen = {f: w for f, w in (pairs or {}).items() if w and f in found}
    if len(set(chosen.values())) != len(chosen):
        raise AppError("invalid", "Two folders are matched to the same participant. Choose one for each.", 400)
    if any(w not in ids for w in chosen.values()):
        raise AppError("invalid", "One of the chosen accounts isn't in the event.", 400)
    saved = []
    for folder, ws_id in chosen.items():
        r = found[folder]
        await save(ws_id, by, r.get("pdf"), r.get("html"), r["name"], r["coach"])
        saved.append(ws_id)
    await db.blueprint_imports.delete_one({"_id": token})
    try:
        await vendors.storage_delete(None, imp["key"])
    except Exception:
        log.warning("import zip not removed", exc_info=True)
    return {"saved": len(saved), "skipped": len(found) - len(saved)}
