"""One set of facts for the whole chain, and the consultant as the documents show them (output review of 16 Dec 2026).

- The consultant: their contact channels, each once; how a document refers to them (their name, or the pronoun they chose,
  never "they"); the one round of profile questions before the first document.
- The chain: a later document reads what an earlier one set, never works it out again: the diagnostic's name and scope,
  each level's name, length, fee and payment terms, who the documents are addressed to, the value estimate, the Outlook
  Paper's title, and today's quarter of the Indian financial year.
- Broken sentences: a sentence a missing value has left half built is mended or left out, never printed.
"""
import re
from datetime import date, timedelta

from app.domain.event import check

# ---------------- the consultant ----------------

PRONOUNS = {"she": ("she", "her", "her"), "he": ("he", "him", "his"), "they": ("they", "them", "their")}
PROFILE_FIELDS = (("name", "full name"), ("practice", "practice name"), ("email", "email"), ("linkedin", "LinkedIn URL"), ("city", "city"))
PROFILE_ASK = "Before your first document: please add your {0} in Settings › Profile. Every document uses them, and nothing is made up for you."
PRONOUN_ASK = "How should your documents refer to you: she, he, or they? Add it under \"Pronouns\" in Settings › Profile (your name is used until you do)."
BOTH_ASK = ("Before your first document: please add your {0} in Settings › Profile, and under \"Pronouns\" say how your documents should refer to "
            "you (she, he or they; your name is used until you do). Nothing is made up for you.")
MEETING_ASK = ("Two answers only you can give, for your first meetings: are you tied to any software vendor, and what are the largest companies "
               "you have worked with or for? Add them in Settings › Profile (\"Vendor ties\" and \"Largest companies\").")
HINT = "Add what you can, then press the button again: your document is written on the next press, whatever is still empty."
PHOTO_ASK = "Add a professional photo in \"Your photo\" in your Origin Story. Your one-page story, profile and paper use it; without one they go without a picture."


def pronoun(k: dict) -> str:
    """"she", "he" or "they" when the consultant chose one, else "" (the documents then use their name)."""
    p = str((k or {}).get("pronouns") or "").strip().lower()
    for key in PRONOUNS:
        if re.match(rf"{key}\b", p):
            return key
    return ""


def first_name(k: dict) -> str:
    return (str((k or {}).get("name") or "").split() or [""])[0]


def refer_note(k: dict) -> str:
    """How every document refers to the consultant: by name, or by the pronoun they chose. Never "they" by default."""
    name = str((k or {}).get("name") or "").strip()
    p = pronoun(k)
    if not name:
        return ""
    if p:
        s, o, poss = PRONOUNS[p]
        return (f"Where the consultant is written about in the third person, call them {name}, then {first_name(k)} or \"{s}\" ({o}, {poss}): "
                f"those are the pronouns they chose.")
    return (f"Where the consultant is written about in the third person, use their name, {name}, and then {first_name(k)}. They haven't "
            "chosen a pronoun, so never write \"he\", \"she\" or \"they\" for them: repeat the name, or recast the sentence.")


def contacts(k: dict) -> list:
    """Every channel the profile holds, each once: [(label, value)]. A phone number written in another box is still one phone."""
    out, seen = [], set()
    for label, key in (("Email", "email"), ("Phone", "phone"), ("LinkedIn", "linkedin"), ("Web", "website"), ("City", "city")):
        v = " ".join(str((k or {}).get(key) or "").split())
        if not v:
            continue
        digits = re.sub(r"\D", "", v)
        same = digits[-10:] if len(digits) >= 8 and len(digits) >= len(re.sub(r"[\s+()\-.]", "", v)) - 1 else v.lower().rstrip("/").removeprefix("https://").removeprefix("http://").removeprefix("www.")
        if same in seen:
            continue
        seen.add(same)
        if key == "website" and digits and same == digits[-10:]:
            label = "Phone"                     # a number typed in the website box is a phone, shown once
        out.append((label, v))
    return out


