"""The Industry Outlook Paper (feature 12): what is particular to it (instructions of 15 Dec 2026).

Two files: the paper (client-facing) and its private kit. A cited line keeps its source only when the source is real, and a figure in it
only when that source states it; a chart is drawn from such figures alone. Any doubt about a source goes in the kit, never in the
paper. A real example is asked for once; with none, a public example with its source is used.
"""
import re
from datetime import date

from app.domain.event import check
from app.domain.event.chain import gap_line
from app.domain.event.proposal import _clean

TITLE = "PAPER_TITLE"
WEAK = re.compile(r"(^|\.)(medium|substack|blogspot|wordpress|quora|reddit|wikipedia|scribd|slideshare|linkedin|facebook|youtube)\.(com|org)$", re.I)
PRIMARY = re.compile(r"(\.gov\.in|\.nic\.in|\.gov|rbi\.org\.in|sebi\.gov|niti\.gov|nasscom|cii\.in|ficci|imf\.org|worldbank|oecd\.org|weforum|mckinsey|bcg\.com|"
                     r"gartner|deloitte|ey\.com|pwc|kpmg|grantthornton|bseindia|nseindia|ibef\.org|siam\.in|acma\.in)", re.I)
DOUBT = re.compile(r"secondary source|claim modest|unverified|could not (be )?(verif|find|confirm)|i (have )?(not|could not) (been able|verif|find)|"
                   r"treat (this|these) with caution|limited data|no reliable|hard to verify", re.I)
MESSAGES = ["Email to a former boss", "Email to a peer", "Email to a past client", "Follow-up after 7 days", "LinkedIn message", "Pitch to an event organiser"]
POSTS = ["Trend 1", "Trend 2", "Trend 3", "The weak signal", "The two scenarios", "The readiness check"]
SCHEDULE = ["Week 1, Tuesday", "Week 1, Friday", "Week 2, Tuesday", "Week 2, Friday", "Week 3, Tuesday", "Week 3, Friday"]
WHO = [("Former bosses and colleagues", "Personal email", "Week 1"), ("Clients and vendors you've worked with", "Personal email", "Week 1"),
       ("LinkedIn connections", "A post, plus messages", "Weeks 1 to 4"), ("Event organisers", "With your speaking pitch", "Weeks 1 to 3")]
FRESH = ("Update the paper every six months: refresh the numbers, check the signs to watch, and send the new edition to everyone who replied "
         "last time.")
EXAMPLE_ASK = ("Have you seen any of these happen yourself: your three trends, or the weak signal? Describe one example of each in two lines under "
               "\"Examples I have seen\", without the company name if it's confidential. If you have none, press the button again and the paper uses "
               "public examples with their sources.")
SAME_ASK = "Trends {0} and {1} make the same point. Merge them, and add a third that is a different force: technology, buyers or regulation, money or people."


