"""The Profile Kit (feature 8): what is particular to it (instructions of 15 Dec 2026).

Five separate files: the profile (A4, three pages), the intro slides (16:9, six), the host's script, the bios, and a private
guide to what to send for each request. The photo is essential: nothing is built without one. Testimonials appear only as
entered; the client story is asked for its number once; the headline is never the About text's opening line.
"""
import re

from app.domain.event import check
from app.domain.event.fees import has_number

PHOTO_ASK = "Please add your photo: the profile is built around it, and a silhouette never stands in for you."
TESTIMONIAL_ASK = ("Do you have two or three short lines from clients, colleagues or seniors that you're allowed to quote, with their name "
                   "and role? Add them under Testimonials, or leave it empty and the profile goes without.")
NUMBER_ASK = "In your client story, what changed, in a number: hours, days, ₹, people kept? If it's confidential, a percentage or a rounded figure works."
EVENT, TALK = "EVENT_NAME", "TALK_TITLE"
SEND = [("A conference invitation", "The profile, the host introduction script and the 100-word bio"),
        ("A CXO meeting request", "The profile only"),
        ("A panel moderator", "The 50-word bio and the intro slides"),
        ("Your LinkedIn Featured section", "The profile PDF"),
        ("Your email signature", "Your one-liner and a link")]
UPDATE = "Update the kit after every new client result: the story, the numbers and the bios."


def photo_of(inputs: dict, docs: dict):
    return (inputs or {}).get("photo") or (((docs or {}).get("origin_story") or {}).get("inputs") or {}).get("photo")


def questions(inputs: dict) -> list:
    """Asked once, before the first draft: a missing testimonial line and a story without a number."""
    qs = []
    if not str(inputs.get("testimonials") or "").strip():
        qs.append(TESTIMONIAL_ASK)
    if str(inputs.get("result") or "").strip() and not has_number(inputs.get("result")):
        qs.append(NUMBER_ASK)
    return qs


def has_story(inputs: dict) -> bool:
    return bool(str((inputs or {}).get("result") or "").strip())


def writer_notes(inputs: dict, k: dict | None = None, docs: dict | None = None) -> str:
    """Their framework's steps by name (the writer named its own, and its lines were then lost). And when no career result was
    entered: the kit goes without a client story, and never hints at one."""
    own = own_stages(k or {}, docs or {})
    steps = (f"How I work has exactly these {len(own)} stages, named and ordered like this: " + ", ".join(own) + ". Write one line for each on what "
             "happens for the client. Their levels are what clients get, never the stages.\n") if own else ""
    if has_story(inputs):
        return steps
    return (steps + "The consultant entered no career result. Leave every field of the client story empty. Nowhere in the kit describe a client they "
            "helped, what they did for one, or what changed: not in About, the numbers, the slides, the speaker notes, the host's script or "
            "the bios. Say what they do and who for, never what they have achieved. In the speaker notes, leave the fourth item empty.")