def contact_line(k: dict, with_city: bool = False) -> str:
    return "  ·  ".join(v for lab, v in contacts(k) if with_city or lab != "City")


def profile_gaps(k: dict) -> list:
    """The profile details a document shows that are still empty, as labels."""
    out = []
    for key, label in PROFILE_FIELDS:
        v = str((k or {}).get(key) or "").strip()
        if key == "name":
            if len(v.split()) < 2:
                out.append(label)
        elif not v:
            out.append(label)
    return out


def setup_questions(k: dict, has_photo: bool) -> list:
    """The one round of profile questions before the first document: the details, the photo, the pronoun."""
    qs = []
    gaps = profile_gaps(k)
    if gaps and not pronoun(k):
        qs.append(BOTH_ASK.format(_and(gaps)))
    elif gaps:
        qs.append(PROFILE_ASK.format(_and(gaps)))
    elif not pronoun(k):
        qs.append(PRONOUN_ASK)
    if not has_photo:
        qs.append(PHOTO_ASK)
    if not str((k or {}).get("vendor_ties") or "").strip() or not str((k or {}).get("larger_clients") or "").strip():
        qs.append(MEETING_ASK)
    return qs


def _and(xs: list) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


# ---------------- the chain ----------------

def _cur(doc) -> dict:
    from app.domain.event.engine import current
    return (current(doc) or {}) if doc else {}


def _out(docs: dict, key: str) -> dict:
    return _cur((docs or {}).get(key)).get("outputs") or {}


def diagnostic_name(k: dict, docs: dict) -> str:
    """The diagnostic's one name, set in My Diagnostic (their own name, or their framework's name plus "Diagnostic"). Before it is
    made, the same name worked out the same way from their framework, so the Meeting Brief already uses it."""
    from app.domain.event import diagnostic
    made = str((_out(docs, "diagnostic").get("product") or {}).get("name") or "").strip()
    if made and made != "Diagnostic":
        return made
    di = ((docs or {}).get("diagnostic") or {}).get("inputs") or {}
    if str(di.get("name") or "").strip() or str(di.get("framework") or "").strip():
        return diagnostic.product_name(di)
    if str((k or {}).get("framework") or "").strip():
        return diagnostic.product_name({"framework": k["framework"]})
    return ""


def diagnostic_scope(docs: dict) -> str:
    """The one description of what the diagnostic covers: the question it answers in My Diagnostic, else the next step the Meeting
    Brief promised."""
    q = str((_out(docs, "diagnostic").get("product") or {}).get("question") or "").strip()
    if q:
        return q
    return str((((docs or {}).get("meeting_brief") or {}).get("inputs") or {}).get("next_step") or "").strip()


def apply(k: dict, docs: dict) -> dict:
    """The facts every later document reads from the earlier ones, put into the profile it writes from: Level 1 carries the
    diagnostic's name; each level its length and payment terms from the Fee and Answers Sheet."""
    name = diagnostic_name(k, docs)
    levels = [dict(x) for x in (k or {}).get("levels") or []]
    if name and levels and levels[0].get("n") == 1 and levels[0].get("name") != name:
        levels[0]["own_name"], levels[0]["name"] = levels[0].get("name"), name
    rows = {r.get("n"): r for r in (_out(docs, "fee_sheet").get("sheet") or {}).get("table") or [] if isinstance(r, dict)}
    for lv in levels:
        r = rows.get(lv.get("n")) or {}
        if r.get("how_long") and not lv.get("how_long"):
            lv["how_long"] = r["how_long"]
        if r.get("terms") and not lv.get("terms"):
            lv["terms"] = r["terms"]
    k = dict(k or {})
    k["levels"] = levels
    k["diagnostic"] = name
    return k