def horizon(inputs: dict, made: str = "") -> tuple:
    """(first year, last year): "the next three years" from 2026 is 2027 to 2029."""
    y = int(str(made or date.today().isoformat())[:4])
    words = {"two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}
    h = str(inputs.get("horizon") or "").lower()
    yrs = [int(x) for x in re.findall(r"\b20\d\d\b", h)]
    if yrs:
        return (min(yrs) if len(yrs) > 1 else y + 1, max(yrs))
    m = re.search(r"\b(\d{1,2})\b", h)
    n = int(m.group(1)) if m else next((v for w, v in words.items() if w in h), 3)
    return (y + 1, y + max(1, min(n, 15)))


def questions(inputs: dict) -> list:
    from app.domain.event.meeting import same_question
    qs = []
    ts = [str(x) for x in inputs.get("trends") or []]
    for i in range(len(ts)):
        for j in range(i + 1, len(ts)):
            if not qs and ts[i].strip() and ts[j].strip() and same_question(ts[i], ts[j]) and same_question(ts[j], ts[i]):
                qs.append(SAME_ASK.format(i + 1, j + 1))
    if not [x for x in inputs.get("examples") or [] if str(x or "").strip()]:
        qs.append(EXAMPLE_ASK)
    return qs


def prompt(inputs: dict, k: dict) -> str:
    trends = [t for t in inputs.get("trends") or [] if str(t).strip()]
    return (f"Industry: {inputs.get('industry') or k.get('niche')}. Today is {date.today().isoformat()}. Find the evidence for a short outlook paper by a senior "
            "advisor:\n" + "\n".join(f"- trend {i + 1}: {t}" for i, t in enumerate(trends)) + f"\n- signal: {inputs.get('signal') or ''}\n"
            "For each trend find what is happening globally, then in India: at least two sources each, at least one of them primary, and about this "
            "industry wherever possible (a figure from another industry says which industry in its text). Primary means the original "
            "survey or report from its publisher; government and regulator pages (RBI, SEBI, MoSPI, the Ministry of MSME, NITI Aayog, PIB); industry bodies "
            "(NASSCOM, CII, FICCI); company annual reports; global bodies and research firms (IMF, World Bank, OECD, WEF, McKinsey, BCG, Gartner, Deloitte, EY, "
            "PwC, KPMG, Grant Thornton). If a news article quotes a survey, find and give the survey's own page. No blogs, no content sites. Published in the last "
            "24 months, unless the point is historical. Prefer facts with figures, and sets of figures that can be compared in one chart (several countries, "
            "years or segments from one source).\nFor the signal, and for each trend, also find one real public example (a named company doing it).\n"
            "Answer with JSON only: {\"found\": true, \"facts\": [{\"text\": one short factual sentence with its figures exactly as the page states them, \"url\": "
            "the exact page, \"about\": \"trend 1 global\" | \"trend 1 india\" | \"trend 2 global\" | ... | \"trend 3 india\" | \"signal\" | \"example\", "
            "\"date\": YYYY-MM-DD, YYYY-MM or YYYY, \"publisher\", \"title\"}]}. Up to 24 facts. Never work out a number a page doesn't state. Only facts from pages "
            "you actually found. Never guess.")


def writer_notes(inputs: dict, k: dict) -> str:
    ind = str(inputs.get("industry") or k.get("niche") or "").strip()
    return ((f"The paper is about the industry the consultant wrote: \"{ind}\". Never narrow it to one company's or one client's industry. " if ind else "")
            + "Prefer sources from this industry. Where a figure comes from another industry (grocery, say), say so in the sentence "
              "(\"In US grocery, …\"), never as if it were this industry's.")


NOT_USED = re.compile(r"\b(not used|wasn't used|was not used|left out|dropped|excluded|omitted|didn't use|did not use|not included|set aside)\b", re.I)


TIME = re.compile(r"\b\d{1,3}[- ](?:minutes?|mins?|hours?|days?|weeks?|months?)\b", re.I)


def _figures(text) -> set:
    """The figures a message cites, without its own asks ("20 minutes", "7 days")."""
    return _digits(TIME.sub(" ", str(text or "")))


def _digits(text) -> set:
    return {re.sub(r"[^\d.]", "", x).strip(".") for x in re.findall(r"\d[\d,]*(?:\.\d+)?", str(text or ""))} - {""}


def _small(d: str) -> bool:
    return bool(re.fullmatch(r"20[2-4]\d", d))       # a year near now


def states(text, fact: dict) -> bool:
    """Every figure in the line is in the fact it cites."""
    known = _digits((fact or {}).get("text")) | _digits((fact or {}).get("date"))
    return all(d in known or _small(d) for d in _digits(text))


def fake(kind: str, inputs: dict, short: str, facts: list):
    say = " ".join(short.split()[:14])
    f1 = next((x for x in facts if x.get("url")), None)
    cite = [{"text": f1["text"], "source": f1["id"]}] if f1 else []
    if kind == "numcite":
        return [{"figure": "42%", "label": say, "source": f1["id"]}] if f1 else []
    if kind == "trend3":
        return [{"title": t, "globally": cite, "india": cite, "means": say, "example": say, "watch": say,
                 "exhibit": {"type": "bars", "label": "Share of suppliers", "unit": "%", "items": [{"label": "2024", "value": "31", "source": f1["id"]}, {"label": "2026", "value": "42", "source": f1["id"]}] if f1 else []}}
                for t in inputs.get("trends") or [] if str(t).strip()]
    if kind == "signal1":
        return {"title": str(inputs.get("signal") or ""), "what": say, "why": say, "example": say, "source": "", "confirm": [say, say]}
    if kind == "scen2":
        return {"uncertainty": "Do plants decide for themselves?", "items": [{"name": str(s).split(":")[0], "looks": str(s), "must": say, "signs": [say, say]}
                                                                          for s in inputs.get("scenarios") or [] if str(s).strip()], "both": [say, say]}
    if kind == "ready":
        return {"questions": [f"Do we {w} limits for our plant heads?" for w in "write agree share review use test keep update".split()],
                "bands": [{"name": n, "means": say, "first": say} for n in ("Starting", "Getting there", "Ready")]}
    if kind == "agenda3":
        return {"d90": [say, say], "m6": [say, say], "m12": [say]}
    if kind == "posts6":
        return [{"about": p, "hook": say, "lines": [say] * 3, "question": "What do you see?"} for p in POSTS]
    if kind == "talk20":
        return {"title": say, "opening": say, "outline": [{"minutes": m, "what": say} for m in ("3", "5", "8", "4")], "headlines": [say] * 8}
    return ""


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict, facts: list) -> dict:
    pp, kt = outputs.setdefault("paper", {}), outputs.setdefault("kit", {})
    by = {x["id"]: x for x in facts if x.get("url")}
    notes, gone = [], []
    for b in (pp.get("ready") or {}).get("bands") or [] if isinstance(pp.get("ready"), dict) else []:
        if isinstance(b, dict):                          # the scores are worked out below: a range the writer put in the name goes
            b["name"] = re.split(r"\s*[(:]|\s+\[|\s+\d", str(b.get("name") or ""))[0].strip()
    pp.update({key: _clean(v, gone) for key, v in pp.items()})

    def cited(rows, where):
        """A cited line stays with a real source that states its figures; without one it stays only as the author's own view."""
        out = []
        for x in rows or []:
            if not isinstance(x, dict) or not str(x.get("text") or "").strip():
                continue
            f = by.get(x.get("source"))
            if f and states(x["text"], f):
                out.append({"text": x["text"], "source": x["source"], "url": f["url"]})
            elif not (_digits(x["text"]) - {d for d in _digits(x["text"]) if _small(d)}) and not f:
                out.append({"text": x["text"]})
            else:
                notes.append(f"{where}: left out a line whose figure isn't on the page it cites: \"{x['text'][:120]}\"")
        return out

    nums = []
    for x in pp.get("numbers") or []:
        f = by.get((x or {}).get("source")) if isinstance(x, dict) else None
        if f and str(x.get("figure") or "").strip() and states(x["figure"], f):
            nums.append({**x, "figure": re.sub(r"(?<=\d)\s*per ?cent\b", "%", str(x["figure"]), flags=re.I), "url": f["url"]})
    pp["numbers"] = nums[:3]
    own = [str(t).strip() for t in inputs.get("trends") or [] if str(t).strip()]
    trends = [x for x in pp.get("trends") or [] if isinstance(x, dict)][:len(own) or 3]
    for i, x in enumerate(trends):
        x["title"] = x.get("title") or (own[i] if i < len(own) else "")
        x["globally"], x["india"] = cited(x.get("globally"), f"Trend {i + 1}"), cited(x.get("india"), f"Trend {i + 1}")
        ex = x.get("exhibit") if isinstance(x.get("exhibit"), dict) else {}
        items = [{**it, "url": by[it["source"]]["url"]} for it in ex.get("items") or []
                 if isinstance(it, dict) and it.get("source") in by and _digits(it.get("value")) and states(it["value"], by[it["source"]])]
        if items and all(re.fullmatch(r"20\d\d", str(it.get("value") or "").strip()) for it in items):
            items = []                                  # years are dates, not amounts: never bars
        if any(re.match(r"[-−–]\s*\d", str(it.get("value") or "").strip()) for it in items):
            items = []                                  # a fall would be drawn as a rise
        ex["items"] = [{"label": it["label"], "value": float(sorted(_digits(it["value"]), key=len)[-1]), "source": it["source"], "url": it["url"], "highlight": False}
                       for it in items[:7] if it.get("label")]
        if ex["items"]:
            ex["items"][-1 if ex.get("type") != "ranked" else 0]["highlight"] = True
        if ex.get("type") not in ("bars", "ranked"):
            ex["type"] = "bars"                        # parts from different pages never add up to a whole
        x["exhibit"] = ex
        src = {c["source"] for c in x["globally"] + x["india"] if c.get("source")}
        hosts = {by[s]["url"] for s in src}
        if len(hosts) < 2:
            notes.append(f"Trend {i + 1} rests on {len(hosts) or 'no'} source{'s' if len(hosts) != 1 else ''}; two are better. Search again before you send it to a CFO.")
        elif not any(PRIMARY.search(u) for u in hosts):
            notes.append(f"Trend {i + 1} has no primary source: look for the original report behind it.")
    pp["trends"] = trends
    sg = pp.get("signal") if isinstance(pp.get("signal"), dict) else {}
    if sg.get("source") in by:
        sg["url"] = by[sg["source"]]["url"]
    elif sg:
        sg["source"] = ""
    pp["signal"] = sg
    sc = pp.get("scenarios") if isinstance(pp.get("scenarios"), dict) else {}
    sc["items"] = [x for x in sc.get("items") or [] if isinstance(x, dict) and x.get("name")][:2]
    pp["scenarios"] = sc
    rd = pp.get("ready") if isinstance(pp.get("ready"), dict) else {}
    rd["questions"] = [q for q in rd.get("questions") or [] if str(q).strip()][:10]
    n, bands = 2 * len(rd["questions"]), [x for x in rd.get("bands") or [] if isinstance(x, dict)][:3]
    edges = [0, n // 3 + 1, 2 * n // 3 + 1, n + 1]
    rd["bands"] = [{**b, "from": edges[i], "to": edges[i + 1] - 1} for i, b in enumerate(bands)] if n and len(bands) == 3 else []
    pp["ready"] = rd
    pp["years"] = list(horizon(inputs))
    pp["title"] = pp.get("title") or (trends[0]["title"] if trends else "")
    # the kit: the paper's own title, the messages and posts in their order, every doubt about a source
    def named(v):
        if isinstance(v, str):
            return v.replace(TITLE, str(pp["title"]).rstrip("."))
        return [named(x) for x in v] if isinstance(v, list) else {a: named(b) for a, b in v.items()} if isinstance(v, dict) else v
    kgone = []
    kt.update({key: named(_clean(v, kgone)) for key, v in kt.items()})
    ms = {str(x.get("name") or "").strip().lower(): x for x in kt.get("messages") or [] if isinstance(x, dict)}
    lst = [x for x in kt.get("messages") or [] if isinstance(x, dict)]
    kt["messages"] = [{**x, "name": nm} for i, nm in enumerate(MESSAGES) for x in [ms.get(nm.lower()) or (lst[i] if i < len(lst) else {})] if x.get("body")]
    kt["posts"] = [{**x, "about": POSTS[i], "when": SCHEDULE[i]} for i, x in enumerate([x for x in kt.get("posts") or [] if isinstance(x, dict) and x.get("hook")][:6])]
    kt["plan"] = _in_plan(docs)
    notes += [gap_line("Left out until you can fill it", g) for g in gone + kgone if "personal line" not in g.lower()]
    old = [by[s] for s in {c.get("source") for t in trends for c in t["globally"] + t["india"]} if s in by and _months_old(by[s].get("date")) > 24]
    notes += [f"An older source: {x.get('publisher') or x['url']} ({x.get('date')})." for x in old]
    # the notes describe the paper as it is: a note saying a source was not used, written before the paper was final, is dropped
    kt["notes"] = notes + [x for x in kt.get("notes") or [] if str(x).strip() and not NOT_USED.search(str(x))]
    # the messages and posts cite only what the paper says
    paper = _digits(check.text_of(pp))
    for x in (kt.get("messages") or []) + (kt.get("posts") or []):
        extra = sorted(d for d in _figures(check.text_of(x)) - paper if not _small(d) and not (d.isdigit() and int(d) <= 12))
        if extra:
            kt["notes"].append(f"\"{x.get('name') or x.get('about')}\" cites {', '.join(extra[:3])}, which isn't in the paper: use a finding from the "
                               "paper, or add this one to it with its source, before you send it.")
    return outputs


def _months_old(when) -> int:
    m = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(when or ""))
    t = date.today()
    return (t.year - int(m.group(1))) * 12 + t.month - int(m.group(2) or 12) if m else 0


