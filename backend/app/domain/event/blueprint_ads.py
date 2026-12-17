"""The LinkedIn Ads view of a Blueprint: its ads plan (stages, audiences, the month-by-month budget, the set-up steps and the six
ads), taken out of the Blueprint's own pages so the hub can draw it.

The AI only sorts the pages' text into fields. Every field is then checked against those pages: text that isn't there is dropped,
and a budget figure that isn't there drops its row. Nothing is ever added to what the Blueprint says.

A Blueprint is queued for this when its PDF is added or replaced (status "queued"); the worker's `blueprint_ads` job builds it.
"""
import logging
import re

from app.core.util import now
from app.db import get_db

log = logging.getLogger("app.event.blueprint_ads")

ADS_LABELS = ("LINKEDIN ADS", "BUDGET", "STEP BY STEP", "THE ADS")

_STR = {"type": "string"}
SCHEMA = {
    "type": "object",
    "properties": {
        "intro": _STR,
        "rules": {"type": "array", "items": {"type": "object", "properties": {"title": _STR, "text": _STR}, "required": ["title", "text"], "additionalProperties": False}},
        "audiences": {"type": "array", "items": {"type": "object", "properties": {"key": _STR, "name": _STR, "targeting": _STR, "used_for": _STR},
                                                 "required": ["key", "name", "targeting", "used_for"], "additionalProperties": False}},
        "exclusions": _STR,
        "stages": {"type": "array", "items": {"type": "object", "properties": {"name": _STR, "ads": _STR, "audiences": _STR, "success": _STR},
                                              "required": ["name", "ads", "audiences", "success"], "additionalProperties": False}},
        "budget": {"type": "object", "properties": {
            "total": _STR, "summary": _STR, "total_line": _STR, "how_estimated": _STR, "stop_rule": _STR,
            "rows": {"type": "array", "items": {"type": "object", "properties": {
                "months": _STR, "per_month": _STR, "campaigns": _STR, "expected": _STR, "gate": _STR},
                "required": ["months", "per_month", "campaigns", "expected", "gate"], "additionalProperties": False}}},
            "required": ["total", "summary", "total_line", "how_estimated", "stop_rule", "rows"], "additionalProperties": False},
        "setup": {"type": "array", "items": {"type": "object", "properties": {"title": _STR, "steps": {"type": "array", "items": _STR}},
                                             "required": ["title", "steps"], "additionalProperties": False}},
        "ads": {"type": "array", "items": {"type": "object", "properties": {
            "n": {"type": "integer"}, "kind": _STR, "label": _STR, "name": _STR, "headline": _STR, "text": _STR,
            "card_title": _STR, "cta": _STR, "visual": _STR, "why": _STR},
            "required": ["n", "kind", "label", "name", "headline", "text", "card_title", "cta", "visual", "why"], "additionalProperties": False}},
    },
    "required": ["intro", "rules", "audiences", "exclusions", "stages", "budget", "setup", "ads"],
    "additionalProperties": False,
}

SYSTEM = """You sort the LinkedIn Ads pages of a consultant's LinkedIn Client Blueprint into fields, for a screen that draws them.
Copy the words exactly as they are on the pages. Never summarise, reword, shorten, add or work anything out. A field the pages
don't have is "". Leave out the page footers (the Blueprint's name line, "Confidential", page numbers) and the chart's axis labels.

- intro: the paragraph under "How your ads will work". rules: each RULE (its title, then its text).
- audiences: each row of "The audiences" (key is the letter, name what follows it, targeting the "Targeting in Campaign Manager"
  cell, used_for the "Used for" cell). exclusions: the paragraph under the table (switch off, exclude).
- stages: each row of "The three stages" (name like "1 · Be known", ads, audiences, success = "Success looks like").
- budget: total = the total amount as written in the table's Total row (e.g. "₹10,80,000"); summary = the paragraph under the
  heading; rows = each row of the month table (months like "1–3", per_month as written like "₹30,000", campaigns, expected =
  "Expected per month", gate = "Gate to move on"); total_line = the sentence(s) beside the total (with GST, pays for itself);
  how_estimated = the "How we estimated it" paragraph; stop_rule = the "Stop rule" paragraph.
- setup: each group of numbered steps under "Setting up your first campaign" (title like "One-time setup (month 3)"), steps in order.
- ads: each AD (n from "AD n"). kind = the words after "AD n ·" (e.g. "THOUGHT LEADER AD · YOUR FIRST POST" -> kind
  "Thought Leader Ad", label "Your first post"). name and headline: the person and the line under their name on the mock post.
  text: the full post text: use the "Full copy" page when it has that ad's post text or intro, otherwise the text on the mock
  (without "… see more"). For a video ad, text is the post line and visual is the quoted line on the video. card_title: the bold
  title under the post (a document's, an event's or a link's headline). cta: its button word (Download, Register, Learn more).
  visual: the words drawn on the ad's image, document cover or video, if any. why: the text after "Why it works:"."""