def level_meaning(lv: dict) -> str:
    """One level said one way everywhere: a total, or a fee a month for how long."""
    from app.domain.event.fees import lakh, rupees
    fee = (lv.get("fee_paise") or 0) // 100 or rupees(lv.get("fee"))
    if not fee:
        return ""
    long = str(lv.get("how_long") or "").strip().rstrip(".")
    if lv.get("monthly"):
        long = re.sub(r"^(?:monthly|every month|a month)\s*,?\s*(?:for\s+)?", "", long, flags=re.I)
        months = months_in(long)
        return (f"{lakh(fee)} a month plus GST" + (f", for {long[0].lower() + long[1:]}" if long else "")
                + (f" ({lakh(fee * months)} in all)" if months else "") + ". It is a monthly fee, never a total.")
    return (f"{lakh(fee)} plus GST in total" + (f", for {long[0].lower() + long[1:]}" if long else "") + ". It is the whole fee, never a fee a month.")


def months_in(text) -> int:
    t = str(text or "").lower()
    m = re.search(r"(\d+)\s*months?", t)
    if m:
        return int(m.group(1))
    words = {"three": 3, "six": 6, "nine": 9, "twelve": 12, "eighteen": 18, "twenty-four": 24}
    m = re.search(r"\b(" + "|".join(words) + r")\s+months?\b", t)
    if m:
        return words[m.group(1)]
    return 12 if re.search(r"\b(a|one) year\b|\b12-month\b|\btwelve-month\b", t) else 0


def addressee(docs: dict, dream: dict | None = None) -> dict:
    """Who the documents are addressed to: the person the Meeting Brief was written for, by name, when it names them plainly; else the
    person and role the consultant gave in the Client Brief. A name marked to confirm, or a gap, is never a name. {name, role, company}."""
    plain = lambda x: re.sub(r"\s*\([^)]*\)", "", str(x or "")).strip(" ,.;")
    cb = dream or ((docs or {}).get("client_brief") or {}).get("inputs") or {}
    sm = (_out(docs, "meeting_brief").get("brief") or {}).get("summary") or {}
    raw = str(sm.get("name") or "")
    mb_name = "" if re.search(r"[\[\]?]|confirm|unknown|not known|to be named", raw, re.I) else plain(raw)
    mb_role = re.split(r"[,;]\s|\s[-–]\s", plain(sm.get("role")))[0].strip()
    if mb_name and mb_role:
        name, role = mb_name, mb_role
    else:
        name, role = plain(cb.get("person")), plain(cb.get("role")) or mb_role
    return {"name": name, "role": role, "company": str(cb.get("company") or "").strip()}


def _same_role(a, b) -> bool:
    wa, wb = set(check._norm(str(a or "")).split()), set(check._norm(str(b or "")).split())
    return bool(wa & wb - {"and", "of", "the", "head"})


def addressee_line(docs: dict) -> str:
    a = addressee(docs)
    return ", ".join(x for x in (a["name"], a["role"]) if x)


def value_figure(docs: dict) -> str:
    return str(((_out(docs, "fee_sheet").get("sheet") or {}).get("worth") or {}).get("figure") or "").strip()


def brief_value(docs: dict) -> str:
    b = _out(docs, "client_brief").get("brief") or {}
    return str((b.get("value") or {}).get("figure") or (b.get("summary") or {}).get("worth") or "").strip()


def paper_title(docs: dict) -> str:
    return str((_out(docs, "outlook").get("paper") or {}).get("title") or "").strip().rstrip(".")


def fiscal_quarter(day: date | None = None) -> str:
    """Today in the Indian financial year (April to March): "Q3 of FY2026-27 (October to December)"."""
    d = day or date.today()
    q = ((d.month - 4) % 12) // 3 + 1
    start = d.year if d.month >= 4 else d.year - 1
    span = {1: "April to June", 2: "July to September", 3: "October to December", 4: "January to March"}[q]
    return f"Q{q} of FY{start}-{str(start + 1)[2:]} ({span})"


