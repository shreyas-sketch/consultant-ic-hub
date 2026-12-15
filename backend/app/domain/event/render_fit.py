"""Fitting a page that promises to be one page onto one page: only the standard library, so the PDF check script can use it
without the app. Each such section (class "onepage" or "fit") is laid out alone; one that runs over gets the same styles with every
point size a little smaller, until it fits. Nothing else in the document changes."""
import re

SCALES = (1, 0.95, 0.9, 0.85, 0.8, 0.75)      # "fit" stops at 0.85 and then keeps its size and runs on; "onepage" goes to the end
SECTION = re.compile(r'<section class="doc sheet[^"]*\b(?:onepage|fit)\b[^"]*"')
PT = re.compile(r"(\d+(?:\.\d+)?)pt\b")


def _smaller(text: str, s: float) -> str:
    return PT.sub(lambda m: f"{float(m.group(1)) * s:.2f}pt" if float(m.group(1)) > 2 else m.group(0), text)


def scaled_css(css: str, s: float, cls: str) -> str:
    """The stylesheet's rules that use points, again, for everything inside .cls, with smaller points. At-rules are left alone."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    flat, depth, start = [], 0, 0
    for i, ch in enumerate(css):                       # top-level rules only: an @media or @page block is skipped whole
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                flat.append(css[start:i + 1].strip())
                start = i + 1
    out = []

    def inside(x: str) -> str:
        """The selector, for anything inside a section with the class, or starting at the section itself."""
        if x in ("body", "html", ":root"):
            return f".{cls}"
        first = re.match(r"[^\s>+~:]+", x)
        own = f", {first.group(0)}.{cls}{x[first.end():]}" if first and x.startswith(".") and first.end() < len(x) and x[first.end()] in " >" else ""
        return f".{cls} {x}{own}"
    for rule in flat:
        sel, _, body = rule.partition("{")
        sel = sel.rsplit(";", 1)[-1].strip()
        if not sel or sel.startswith("@") or not PT.search(body):
            continue
        out.append(", ".join(inside(x.strip()) for x in sel.split(",")) + "{" + _smaller(body, s))
    return "\n".join(out)


def page_starts(pages) -> tuple:
    """({id: the page it starts on}, how many pages) of a laid-out WeasyPrint document."""
    return {name: i for i, p in reversed(list(enumerate(pages))) for name in p.anchors}, len(pages)


def fit_pages(full_html: str, layout) -> str:
    """full_html with every one-page section made to fit. layout(html) says where each id starts and how many pages there are
    (page_starts). Every section is measured in one layout, and every smaller size of those that run over in a second, so a long
    document takes two extra layouts and not one for each section and size (60 people download at once)."""
    head = full_html[:full_html.find("<body>") + 6]
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", head, flags=re.S))
    spots = [(m, m.start(), full_html.find("</section>", m.start()) + 10) for m in SECTION.finditer(full_html)]
    if not spots:
        return full_html

    def lengths(items, add="") -> list:
        """How many pages each section takes, laid out one after another (each starts its own page)."""
        marked = "".join(x.replace("<section", f'<section id="fit-{i}"', 1) for i, x in enumerate(items))
        at, total = layout(head.replace("</style>", add + "</style>", 1) + marked + "</body></html>")
        firsts = [at[f"fit-{i}"] for i in range(len(items))] + [total]
        return [b - a for a, b in zip(firsts, firsts[1:])]
    secs = [full_html[a:b] for _, a, b in spots]
    over = [i for i, n in enumerate(lengths(secs)) if n > 1]
    if not over:
        return full_html
    extra = {s: scaled_css(css, s, f"fit{int(round(s * 100))}") for s in SCALES[1:]}

    def at_size(sec, s):
        return _smaller(sec, s).replace('class="doc sheet', f'class="doc sheet fit{int(round(s * 100))}', 1)
    tries = [(i, s) for i in over for s in SCALES[1:] if s >= 0.85 or "onepage" in spots[i][0].group(0)]
    fits = dict(zip(tries, lengths([at_size(secs[i], s) for i, s in tries], "\n".join(extra.values()))))
    used = set()
    for i in over:
        mine = [s for j, s in tries if j == i]
        best = next((s for s in mine if fits[(i, s)] <= 1), None)
        if best is None and "onepage" in spots[i][0].group(0):
            best = mine[-1]
        if best is not None:                           # else too long for one page at a readable size: it runs on, at its own size
            secs[i] = at_size(secs[i], best)
            used.add(best)
    out, pos = [], 0
    for (_, a, b), sec in zip(spots, secs):
        out += [full_html[pos:a], sec]
        pos = b
    return ("".join(out) + full_html[pos:]).replace("</style>", "\n".join(extra[s] for s in SCALES if s in used) + "</style>", 1)