def _norm(s: str) -> str:
    s = (s or "").lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("… see more", "").replace("...", "")
    return re.sub(r"[^a-z0-9₹%]", "", s)


def _found(s: str, corpus: str) -> bool:
    """Whether the text is on the pages: every sentence of it (any spacing or line breaks; a sentence the pages split across a
    column still has to be there piece by piece)."""
    parts = [p for p in re.split(r"(?<=[.!?:;])\s+|\n+|\s+·\s+|\s+→\s+", s or "") if len(_norm(p)) >= 4]
    if not parts:
        return not _norm(s) or _norm(s) in corpus
    return all(_norm(p) in corpus or all(_norm(w) in corpus for w in re.split(r"[,()]\s*", p) if len(_norm(w)) >= 4) for p in parts)


def _clean_ad_text(s: str) -> str:
    return re.sub(r"\s*…\s*see more\s*$", "", (s or "").strip())


def check(got: dict, pages_text: str) -> tuple:
    """(what was kept, how many fields were dropped). A field not found on the pages is emptied; an ad or budget row missing
    its core is left out."""
    corpus = _norm(pages_text)
    dropped = 0

    def keep(s):
        nonlocal dropped
        s = (s or "").strip()
        if s and not _found(s, corpus):
            dropped += 1
            return ""
        return s

    out = {"intro": keep(got.get("intro")), "exclusions": keep(got.get("exclusions"))}
    out["rules"] = [r for r in ({"title": keep(x.get("title")), "text": keep(x.get("text"))} for x in got.get("rules") or []) if r["title"] and r["text"]][:4]
    out["audiences"] = [a for a in ({k: keep(x.get(k)) for k in ("key", "name", "targeting", "used_for")} for x in got.get("audiences") or [])
                        if a["name"] and a["targeting"]][:8]
    out["stages"] = [s for s in ({k: keep(x.get(k)) for k in ("name", "ads", "audiences", "success")} for x in got.get("stages") or []) if s["name"]][:5]
    b = got.get("budget") or {}
    rows = []
    for r in b.get("rows") or []:
        row = {k: keep(r.get(k)) for k in ("months", "per_month", "campaigns", "expected", "gate")}
        amount = _rupees(row["per_month"])
        months = _months(row["months"])
        if row["months"] and row["per_month"] and amount is not None and months:
            rows.append({**row, "amount": amount, "from": months[0], "to": months[1]})
        else:
            dropped += 1
    rows.sort(key=lambda r: r["from"])
    total = keep(b.get("total"))
    out["budget"] = {"total": total, "summary": keep(b.get("summary")), "total_line": keep(b.get("total_line")),
                     "how_estimated": keep(b.get("how_estimated")), "stop_rule": keep(b.get("stop_rule")), "rows": rows,
                     "sum": sum(r["amount"] * (r["to"] - r["from"] + 1) for r in rows)}
    if total and _rupees(total) is not None and rows and _rupees(total) != out["budget"]["sum"]:
        out["budget"]["rows"] = []                    # the months don't add up to the total as read: show the text, not a chart
        dropped += 1
    out["setup"] = [g for g in ({"title": keep(x.get("title")), "steps": [s for s in (keep(y) for y in x.get("steps") or []) if s]}
                                for x in got.get("setup") or []) if g["title"] and g["steps"]][:5]
    ads = []
    for a in got.get("ads") or []:
        ad = {k: keep(_clean_ad_text(a.get(k)) if k == "text" else a.get(k)) for k in ("kind", "label", "name", "headline", "text", "card_title", "cta", "visual", "why")}
        ad["n"] = int(a.get("n") or 0)
        if ad["n"] and ad["kind"] and (ad["text"] or ad["card_title"] or ad["visual"]):
            ads.append(ad)
        else:
            dropped += 1
    out["ads"] = sorted(ads, key=lambda x: x["n"])[:8]
    return out, dropped