def notes(f: dict, k: dict, docs: dict) -> str:
    """The facts this document must use exactly as the earlier ones set them, for the writer."""
    key = f["key"]
    reads = set(f.get("reads") or [])
    later = "all" in reads or bool(reads & {"client_brief", "meeting_brief", "diagnostic", "proposal", "fee_sheet"})
    out = []
    who = refer_note(k)
    if who:
        out.append(who)
    if key != "origin_story":
        out.append(f"Today is {date.today().strftime('%d %B %Y').lstrip('0')}: {fiscal_quarter()} of the Indian financial year. Q4 is January to March.")
    if not later and key not in ("outlook", "profile_pack"):
        return "\n".join(out)
    name = k.get("diagnostic") or diagnostic_name(k, docs)
    if name and key != "diagnostic":
        out.append(f"The diagnostic is called \"{name}\" everywhere: never another name for it, and never its level's old name.")
    scope = diagnostic_scope(docs)
    if scope and key not in ("diagnostic", "client_brief", "meeting_brief", "outlook", "profile_pack"):
        out.append(f"What the diagnostic covers, said one way in every document: \"{scope}\". Never a different scope for it.")
    lines = [f"Level {lv['n']}, {lv.get('name')}: {level_meaning(lv)}" + (f" Payment: {lv['terms']}." if lv.get("terms") else "")
             for lv in k.get("levels") or [] if level_meaning(lv)]
    if lines and key not in ("client_brief", "outlook"):
        out.append("Each level means exactly this, in every document (never a level with its terms left empty):\n" + "\n".join(f"- {x}" for x in lines))
    if key not in ("client_brief", "meeting_brief", "outlook", "profile_pack", "diagnostic"):
        a = addressee(docs)
        if a["role"]:
            out.append(f"Address it to {', '.join(x for x in (a['name'], a['role']) if x)}" + (f" at {a['company']}" if a["company"] else "")
                       + ": the person the Meeting Brief is for. Every page that names who it is for, who decides or who sponsors it names this person.")
    person = " ".join(check.strings((_out(docs, "client_brief").get("brief") or {}).get("person")))[:500]
    if person and key in ("negotiation", "findings", "retainer", "proposal", "engagement_plan"):
        out.append(f"Who the people at the client are comes from the Client Brief's dated facts first: \"{person}\". A source older than those never "
                   "overrides them; never ask the consultant to confirm a name the Client Brief already dates.")
    v, bv = value_figure(docs), brief_value(docs)
    if key not in ("client_brief", "outlook", "profile_pack", "diagnostic", "meeting_brief"):
        if v and bv and check._norm(v) != check._norm(bv):
            out.append(f"The value to the client is {v} a year (the Fee and Answers Sheet). The Client Brief's estimate was {bv}: wherever a value is "
                       "given, use the first, and if you mention both, say plainly why they differ (the Client Brief measured more than this work touches).")
        elif v:
            out.append(f"The value to the client is {v} a year (the Fee and Answers Sheet): one figure everywhere.")
    pt = paper_title(docs)
    if pt and key not in ("outlook",):
        out.append(f"The Industry Outlook Paper's title is exactly \"{pt}\": quote it so, or don't quote it.")
    if key in ("meeting_brief", "client_brief", "proposal", "fee_sheet", "profile_pack"):
        out.append("Lines from their own story (the 60-second story, the one-liner, their number) come from their Origin Story Kit in "
                   "<earlier_work>: use them, and never write a placeholder for anything it gives.")
    return "\n".join(out)


# ---------------- broken sentences ----------------

SENT = re.compile(r"(?<=[.!?])\s+(?=[\"“(]?[A-Z0-9₹])")
EMPTY_LABEL = re.compile(r"(?:(?<=^)|(?<=[.;!?]\s)|(?<=\n))\s*(?:[A-Z][\w'’&/ -]{0,40}|Level \d)\s*:\s*(?:[.;,]+\s*|$)")
# Only what never ends a phrase in good English: an article or "of" before a stop, "and" before a full stop, "have, and". A
# sentence may end in a preposition ("…what we can point to."), so those are never counted.
DANGLING = re.compile(r"\b(?:the|a|an|our|your|their|my|its)\s*[.,;:!?](?!\w)|\b(?:of|and|or)\s*[.;:](?!\w)|\b(?:have|has|had),\s+and\b"
                      r"|(?<!\.[a-z])(?<!\s[a-z])[.!?]\s*,|,\s*by\s+(?:At|In|On|The)\s|,\s*,|\(\s*\)")