def _in_plan(docs: dict) -> list:
    """Where the paper appears in their First 90 Days, once that is made."""
    from app.domain.event.engine import current
    weeks = (((current((docs or {}).get("ninety_days")) or {}).get("outputs") or {}).get("plan") or {}).get("weeks") or [] if (docs or {}).get("ninety_days") else []
    return [f"Week {w['week']}: {w.get('focus')}" for w in weeks if isinstance(w, dict) and "outlook" in check.text_of(w).lower()][:6]


def raw_problems(raw: dict, inputs: dict, facts: list) -> list:
    out = []
    pp, kt = raw.get("paper") or {}, raw.get("kit") or {}
    by = {x["id"]: x for x in facts if x.get("url")}
    text = check.text_of(pp)
    if check.BRACKET.search(text):
        out.append("Never a placeholder or a highlighted gap in the paper.")
    if DOUBT.search(text):
        out.append("No doubts about sources in the paper: drop the claim, or put the note in the kit.")
    if re.match(r"\s*where .{3,80} (is|are) (heading|going)", str(pp.get("title") or ""), re.I) or check.words(str(pp.get("title") or "")) < 6:
        out.append("The title makes the paper's point in a sentence: never a topic label such as \"Where … is heading\".")
    for i, x in enumerate(pp.get("trends") or []):
        if not isinstance(x, dict):
            continue
        rows = [c for c in (x.get("globally") or []) + (x.get("india") or []) if isinstance(c, dict)]
        if any(c.get("source") in by and not states(c.get("text"), by[c["source"]]) for c in rows):
            out.append(f"Trend {i + 1} gives a figure its source doesn't state: use the source's own figure, never one worked out.")
        if by and len({by[c["source"]]["url"] for c in rows if c.get("source") in by}) < 2 and len({f["url"] for f in by.values() if f"trend {i + 1}" in str(f.get("about") or "")}) >= 2:
            out.append(f"Trend {i + 1} needs at least two different sources.")
    n = len((pp.get("ready") or {}).get("questions") or [])
    if not 8 <= n <= 10:
        out.append(f"The readiness check has eight to ten questions (got {n}).")
    if kt and len([x for x in kt.get("messages") or [] if isinstance(x, dict) and x.get("body")]) < 6:
        out.append("Six messages, ready to send: " + "; ".join(MESSAGES) + ".")
    paper = _digits(text)
    stray = sorted(d for x in (kt.get("messages") or []) + (kt.get("posts") or []) if isinstance(x, dict)
                   for d in _figures(check.text_of(x)) - paper if not _small(d) and not (d.isdigit() and int(d) <= 12))
    if pp and stray:
        out.append(f"The messages and posts cite figures that aren't in the paper ({', '.join(stray[:4])}): cite only findings the paper gives, with their source.")
    if kt and len(kt.get("posts") or []) < 6:
        out.append("Six LinkedIn posts: " + "; ".join(POSTS) + ".")
    return out