def _rupees(s: str):
    """₹30,000 -> 30000; ₹0 -> 0; "₹1.2 lakh" -> 120000. None when it isn't a plain amount."""
    s = (s or "").replace(" ", "")
    m = re.match(r"^\+?₹([\d,]+(?:\.\d+)?)(lakh|l|k)?", s, re.I)
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    return round(n * (100_000 if unit in ("lakh", "l") else 1_000 if unit == "k" else 1))


def _months(s: str):
    m = re.match(r"^\s*(\d{1,2})\s*(?:[–\-—to]+\s*(\d{1,2}))?\s*$", s or "")
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2) or m.group(1))
    return (a, b) if 1 <= a <= b <= 36 else None


def pages_for(read: dict, all_pages: list) -> str:
    """The text of the ads pages: from "LinkedIn Ads" up to the page before the next section that isn't about ads."""
    secs = read.get("sections") or []
    start = next((s["page"] for s in secs if s["label"].upper() == "LINKEDIN ADS"), None)
    if not start:
        return ""
    end = len(all_pages)
    for s in secs:
        if s["page"] > start and s["label"].upper() not in ADS_LABELS:
            end = s["page"] - 1
            break
    return "\n\n".join(all_pages[start - 1:end])


def _page_texts(data: bytes) -> list:
    import io
    import pypdf
    return [p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(data)).pages]


async def build(ws_id: str) -> bool:
    """Build (or rebuild) one Blueprint's ads view. True when there is one to show."""
    from app.domain.event import blueprint
    from app.integrations import llm
    db = get_db()
    b = await db.linkedin_blueprints.find_one({"_id": ws_id})
    if not b or not b.get("pdf_key"):
        return False
    try:
        texts = _page_texts(await blueprint.file(ws_id, "pdf"))
    except Exception:
        log.warning("blueprint PDF unreadable for the ads view", exc_info=True)
        texts = []
    text = pages_for(b.get("read") or {}, texts) if texts else ""
    if not text.strip():
        await db.linkedin_blueprints.update_one({"_id": ws_id}, {"$set": {"ads": {"status": "none", "at": now()}}})
        return False
    got, _res = await llm.complete_json("large", SYSTEM, "The pages:\n\n" + text[:40_000], fake={}, strict=True, schema=SCHEMA,
                                        max_tokens=9000, effort="low", timeout=180)
    if not got:
        await db.linkedin_blueprints.update_one({"_id": ws_id}, {"$set": {"ads": {"status": "failed", "at": now()}}})
        return False
    view, dropped = check(got, text)
    useful = bool(view["ads"] or view["budget"]["rows"] or view["stages"])
    await db.linkedin_blueprints.update_one({"_id": ws_id}, {"$set": {"ads": {
        "status": "ready" if useful else "none", "at": now(), "dropped": dropped, "view": view if useful else None}}})
    if dropped:
        log.info("blueprint ads view: fields not found on the pages were left out", extra={"fields": {"ws": ws_id, "dropped": dropped}})
    return useful


async def run_queued(limit: int = 4) -> int:
    """The worker's job: build the queued ones, a few at a time."""
    db = get_db()
    n = 0
    for b in await db.linkedin_blueprints.find({"ads.status": "queued"}, {"_id": 1}).to_list(limit):
        r = await db.linkedin_blueprints.update_one({"_id": b["_id"], "ads.status": "queued"}, {"$set": {"ads.status": "building", "ads.started": now()}})
        if not r.modified_count:
            continue
        try:
            await build(b["_id"])
            n += 1
        except Exception:
            log.exception("blueprint ads view failed")
            await db.linkedin_blueprints.update_one({"_id": b["_id"]}, {"$set": {"ads": {"status": "failed", "at": now()}}})
    # a build a restart cut off goes back in the queue
    from datetime import timedelta
    await db.linkedin_blueprints.update_many({"ads.status": "building", "ads.started": {"$lt": now() - timedelta(minutes=10)}},
                                             {"$set": {"ads.status": "queued"}})
    return n
