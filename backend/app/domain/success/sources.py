"""What the Office knows about a client: the notes, meeting write-ups, questionnaire
answers and documents on a project, each with an id so every claim can point to
where it came from. Nothing here is invented: if it isn't in a source, it isn't known.
"""
import re

from app.core.util import aware, fmt_date


async def project_sources(ctx, pid) -> list:
    out = []
    for n in await ctx.data.notes.find({"project_id": pid}, sort=[("created_at", 1)]):
        kind = "meeting" if n.get("kind") in ("meeting", "call") else "enquiry" if n.get("kind") == "enquiry" else "note"
        label = {"meeting": "Meeting notes", "enquiry": "Their enquiry", "note": "Note"}[kind]
        out.append({"kind": "note", "id": n["_id"], "label": f"{label}, {fmt_date(n['created_at'])}", "date": aware(n["created_at"]),
                    "text": n.get("text") or ""})
    for m in await ctx.data.meeting_notes.find({"project_id": pid}, sort=[("created_at", 1)]):
        out.append({"kind": "meeting", "id": m["_id"], "label": f"Call write-up, {fmt_date(m['created_at'])}", "date": aware(m["created_at"]),
                    "text": m.get("summary") or ""})
    for f in await ctx.data.client_files.find({"project_id": pid, "answers": {"$exists": True, "$ne": {}}}):
        labels = {}
        for pg in f.get("pages", []):
            for b in pg.get("blocks", []):
                for q in b.get("questions", []) or []:
                    labels[q["id"]] = q.get("label", "")
        lines = [f"{labels.get(k, k)}: {v}" for k, v in (f.get("answers") or {}).items() if isinstance(v, (str, int, float)) and str(v).strip()]
        if lines:
            out.append({"kind": "questionnaire", "id": f["_id"], "label": f"Answers in “{f.get('title', 'questionnaire')}”",
                        "date": aware(f.get("updated_at") or f["created_at"]), "text": "\n".join(lines)})
    for u in await ctx.data.uploads.find({"project_id": pid}):
        out.append({"kind": "document", "id": u["_id"], "label": f"Document: {u.get('name', 'file')}", "date": aware(u["created_at"]),
                    "text": ""})
    return out


async def source_exists(ctx, pid, kind, sid) -> bool:
    coll = {"note": "notes", "meeting": "meeting_notes", "questionnaire": "client_files", "document": "uploads"}.get(kind)
    if not coll or not sid:
        return False
    return bool(await getattr(ctx.data, coll).find_one({"_id": sid, "project_id": pid}))


def sentences(text):
    for line in re.split(r"(?<=[.!?])\s+|\n+", text or ""):
        line = line.strip(" -•\t")
        if len(line) > 8:
            yield line


MONEY_RX = re.compile(r"₹?\s?(\d+(?:\.\d+)?)\s?(crore|cr|lakh|lac|l)\b", re.I)


def money_paise(num: str, unit: str) -> int:
    v = float(num)
    u = unit.lower()
    v *= 1_00_00_000 if u in ("crore", "cr") else 1_00_000
    return int(round(v * 100))


def first_match(sources, rx, kinds=None):
    """(match, sentence, source) for the first sentence in the sources that matches."""
    if isinstance(rx, str):
        rx = re.compile(rx, re.I)
    for s in sources:
        if kinds and s["kind"] not in kinds:
            continue
        for sent in sentences(s["text"]):
            m = rx.search(sent)
            if m:
                return m, sent, s
    return None, None, None


def cite(source) -> dict:
    return {"kind": source["kind"], "id": source["id"], "label": source["label"]} if source else None
