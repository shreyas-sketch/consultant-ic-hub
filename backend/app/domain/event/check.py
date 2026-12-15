"""The document checker for event features. Not compose.check: these documents need [placeholders] and source links.

What it refuses:
- a number the participant didn't give: not in their notes, profile, levels, earlier documents or the research facts;
- a missing section, or the wrong count where the workbook fixed it (seven questions, ten questions, one row a week…);
- a never-say line from the brief;
- for feature 9, a reply that offers the same scope for less.
After one retry the engine calls `fix_numbers`, which turns each number nobody gave into [confirm: …], so the document
is still useful and the participant sees exactly what to check. A structural problem is never papered over.
"""
import re

NUM = re.compile(r"(?<![\w\[])(?:₹\s?)?\d[\d,]*(?:\.\d+)?(?:\s?(?:%|per\s?cent|lakhs?|lacs?|crores?|cr\b|k\b))?", re.I)
BRACKET = re.compile(r"\[[^\]]{1,120}\]")
DISCOUNT = re.compile(r"\b(discount|lower (?:the |my )?(?:fee|price)|reduce (?:the |my )?(?:fee|price)|cut (?:the |my )?(?:fee|price)"
                      r"|for less\b|cheaper|knock (?:off|down)|special price)", re.I)
WORD = re.compile(r"[\w'’₹-]+")


def words(s: str) -> int:
    return len(WORD.findall(s or ""))


def _digits(tok: str) -> str:
    return re.sub(r"[^\d.]", "", tok).strip(".")


def number_tokens(text: str) -> list:
    """Each number in the text outside [placeholders], as written."""
    return [m.group(0) for m in NUM.finditer(FUTURE.sub(_ahead, BRACKET.sub(" ", text or "")))]


MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
FUTURE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)? (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* (20\d\d)\b", re.I)


def _is_ahead(m) -> bool:
    """A date still to come is a plan (the plan's weeks worked out from its start), not a fact about anyone."""
    from datetime import date
    try:
        return date(int(m.group(3)), MONTHS.index(m.group(2).lower()) + 1, int(m.group(1))) >= date.today()
    except ValueError:
        return False


def _ahead(m) -> str:
    return " " if _is_ahead(m) else m.group(0)


def allowed_numbers(text: str) -> set:
    out = set()
    for m in NUM.finditer(text or ""):
        d = _digits(m.group(0))
        if d:
            out.add(d)
            out.add(d.lstrip("0") or "0")
            if "." in d:
                out.add(d.rstrip("0").rstrip("."))
    return out


def _harmless(tok: str) -> bool:
    """Small counts (Week 3, 7 questions, stage 2) and years near now are not claims."""
    d = _digits(tok)
    if not d or "." in d:
        return False
    v = int(d)
    unit = re.search(r"%|cent|lakh|lac|crore|cr|k|₹", tok, re.I)
    if unit:
        return False
    return v <= 12 or 2020 <= v <= 2040


NOT_CLAIMS = ("source", "url", "stage", "type", "minutes")     # links, labels and an agenda's timings are not figures to check


def strings(x):
    """Every string inside a section value (lists and dicts included), with a setter to change it."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in NOT_CLAIMS:
                yield from strings(v)


def text_of(outputs: dict) -> str:
    return "\n".join(strings(outputs))


def unknown_numbers(outputs: dict, allowed_text: str) -> list:
    ok = allowed_numbers(allowed_text)
    bad = []
    for tok in number_tokens(text_of(outputs)):
        d = _digits(tok)
        if d and d not in ok and (d.lstrip("0") or "0") not in ok and not _harmless(tok):
            bad.append(tok.strip())
    return list(dict.fromkeys(bad))


def fix_numbers(outputs, allowed_text: str):
    """Every number nobody gave becomes [confirm: X]. Returns the changed outputs and the list of what was wrapped."""
    bad = set(unknown_numbers(outputs, allowed_text))
    if not bad:
        return outputs, []

    def fix(s: str) -> str:
        parts, last = [], 0
        for m in NUM.finditer(s):
            if any(m.start() >= b.start() and m.end() <= b.end() for b in BRACKET.finditer(s)):
                continue
            if any(m.start() >= b.start() and m.end() <= b.end() and _is_ahead(b) for b in FUTURE.finditer(s)):
                continue
            if m.group(0).strip() in bad:
                parts.append(s[last:m.start()] + f"[confirm: {m.group(0).strip()}]")
                last = m.end()
        return "".join(parts) + s[last:]

    def walk(x):
        if isinstance(x, str):
            return fix(x)
        if isinstance(x, list):
            return [walk(v) for v in x]
        if isinstance(x, dict):
            return {k: (v if k in NOT_CLAIMS else walk(v)) for k, v in x.items()}
        return x
    return walk(outputs), sorted(bad)


def placeholders(outputs) -> list:
    """The [square-bracket] gaps the participant should fill, in order, once each."""
    return list(dict.fromkeys(m.group(0) for m in BRACKET.finditer(text_of(outputs)) if m.group(0).lower() != "[pause]"))


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w\s₹]", " ", (s or "").lower()).split())


def contains(hay: str, needle: str) -> bool:
    n = _norm(needle)
    return bool(n) and n in _norm(hay)


def _count_ok(n: int, want) -> bool:
    if want is None:
        return True
    lo, hi = (want, want) if isinstance(want, int) else want
    return lo <= n <= hi


def problems(f: dict, outputs: dict, inputs: dict, allowed_text: str, never_say=(), left_out=()) -> list:
    """Plain problems with a draft; empty means it can be shown. left_out: sections that were written but left out on purpose
    (an unsourced number, a gap): they are listed for the consultant, so they don't stop the document."""
    out = []
    for o in f["outputs"]:
        got = outputs.get(o["key"]) or {}
        for s in o["sections"]:
            if s.get("code"):
                continue
            v = got.get(s["key"])
            optional = isinstance(s.get("count"), list) and s["count"][0] == 0 or (s.get("words") and s["words"][0] == 0)
            if v in (None, "", [], {}) and not optional and not s.get("optional") and (o["key"], s["key"]) not in left_out:
                out.append(f"The section \"{s['title'] or s['key']}\" in the {o['title'].lower()} is missing.")
                continue
            if isinstance(v, list) and s.get("count") is not None and not _count_ok(len(v), s["count"]):
                out.append(f"\"{s['title'] or s['key']}\" should have {s['count'] if isinstance(s['count'], int) else '-'.join(map(str, s['count']))} items, not {len(v)}.")
            if s.get("words") and s["words"][1]:
                n = words("\n".join(strings(v)))
                if n > s["words"][1] * 1.15:
                    out.append(f"\"{s['title'] or s['key']}\" is {n} words; keep it under {s['words'][1]}.")
                elif s["kind"] in ("para",) and n < s["words"][0] * 0.75:
                    out.append(f"\"{s['title'] or s['key']}\" is {n} words; it should be at least {s['words'][0]}.")
    bad = unknown_numbers(outputs, allowed_text)
    if bad:
        out.append("These numbers weren't given by the participant: " + ", ".join(bad[:6])
                   + ". Use only numbers from their notes, profile or the facts; otherwise write a [placeholder] in square brackets.")
    text = text_of(outputs)
    said = [s for s in never_say or () if s and contains(text, " ".join(s.split()[:8]))]
    if said:
        out.append(f"It uses a line the participant never says: \"{said[0][:80]}\".")
    for m in f.get("musts") or []:
        out += _must(m, f, outputs, inputs)
    return out


NEGATED = re.compile(r"\b(not|never|no|without|instead of|rather than|won't|don't|can't|cannot)\b(?:\s+\S+){0,2}\s*$", re.I)


def offers_discount(text: str) -> bool:
    """A reply that gives the same scope for less. "Not a lower price" and "instead of a discount" are the opposite."""
    for m in DISCOUNT.finditer(text or ""):
        if not NEGATED.search(text[max(0, m.start() - 40):m.start()]):
            return True
    return False


def _must(m, f, outputs, inputs) -> list:
    if m == "seven_questions":
        n = len([q for q in inputs.get("questions") or [] if str(q).strip()])
        got = len(((outputs.get("brief") or {}).get("questions")) or [])
        return [] if got == n else [f"Use exactly the {n} questions entered (got {got})."]
    if m == "ten_questions":
        n = len([q for q in inputs.get("questions") or [] if str((q or {}).get("q") if isinstance(q, dict) else q).strip()])
        got = len(((outputs.get("diagnostic") or {}).get("questions")) or [])
        return [] if got == n else [f"Use exactly the {n} questions entered (got {got})."]
    if m == "weeks_match":
        from app.domain.event.engagement import week_inputs
        n = (outputs.get("plan") or {}).get("n_weeks") or len(week_inputs(inputs))      # the diagnostic's weeks, when the kit is for it
        got = len(((outputs.get("plan") or {}).get("weeks")) or [])
        return [] if got == n else [f"The week-by-week table must have one row for each of the {n} weeks entered (got {got})."]
    if m == "findings_count":
        n = len([x for x in inputs.get("findings") or [] if (x or {}).get("what")])
        got = len(((outputs.get("deck") or {}).get("findings")) or [])
        return [] if got == n else [f"Write one slide for each of the {n} findings entered (got {got})."]
    if m == "headline_same":
        h = (inputs.get("headline") or "").strip()
        script = " ".join(strings((outputs.get("script") or {}).get("script")))
        return [] if not h or contains(script, h) else [f"The host's script must use the headline word for word: \"{h}\"."]
    if m == "story_words":      # soft: a draft outside 60-90 words gets one more try, never a failure
        stories = [(a or {}).get("story", "") for a in ((outputs.get("sheet") or {}).get("answers") or []) if isinstance(a, dict)]
        off = [words(s) for s in stories if s and not 54 <= words(s) <= 104]
        return [] if not off else [f"Each story answer should be 60 to 90 words (some are {', '.join(map(str, off))})."]
    if m == "no_discount":
        asks = (outputs.get("sheet") or {}).get("asks") or []
        bad = [p.get("b", "") for p in asks if isinstance(p, dict) and offers_discount(p.get("b", ""))]
        return [] if not bad else ["A reply offers a lower fee. Every reply must change scope, terms or timing, never the price of the full scope."]
    return []