def origin_bits(docs: dict) -> dict:
    from app.domain.event.engine import current
    out = (current(docs.get("origin_story")) or {}).get("outputs") or {} if docs.get("origin_story") else {}
    sp, pg = out.get("spoken") or {}, out.get("page") or {}
    return {"oneliner": str(sp.get("oneliner") or "").strip(), "figure": str(pg.get("figure") or "").strip(),
            "caption": str(pg.get("caption") or "").strip(), "number": str(pg.get("number") or "").strip()}


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict) -> dict:
    h = str(inputs.get("headline") or "").strip()
    ob = origin_bits(docs)
    pr = outputs.setdefault("profile", {})
    for o in ("profile", "slides", "script", "bios"):
        outputs.setdefault(o, {})["headline"] = h
    pr["oneliner"] = ob["oneliner"]
    gaps = []
    # never a placeholder in the kit: a sentence with one is left out, and listed in the private guide
    from app.domain.event.proposal import _clean
    for o in ("profile", "slides", "script", "bios"):
        gone = []
        outputs[o] = _clean(outputs[o], gone)
        gaps += [f"Left out until you can fill it: \"{g[:150]}\"" for g in gone]
    pr = outputs["profile"]
    # testimonials only as entered
    if not str(inputs.get("testimonials") or "").strip():
        pr["testimonials"] = []
        gaps.append("No testimonials yet: two or three short, real lines with name and role would strengthen page 2.")
    pr["numbers"] = [x for x in pr.get("numbers") or [] if isinstance(x, dict) and str(x.get("figure") or "").strip()][:3]
    if not pr["numbers"] and ob["figure"]:
        pr["numbers"] = [{"figure": ob["figure"], "label": ob["caption"]}]
    # the About text never opens with the headline
    about = pr.get("about") or []
    about = [about] if isinstance(about, str) else about
    if about and h and check._norm(str(about[0])).startswith(check._norm(h)[:40]):
        first = re.split(r"(?<=[.!?])\s+", str(about[0]), maxsplit=1)
        about[0] = first[1] if len(first) > 1 else ""
        about = [a for a in about if str(a).strip()]
    pr["about"] = about
    # the framework's stages are the consultant's own, named the same in every document
    own = own_stages(k, docs)
    got = [x for x in pr.get("framework") or [] if isinstance(x, dict)]
    if own:
        by = {check._norm(x.get("stage")): x for x in got}
        for o in own:                             # "Step 1: Measure" is still their "Measure"
            near = next((x for n, x in by.items() if check._norm(o) in n), None)
            by.setdefault(check._norm(o), near or {})
        used = [id(by[check._norm(o)]) for o in own]
        left = [x for x in got if id(x) not in used]
        pr["framework"] = [{"stage": o, "line": (by.get(check._norm(o)) or (left.pop(0) if left and len(got) == len(own) else {})).get("line") or ""} for o in own]
        if not all(x["line"] for x in pr["framework"]):
            gaps.append("How I work names your stages without a line for each: say in a few words what happens for the client in each one, or write the kit again.")
    case = pr.get("case") if isinstance(pr.get("case"), dict) else {}
    if not has_story(inputs):                     # they entered none, so any story here was made up
        pr["case"] = {}
        notes = (outputs.get("slides") or {}).get("notes")
        if isinstance(notes, list) and len(notes) > 3:          # six came back, or five with the empty fourth already dropped
            outputs["slides"]["notes"] = notes[:3] + [""] + notes[4 if len(notes) >= 6 else 3:]
        gaps.append("There is no client story yet: only you know it. Add one career result (their situation, what you did, the result with a "
                    "number) to your notes and write the kit again. Until then the profile and the slides go without one.")
    elif not str(case.get("figure") or "").strip():
        gaps.append("The client story has no number yet: what changed, in hours, days, ₹ or people kept?")
    # the host says the headline word for word, and the organiser's two gaps are marked for them
    sc = outputs["script"]
    text = sc.get("script") or []
    text = [text] if isinstance(text, str) else list(text)
    if h and not check.contains(" ".join(map(str, text)), h):
        text.append(f"In {(k.get('name') or 'their').split()[0]}'s own words: {h.rstrip('. ')}.")
    joined = " ".join(map(str, text))
    if EVENT not in joined:
        text.insert(0, f"Welcome to {EVENT}.")
    if TALK not in " ".join(map(str, text)):
        text.append(f"Please welcome them for {TALK}.")
    sc["script"] = text
    sc["pronounce"] = str(inputs.get("pronounce") or "").strip()
    # the private guide
    outputs["guide"] = {"send": [{"a": a, "b": b} for a, b in SEND], "update": UPDATE, "before": gaps}
    return outputs


def own_stages(k: dict, docs: dict) -> list:
    """The framework's stages as the consultant named them in the Diagnostic, else in their profile."""
    di = ((docs or {}).get("diagnostic") or {}).get("inputs") or {}
    return [str(x).strip() for x in di.get("stages") or (k or {}).get("framework_stages") or [] if str(x).strip()]


def raw_problems(raw: dict, inputs: dict, k: dict | None = None, docs: dict | None = None) -> list:
    out = []
    own = own_stages(k or {}, docs or {})
    got = {check._norm(x.get("stage")): str(x.get("line") or "").strip() for x in (raw.get("profile") or {}).get("framework") or [] if isinstance(x, dict)}
    if own and any(not got.get(check._norm(o)) for o in own):
        out.append("How I work uses the framework's own stages, named exactly: " + ", ".join(own) + ". One line for each on what happens for the client.")
    if not has_story(inputs) and any(str(v or "").strip() for v in ((raw.get("profile") or {}).get("case") or {}).values()):
        out.append("No career result was entered: leave the client story empty, and describe no past client anywhere in the kit.")
    pages = {o: raw.get(o) for o in ("profile", "slides", "bios")}
    if check.BRACKET.search(check.text_of(pages)):
        out.append("No placeholders in the kit: write around a missing number in plain words.")
    if not str(inputs.get("testimonials") or "").strip() and ((raw.get("profile") or {}).get("testimonials")):
        out.append("No testimonials were entered: leave them out. Never write one.")
    h = str(inputs.get("headline") or "").strip()
    about = (raw.get("profile") or {}).get("about")
    first = str((about[0] if isinstance(about, list) and about else about) or "")
    if h and check._norm(first).startswith(check._norm(h)[:40]):
        out.append("The About text starts with the problem, never with the headline repeated.")
    for tk in (raw.get("profile") or {}).get("talks") or []:
        if isinstance(tk, dict) and check._norm(tk.get("title")) in {check._norm(x) for x in inputs.get("topics") or []}:
            out.append("Each talk title makes people curious: never the topic label as written.")
            break
    if len(((raw.get("slides") or {}).get("notes")) or []) != 6:
        out.append("Speaker notes: one for each of the six slides.")
    return out