ANAPHOR = re.compile(r"^[\"“]?(?:that|this|these|those|it|so|then|if (?:that|this|so)|once (?:that|this))\b", re.I)


def broken(s: str) -> bool:
    """A sentence a missing value left half built: "Level 3:.", "we have, and", "take on., by At the next…"."""
    s = " ".join(str(s or "").split())
    return bool(s) and bool(DANGLING.search(s) or EMPTY_LABEL.search(s))


def mend(s: str) -> tuple:
    """(the text with its broken sentences left out and its stray punctuation tidied, the sentences left out)."""
    if not isinstance(s, str) or not s.strip():
        return s, []
    if "\n" in s.strip():
        got = [mend(x) for x in s.split("\n")]
        return "\n".join(x for x, _ in got), [g for _, gs in got for g in gs]
    lead = s[:len(s) - len(s.lstrip())]
    text = " ".join(s.split())
    text = re.sub(r"(?<![.])\.\.(?!\.)", ".", text)                      # "April.." is "April."
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    keep, gone, drop_next = [], [], False
    for part in SENT.split(text):
        if drop_next and ANAPHOR.match(part):                            # "If that works…" after the sentence it pointed to was left out
            gone.append(part)
            continue
        drop_next = False
        cleaned = EMPTY_LABEL.sub(" ", part).strip() if EMPTY_LABEL.search(part) and len(EMPTY_LABEL.sub("", part).strip()) > 3 else part
        if broken(cleaned) or not cleaned.strip(" .;,"):
            gone.append(part)
            drop_next = True
            continue
        keep.append(cleaned.strip())
    return lead + " ".join(keep), gone


def mend_all(v, gone: list | None = None):
    """mend() through a whole document part; what was left out is added to `gone`."""
    gone = [] if gone is None else gone
    if isinstance(v, str):
        s, g = mend(v)
        gone += g
        return s
    if isinstance(v, list):
        out = [mend_all(x, gone) for x in v]
        return [x for x, was in zip(out, v) if not (x == "" and str(was).strip())]        # an item emptied by mending goes; one left empty on purpose stays
    if isinstance(v, dict):
        return {a: (b if a in ("source", "url", "n", "minutes", "week", "date", "by", "launch") else mend_all(b, gone)) for a, b in v.items()}
    return v


def gap_line(prefix: str, sentence: str, n: int = 150) -> str:
    """A private "before you send" item in plain words: the sentence with its gaps shown as "…", and what to add said after it.
    Never a bracket string inside quotation marks."""
    s = " ".join(str(sentence or "").split())
    wants = []
    for m in check.BRACKET.finditer(s):
        inner = m.group(0)[1:-1].strip()
        c = re.match(r"confirm:\s*(.+)", inner, re.I)
        wants.append(f"check {c.group(1).strip()}" if c else re.sub(r"^(?:add|insert|fill in)\s+", "", inner, flags=re.I).rstrip("."))
    shown = check.BRACKET.sub("…", s)
    shown = shown if len(shown) <= n else shown[:n].rsplit(" ", 1)[0] + "…"
    what = ("; ".join(dict.fromkeys(w for w in wants if w)))
    return f"{prefix}: \"{shown}\"" + (f" (to add: {what})" if what else "")


def two_weeks_after(made: str = "") -> str:
    try:
        d = date.fromisoformat(str(made)[:10]) if made else date.today()
    except ValueError:
        d = date.today()
    return (d + timedelta(days=14)).strftime("%d %B %Y").lstrip("0")
