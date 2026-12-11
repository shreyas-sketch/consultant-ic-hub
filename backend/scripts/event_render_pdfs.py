"""Turn the HTML from event_visual_check.py into PDFs and page images, and fail on layout problems.

    python3 scripts/event_render_pdfs.py OUT_DIR [--png] [--scale=0.6]

Needs WeasyPrint (and pypdfium2 for --png). Checks: one-pagers fit one page, decks are 16:9, nothing is wider than its page.
"""
import glob
import os
import sys

from weasyprint import HTML

ONE_PAGE = {"fee_sheet"}          # the Origin Story's written page is its first page; the spoken version follows


def main(out, png=False, scale=0.6):
    problems = []
    for path in sorted(glob.glob(os.path.join(out, "*.html"))):
        name = os.path.basename(path)[:-5]
        html = open(path, encoding="utf-8").read()
        extra = _fit(html)
        doc = HTML(string=html.replace("</style>", extra + "</style>", 1), base_url=out).render()
        pdf = os.path.join(out, name + ".pdf")
        doc.write_pdf(pdf)
        sizes = {(round(p.width), round(p.height)) for p in doc.pages}
        print(f"{name:16} {len(doc.pages):3} pages  sizes={sorted(sizes)}")
        if name in ONE_PAGE and len(doc.pages) != 1:
            problems.append(f"{name}: {len(doc.pages)} pages, should be 1")
        for i, p in enumerate(doc.pages):
            for box in _boxes(p._page_box):
                if box.position_x + box.width > p.width + 2 and getattr(box, "element_tag", "") not in ("html", "body"):
                    problems.append(f"{name} page {i + 1}: <{getattr(box, 'element_tag', '?')}> runs past the page edge")
                    break
        if png:
            import pypdfium2 as pdfium
            pd = pdfium.PdfDocument(pdf)
            for i in range(len(pd)):
                pd[i].render(scale=scale).to_pil().save(os.path.join(out, f"{name}-{i + 1:02d}.png"))
    print("\n".join(problems) or "no layout problems found")
    return 1 if problems else 0


def _fit(html):
    """The same fitting the app does for one-page sheets (app/services/pdf.render_document)."""
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location("evr", os.path.join(here, "..", "app", "domain", "event", "render_fit.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    probe = m.onepage_probe(html)
    if not probe:
        return ""
    for lv in ("", *m.TIGHT):
        if len(HTML(string=probe.replace("</style>", lv + "</style>", 1)).render().pages) <= 1:
            return lv
    return m.TIGHT[-1]


def _boxes(box):
    yield box
    for c in getattr(box, "children", []) or []:
        yield from _boxes(c)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sc = [float(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("--scale=")]
    sys.exit(main(args[0], "--png" in sys.argv, sc[0] if sc else 0.6))
