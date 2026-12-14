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


def fit_pages(full_html: str, pages) -> str:
    """full_html with every one-page section made to fit. pages(html) says how many pages some HTML takes."""
    head = full_html[:full_html.find("<body>") + 6]
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", head, flags=re.S))
    out, at, extra = [], 0, {}
    for m in SECTION.finditer(full_html):
        end = full_html.find("</section>", m.start()) + 10
        sec, best = full_html[m.start():end], None
        for s in SCALES:
            cls = f"fit{int(round(s * 100))}"
            html = sec if s == 1 else _smaller(sec, s).replace('class="doc sheet', f'class="doc sheet {cls}', 1)
            add = "" if s == 1 else extra.get(s) or scaled_css(css, s, cls)
            if s < 0.85 and "onepage" not in m.group(0):
                best = (1, sec, "")                    # too long for one page at a readable size: it runs on, at its own size
                break
            best = (s, html, add)
            if pages(head.replace("</style>", add + "</style>", 1) + html + "</body></html>") <= 1:
                break
        s, html, add = best
        if s != 1:
            extra[s] = add
        out += [full_html[at:m.start()], html]
        at = end
    return ("".join(out) + full_html[at:]).replace("</style>", "\n".join(extra.values()) + "</style>", 1)
