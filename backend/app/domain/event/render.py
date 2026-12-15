"""Event documents as HTML: the same markup is the on-screen preview and, through WeasyPrint, the PDF.

Print design: Newsreader for headlines and pull quotes, Manrope for reading, ink for every word, one accent per practice
(its theme colour) for rules, marks and the pictures drawn in code (visuals.py). A4 documents open with a cover (the
cover picture, or a quiet pattern when none came); decks are 16:9 pages, one idea each. Every value from the participant
or the AI is escaped; [placeholders] are highlighted so they're filled in before the document goes anywhere.
"""
import base64
import html
import os
import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from functools import lru_cache

from app.core.util import now
from app.domain.event import visuals as V
from app.domain.event.check import BRACKET
from app.domain.event.features import BY_KEY, DAYS, FEATURES

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets", "fonts")
FONTS = [("Newsreader", 400, "normal", "newsreader-400-normal.ttf"), ("Newsreader", 400, "italic", "newsreader-400-italic.ttf"),
         ("Newsreader", 500, "normal", "newsreader-500-normal.ttf"), ("Newsreader", 600, "normal", "newsreader-600-normal.ttf"),
         ("Manrope", 400, "normal", "manrope-400-normal.ttf"), ("Manrope", 500, "normal", "manrope-500-normal.ttf"),
         ("Manrope", 600, "normal", "manrope-600-normal.ttf"), ("Manrope", 700, "normal", "manrope-700-normal.ttf")]


@lru_cache(maxsize=1)
def _font_data() -> dict:
    out = {}
    for fam, wt, st, fn in FONTS:
        with open(os.path.join(FONT_DIR, fn), "rb") as fh:
            out[fn] = "data:font/ttf;base64," + base64.b64encode(fh.read()).decode()
    return out


def font_css(target: str) -> str:
    data = _font_data() if target == "pdf" else {}
    return "".join(f"@font-face{{font-family:'{fam}';font-weight:{wt};font-style:{st};src:url('{data.get(fn) or '/api/event/fonts/' + fn}') format('truetype');}}"
                   for fam, wt, st, fn in FONTS)


def css(pal: dict) -> str:
    a, deep, t10, t20, t40 = pal["accent"], pal["deep"], pal["t10"], pal["t20"], pal["t40"]
    return f"""
@page {{ size: A4; margin: 24mm 20mm 22mm 20mm;
  @top-left {{ content: string(practice); font: 600 7.5pt Manrope, sans-serif; color: #7A7F96; }}
  @top-right {{ content: string(doctitle); font: 500 7.5pt Manrope, sans-serif; color: #7A7F96; }}
  @bottom-left {{ content: string(contact); font: 500 7pt Manrope, sans-serif; color: #9A9EB2; }}
  @bottom-right {{ content: counter(page) " of " counter(pages); font: 600 7.5pt Manrope, sans-serif; color: #7A7F96; }} }}
@page cover {{ margin: 0; @top-left {{ content: none; }} @top-right {{ content: none; }} @bottom-left {{ content: none; }} @bottom-right {{ content: none; }} }}
@page deck {{ size: 338.67mm 190.5mm; margin: 0; @top-left {{ content: none; }} @top-right {{ content: none; }} @bottom-left {{ content: none; }} @bottom-right {{ content: none; }} }}
@page onepage {{ size: A4; margin: 15mm 16mm 13mm 16mm; @top-left {{ content: none; }} @top-right {{ content: none; }} @bottom-left {{ content: none; }} @bottom-right {{ content: none; }} }}
@page divider {{ margin: 0; @top-left {{ content: none; }} @top-right {{ content: none; }} @bottom-left {{ content: none; }} @bottom-right {{ content: none; }} }}
* {{ box-sizing: border-box; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ margin: 0; font-family: Manrope, 'DejaVu Sans', sans-serif; font-size: 10pt; line-height: 1.58; color: #151B42; font-variant-numeric: lining-nums; }}
h1, h2, h3, .serif {{ font-family: Newsreader, 'DejaVu Serif', serif; font-weight: 500; color: #151B42; margin: 0; }}
p {{ margin: 0 0 7pt; orphans: 3; widows: 3; }}
.meta-strings {{ string-set: practice attr(data-practice), doctitle attr(data-title), contact attr(data-contact); position: absolute; left: 0; top: 0; width: 0; height: 0; overflow: hidden; }}
.doc {{ page-break-before: always; }}
.doc:first-of-type {{ page-break-before: auto; }}
.doc-head {{ margin: 0 0 16pt; padding-bottom: 12pt; border-bottom: 1.2pt solid {a}; }}
.doc-head .for {{ font-size: 8.5pt; font-weight: 600; color: #6A6F88; margin-bottom: 4pt; }}
.doc-head h1 {{ font-size: 28pt; line-height: 1.1; letter-spacing: -0.01em; }}
.doc-head .sub {{ font-size: 10.5pt; color: #454B66; margin-top: 5pt; max-width: 125mm; }}
.sec {{ margin: 0 0 15pt; page-break-inside: auto; }}
.sec > h2 {{ font-size: 15pt; line-height: 1.2; margin: 0 0 7pt; page-break-after: avoid; }}
.sec > h2 .n {{ color: {deep}; font-family: Manrope, sans-serif; font-size: 9pt; font-weight: 700; margin-right: 6pt; vertical-align: 2pt; }}
.lede {{ font-family: Newsreader, serif; font-size: 13pt; line-height: 1.45; color: #151B42; }}
.quote {{ font-family: Newsreader, serif; font-style: italic; font-size: 15pt; line-height: 1.4; color: #151B42; padding: 2pt 0 2pt 12pt; border-left: 2.5pt solid {a}; margin: 4pt 0 10pt; page-break-inside: avoid; }}
.pull {{ font-family: Newsreader, serif; font-size: 19pt; line-height: 1.28; color: #151B42; margin: 12pt 0; padding: 12pt 0; border-top: 0.8pt solid {t40}; border-bottom: 0.8pt solid {t40}; page-break-inside: avoid; }}
ul.clean {{ margin: 0; padding: 0; list-style: none; }}
ul.clean > li {{ position: relative; padding-left: 14pt; margin: 0 0 5pt; }}
ul.clean > li:before {{ content: ""; position: absolute; left: 1pt; top: 6.2pt; width: 5pt; height: 5pt; border-radius: 50%; background: {a}; }}
ul.check > li:before {{ width: 7pt; height: 7pt; top: 4.6pt; border-radius: 1.5pt; background: #fff; border: 1pt solid {deep}; }}
.ph {{ background: #FFF1C9; border-radius: 2pt; padding: 0 2pt; color: #6B4A00; font-weight: 600; }}
sup.src {{ font-size: 6.5pt; font-weight: 700; color: {deep}; margin-left: 1pt; }}
table.t {{ width: 100%; border-collapse: collapse; margin: 4pt 0 8pt; font-size: 9.3pt; }}
table.t th {{ text-align: left; font-size: 8pt; font-weight: 700; color: #454B66; padding: 5pt 6pt; border-bottom: 1.2pt solid {a}; }}
table.t td {{ padding: 6pt 6pt; border-bottom: 0.6pt solid #DCDFEC; vertical-align: top; }}
table.t tr {{ page-break-inside: avoid; }}
table.t td.wk {{ font-weight: 700; color: {deep}; white-space: nowrap; width: 15mm; }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8pt 14pt; }}
.grid3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10pt; }}
.tile {{ background: {t10}; border-radius: 5pt; padding: 8pt 10pt; page-break-inside: avoid; }}
.tile .k {{ font-size: 8pt; font-weight: 700; color: {deep}; margin-bottom: 2pt; }}
.card {{ border: 0.8pt solid #DCDFEC; border-radius: 6pt; padding: 10pt 12pt; page-break-inside: avoid; }}
.card h3 {{ font-size: 12.5pt; margin: 0 0 4pt; line-height: 1.25; }}
.qa {{ display: grid; grid-template-columns: 18pt 1fr; gap: 0 8pt; margin: 0 0 9pt; page-break-inside: avoid; }}
.qa .dot {{ align-self: start; justify-self: start; width: 16pt; height: 16pt; min-height: 0; border-radius: 50%; font: 700 8pt Manrope, sans-serif; color: #fff; text-align: center; line-height: 16pt; margin-top: 1pt; }}
.qa .q {{ font-family: Newsreader, serif; font-size: 12pt; line-height: 1.3; margin-bottom: 2pt; }}
.qa .w {{ font-size: 8.8pt; color: #454B66; }}
.qa .w b {{ color: #151B42; font-weight: 700; }}
.timeline {{ border-left: 1.2pt solid {t40}; margin-left: 4pt; padding-left: 12pt; }}
.timeline .ev {{ position: relative; margin-bottom: 7pt; }}
.timeline .ev:before {{ content: ""; position: absolute; left: -16.4pt; top: 4pt; width: 7pt; height: 7pt; border-radius: 50%; background: #fff; border: 1.4pt solid {deep}; }}
.lines .l {{ border-bottom: 0.6pt solid #C9CDE0; height: 17pt; }}
.guide {{ color: #7A7F96; font-size: 8.8pt; font-style: italic; margin-bottom: 4pt; }}
.dq {{ padding: 8pt 0; border-bottom: 0.6pt solid #DCDFEC; page-break-inside: avoid; }}
.dq .q {{ font-family: Newsreader, serif; font-size: 12pt; line-height: 1.3; }}
.dq .why {{ font-size: 8.5pt; color: #6A6F88; margin: 2pt 0 5pt; }}
.yn span {{ display: inline-block; border: 1pt solid {t40}; border-radius: 3pt; padding: 1pt 10pt; margin-right: 6pt; font-size: 8.5pt; font-weight: 700; color: #454B66; }}
.stagehead {{ font-size: 8.5pt; font-weight: 700; color: {deep}; margin: 12pt 0 0; padding-bottom: 3pt; border-bottom: 1pt solid {a}; page-break-after: avoid; }}
.callout {{ background: {t10}; border-left: 3pt solid {a}; border-radius: 0 6pt 6pt 0; padding: 10pt 14pt; margin: 6pt 0 10pt; page-break-inside: avoid; }}
.view {{ display: inline-block; font-size: 7.5pt; font-weight: 700; color: #6A6F88; border: 0.8pt solid #C9CDE0; border-radius: 8pt; padding: 0 6pt; margin-left: 6pt; vertical-align: 1pt; }}
.trade {{ display: grid; grid-template-columns: 1fr 18pt 1fr 18pt 1fr; align-items: center; gap: 4pt; padding: 6pt 0; border-bottom: 0.6pt solid #DCDFEC; page-break-inside: avoid; }}
.trade .h {{ font-size: 7.8pt; font-weight: 700; color: #6A6F88; }}
.levels {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10pt; margin: 4pt 0 10pt; }}
.level {{ border: 0.8pt solid #DCDFEC; border-top: 3pt solid {t40}; border-radius: 4pt; padding: 9pt 11pt; page-break-inside: avoid; }}
.level:nth-child(3) {{ border-top-color: {a}; }}
.level .ln {{ font-size: 8pt; font-weight: 700; color: {deep}; }}
.level .nm {{ font-family: Newsreader, serif; font-size: 13pt; line-height: 1.2; margin: 2pt 0 4pt; }}
.level .fee {{ font-family: Newsreader, serif; font-size: 17pt; font-weight: 600; color: #151B42; }}
.level .per {{ font-size: 8pt; color: #6A6F88; }}
.level .gets {{ font-size: 8.8pt; color: #454B66; margin-top: 5pt; }}
.sources {{ margin-top: 18pt; padding-top: 8pt; border-top: 0.6pt solid #DCDFEC; font-size: 7.8pt; color: #5A5F78; page-break-inside: avoid; }}
.sources ol {{ margin: 3pt 0 0; padding-left: 14pt; }}
.sources a {{ color: #454B66; text-decoration: none; word-break: break-all; }}
.notes {{ background: #FFF6DD; border-radius: 5pt; padding: 7pt 10pt; font-size: 8.8pt; margin-bottom: 12pt; color: #5B4300; }}
.byline {{ display: flex; align-items: center; gap: 12pt; }}
.byline img, .byline svg {{ width: 58pt; height: 58pt; border-radius: 50%; object-fit: cover; }}
.byline .who {{ font-family: Newsreader, serif; font-size: 20pt; line-height: 1.1; }}
.byline .role {{ font-size: 9pt; color: #454B66; }}
.contact {{ font-size: 8.6pt; color: #454B66; }}
.contact span {{ margin-right: 12pt; }}
.logo {{ max-height: 30pt; max-width: 120pt; }}
.private {{ font-size: 8pt; font-weight: 700; color: #8A3B2F; }}
.script {{ font-family: Newsreader, serif; font-size: 15pt; line-height: 1.6; color: #151B42; }}
.script p {{ margin-bottom: 10pt; }}
.time {{ font-size: 8.5pt; font-weight: 700; color: {deep}; }}

/* ---------- the cover ---------- */
.cover {{ page: cover; position: relative; width: 210mm; height: 297mm; page-break-after: always; overflow: hidden; background: #fff; }}
.cover .art {{ position: absolute; left: 0; top: 0; width: 210mm; height: 168mm; overflow: hidden; }}
.cover .art img {{ width: 100%; height: 100%; object-fit: cover; }}
.cover .band {{ position: absolute; left: 0; top: 168mm; width: 210mm; height: 2.2mm; background: {a}; }}
.cover .body {{ position: absolute; left: 20mm; right: 20mm; top: 184mm; }}
.cover .for {{ font-size: 10pt; font-weight: 600; color: #6A6F88; }}
.cover h1 {{ font-size: 40pt; line-height: 1.04; letter-spacing: -0.015em; margin: 6pt 0 10pt; }}
.cover h1.l1 {{ font-size: 31pt; }} .cover h1.l2 {{ font-size: 24pt; line-height: 1.1; }}
.cover .sub {{ font-size: 11.5pt; color: #454B66; max-width: 140mm; }}
.cover .foot {{ position: absolute; left: 20mm; right: 20mm; bottom: 16mm; display: flex; justify-content: space-between; align-items: flex-end; font-size: 9pt; color: #454B66; }}
.cover .foot b {{ display: block; font-family: Newsreader, serif; font-weight: 600; font-size: 13pt; color: #151B42; }}

/* ---------- decks (16:9) ---------- */
.slide {{ page: deck; position: relative; width: 338.67mm; height: 190.5mm; page-break-after: always; overflow: hidden; background: #fff; padding: 20mm 24mm 18mm 30mm; }}
.slide:before {{ content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 7mm; background: {t10}; }}
.slide .rule {{ position: absolute; left: 30mm; top: 13mm; width: 22mm; height: 1.4mm; background: {a}; }}
.slide .kick {{ font-size: 11pt; font-weight: 600; color: #6A6F88; margin-bottom: 6mm; }}
.slide h2 {{ font-family: Newsreader, serif; font-weight: 500; font-size: 36pt; line-height: 1.12; letter-spacing: -0.01em; max-width: 245mm; margin: 0 0 9mm; }}
.slide .pts {{ font-size: 17pt; line-height: 1.5; max-width: 235mm; }}
.slide .pts li {{ margin-bottom: 5mm; padding-left: 16pt; }}
.slide .pts > li:before {{ top: 10pt; width: 6.5pt; height: 6.5pt; }}
.slide .foot {{ position: absolute; left: 30mm; right: 24mm; bottom: 9mm; display: flex; justify-content: space-between; font-size: 9pt; color: #8A8EA4; }}
.slide.title {{ padding: 0; }}
.slide.title:before {{ display: none; }}
.slide.title .art {{ position: absolute; left: 0; right: 0; top: 0; bottom: 0; overflow: hidden; }}
.slide.title .art img {{ width: 100%; height: 100%; object-fit: cover; }}
.slide.title .fade {{ position: absolute; left: 0; top: 0; bottom: 0; width: 210mm; background: linear-gradient(90deg, #fff 0%, #fff 52%, rgba(255,255,255,0.86) 72%, rgba(255,255,255,0) 100%); }}
.slide.title .tx {{ position: absolute; left: 26mm; top: 30mm; width: 138mm; }}
.slide.title h1.l1 {{ font-size: 34pt; }} .slide.title h1.l2 {{ font-size: 27pt; line-height: 1.12; }}
.slide.long h2 {{ font-size: 28pt; max-width: 270mm; margin-bottom: 7mm; }}
.slide.title .band {{ position: absolute; left: 26mm; bottom: 20mm; width: 30mm; height: 1.6mm; background: {a}; }}
.slide.side {{ padding-right: 112mm; }}
.slide.side .strip {{ position: absolute; right: 0; top: 0; bottom: 0; width: 92mm; overflow: hidden; }}
.slide.side .strip img, .slide.side .strip svg {{ width: 100%; height: 100%; object-fit: cover; }}
.slide.side .foot {{ right: 112mm; }}
.arc-labels {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8pt; margin-top: -2pt; }}
.arc-labels div {{ font-size: 8.5pt; font-weight: 700; color: {deep}; }}
.arc-labels div:nth-child(2) {{ text-align: center; }}
.arc-labels div:nth-child(3) {{ text-align: right; }}
.onepage p {{ font-size: 10.6pt; line-height: 1.6; }}
.onepage .lede {{ font-size: 14pt; line-height: 1.45; }}
.slide.title h1 {{ font-size: 44pt; line-height: 1.05; letter-spacing: -0.015em; margin: 6mm 0 8mm; }}
.slide .levels {{ gap: 8mm; margin-top: 2mm; }}
.slide .level {{ padding: 6mm 7mm; }}
.slide .level .nm {{ font-size: 17pt; }}
.slide .level .fee {{ font-size: 26pt; }}
.slide .level .gets {{ font-size: 11.5pt; }}
.slide .steps {{ display: grid; gap: 6mm; margin-top: 6mm; }}
.slide .step h3 {{ font-size: 15pt; margin-bottom: 2mm; }}
.slide .step p {{ font-size: 11.5pt; color: #454B66; }}
.slide .cols {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 9mm; }}
.slide .cols .k {{ font-size: 12pt; font-weight: 700; color: {deep}; margin-bottom: 2mm; }}
.slide .cols p {{ font-size: 15pt; line-height: 1.45; }}
.slide .ladder li {{ font-family: Newsreader, serif; font-size: 17pt; line-height: 1.3; margin-bottom: 4mm; }}

/* ---------- one-pagers ---------- */
.onepage {{ page: onepage; }}
.op-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 14pt; padding-bottom: 10pt; border-bottom: 1.2pt solid {a}; margin-bottom: 12pt; }}
.op-head .who {{ font-family: Newsreader, serif; font-size: 24pt; line-height: 1.08; }}
.op-head .hl {{ font-family: Newsreader, serif; font-style: italic; font-size: 12.5pt; color: #454B66; margin-top: 4pt; max-width: 120mm; }}
.op-head img.photo {{ width: 34mm; height: 34mm; border-radius: 4pt; object-fit: cover; }}
.answers .card {{ margin-bottom: 8pt; }}

/* ---------- the origin story kit ---------- */
.kit-intro {{ font-family: Newsreader, serif; font-size: 13pt; color: #454B66; margin: -4pt 0 16pt; }}
.pause {{ display: inline-block; font-family: Manrope, sans-serif; font-size: 7.5pt; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
  color: {deep}; border: 0.8pt solid {t40}; border-radius: 8pt; padding: 0 6pt; vertical-align: 2pt; margin: 0 2pt; }}
.script b {{ font-weight: 700; }}
.op-head .help {{ font-size: 11pt; color: #454B66; margin-top: 5pt; max-width: 120mm; }}
.op-sec h3 {{ font-size: 9pt; font-weight: 700; color: {deep}; letter-spacing: .04em; text-transform: uppercase; margin: 10pt 0 3pt; }}
.figure {{ display: grid; grid-template-columns: auto 1fr; gap: 12pt; align-items: center; margin: 14pt 0 10pt; padding: 10pt 14pt; background: {t10};
  border-left: 3pt solid {a}; border-radius: 0 6pt 6pt 0; page-break-inside: avoid; }}
.figure .big {{ font-family: Newsreader, serif; font-size: 26pt; line-height: 1.05; color: #151B42; max-width: 100mm; overflow-wrap: anywhere; }}
.figure .cap {{ font-size: 10pt; color: #454B66; }}
.checks {{ margin: 0; padding: 0; list-style: none; }}
.checks li {{ display: grid; grid-template-columns: 16pt 1fr; gap: 8pt; padding: 6pt 0; border-bottom: 0.6pt solid #DCDFEC; page-break-inside: avoid; }}
.checks .mk {{ width: 14pt; height: 14pt; border-radius: 50%; font-size: 8.5pt; font-weight: 700; text-align: center; line-height: 14pt; color: #fff; background: {deep}; }}
.checks .mk.no {{ background: #fff; color: #B4462F; border: 1pt solid #B4462F; line-height: 12pt; }}
.checks .mk.na {{ background: #fff; color: #5A5F78; border: 1pt solid #DCDFEC; line-height: 12pt; }}
.checks .fix {{ font-size: 9.5pt; color: #454B66; margin-top: 2pt; }}
table.use td:first-child {{ font-weight: 600; width: 24%; }}
table.use {{ font-size: 9pt; }} table.use td, table.use th {{ padding: 3pt 4pt; }}
.kit-tight .checks li {{ padding: 3pt 0; }} .kit-tight .sec {{ margin-bottom: 9pt; }} .keep {{ page-break-inside: avoid; break-inside: avoid; }}
.checks .fixed {{ font-size: 9.5pt; color: #2F6B4A; margin-top: 2pt; }}

/* ---------- the client brief ---------- */
.brief-box {{ border: 1.2pt solid {a}; border-radius: 6pt; padding: 12pt 14pt; margin: 0 0 16pt; page-break-inside: avoid; }}
.brief-box .bb-h {{ font-family: Newsreader, serif; font-size: 15pt; margin-bottom: 6pt; }}
.brief-box .bb-r {{ display: grid; grid-template-columns: 34mm 1fr; gap: 8pt; padding: 5pt 0; border-top: 0.6pt solid #DCDFEC; font-size: 10.2pt; }}
.brief-box .bb-k {{ font-size: 8.5pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .04em; padding-top: 1.5pt; }}
h3.sub {{ font-size: 10pt; font-weight: 700; color: {deep}; margin: 11pt 0 4pt; page-break-after: avoid; }}
.timeline .when {{ font-size: 8.5pt; font-weight: 700; color: {deep}; }}
.timeline .means {{ font-size: 9.6pt; color: #454B66; margin-top: 2pt; }}
.said {{ font-family: Newsreader, serif; font-style: italic; font-size: 11.5pt; border-left: 2pt solid {t40}; padding-left: 9pt; }}
.flag {{ font-size: 7.5pt; font-weight: 700; color: #B4462F; border: 0.8pt solid #B4462F; border-radius: 6pt; padding: 0 5pt; margin-left: 4pt; }}
.hyp {{ padding: 7pt 0; border-bottom: 0.6pt solid #DCDFEC; page-break-inside: avoid; }}
.hyp .hn {{ font-size: 8pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .04em; }}
.hyp .sign {{ font-size: 9.6pt; color: #454B66; margin-top: 2pt; }}
.value {{ background: {t10}; border-radius: 6pt; padding: 10pt 14pt; margin-top: 10pt; page-break-inside: avoid; }}
.value .vk {{ font-size: 8.5pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .04em; }}
.value .vf {{ font-family: Newsreader, serif; font-size: 17pt; margin: 3pt 0 6pt; }}
.value .vh {{ font-size: 9pt; font-weight: 700; margin: 6pt 0 3pt; }}
.copybox {{ border: 1pt dashed {deep}; border-radius: 6pt; padding: 10pt 14pt; margin: 6pt 0 10pt; page-break-inside: avoid; }}
.copybox .ck {{ font-size: 8.5pt; font-weight: 700; color: {deep}; margin-bottom: 4pt; }}
.rung {{ font-size: 8.5pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .04em; margin: 10pt 0 2pt; }}
.muted {{ color: #5A607A; font-size: 9.6pt; }}
.inv {{ display: flex; align-items: baseline; gap: 10pt; border-top: 1pt solid {a}; margin-top: 12pt; padding-top: 8pt; }}
.inv span:first-child {{ font-size: 8.5pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .04em; }}
.inv b {{ font-family: Newsreader, serif; font-size: 15pt; font-weight: 500; }}
.inv .blank {{ display: inline-block; width: 46mm; border-bottom: 0.8pt solid #9AA0B8; height: 12pt; }}
.contact-line {{ margin-top: 10pt; font-size: 8.5pt; color: #5A607A; }}
.chip {{ font-size: 7.5pt; font-weight: 700; color: {deep}; border: 0.8pt solid {t40}; border-radius: 6pt; padding: 0 5pt; margin-left: 3pt; }}
.gap {{ display: inline-block; background: #EEF0F6; color: #8A90A8; font-size: 8.5pt; font-weight: 500; border-radius: 3pt; padding: 0 6pt; }}
.tbc {{ background: #F4F0E2; border-radius: 3pt; padding: 0 3pt; }}
.tbc-l {{ font-size: 7.5pt; font-weight: 700; color: #9A7B2F; text-transform: uppercase; letter-spacing: .04em; }}
.report1 .r-q {{ font-size: 10.5pt; margin-bottom: 8pt; }}
.rnum {{ display: flex; justify-content: space-between; gap: 8pt; padding: 4pt 0; border-bottom: 0.6pt solid #DCDFEC; font-size: 9.6pt; }}
.rfound {{ display: grid; grid-template-columns: 38mm 1fr; gap: 8pt; padding: 4pt 0; border-bottom: 0.6pt solid #DCDFEC; font-size: 9.6pt; }}
.score {{ font-family: Newsreader, serif; font-size: 13pt; margin-left: 6pt; }}
.score small {{ font-size: 8pt; color: #8A90A8; }}
ol.tight {{ margin: 0; padding-left: 16pt; }} ol.tight li {{ margin-bottom: 5pt; }}
.slide.tension {{ background: {deep}; color: #fff; }}
.slide.tension h2, .slide.tension .pts li {{ color: #fff; }}
.slide.tension .kick {{ color: {t40}; }}
.slide.tension .foot {{ color: rgba(255,255,255,.55); }}
.slide.tension .rule {{ background: {t40}; }}
.slide.tension .working {{ color: rgba(255,255,255,.7); }}
.bignum {{ display: flex; align-items: baseline; gap: 6mm; margin: 2mm 0 6mm; }}
.bignum b {{ font-family: Newsreader, serif; font-weight: 500; font-size: 60pt; line-height: 1; }}
.bignum span {{ font-size: 14pt; max-width: 120mm; }}
.said-big {{ font-family: Newsreader, serif; font-style: italic; font-size: 24pt; line-height: 1.3; margin: 0 0 8mm; max-width: 250mm; }}
.working {{ font-size: 11pt; color: #5A607A; margin-top: 5mm; max-width: 250mm; }}
.deck-t {{ font-size: 12pt; }} table.deck-t td {{ font-size: 12pt; }} table.deck-t td, table.deck-t th {{ padding: 2.6mm 3mm; }}
.deck-small {{ font-size: 12pt; margin: 3mm 0 0; }}
.me-line {{ display: flex; align-items: center; gap: 5mm; margin-top: 6mm; font-size: 13pt; }}
.me-line img {{ width: 18mm; height: 18mm; border-radius: 50%; object-fit: cover; }}
.level.rec {{ border: 1.6pt solid {a}; position: relative; }}
.recb {{ font-size: 9pt; font-weight: 700; color: #fff; background: {a}; display: inline-block; border-radius: 6pt; padding: 1pt 8pt; margin-bottom: 3mm; }}
.deck-contact {{ margin-top: 12mm; font-size: 12pt; color: #454B66; }}
.worth {{ text-align: center; margin: 2pt 0 8pt; }}
.worth .wk {{ font-size: 8.5pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .04em; }}
.worth .wf {{ font-family: Newsreader, serif; font-size: 30pt; line-height: 1.1; margin: 2pt 0; }}
.worth .ww {{ font-size: 8.6pt; color: #5A607A; max-width: 150mm; margin: 0 auto; }}
.fee-t {{ font-size: 8.6pt; }} table.fee-t td, table.fee-t th {{ padding: 3pt 4pt; }} .nowrap {{ white-space: nowrap; }}
.pay {{ font-size: 8.6pt; margin-top: 3pt; }}
.say {{ font-size: 9pt; margin-bottom: 4pt; }} .say.first {{ font-size: 10.5pt; font-weight: 700; }}
.say .sl {{ display: block; font-size: 7.5pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .04em; }}
.stop {{ font-size: 7.8pt; font-weight: 700; color: #B4462F; margin: 3pt 0; }}
.maths {{ font-size: 9pt; }} .maths div {{ margin-bottom: 3pt; }}
.answers3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8pt; }}
.ans {{ font-size: 8.3pt; }} .ans .aq {{ font-family: Newsreader, serif; font-size: 10.5pt; margin-bottom: 3pt; }}
.ap {{ margin-bottom: 2pt; font-size: 8.3pt; }} .a10 {{ margin-top: 3pt; font-size: 8pt; color: #454B66; }}
.phases {{ display: grid; gap: 8pt; }}
.phases .phase {{ border-top: 2.4pt solid {a}; padding-top: 5pt; font-size: 9.6pt; }}
.phases .phase .k {{ font-size: 8pt; font-weight: 700; color: #6A6F88; }} .phases .ms {{ margin-top: 3pt; font-size: 8.8pt; }}
.doc-head .for.private {{ color: #B4462F; }}
ol.todo {{ list-style: none; padding-left: 0; }} ol.todo li {{ position: relative; padding-left: 16pt; }}
ol.todo li::before {{ content: ""; position: absolute; left: 0; top: 3pt; width: 7pt; height: 7pt; border: 1pt solid {deep}; border-radius: 1.5pt; }}
h2, h3, h3.sub, .sub, .stagehead {{ break-after: avoid; }} table.t tr:first-child {{ break-after: avoid; }}
.pf-hero {{ display: grid; grid-template-columns: 58mm 1fr; gap: 10mm; align-items: center; margin-bottom: 8mm; }}
.pf-hero.solo, .sl-me.solo {{ grid-template-columns: 1fr; }}
.pf-photo img, .pf-photo svg {{ width: 58mm; height: 58mm; object-fit: cover; border-radius: 4pt; display: block; }}
.pf-photo.big img, .pf-photo.big svg {{ width: 80mm; height: 80mm; }}
.pf-name {{ font-family: Newsreader, serif; font-size: 22pt; line-height: 1.1; }}
.pf-practice {{ font-size: 10pt; font-weight: 600; color: #6A6F88; margin-top: 2pt; }}
.pf-head {{ font-family: Newsreader, serif; font-weight: 500; font-size: 21pt; line-height: 1.2; margin: 8pt 0 6pt; border: 0; }}
.pf-one {{ font-size: 11pt; color: #454B66; }}
.pf-nums {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8pt; border-top: 1pt solid {t40}; border-bottom: 1pt solid {t40}; padding: 8pt 0; margin-bottom: 8pt; }}
.pf-nums .pn b {{ display: block; font-family: Newsreader, serif; font-weight: 500; font-size: 20pt; color: {deep}; }}
.pf-nums .pn span {{ font-size: 8.8pt; color: #454B66; }}
.pf-top {{ font-size: 8.5pt; font-weight: 600; color: #6A6F88; border-bottom: 0.8pt solid {t40}; padding-bottom: 4pt; margin-bottom: 6pt; }}
.pf-stages {{ display: grid; gap: 8pt; font-size: 9pt; }} .pf-stages p {{ margin: 2pt 0 0; }}
.pf-case {{ display: grid; grid-template-columns: 1fr 52mm; gap: 8mm; background: {t10}; border-left: 3pt solid {a}; padding: 10pt 12pt; margin: 12pt 0; page-break-inside: avoid; }}
.pf-case .k {{ font-size: 8pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .05em; margin-bottom: 4pt; }}
.pf-big b {{ display: block; font-family: Newsreader, serif; font-weight: 500; font-size: 28pt; line-height: 1.05; color: {deep}; }}
.pf-big span {{ font-size: 9pt; }}
.qby {{ font: 600 8.5pt Manrope; color: #6A6F88; font-style: normal; margin-top: 3pt; }}
.pf-talks {{ display: grid; gap: 10pt; }}
.pf-talk {{ border-top: 1.6pt solid {a}; padding-top: 6pt; page-break-inside: avoid; }}
.pf-talk h3 {{ font-family: Newsreader, serif; font-weight: 500; font-size: 14pt; margin: 0 0 3pt; }}
.pf-talk p {{ margin: 0 0 3pt; font-size: 9.6pt; }} .pf-formats {{ margin-top: 3pt; }} .pf-formats .chip {{ margin: 0 4pt 0 0; }}
.pf-contact {{ margin-top: 14pt; background: {deep}; color: #fff; border-radius: 4pt; padding: 10pt 14pt; display: grid; grid-template-columns: repeat(3, 1fr); gap: 6pt 12pt; font-size: 9pt; }}
.pf-contact .pf-cname {{ grid-column: span 3; font-family: Newsreader, serif; font-size: 15pt; }}
.pf-contact .pf-cname span {{ font: 600 9pt Manrope; margin-left: 8pt; opacity: .8; }}
.pf-contact div span {{ display: block; font-size: 7.5pt; opacity: .7; text-transform: uppercase; letter-spacing: .05em; }}
.sl-me {{ display: grid; grid-template-columns: 82mm 1fr; gap: 14mm; align-items: center; height: 100%; }}
.fill {{ display: inline-block; border-bottom: 1.2pt solid {a}; min-width: 40mm; padding: 0 4pt; color: {deep}; font-weight: 700; }}
.fill i {{ display: block; font: italic 7pt Manrope; color: #B4462F; }}
.ng-deal {{ display: grid; grid-template-columns: 40mm 1fr; gap: 7pt 12pt; border: 1.2pt solid {deep}; border-radius: 6pt; padding: 12pt 14pt; margin-bottom: 8pt; }}
.ng-k {{ font-size: 8pt; font-weight: 700; color: {deep}; text-transform: uppercase; letter-spacing: .05em; }}
.ng-fee {{ font-family: Newsreader, serif; font-size: 18pt; font-weight: 500; }}
.ng-say {{ font-family: Newsreader, serif; font-style: italic; font-size: 12pt; margin-top: 3pt; }}
.ng-qs {{ display: grid; grid-template-columns: 1fr 1fr; gap: 7pt; }}
.ng-q {{ border: 0.8pt solid {t40}; border-radius: 5pt; padding: 7pt 9pt; font-size: 8.8pt; page-break-inside: avoid; }}
.ng-qq {{ font-family: Newsreader, serif; font-size: 11pt; margin-bottom: 3pt; }} .ng-qq .rnum {{ margin-right: 5pt; }}
.ng-a {{ margin: 3pt 0; }} .ng-t {{ font-size: 8.4pt; color: #454B66; }}
.ng-ladder {{ padding-left: 16pt; }} .ng-ladder li {{ margin-bottom: 5pt; }} .ng-ladder li span {{ display: block; font-size: 9pt; color: #5A607A; }}
.ng-ladder li.never {{ color: #B4462F; list-style: none; margin-left: -16pt; margin-top: 8pt; }}
.rt-res {{ display: grid; gap: 10pt; margin-bottom: 6pt; }}
.rt-res .k {{ font-size: 8.5pt; font-weight: 700; color: #6A6F88; }}
.rt-ba span {{ font-size: 12pt; color: #6A6F88; text-decoration: line-through; margin-right: 6pt; }}
.rt-ba b {{ font-family: Newsreader, serif; font-weight: 500; font-size: 30pt; color: {deep}; }}
.rt-cost {{ margin-top: 4pt; font-weight: 700; color: #B4462F; font-size: 9pt; }}
.rt-opts {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8pt; }}
.rt-opt {{ border: 1pt solid {t40}; border-radius: 6pt; padding: 10pt; font-size: 9pt; page-break-inside: avoid; }}
.rt-opt.rec {{ border: 1.8pt solid {a}; }}
.rt-opt .nm {{ font-family: Newsreader, serif; font-size: 17pt; }} .rt-opt .ln {{ color: #454B66; margin-bottom: 4pt; }}
.rt-opt .fee {{ font-weight: 700; font-size: 11pt; margin: 4pt 0; color: {deep}; }}
.rt-year {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 4pt; }}
.rt-year .m {{ border-top: 2pt solid {t40}; padding-top: 3pt; font-size: 7.6pt; }} .rt-year .m.q {{ border-top-color: {a}; }}
.rt-year span {{ display: block; color: #5A607A; }} .rt-year .rv {{ color: {deep}; font-weight: 700; }} .rt-year .im {{ color: #1C2140; }}
.rt-q {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6pt 12pt; margin-top: 8pt; font-size: 8.8pt; }} .rt-q b {{ color: {deep}; }}
.rt-accept {{ border: 1pt solid {deep}; border-radius: 6pt; padding: 10pt 12pt; margin-top: 10pt; }}
.rt-accept .k {{ font-size: 8pt; font-weight: 700; color: {deep}; text-transform: uppercase; margin-bottom: 8pt; }}
.rt-path {{ display: flex; gap: 6pt; margin: 4pt 0 8pt; }} .rt-path span {{ border: 1pt solid {t40}; border-radius: 12pt; padding: 2pt 9pt; font-size: 9pt; }}
.rt-path span.on {{ background: {deep}; color: #fff; border-color: {deep}; font-weight: 700; }}
.slide.dense h2 {{ font-size: 25pt; margin-bottom: 5mm; max-width: 280mm; }} .slide.dense table.deck-t td {{ font-size: 10.5pt; padding: 1.7mm 3mm; }}
.slide.dense .deck-small {{ font-size: 10.5pt; margin-top: 2mm; }} .slide.dense .me-line {{ margin-top: 4mm; font-size: 11.5pt; }}
.slide.fd h2 {{ font-size: 32pt; margin-bottom: 9mm; max-width: 268mm; }}
.slide.fd .cols p {{ font-size: 18pt; }} .slide.fd .cols {{ margin-top: 8mm; }} .slide.fd .cols .k {{ font-size: 13pt; }}
.slide.fd table.deck-t td {{ font-size: 15pt; }} .slide.fd .pts li {{ font-size: 20pt; }} .slide.fd .cols p.deck-small {{ font-size: 14pt; }}
.cols.two {{ grid-template-columns: repeat(2, 1fr); }}
.slide.fd .pts.small li {{ font-size: 14pt; margin-bottom: 3mm; }}
.fd-ex {{ max-width: 284mm; margin-bottom: 4mm; }} .fd-ex svg {{ max-height: 58mm; display: block; }}
.slide.fd .fd-ex + .cols {{ margin-top: 5mm; }} .slide.fd .fd-ex + .cols p {{ font-size: 15pt; }}
.fd-lab {{ font-size: 11pt; font-weight: 700; color: #454B66; margin-bottom: 2mm; }}
.fd-src {{ font-size: 10pt; color: #6A6F88; margin-top: 2mm; }}
.fd-lines {{ font-size: 21pt; line-height: 1.4; padding-left: 8mm; margin: 0 0 7mm; }} .fd-lines li {{ margin-bottom: 3mm; }}
.fd-lines li span {{ display: block; font-size: 13pt; color: #6A6F88; }}
.fd-rec {{ display: grid; grid-template-columns: 1fr 105mm; gap: 14mm; align-items: start; }}
.fd-when {{ font-family: Newsreader, serif; font-size: 34pt; margin-bottom: 2mm; }}
.fd-ask {{ font-size: 25pt; line-height: 1.4; border-left: 3pt solid {a}; padding-left: 8mm; margin: 0 0 9mm; max-width: 230mm; }}
.nd-pr {{ font-family: Newsreader, serif; font-size: 40pt; line-height: 1.05; color: {deep}; }}
.nd-date {{ font-size: 12pt; font-weight: 600; color: #454B66; margin: 4pt 0 10pt; }}
.nd-say {{ font-family: Newsreader, serif; font-size: 15pt; line-height: 1.4; background: {t10}; border-left: 3pt solid {a}; padding: 10pt 14pt; margin-bottom: 8pt; }}
.nd-tiles {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 8pt; }}
.nd-tiles b {{ display: block; font-family: Newsreader, serif; font-weight: 500; font-size: 20pt; line-height: 1.1; color: {deep}; }}
.nd-tiles span {{ font-size: 8.4pt; color: #454B66; }}
.nd-three {{ border: 1pt solid {t40}; border-radius: 6pt; padding: 8pt 12pt; margin: 10pt 0; page-break-inside: avoid; }}
.nd-three .k, .nd-block .k {{ font-size: 8.5pt; font-weight: 700; color: {deep}; }}
.nd-chain {{ display: flex; gap: 5pt; margin: 8pt 0; }}
.nd-chain div {{ flex: 1; background: {t10}; border-radius: 5pt; padding: 8pt; }}
.nd-chain b {{ display: block; font-family: Newsreader, serif; font-weight: 500; font-size: 19pt; color: {deep}; }} .nd-chain span {{ font-size: 8.4pt; }}
.nd-block {{ border-top: 2pt solid {a}; padding: 8pt 0 6pt; margin-bottom: 10pt; page-break-inside: avoid; }} .nd-block h2 {{ margin: 0 0 4pt; }}
.nd-week {{ display: grid; grid-template-columns: 17mm 1fr 45mm; gap: 8pt; border-top: 0.8pt solid {t40}; padding: 7pt 0; font-size: 8.8pt; page-break-inside: avoid; }}
.nd-w {{ font-weight: 700; color: {deep}; }} .nd-w i {{ font-style: normal; font-weight: 500; color: #6A6F88; }}
.nd-f {{ font-family: Newsreader, serif; font-size: 12pt; margin-bottom: 3pt; }}
.nd-tr {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3pt 10pt; }}
.nd-done {{ background: {t10}; border-radius: 5pt; padding: 6pt 8pt; font-size: 8.4pt; }}
.box {{ display: inline-block; width: 8pt; height: 8pt; border: 1pt solid {deep}; border-radius: 1.5pt; margin-right: 5pt; vertical-align: -1pt; }}
table.nd-hours td:first-child {{ width: 18mm; font-size: 13pt; }}
.nd-track {{ font-size: 7.6pt; table-layout: fixed; }} table.nd-track th {{ font-size: 5.8pt; padding: 3pt 1.5pt; vertical-align: bottom; letter-spacing: -0.01em; }}
.nd-done .muted {{ font-size: 7.6pt; margin-top: 3pt; }}
table.nd-track td {{ height: 16pt; border: 0.6pt solid {t40}; padding: 2pt 3pt; }} table.nd-track th:first-child {{ width: 14%; }} table.nd-track th:nth-child(2) {{ width: 13%; }} table.nd-track th:last-child {{ width: 13%; }}
table.nd-ck td {{ height: 22pt; }} table.nd-ck th:last-child {{ width: 36%; }}
.nd-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6pt; font-size: 8.4pt; }}
.nd-grid > div {{ border-top: 3pt solid {t40}; background: #FAFAFD; padding: 5pt 7pt; }} .nd-grid .b1 {{ border-top-color: {a}; }} .nd-grid .b2 {{ border-top-color: {deep}; }}
.ol-thesis {{ font-family: Newsreader, serif; font-size: 14pt; line-height: 1.45; }}
.ol-nums {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12pt; border-top: 1.4pt solid {a}; border-bottom: 0.8pt solid {t40}; padding: 10pt 0; margin: 10pt 0; }}
.ol-nums b {{ display: block; font-family: Newsreader, serif; font-weight: 500; font-size: 30pt; line-height: 1.1; color: {deep}; }} .ol-nums span {{ font-size: 9pt; }}
.ol-do {{ font-size: 11.5pt; padding-left: 16pt; }} .ol-do li {{ margin-bottom: 6pt; }}
.ol-ex {{ border-top: 1.4pt solid {a}; padding-top: 6pt; margin: 8pt 0 10pt; page-break-inside: avoid; }} .ol-ex svg {{ max-height: 58mm; }}
.ol-ex.one b {{ font-family: Newsreader, serif; font-weight: 500; font-size: 38pt; line-height: 1; color: {deep}; margin-right: 10pt; }}
.ol-lab {{ font-weight: 700; font-size: 9pt; margin-bottom: 4pt; }} .ol-src {{ font-size: 8pt; color: #6A6F88; margin-top: 4pt; }}
.ol-pull {{ font-family: Newsreader, serif; font-size: 16pt; line-height: 1.4; border-left: 3pt solid {a}; padding-left: 12pt; margin: 6pt 0 12pt; }}
.ol-q {{ display: grid; grid-template-columns: 1fr 64mm 1fr; align-items: center; gap: 8pt; margin: 4pt 0 12pt; text-align: center; }}
.ol-q span {{ font-weight: 700; color: {deep}; border-top: 2pt solid {a}; padding-top: 6pt; }}
.ol-q div {{ background: {deep}; color: #fff; border-radius: 5pt; padding: 10pt; font-family: Newsreader, serif; font-size: 12.5pt; line-height: 1.3; }}
.ol-q i {{ display: block; font: 600 7.6pt Manrope; opacity: .8; margin-bottom: 4pt; }}
.ol-sc h2, .ol-ag h2 {{ font-size: 14pt; margin: 0 0 5pt; }} .ol-about {{ margin-top: 20pt; border-top: 1pt solid {t40}; padding-top: 12pt; }} .ol-sc {{ border-top: 1pt solid {t40}; padding-top: 7pt; }}
.pip {{ display: inline-block; width: 15pt; height: 15pt; line-height: 15pt; text-align: center; border: 0.8pt solid {t40}; border-radius: 50%; font-size: 8pt; margin-left: 4pt; }}
.ol-band {{ font-family: Newsreader, serif; font-size: 18pt; color: {deep}; }}
.ol-bio {{ display: flex; gap: 14pt; align-items: flex-start; }} .ol-bio img {{ width: 34mm; height: 34mm; object-fit: cover; border-radius: 4pt; }}
.cover .ol-face {{ width: 20mm; height: 20mm; object-fit: cover; border-radius: 50%; display: block; margin-bottom: 6pt; }}
.flag-line {{ font-size: 9pt; font-weight: 700; color: #B4462F; margin-bottom: 4pt; }}
.short {{ font-size: 9pt; font-weight: 600; color: {deep}; margin-top: 4pt; }}

/* ---------- the book ---------- */
.divider {{ page: divider; width: 210mm; height: 297mm; position: relative; background: {t10}; page-break-before: always; page-break-after: always; }}
.divider .day {{ position: absolute; left: 22mm; bottom: 40mm; }}
.divider .day .d {{ font-size: 11pt; font-weight: 700; color: {deep}; }}
.divider .day h1 {{ font-size: 46pt; line-height: 1.04; margin-top: 6pt; }}
.toc {{ page-break-after: always; }}
.toc h1 {{ font-size: 30pt; margin-bottom: 16pt; }}
.toc .row {{ padding: 5pt 0; font-size: 11pt; }}
.toc .row a {{ display: block; color: #151B42; text-decoration: none; }}
.toc .row a::after {{ content: leader(dotted) " " target-counter(attr(href), page); font-weight: 700; color: {deep}; }}
.toc .day {{ font-size: 8.5pt; font-weight: 700; color: {deep}; margin-top: 12pt; }}

@media screen {{
  body {{ background: #E9EBF3; padding: 18px 0 40px; }}
  .sheet {{ width: 210mm; margin: 0 auto 18px; background: #fff; padding: 22mm 20mm; box-shadow: 0 1px 2px rgba(21,27,66,.08), 0 12px 32px -12px rgba(21,27,66,.22); }}
  .sheet.onepage {{ padding: 15mm 16mm; }}
  .cover, .slide, .divider {{ margin: 0 auto 18px; box-shadow: 0 1px 2px rgba(21,27,66,.08), 0 12px 32px -12px rgba(21,27,66,.22); }}
  .meta-strings {{ display: none; }}
}}
"""


def t(s) -> str:
    """Escaped text with [placeholders] highlighted."""
    e = html.escape(str(s or ""))
    return BRACKET.sub(lambda m: '<span class="pause">pause</span>' if m.group(0).lower() == "[pause]" else f'<span class="ph">{m.group(0)}</span>', e)


def paras(v) -> str:
    return "".join(f"<p>{t(p)}</p>" for p in (v if isinstance(v, list) else [v]) if str(p or "").strip())


def cparas(v) -> str:
    """Paragraphs for a page that never shows a gap: cleaned and escaped once (tclean)."""
    return "".join(f"<p>{tclean(x)}</p>" for p in (v if isinstance(v, list) else [v]) for x in str(p or "").splitlines() if x.strip())


def cmail(d, v) -> str:
    """An email's body, signed once: the writer often signs it already."""
    text = " ".join(str(x or "") for x in (v if isinstance(v, list) else [v]))
    return cparas(v) + (f"<p>{t(d.name)}</p>" if d.name and d.name.lower() not in text[-60:].lower() else "")


def cbullets(v, cls="clean") -> str:
    return f'<ul class="{cls}">' + "".join(f"<li>{tclean(i)}</li>" for i in v or [] if str(i or "").strip()) + "</ul>" if v else ""


def bullets(v, cls="clean") -> str:
    return f'<ul class="{cls}">' + "".join(f"<li>{t(i)}</li>" for i in v or [] if str(i or "").strip()) + "</ul>" if v else ""


def nice_date(iso: str) -> str:
    try:
        d = date.fromisoformat(str(iso)[:10])
        return f"{d.day} {d.strftime('%B %Y')}"
    except ValueError:
        return str(iso or "")


def nice_month(when: str) -> str:
    """A fact's date as written in the brief: 14 March 2026, March 2026 or 2026."""
    w = str(when or "").strip()
    try:
        if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", w):
            return nice_date(w)
        if re.fullmatch(r"\d{4}-\d{1,2}", w):
            return date(int(w[:4]), int(w.split("-")[1]), 1).strftime("%B %Y")
    except ValueError:
        pass
    return w


def short_date(iso: str) -> str:
    try:
        d = date.fromisoformat(str(iso)[:10])
        return f"{d.day} {d.strftime('%b')}"
    except ValueError:
        return ""


class Doc:
    """Everything a renderer needs: the feature, the version, the practice, pictures, sources numbering."""

    def __init__(self, f, version, inputs, k, pal, images, dream, docs, part=None):
        self.f, self.v, self.inputs, self.k, self.pal, self.img, self.dream, self.docs = f, version, inputs, k, pal, images, dream, docs
        self.part = part              # one shareable part on its own (the origin kit's one-page story), or the whole
        self.target = "screen"        # "pdf" when printed: a PDF never mixes A4 pages and slides
        self.out = version.get("outputs") or {}
        self.src_order = []
        self.src = {s["id"]: s for s in version.get("sources") or []}

    def sup(self, sid) -> str:
        """The footnote number of a fact's source: one number per page, however many facts come from it."""
        if sid not in self.src:
            return ""
        url = self.src[sid]["url"]
        if url not in self.src_order:
            self.src_order.append(url)
        return f'<sup class="src">{self.src_order.index(url) + 1}</sup>'

    def sources(self) -> str:
        if not self.src_order:
            return ""
        by_url = {}
        for s in self.src.values():
            by_url.setdefault(s["url"], s)

        def item(u):
            s = by_url.get(u) or {}
            bits = [t(s.get("publisher") or s.get("host") or "")]
            if s.get("title"):
                bits.append(f"“{t(s['title'])}”")
            if s.get("date"):
                bits.append(t(nice_month(s["date"])) + (" (old)" if s.get("old") and self.f["key"] != "outlook" else ""))
            if s.get("wiki"):
                bits.append("a wiki, used only where nothing better was found")
            return f'<li>{", ".join(b for b in bits if b)}. <a href="{html.escape(u, quote=True)}">{html.escape(u)}</a></li>'
        items = "".join(item(u) for u in self.src_order if u)
        return f'<div class="sources"><b>Sources</b> (public pages, checked when this was written)<ol>{items}</ol></div>'

    @property
    def name(self):
        return self.k.get("name") or ""

    @property
    def practice(self):
        return self.k.get("practice") or ""

    def contact_line(self) -> str:
        from app.domain.event import chain
        return chain.contact_line(self.k)          # every channel the profile holds, each once

    def photo(self):
        return self.img.get("photo")

    def for_line(self) -> str:
        c = self.dream.get("company")
        if self.f["key"] in ("client_brief", "meeting_brief"):
            return "Private: for your preparation only"      # never "Prepared for" the company: it is never sent to them
        if self.f["key"] in ("proposal", "findings"):
            return _prepared_for(self)
        if self.f["key"] == "engagement_plan":
            return "Client-facing documents, and your own"
        if self.f["key"] == "outlook":
            return "Industry outlook"
        if self.f.get("private"):
            return "Private: for your eyes only"
        if c and ("dream_client" in (self.f.get("reads") or []) or self.f.get("dream")):
            return f"Prepared for {c}"
        return self.f["name"]                             # never an event label ("Day 4") on a document


# ---------------- sections, by kind ----------------

def section(d: Doc, o, s, n=None) -> str:
    v = d.out.get(o["key"], {}).get(s["key"])
    if v in (None, "", [], {}):
        return ""
    title = s["title"]
    h = f'<h2>{f"<span class=n>{n}</span>" if n else ""}{t(title)}</h2>' if title else ""
    kind = s["kind"]
    if kind == "para":
        body = paras(v)
    elif kind == "bullets":
        body = bullets(v)
    elif kind == "quote":
        body = f'<div class="quote">{t(v)}</div>'
    elif kind == "facts":
        body = '<div class="grid2">' + "".join(f'<div class="tile">{t(x["text"])}{d.sup(x.get("source"))}</div>' for x in v) + "</div>"
    elif kind == "qa":
        cols = V.rail(len(v), d.pal)
        body = "".join(f'<div class="qa"><div class="dot" style="background:{c}; color:{"#fff" if V.contrast(c, "#fff") > 3 else "#151B42"}">{i + 1}</div><div>'
                       f'<div class="q">{t(x.get("q"))}</div>' + (f'<div class="w"><b>Why:</b> {t(x.get("why"))}</div>' if x.get("why") else "")
                       + (f'<div class="w"><b>Listen for:</b> {t(x.get("listen"))}</div>' if x.get("listen") else "") + "</div></div>"
                       for i, (x, c) in enumerate(zip(v, cols)))
    elif kind == "pairs":
        a, b = (s.get("cols") or ["", ""])[:2]
        body = (f'<table class="t"><tr><th>{t(a)}</th><th>{t(b)}</th></tr>' + "".join(f'<tr><td style="width:42%">{t(x.get("a"))}</td><td>{t(x.get("b"))}</td></tr>' for x in v) + "</table>")
    elif kind == "steps":
        body = '<div class="grid3">' + "".join(f'<div class="card"><h3>{t(x.get("title"))}</h3><p>{t(x.get("text"))}</p></div>' for x in v) + "</div>"
    elif kind == "rows":
        cols = s.get("cols") or []
        body = (f'<table class="t"><tr>' + "".join(f"<th>{t(c)}</th>" for c in cols) + "</tr>"
                + "".join("<tr>" + "".join(f'<td{" class=wk" if j == 0 and str(c).startswith("Week") else ""}>{t(c)}</td>' for j, c in enumerate(r)) + "</tr>" for r in v)
                + "</table>")
    elif kind == "lines":
        body = "".join(f'<div class="callout"><div class="tile k" style="background:none;padding:0">{t(x.get("label"))}</div>{t(x.get("text"))}</div>'
                       if s["key"] in ("rules", "walkaway") else f'<p><b>{t(x.get("label"))}.</b> {t(x.get("text"))}</p>' for x in v)
    elif kind == "levels":
        body = levels_html(v)
    else:
        body = paras(v) if isinstance(v, (str, list)) else ""
    return f'<div class="sec">{h}{body}</div>'


def levels_html(levels) -> str:
    if not levels:
        return '<p class="ph">[add your three levels and fees in Settings › Levels]</p>'
    return '<div class="levels">' + "".join(
        f'<div class="level"><div class="ln">Level {lv["n"]}</div><div class="nm">{t(lv["name"])}</div>'
        f'<div class="fee">{t(lv["fee"])}</div><div class="per">{"a month" if lv.get("monthly") else "for the engagement"}</div>'
        + (f'<div class="gets">{t(lv["gets"])}</div>' if lv.get("gets") else "") + "</div>" for lv in levels) + "</div>"


# ---------------- page pieces ----------------

def cover(d: Doc, title: str, sub: str) -> str:
    art = d.img.get("cover")
    pic = f'<img src="{art}" alt="">' if art else V.cover_pattern(d.pal, seed=d.f["n"])
    logo = f'<img class="logo" src="{d.img["logo"]}" alt="">' if d.img.get("logo") else ""
    return (f'<section class="cover"><div class="art">{pic}</div><div class="band"></div><div class="body">'
            f'<div class="for">{t(d.for_line())}</div><h1{" class=l2" if len(str(title)) > 90 else " class=l1" if len(str(title)) > 55 else ""}>{t(title)}</h1><div class="sub">{t(sub)}</div></div>'
            f'<div class="foot"><div><b>{t(d.name)}</b>{t(d.practice)}</div><div style="text-align:right">{logo}<div>{made(d)}</div></div></div></section>')


def made(d: Doc) -> str:
    m = d.v.get("made_at") or now()
    if isinstance(m, datetime):              # stored in UTC; the participants are in India
        m = (m if m.tzinfo else m.replace(tzinfo=timezone.utc)).astimezone(ZoneInfo("Asia/Kolkata"))
    return nice_date(m.isoformat() if hasattr(m, "isoformat") else str(m))


def head(d: Doc, title: str, sub: str = "") -> str:
    return (f'<div class="doc-head"><div class="for">{t(d.for_line())}</div><h1>{t(title)}</h1>'
            + (f'<div class="sub">{t(sub)}</div>' if sub else "") + "</div>")


def slide(d: Doc, kick: str, inner: str, n: int, total: int, cls="", strip=None) -> str:
    side = ""
    if strip is not None:
        art = d.img.get("cover")
        side = (f'<div class="strip"><img src="{art}" alt="" style="object-position:{strip}% 50%"></div>' if art
                else f'<div class="strip">{V.cover_pattern(d.pal, w=400, h=700, seed=n)}</div>')
        cls = (cls + " side").strip()
    m = re.search(r"<h2[^>]*>(.*?)</h2>", inner, flags=re.S)
    if m and len(re.sub(r"<[^>]+>", "", m.group(1))) > 85 and "dense" not in cls:      # a long headline takes a smaller size, so the rest fits
        cls = (cls + " long").strip()
    return (f'<section class="slide {cls}">{side}<div class="rule"></div>' + (f'<div class="kick">{t(kick)}</div>' if kick else "") + inner
            + f'<div class="foot"><span>{t(" · ".join(x for x in (d.practice or d.name, d.dream.get("company") if d.f["key"] != "profile_pack" else "") if x))}</span><span>{n} of {total}</span></div></section>')


def slide_points(v: dict) -> str:
    v = v or {}
    return f'<h2>{t(v.get("headline"))}</h2>' + (f'<ul class="clean pts">' + "".join(f"<li>{t(p)}</li>" for p in v.get("points") or []) + "</ul>" if v.get("points") else "")


def title_slide(d: Doc, title: str, sub: str, total: int) -> str:
    art = d.img.get("cover")
    pic = f'<img src="{art}" alt="">' if art else V.cover_pattern(d.pal, seed=d.f["n"])
    return (f'<section class="slide title"><div class="art">{pic}</div><div class="fade"></div><div class="tx"><div class="kick" style="margin:0">{t(d.for_line())}</div>'
            f'<h1{" class=l2" if len(str(title)) > 105 else " class=l1" if len(str(title)) > 60 else ""}>{t(title)}</h1><div style="font-size:13pt;color:#454B66">{t(sub)}</div>'
            f'<div style="margin-top:12mm;font-size:11pt"><b class="serif" style="font-size:15pt;font-weight:600">{t(d.name)}</b><br>{t(d.practice)}</div></div>'
            f'<div class="band"></div></section>')


def script_page(d: Doc, title: str, v, speak=True, kind="spoken") -> str:
    text = " ".join(str(p) for p in (v or []))
    secs = round(len(text.split()) / 2.4)
    return (f'<section class="doc sheet">{head(d, title, "")}<div class="time">About {secs} seconds, read aloud</div>'
            f'<div class="script" style="margin-top:10pt">{paras(v)}</div></section>')


# ---------------- each feature ----------------

def one_stop(page: str) -> str:
    """Never two full stops: a sentence set into another keeps its own. Three dots stay, and so does anything inside a tag."""
    return re.sub(r"(<[^>]*>)|(?<![.\s])\.\.(?=\s|<|$|”)", lambda m: m.group(1) or ".", page)


def body(d: Doc) -> str:
    """The whole feature: every document it makes, in order."""
    from app.domain.event.features import is_older
    fn = r_saved if d.out and is_older(d.f["key"], d.v) else RENDER.get(d.f["key"], generic)
    inner = one_stop(fn(d))
    return inner + ("" if getattr(d, "sourced", False) else d.sources())


SAVED_SKIP = {"url", "source", "n", "fee_paise", "view", "own", "headline_of"}


def r_saved(d: Doc) -> str:
    """A document made before its contents changed (features.SHAPE_NOW): everything in it, plainly, so nothing anyone wrote is lost."""
    label = lambda s: str(s or "").replace("_", " ").strip().capitalize()

    def show(v) -> str:
        if isinstance(v, dict):
            rows = [(a, b) for a, b in v.items() if a not in SAVED_SKIP and b not in (None, "", [], {}, False)]
            return "".join(f"<p><b>{t(label(a))}:</b> {t(b)}</p>" if not isinstance(b, (list, dict)) else f"<p><b>{t(label(a))}</b></p>{show(b)}" for a, b in rows)
        if isinstance(v, list):
            if all(isinstance(x, list) for x in v) and v:
                return '<table class="t">' + "".join("<tr>" + "".join(f"<td>{t(x)}</td>" for x in r) + "</tr>" for r in v) + "</table>"
            if any(isinstance(x, dict) for x in v):
                return "".join(f'<div class="card" style="margin-bottom:6pt">{show(x)}</div>' for x in v if x)
            return paras(v) if len(v) == 1 else bullets(v)
        return f"<p>{t(v)}</p>"
    note = ('<div class="notes">This was made before the update of 15 December. Press "Write it again" for the new version; this one is kept.</div>' if d.target == "screen" else "")
    return note_in(d, note, "".join(f"<h2>{t(label(a))}</h2>{show(b)}" for o in d.out.values() if isinstance(o, dict)
                                    for a, b in o.items() if a not in SAVED_SKIP and b not in (None, "", [], {}, False)))


def note_in(d: Doc, note: str, inner: str) -> str:
    return f'<section class="doc sheet">{head(d, d.f["name"], d.dream.get("company") or "")}{note}{inner}</section>'


def generic(d: Doc) -> str:
    out = []
    for i, o in enumerate(d.f["outputs"]):
        if o["layout"] == "text":
            out.append(script_page(d, o["title"], d.out.get(o["key"], {}).get("script")))
            continue
        if i == 0 and o["layout"] in ("a4",) and not d.f.get("private"):
            out.append(cover(d, o["title"], d.f["purpose"]))
        secs = "".join(section(d, o, s) for s in o["sections"])
        out.append(f'<section class="doc sheet">{head(d, o["title"])}{secs}</section>')
    return "".join(out)


def _script_with_line(v, line: str) -> str:
    """Spoken paragraphs, with their sentence in bold and the [pause] shown as a mark."""
    out, el, done = [], t(line) if line else "", False
    for p in v if isinstance(v, list) else [v]:
        if not str(p or "").strip():
            continue
        e = t(p)
        if el and not done and el in e:
            e, done = e.replace(el, f"<b>{el}</b>", 1), True
        out.append(f"<p>{e}</p>")
    return "".join(out)


def r_origin(d: Doc) -> str:
    """The Origin Story Kit, A to H."""
    from app.domain.event import origin
    sp, pg, use = d.out.get("spoken", {}), d.out.get("page", {}), d.out.get("use", {})
    first = (d.name.split() or [""])[0]
    h = lambda letter, title: f'<h2><span class=n>{letter}</span>{t(title)}</h2>'
    n = origin.spoken_words(sp.get("script"))
    private = '<div class="for">Private: for you only</div>'
    send = origin.before_send(d.k, bool(d.photo()), pg, d.inputs)
    kit = (f'<section class="doc sheet"><div class="doc-head">{private}<h1>Your Origin Story Kit</h1></div>'
           + (f'<div class="kit-intro">{t(first)}, this is your story, ready to use tomorrow morning.</div>' if first else "")
           + f'<div class="sec">{h("A", "Your 60-second story")}<div class="time">{n} words · about {origin.seconds(n)} seconds out loud</div>'
           f'<div class="script" style="margin-top:10pt">{_script_with_line(sp.get("script"), sp.get("line"))}</div></div>'
           f'<div class="sec">{h("B", "Your one-page story")}<p>It is on the next page, ready to print or send as it is, for example to a host before you speak.</p>'
           + (f'<div class="callout"><b>Before you send it</b>{bullets(send)}</div>' if send else "")
           + "</div></section>")
    # The one-page story can go to anyone as it is: no kit labels, no workshop marks, no stand-in picture (standards 2, 8, 9).
    photo = f'<img class="photo" src="{d.photo()}" alt="">' if d.photo() else ""
    paras_ = "".join(f'<div class="op-sec"><h3>{t(title)}</h3>{paras(pg.get(key))}</div>'
                     for key, title in (("problem", "The problem I kept seeing"), ("moment", "The moment it became clear"), ("why_now", "Why I do this now"))
                     if pg.get(key))
    figure = (f'<div class="figure"><div class="big">{t(pg.get("figure"))}</div><div class="cap">{t(pg.get("caption"))}</div></div>'
              if pg.get("figure") else "")
    from app.domain.event import chain
    contact = [v for _, v in chain.contacts(d.k)]
    page = (f'<section class="doc sheet onepage">'
            f'<div class="op-head"><div><div class="who">{t(d.name)}</div>'
            + (f'<div class="help">{t(pg.get("help_line"))}</div>' if pg.get("help_line") else "") + f'</div>{photo}</div>'
            f'<div class="pull" style="margin-top:4pt;border-top:none;padding-top:2pt">{t(pg.get("sentence"))}</div>{paras_}{figure}'
            '<div class="contact">' + (f'<span><b>{t(d.practice)}</b></span>' if d.practice else "")
            + "".join(f"<span>{t(c)}</span>" for c in contact) + "</div></section>")
    if d.part == "page":
        return page
    rows = use.get("where") or []
    cols = ["Situation", "Which version", "How long", "How to lead in", "How to hand over"]
    table = ('<table class="t use"><tr>' + "".join(f"<th>{c}</th>" for c in cols) + "</tr>"
             + "".join("<tr>" + "".join(f"<td>{t(c)}</td>" for c in (list(r) + [""] * 5)[:5]) + "</tr>" for r in rows) + "</table>")
    versions = (f'<section class="doc sheet"><div class="doc-head">{private}</div><div class="sec">{h("C", "Your 20-second version")}<div class="script">{paras(sp.get("short"))}</div></div>'
                f'<div class="sec">{h("D", "Your one-liner")}<div class="quote">{t(sp.get("oneliner"))}</div></div>'
                f'<div class="sec">{h("E", "Where to use it, and how")}{table}'
                f'<div class="keep"><h3 style="margin:8pt 0 4pt">When not to use it</h3>{bullets(use.get("not_when"))}</div></div></section>')

    def mark(c):
        met = c.get("met")
        return ('<span class="mk">✓</span>' if met is True else '<span class="mk no">✗</span>' if met is False else '<span class="mk na">–</span>')
    checks = "".join(f'<li>{mark(c)}<div>{t(c.get("point"))}'
                     + (f'<div class="fix"><b>Missing:</b> {t(c["missing"])}</div>' if c.get("missing") else "")
                     + (f'<div class="fix"><b>Ask yourself:</b> {t(c["question"])}</div>' if c.get("question") else "")
                     + (f'<div class="fixed">{t(c["fixed"])}</div>' if c.get("fixed") and c.get("met") is True else "")
                     + "</div></li>" for c in use.get("checks") or [])
    steps = "".join(f"<li>{t(x)}</li>" for x in use.get("practice") or [])
    how = (f'<section class="doc sheet kit-tight"><div class="doc-head">{private}</div><div class="sec">{h("F", "How to say it")}{bullets(use.get("say"))}</div>'
           f'<div class="sec">{h("G", "The check")}<ul class="checks">{checks}</ul></div>'
           f'<div class="sec keep">{h("H", "Your practice for today")}<ol style="margin:0 0 0 14pt">{steps}</ol></div></section>')
    return kit + page + versions + how


def _src(d: Doc, x: dict) -> str:
    return d.sup(x.get("source")) if (x or {}).get("source") else ""


def r_client_brief(d: Doc) -> str:
    """The Client Brief: a private preparation document, ten parts, summary first (instructions of 15 Dec 2026)."""
    from app.domain.event import brief as B
    b = d.out.get("brief", {})
    company = d.dream.get("company") or ""
    sm = b.get("summary") or {}
    h = lambda n, title: f'<h2><span class=n>{n}</span>{t(title)}</h2>'
    fit = {"strong": "Strong", "medium": "Medium", "stretch": "Stretch"}.get(str(sm.get("fit") or "").strip().lower(), "")
    rows = [("Fit", (f"<b>{fit}</b>. " if fit else "") + t(sm.get("fit_why"))), ("Why now", t(sm.get("why_now")) + _src(d, sm)),
            ("Start with", t(sm.get("start_with"))), ("Your first move", t(sm.get("first_move"))),
            ("What it could be worth to them", t(sm.get("worth")))]
    summary = ('<div class="brief-box"><div class="bb-h">The brief on one page</div>'
               + "".join(f'<div class="bb-r"><div class="bb-k">{k}</div><div>{v}</div></div>' for k, v in rows if v) + "</div>")
    notes = "".join(f'<div class="notes">{t(n)}</div>' for n in d.v.get("notes") or [])
    glance = b.get("glance") or []
    p2 = (h(2, "The company at a glance") + ('<div class="grid2">' + "".join(f'<div class="tile">{t(x["text"])}{_src(d, x)}</div>' for x in glance) + "</div>"
          if glance else "<p>No public facts were found about this company, so this brief is written from your notes.</p>"))
    ev = b.get("changed") or []
    p3 = (h(3, "What has changed recently, and why it matters to you")
          + ('<div class="timeline">' + "".join(
              f'<div class="ev"><div class="when">{t(B_date(x))}</div>{t(x.get("text"))}{_src(d, x)}'
              + (f'<div class="means"><b>For you:</b> {t(x.get("means"))}</div>' if x.get("means") else "") + "</div>" for x in ev) + "</div>"
             if ev else "<p>No dated changes were found in public sources.</p>")
          + (f'<div class="callout"><b>The one to mention when you reach out.</b> {t(b.get("mention"))}</div>' if b.get("mention") else ""))
    said = b.get("said") or []
    dials = b.get("dials") or []
    dial_t = ('<table class="t"><tr><th>Dial</th><th>Setting</th><th>Why</th></tr>'
              + "".join(f'<tr><td><b>{t(x.get("dial"))}</b></td><td>{t(x.get("setting"))}' + (' <span class="flag">check this</span>' if x.get("differs") else "")
                        + f'</td><td>{t(x.get("reason"))}</td></tr>' for x in dials) + "</table>") if dials else ""
    others = b.get("others") or []
    p4 = (h(4, "The decision-maker") + paras(b.get("person"))
          + '<h3 class="sub">What they have said publicly</h3>'
          + ("".join(f'<p class="said">{t(x["text"])}{_src(d, x)}</p>' for x in said) if said
                                                  else "<p>Nothing public was found where they speak about this.</p>")
          + '<h3 class="sub">What they are likely measured on, and what likely worries them</h3>' + paras(b.get("measured"))
          + '<h3 class="sub">The four dials for this person</h3>' + dial_t
          + ('<h3 class="sub">Who else matters</h3><ul class="clean">' + "".join(
              f'<li><b>{t(x.get("role"))}</b>' + (f", {t(x['name'])}{_src(d, x)}" if x.get("name") else "") + f": {t(x.get('why'))}</li>" for x in others) + "</ul>"
             if others else ""))
    hyp = b.get("hypotheses") or []
    val = b.get("value") or {}
    p5 = (h(5, "Where your problem shows up, and what it could be worth")
          + "".join(f'<div class="hyp"><div class="hn">Hypothesis {i + 1}, to test</div><b>{t(x.get("where"))}</b>'
                    + (f'<div class="sign">The sign: {t(x.get("sign"))}{_src(d, x)}</div>' if x.get("sign") else "") + "</div>" for i, x in enumerate(hyp))
          + ('<div class="value"><div class="vk">The value hypothesis: an estimate</div>'
             f'<div class="vf">{t(val.get("figure"))}</div>'
             + (f'<div class="vh">The working</div>{bullets(val.get("working"))}' if val.get("working") else "")
             + (f'<div class="vh">Assumptions</div>{bullets(val.get("assumptions"))}' if val.get("assumptions") else "") + "</div>" if val else ""))
    kinds = {"question": "A question", "observation": "From the research", "experience": "From your experience"}
    p6 = (h(6, "How to open") + '<h3 class="sub">A 60-second opening for this person</h3>' + f'<div class="script">{paras(b.get("opening"))}</div>'
          + '<h3 class="sub">Three other first lines</h3>'
          + "".join(f'<p><b>{kinds.get(x.get("kind"), "")}.</b> {t(x.get("line"))}{_src(d, x)}</p>' for x in b.get("first_lines") or [])
          + '<h3 class="sub">Three things not to say to this person</h3>'
          + '<table class="t"><tr><th>Don\'t say</th><th>Why</th></tr>' + "".join(f'<tr><td style="width:42%">{t(x.get("a"))}</td><td>{t(x.get("b"))}</td></tr>'
                                                                           for x in b.get("dont") or []) + "</table>")
    if b.get("intro"):
        p7 = (h(7, "Your way in") + paras(b.get("connect"))
              + f'<div class="copybox"><div class="ck">Your introduction request: ready to copy</div>{paras(b.get("intro"))}</div>')
    else:
        p7 = (h(7, "Your way in") + "<p>You didn't name anyone who knows someone there yet. Two realistic routes:</p>"
              + '<table class="t"><tr><th>Route</th><th>How</th></tr>' + "".join(f'<tr><td style="width:34%"><b>{t(x.get("a"))}</b></td><td>{t(x.get("b"))}</td></tr>'
                                                                           for x in b.get("routes") or []) + "</table>")
    lt = b.get("letter") or {}
    letter = ""
    if lt:
        letter = (h(8, "Your approach letter") + f'<div class="flag-line">{t(B.LETTER_LABEL)}</div>'
                  + '<div class="copybox letter">' + (f"<p>{t(lt.get('greeting'))}</p>" if lt.get("greeting") else "")
                  + f"<p>{t(lt.get('why_company'))}{_src(d, lt)}</p><p>{t(lt.get('why_you'))}</p>"
                  + ("<p>I would like to discuss:</p>" + bullets(lt.get("discuss")) if lt.get("discuss") else "")
                  + f"<p>{t(lt.get('next_step'))}</p>" + (f"<p>{t(lt.get('close'))}</p>" if lt.get("close") else "") + "</div>")
    p9 = h(9, "What to find out in the first meeting") + bullets(b.get("find_out"), "clean check")
    alts = b.get("alternatives") or []
    p10 = (h(10, "If this isn't the right first client") + '<ul class="clean">'
           + "".join(f'<li><b>{t(x.get("company"))}</b>{_src(d, x)}: {t(x.get("why"))}</li>' for x in alts) + "</ul>") if alts else ""
    if not alts and fit and fit != "Strong":
        p10 = (h(10, "If this isn't the right first client") + "<p>No better-fit companies with a public source were found this time. "
               + "Make the brief again and the research will look once more.</p>")
    cov = cover(d, f"Client Brief: {company}", f"Prepared by the Consultant's Office for {d.name or 'you'}")
    return cov + _inline_cites(d, f'<section class="doc sheet"><div class="doc-head"><div class="for">{t(B.PRIVATE)}</div><h1>Client Brief: {t(company)}</h1></div>'
            + summary + notes + f'<div class="sec">{p2}</div><div class="sec">{p3}</div></section>'
            + f'<section class="doc sheet"><div class="sec">{p4}</div><div class="sec">{p5}</div></section>'
            + f'<section class="doc sheet"><div class="sec">{p6}</div><div class="sec">{p7}</div></section>'
            + f'<section class="doc sheet"><div class="sec">{letter}</div><div class="sec">{p9}</div>'
            + (f'<div class="sec">{p10}</div>' if p10 else "") + "</section>")


CITE_GROUP = re.compile(r"\s?\(([^()<>]*\bS\d+\b[^()<>]*)\)")
CITE_ID = re.compile(r"\bS(\d+)\b")


def _inline_cites(d: Doc, body: str) -> str:
    """Fact ids the writer put into running text, "(S4, 6 August 2026)" or "S10", become the page's footnote numbers;
    an id that isn't a sourced fact is dropped, never shown."""
    def group(m):
        parts = [p.strip() for p in m.group(1).split(",")]
        ids = [p for p in parts if CITE_ID.fullmatch(p)]
        rest = [p for p in parts if not CITE_ID.fullmatch(p)]
        if not ids or any(CITE_ID.search(p) for p in rest):
            return CITE_ID.sub(lambda x: d.sup(x.group(0)) if x.group(0) in d.src else x.group(0), m.group(0))
        return (f" ({', '.join(rest)})" if rest else "") + "".join(dict.fromkeys(d.sup(i) for i in ids))
    body = CITE_GROUP.sub(group, body)
    return CITE_ID.sub(lambda x: d.sup(x.group(0)) if x.group(0) in d.src else x.group(0), body)


def B_date(x: dict) -> str:
    return nice_month(x.get("date") or "") + (" (old)" if x.get("old") else "")


def r_meeting(d: Doc) -> str:
    """The Meeting Brief: nine parts, private, summary first (instructions of 15 Dec 2026)."""
    from app.domain.event import meeting as M
    b = d.out.get("brief", {})
    company = d.dream.get("company") or ""
    sm = b.get("summary") or {}
    who = ", ".join(x for x in (sm.get("name"), sm.get("role")) if x) or d.dream.get("person") or d.dream.get("role") or "the decision-maker"
    h = lambda n, title: f'<h2><span class=n>{n}</span>{t(title)}</h2>'
    box = lambda label, inner: f'<div class="copybox"><div class="ck">{t(label)}</div>{inner}</div>'
    plan = b.get("plan") or []
    rows = [("Who", t(who) + (f"<br><span class=muted>{t(sm.get('dials'))}</span>" if sm.get("dials") else "")),
            ("The one next step to win", t(sm.get("next_step"))), ("The one insight", t(sm.get("insight"))),
            ("Listen for", t(sm.get("listen_for"))),
            ("The plan", " · ".join(f"{t(m['move'])} {m['minutes']} min" for m in plan))]
    summary = ('<div class="brief-box"><div class="bb-h">The meeting on one page</div>'
               + "".join(f'<div class="bb-r"><div class="bb-k">{k}</div><div>{v}</div></div>' for k, v in rows if v) + "</div>")
    p2 = (h(2, "The plan: 45 minutes in five moves")
          + '<table class="t"><tr><th>Move</th><th>Minutes</th><th>What you do</th><th>What you say</th></tr>'
          + "".join(f'<tr><td><b>{t(m["move"])}</b></td><td>{m["minutes"]}</td><td>{t(m["do"])}</td><td>{t(m["say"])}</td></tr>' for m in plan)
          + f'</table><p class="callout">{t(b.get("finish") or M.FINISH)}</p>')
    fl = b.get("first_line") or {}
    first = (f'<p><b>Your line.</b> {t(fl.get("theirs"))}</p>'
             + (f'<p><b>About them instead.</b> {t(fl["better"])}</p><p class=muted>Your line is about you; the second version is about them. '
                'Use whichever you will say naturally.</p>' if fl.get("better") else ""))
    p3 = (h(3, "How to open") + '<h3 class="sub">The first line</h3>' + first
          + '<h3 class="sub">Your 60-second introduction</h3>' + box("Say it in under a minute", paras(b.get("intro")))
          + (f'<h3 class="sub">Then hand over to them</h3><div class="lede">{t(b.get("handover"))}</div>' if b.get("handover") else ""))
    ins = b.get("insight") or {}
    behind = b.get("behind") or []
    p4 = (h(4, "The insight")
          + box("The insight, in three parts", f"<p>{t(ins.get('noticed'))}{_src(d, ins)}</p><p>{t(ins.get('experience'))}</p><p><b>{t(ins.get('question'))}</b></p>")
          + ('<h3 class="sub">The facts behind it</h3><ul class="clean">' + "".join(f'<li>{t(x["text"])}{_src(d, x)}</li>' for x in behind) + "</ul>" if behind else "")
          + (f'<p><b>If they agree.</b> {t(b.get("if_agree"))}</p>' if b.get("if_agree") else "")
          + f'<p><b>If they disagree.</b> “{t(b.get("if_disagree") or M.IF_DISAGREE)}” {t(M.DISAGREE_WHY)}</p>')
    qs = b.get("questions") or []
    ql, last = [], None
    for i, q in enumerate(qs):
        if q.get("rung") != last:
            ql.append(f'<div class="rung">{t(M.RUNG_NAMES.get(q.get("rung"), ""))}</div>')
            last = q.get("rung")
        ql.append(f'<div class="hyp"><b>{i + 1}. {t(q.get("q"))}</b>' + ("" if q.get("own") else ' <span class="flag">suggested</span>')
                  + "".join(f'<div class="sign"><b>{k}:</b> {t(q.get(f))}</div>' for k, f in
                            (("Why you ask it", "why"), ("Listen for", "listen"), ("Your follow-up", "follow_up")) if q.get(f)) + "</div>")
    p5 = h(5, "Your seven questions") + "<p class=muted>They talk seventy percent, you talk thirty. Ask, then stop, and write their words down.</p>" + "".join(ql)
    p6 = (h(6, "What they will ask you") + '<table class="t"><tr><th>They may ask</th><th>Your answer</th></tr>'
          + "".join(f'<tr><td style="width:34%"><b>{t(x.get("a"))}</b></td><td>{t(x.get("b"))}</td></tr>' for x in b.get("asked") or []) + "</table>")
    p7 = (h(7, "What not to say") + '<table class="t"><tr><th>Don\'t say</th><th>Why</th></tr>'
          + "".join(f'<tr><td style="width:40%">{t(x.get("a"))}</td><td>{t(x.get("b"))}</td></tr>' for x in b.get("dont") or []) + "</table>")
    sh = b.get("short") or {}
    p8 = (h(8, "If the meeting is cut to 15 minutes")
          + box("The short version", f"<p><b>First line.</b> {t(sh.get('first_line'))}</p><p><b>The insight.</b> {t(sh.get('insight'))}</p>"
                + "<p><b>Three questions.</b></p>" + bullets(sh.get("questions")) + f"<p><b>The next step.</b> {t(sh.get('next_step'))}</p>"))
    em = b.get("followup") or {}
    note = ((f"<p><b>Subject:</b> {t(em.get('subject'))}</p>" if em.get("subject") else "") + f"<p>{t(em.get('thanks'))}</p>"
            + ("<p>What I heard:</p>" + bullets(em.get("heard")) if em.get("heard") else "")
            + f"<p>{t(em.get('next_step'))}</p><p>{t(em.get('others'))}</p>" + (f"<p>{t(em.get('close'))}</p>" if em.get("close") else ""))
    p9 = (h("", "Before you go") + '<ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in b["before"]) + "</ol>" if b.get("before") else "") + h(9, "After the meeting: your follow-up note") + f'<div class="flag-line">{t(b.get("followup_label") or M.FOLLOWUP_LABEL)}</div>' + box("Ready to send the same day", note)
    title = f"Meeting Brief: {company}" if company else "Meeting Brief"
    cov = cover(d, title, f"First meeting with {who} · Prepared by the Consultant's Office for {d.name or 'you'}")
    return cov + _inline_cites(d, f'<section class="doc sheet"><div class="doc-head"><div class="for">{t(M.PRIVATE)}</div><h1>{t(title)}</h1>'
                                  f'<div class=muted>First meeting with {t(who)}</div></div>'
                                  + summary + f'<div class="sec">{p2}</div></section>'
                                  + f'<section class="doc sheet"><div class="sec">{p3}</div><div class="sec">{p4}</div></section>'
                                  + f'<section class="doc sheet"><div class="sec">{p5}</div></section>'
                                  + f'<section class="doc sheet"><div class="sec">{p6}</div><div class="sec">{p7}</div><div class="sec">{p8}</div></section>'
                                  + f'<section class="doc sheet"><div class="sec">{p9}</div></section>')

CONFIRM = re.compile(r"\[confirm:\s*([^\]]{1,60})\]", re.I)


def tclean(s) -> str:
    """Text for a client-facing page: a number to confirm shows as the number, any other placeholder is left out."""
    s = CONFIRM.sub(lambda m: m.group(1).strip(), str(s or ""))
    s = re.sub(r"\s+([.,;:!?])", r"\1", " ".join(BRACKET.sub("", s).split()))
    return html.escape(re.sub(r"^[.,;:!?]\s+", "", s))                      # a first sentence that was only a placeholder leaves no full stop


def treport(s) -> str:
    """Text for the pre-filled report: a figure to confirm is shown greyed and marked; any other gap reads "from the diagnostic"."""
    e = html.escape(str(s or ""))
    e = re.sub(r"\[confirm:\s*([^\]]{1,60})\]", lambda m: f'<span class="tbc">{m.group(1).strip()}</span>', e, flags=re.I)
    return BRACKET.sub('<span class="gap">from the diagnostic</span>', e)


def r_diagnostic(d: Doc) -> str:
    """My Diagnostic as a product: the product sheet (for clients), the guide (for you), the one-page report pre-filled for the
    dream client, and the pre-read. No event labels anywhere (instructions of 15 Dec 2026)."""
    pr, gd, rp = d.out.get("product", {}), d.out.get("guide", {}), d.out.get("report", {})
    name = pr.get("name") or d.inputs.get("framework") or "Diagnostic"
    by = " · ".join(x for x in (d.name, d.practice) if x)
    stages = gd.get("stages") or [str(x) for x in d.inputs.get("stages") or [] if str(x).strip()]
    cl = lambda v: "".join(f"<li>{tclean(x)}</li>" for x in v or [] if str(x or "").strip())
    inv = (f'<div class="inv"><span>The investment</span><b>{tclean(pr["investment"])}</b></div>' if pr.get("investment")
           else '<div class="inv"><span>The investment</span><span class="blank"></span><span class=muted>plus GST</span></div>')
    sheet = (f'<section class="doc sheet onepage"><div class="doc-head"><div class="for">{tclean(by)}</div><h1>{tclean(name)}</h1></div>'
             f'<div style="margin:4pt 0 12pt">{V.stage_flow(stages, d.pal)}</div>'
             f'<div class="lede">{tclean(pr.get("question"))}</div>'
             + (f'<div class="bb-r"><div class="bb-k">How long it takes</div><div><b>{tclean(pr.get("length"))}</b></div></div>' if pr.get("length") else "")
             + '<h3 class="sub">What happens, week by week</h3><table class="t">'
             + "".join(f'<tr><td style="width:22%"><b>{tclean(x.get("a"))}</b></td><td>{tclean(x.get("b"))}</td></tr>' for x in pr.get("weeks") or []) + "</table>"
             + f'<div class="grid2"><div><h3 class="sub">What you get</h3><ul class="clean">{cl(pr.get("gets"))}</ul></div>'
             f'<div><h3 class="sub">What we need from you</h3><ul class="clean">{cl(pr.get("needs"))}</ul></div></div>'
             + inv + f'<div class="contact-line">{html.escape(d.contact_line())}</div></section>')
    if d.part == "sheet":
        return sheet
    rows = gd.get("questions") or []
    kinds = {"number": "a number", "process": "a process", "story": "a story", "yes_no": "a yes or no", "rating": "a rating"}
    g, last = [], None
    for i, r in enumerate(rows):
        if r.get("stage") != last:
            g.append(f'<div class="stagehead">{t(r.get("stage"))}</div>')
            last = r.get("stage")
        g.append(f'<div class="hyp"><b>{i + 1}. {t(r.get("q"))}</b> <span class="chip">{kinds.get(r.get("type"), "")}</span>'
                 + ("" if r.get("own") else ' <span class="flag">suggested</span>')
                 + (f'<div class="sign"><b>A stronger version ({kinds.get(r.get("stronger_type"), "")}):</b> {t(r["stronger"])} '
                    '<span class=muted>Yours collects an opinion; this collects evidence. You choose.</span></div>' if r.get("stronger") else "")
                 + "".join(f'<div class="sign"><b>{k}:</b> {t(r.get(f))}</div>' for k, f in
                           (("Why you ask it", "why"), ("Listen for", "listen"), ("Your follow-up", "follow_up"), ("Feeds", "feeds")) if r.get(f))
                 + "</div>")
    chk = ('<h3 class="sub">The check</h3><table class="t">'
           + "".join(f'<tr><td>{"✓" if c["met"] else "✗"}</td><td>{t(c["check"])}</td><td class=muted>{t(c.get("detail"))}</td></tr>' for c in gd.get("checks") or [])
           + "</table>")
    data = ('<h3 class="sub">The data request: ask for these on day one</h3><table class="t"><tr><th>Ask for</th><th>Stage</th></tr>'
            + "".join(f'<tr><td>{t(x.get("a"))}</td><td style="width:26%">{t(x.get("b"))}</td></tr>' for x in gd.get("data") or []) + "</table>")
    guide = (f'<section class="doc sheet"><div class="doc-head"><div class="for">Private: your guide to running it</div>'
             f'<h1>Your guide to {t(name if name.lower().startswith("the ") else "the " + name)}</h1></div>' + "".join(g) + chk + data + "</section>")
    client = d.dream.get("company") or "your client"
    sc = lambda x: (f'<span class="score">{x["score"]}<small>/5</small></span>' if x.get("score") else '<span class="gap">from the diagnostic</span>')
    tbc = lambda x: ' <span class="tbc-l">to confirm</span>' if x.get("to_confirm") else ""
    report = (f'<section class="doc sheet onepage report1"><div class="doc-head"><div class="for">{tclean(name)} · {tclean(by)}</div>'
              f'<h1>Report for {tclean(client)}</h1></div>'
              f'<div class="r-q"><b>The question.</b> {treport(rp.get("question"))}</div>'
              '<div class="grid2"><div><h3 class="sub">Where you are</h3>'
              + "".join(f'<div class="rnum"><span>{treport(x.get("label"))}</span><b>{treport(x["value"]) if x.get("value") else "<span class=gap>from the diagnostic</span>"}</b>{tbc(x)}</div>'
                        for x in rp.get("today") or [])
              + f'</div><div><h3 class="sub">Where you could be</h3><p>{treport(rp.get("target"))}</p></div></div>'
              + '<h3 class="sub">What we found</h3>' + "".join(f'<div class="rfound"><div><b>{t(x.get("stage"))}</b> {sc(x)}</div>'
                                                                 f'<div>{treport(x.get("evidence"))}{tbc(x)}</div></div>' for x in rp.get("found") or [])
              + f'<h3 class="sub">What it is costing</h3><p>{treport(rp["costing"]) if rp.get("costing") else "<span class=gap>from the diagnostic</span>"}</p>'
              + '<h3 class="sub">The three priorities, in order of value</h3><ol class="tight">'
              + "".join(f'<li><b>{treport(x.get("priority"))}</b> <span class=muted>({t(x.get("stage"))})</span> {treport(x.get("result"))}</li>' for x in rp.get("priorities") or [])
              + '</ol><div class="grid2"><div>' + ('<h3 class="sub">Who owns what</h3>' if rp.get("owners") else "") + '<ul class="clean">'
              + "".join(f'<li><b>{treport(x.get("a"))}:</b> {treport(x.get("b"))}</li>' for x in rp.get("owners") or [])
              + f'</ul></div><div><h3 class="sub">How we\'ll know: three numbers</h3><ul class="clean">{"".join(f"<li>{treport(x)}</li>" for x in rp.get("watch") or [])}</ul></div></div>'
              + f'<div class="callout"><b>The recommended next step.</b> {treport(rp.get("next"))}</div></section>')
    pre = pr.get("preread") or []
    preread = (f'<section class="doc sheet"><div class="doc-head"><div class="for">{tclean(name)} · {tclean(by)}</div><h1>Before we meet</h1></div>'
               f'<p>Part of {"" if name.lower().startswith("the ") else "the "}{tclean(name)}. Please answer these before our first conversation, so we can use the time on what matters. '
               'Short answers and rough numbers are fine.</p><ol class="tight">'
               + "".join(f'<li>{tclean(x)}<div class="lines"><div class="l"></div><div class="l"></div></div></li>' for x in pre) + "</ol></section>") if pre else ""
    return cover(d, name, f"By {by}" if by else "") + sheet + guide + report + preread


STRIPS = [12, 50, 88, 30, 70]


def _deck(d: Doc, title: str, sub: str, slides: list) -> str:
    """slides: (kicker, inner html[, True for a text slide that carries a strip of the cover picture])."""
    total = len(slides) + 1
    out = [title_slide(d, title, sub, total)]
    k = 0
    for i, sl in enumerate(slides):
        kick, inner = sl[0], sl[1]
        strip = None
        if len(sl) > 2 and sl[2]:
            # The cover picture returns at most twice, a few slides apart: on every slide it reads as wallpaper.
            if k % 3 == 0 and k < 6:
                strip = STRIPS[(k // 3) % len(STRIPS)]
            k += 1
        out.append(slide(d, kick, inner, i + 2, total, strip=strip))
    return "".join(out)


def _prepared_for(d: Doc) -> str:
    """"Prepared for [Name], [Role], [Company]": the person the Meeting Brief was written for, by name (review of 16 Dec, fix B)."""
    from app.domain.event import chain
    a = chain.addressee(d.docs, d.dream or None)
    who = [x for x in (a["name"], a["role"], a["company"] or d.dream.get("company")) if x]
    return "Prepared for " + ", ".join(who) if who else ""


def check_text(v) -> str:
    from app.domain.event import check
    return check.text_of(v if isinstance(v, dict) else {"v": v})


def engine_current_outputs(doc) -> dict:
    from app.domain.event import engine
    v = engine.current(doc) if doc else None
    return (v or {}).get("outputs") or {}


def r_proposal(d: Doc) -> str:
    """The Proposal: ten slides for the client (problem, tension, resolution), and a private note for the consultant. The PDF is
    the deck alone (never A4 pages among slides); the note downloads on its own; the screen shows both (instructions of 15 Dec 2026)."""
    from app.domain.event import proposal as P
    dk, nt = d.out.get("deck", {}), d.out.get("note", {})
    c = tclean
    sl = lambda i: dk.get(f"s{i}") or {}
    pts = lambda v: ('<ul class="clean pts">' + "".join(f"<li>{c(p)}</li>" for p in v.get("points") or []) + "</ul>") if v.get("points") else ""
    big = lambda v: (f'<div class="bignum"><b>{c(v["big"])}</b><span>{c(v.get("big_label"))}</span></div>' if v.get("big") else "")
    h2 = lambda v: f'<h2>{c(v.get("headline"))}</h2>'
    kick = list(P.KICKERS)
    kick[1] = "What you told us" if sl(2).get("told") else "What we understand"
    kick[3] = "What we found" if dk.get("findings_run") else "What we expect to find"
    s2 = h2(sl(2)) + (f'<blockquote class="said-big">“{c(sl(2)["quote"])}”</blockquote>' if sl(2).get("quote") and sl(2).get("told") else "") + pts(sl(2))
    s3 = h2(sl(3)) + big(sl(3)) + pts(sl(3)) + (f'<div class="working">How this is worked out: {c(sl(3)["working"])}</div>' if sl(3).get("working") else "")
    said = check_text(sl(4))
    s4 = h2(sl(4)) + pts(sl(4)) + ("" if dk.get("findings_run") or re.search(r"diagnos\w*\s+will\s+(?:show|confirm|tell|measure|prove)", said, re.I)
                                   else '<div class="working">The diagnostic will confirm it.</div>')
    s5 = h2(sl(5)) + big(sl(5)) + pts(sl(5))
    st = sl(6).get("stages") or []
    s6 = (h2(sl(6)) + f'<div style="margin:0 0 6mm">{V.stage_flow([x.get("stage") for x in st], d.pal, w=760, h=80)}</div>'
          + f'<div class="steps" style="grid-template-columns:repeat({max(1, min(len(st), 5))},1fr)">'
          + "".join(f'<div class="step"><h3>{c(x.get("stage"))}</h3><p>{c(x.get("for_you"))}</p></div>' for x in st[:5]) + "</div>")
    ba = sl(7)
    s7 = (h2(ba) + '<table class="t deck-t"><tr><th>Measure</th><th>Today</th><th>After' + (f", by {c(ba['by'])}" if ba.get("by") else "") + "</th></tr>"
          + "".join(f'<tr><td>{c(x.get("measure"))}</td><td>{c(x.get("before"))}</td><td><b>{c(x.get("after"))}</b></td></tr>' for x in ba.get("rows") or []) + "</table>")
    hw = sl(8)
    photo = d.photo()
    s8 = (h2(hw) + '<table class="t deck-t"><tr><th>Phase</th><th>Weeks</th><th>We do</th><th>Your team does</th></tr>'
          + "".join(f'<tr><td><b>{c(x.get("phase"))}</b></td><td>{c(x.get("weeks"))}</td><td>{c(x.get("we_do"))}</td><td>{c(x.get("your_team"))}</td></tr>'
                    for x in hw.get("phases") or []) + "</table>"
          + (f'<p class="deck-small"><b>How we meet:</b> {c(hw["rhythm"])}</p>' if hw.get("rhythm") else "")
          + (f'<p class="deck-small"><b>Who owns what:</b> {"; ".join(c(x) for x in hw["owners"])}</p>' if hw.get("owners") else "")
          + (f'<div class="me-line">' + (f'<img src="{photo}" alt="">' if photo else "") + f'<span>{c(hw["me_line"])}</span></div>' if hw.get("me_line") else ""))
    lv = [dict(x) for x in sl(9).get("levels") or []]
    feerows = (engine_current_outputs(d.docs.get("fee_sheet")).get("sheet") or {}).get("table") or []
    for x in lv:                                   # the Fee and Answers Sheet's fees, plus GST, once it is made
        hit = next((r for r in feerows if str(r.get("name") or "").strip().lower() == str(x.get("name") or "").strip().lower()), None) \
            or next((r for r in feerows if x.get("n") and r.get("n") == x.get("n")), None)
        if hit and hit.get("fee"):
            x["fee"] = hit["fee"]
    s9 = (h2(sl(9)) + '<div class="levels">' + "".join(
        f'<div class="level{" rec" if x.get("recommended") else ""}">' + ('<div class="recb">Recommended</div>' if x.get("recommended") else "")
        + f'<div class="nm">{c(x["name"])}</div><div class="fee">{c(x.get("fee"))}</div>'
        + (f'<div class="per">{c(x["how_long"])}</div>' if x.get("how_long") else "")
        + (f'<div class="gets">{c(x["gets"])}</div>' if x.get("gets") else "") + "</div>" for x in lv) + "</div>")
    s10 = h2(sl(10)) + pts(sl(10)) + f'<div class="deck-contact">{html.escape(d.contact_line())}</div>'
    bodies = [None, s2, s3, s4, s5, s6, s7, s8, s9, s10]
    title = sl(1).get("headline") or f"A proposal for {d.dream.get('company') or 'you'}"
    deck = title_slide(d, title, " · ".join(x for x in (c_raw(sl(1).get("sub")).rstrip("."), made(d)) if x), 10)
    deck += "".join(slide(d, kick[i], bodies[i], i + 1, 10, cls="tension" if i + 1 in P.TENSION else "dense" if i + 1 == 8 else "") for i in range(1, 10))
    hd = nt.get("headlines") or []
    note = (f'<section class="doc sheet"><div class="doc-head"><div class="for">Private: for you only, never part of the deck</div>'
            f'<h1>Before you send</h1></div>'
            '<h3 class="sub">The headline test: read them alone, they should tell the whole story</h3><ol class="tight">'
            + "".join(f'<li>{t(x["headline"])}' + (f'<div class="muted">Your original: {t(x["original"])}</div>' if x.get("changed") else "") + "</li>" for x in hd)
            + "</ol>"
            + (f'<h3 class="sub">Gaps to fill before presenting</h3>{bullets(nt.get("gaps"))}' if nt.get("gaps") else "")
            + (f'<h3 class="sub">Checks on the fee and the scope</h3>{bullets(nt.get("fee_scope"))}' if nt.get("fee_scope") else "")
            + (f'<h3 class="sub">Consistency with your earlier documents</h3>{bullets(nt.get("consistency"))}' if nt.get("consistency") else "")
            + "</section>"
            + '<section class="doc sheet"><h2>How to present it: ten minutes</h2>'
            '<p class=muted>Present it in person or on a call. Never send it cold: a proposal sent cold gets read from the last page.</p>'
            '<table class="t"><tr><th>Slide</th><th>What you do</th></tr>'
            + "".join(f'<tr><td style="width:20%"><b>{t(x.get("a"))}</b></td><td>{t(x.get("b"))}</td></tr>' for x in nt.get("present") or []) + "</table>"
            + '<h2 style="margin-top:14pt">Your cover email, to send after presenting</h2>'
            + f'<div class="copybox"><div class="ck">Ready to copy</div>' + (f"<p><b>Subject:</b> {t(nt.get('email_subject'))}</p>" if nt.get("email_subject") else "")
            + paras(nt.get("email")) + "</div></section>")
    if d.part == "note":
        return note
    if getattr(d, "target", "screen") == "pdf":
        return deck                                    # slides only: the note is its own download
    return deck + note


def r_fee(d: Doc) -> str:
    """The Fee and Answers Sheet: one card at the front (value largest, the levels, how I say it, my answers), the private flags on
    the back. Never sent to a client (instructions of 15 Dec 2026)."""
    sh = d.out.get("sheet", {})
    c = tclean
    client = d.dream.get("company") or "this client"
    w = sh.get("worth") or {}
    worth = (f'<div class="worth"><div class="wk">What it\'s worth to {c(client)}, in the first year' + (" (an estimate)" if w.get("estimate") else "") + "</div>"
             + (f'<div class="wf">{c(w.get("figure"))}</div>' if w.get("figure") else "") +
             f'<div class="ww">{c(w.get("working"))}</div></div>')
    table = ('<table class="t fee-t"><tr><th>Level</th><th>Name</th><th>What ' + c(client) + ' gets</th><th>How long</th><th>Fee</th><th>Share of value</th></tr>'
             + "".join(f'<tr><td>{r["n"]}</td><td><b>{c(r["name"])}</b></td><td>{c(r["gets"])}</td><td>{c(r["how_long"])}</td>'
                       f'<td class="nowrap"><b>{c(r["fee"])}</b></td><td>{c(r["share"])}</td></tr>' for r in sh.get("table") or []) + "</table>"
             + (f'<div class="pay"><b>How payment works.</b> {c(sh.get("payment"))}</div>' if sh.get("payment") else ""))
    say = sh.get("say") or []
    say_html = ("".join(f'<div class="say{" first" if i == 0 else ""}"><span class="sl">{c(x.get("level"))}</span>“{c(x.get("words"))}”</div>' for i, x in enumerate(say))
                + '<div class="stop">Stop. Count to five. Let them speak first.</div>'
                + (f'<div class="muted">Removed from your sentence: {", ".join(html.escape(h) for h in sh["hedges"])}.</div>' if sh.get("hedges") else ""))
    ans = "".join(f'<div class="ans"><div class="aq">“{c(a.get("q"))}”</div>'
                  + "".join(f'<div class="ap"><b>{lab}</b> {c(a.get(k))}</div>' for lab, k in (("Acknowledge.", "acknowledge"), ("Story.", "story"),
                                                                                         ("Bridge.", "bridge"), ("Check.", "check")) if a.get(k))
                  + (f'<div class="a10"><b>In ten seconds:</b> {c(a.get("short"))}</div>' if a.get("short") else "") + "</div>" for a in sh.get("answers") or [])
    more = "".join(f'<div class="ap"><b>“{c(x.get("a"))}”</b> {c(x.get("b"))}</div>' for x in sh.get("more") or [])
    m = sh.get("maths") or {}
    maths = "".join(f"<div>{c(x)}</div>" for x in (m.get("one_client"), m.get("dream")) if x)
    front = (f'<section class="doc sheet onepage fee-card"><div class="op-head"><div><div class="private">Private: keep this in front of you</div>'
             f'<div class="who" style="margin-top:2pt">Fees and answers · {c(client)}</div></div><div class="contact">{t(d.name)}</div></div>'
             + worth + f'<h3 class="sub">My three levels</h3>{table}'
             + f'<div class="grid2"><div><h3 class="sub">How I say it</h3>{say_html}</div><div><h3 class="sub">What this means for me</h3>'
             f'<div class="maths">{maths}</div>' + (f'<h3 class="sub">Two more you may hear from {c(client)}</h3>{more}' if more else "") + "</div></div>"
             + f'<h3 class="sub">My three answers</h3><div class="answers3">{ans}</div></section>')
    back = (f'<section class="doc sheet"><div class="doc-head"><div class="for">Private flags: never shown to a client</div><h1>Before the fee conversation</h1></div>'
            + bullets(sh.get("flags")) + "</section>") if sh.get("flags") else ""
    return front + back


def r_engagement(d: Doc) -> str:
    """The Engagement Kit: six parts, each on new pages labelled client-facing or for you (instructions of 15 Dec 2026). Client-facing
    pages carry the consultant's name and practice and never a gap or a private note; the "for you" pages hold the rest."""
    from app.domain.event import engagement as E
    c = tclean
    client = d.dream.get("company") or "the client"
    me = " · ".join(x for x in (d.name, d.practice) if x)

    def page(part: str, title: str, inner: str, private=False) -> str:
        lab = ("For you: private, never shared" if private else "Client-facing" + (f" · {me}" if me else ""))
        return (f'<section class="doc sheet fit"><div class="doc-head"><div class="for{" private" if private else ""}">{t(part)} · {t(lab)}</div>'
                f'<h1>{t(title)}</h1></div>{inner}</section>')

    def table(cols, rows, widths=None) -> str:
        if not rows:
            return ""
        return ('<table class="t"><tr>' + "".join(f"<th>{t(x)}</th>" for x in cols) + "</tr>"
                + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</table>")

    sub = lambda x: f'<h3 class="sub">{t(x)}</h3>'
    txt = lambda x: (x.get("text") or x.get("line") or "") if isinstance(x, dict) else x      # "lines" come as {label, text}
    lst = lambda v: cbullets([txt(x) for x in v or [] if str(txt(x)).strip()]) if v else ""
    pl, ko, rn, hd, ho, gl = (d.out.get(x, {}) for x in ("plan", "kickoff", "running", "hard", "handover", "glance"))
    ms = pl.get("measures") or []
    # Part 1: the engagement plan
    p1a = ((f'<div class="pull">{c(pl.get("goal"))}</div>' if pl.get("goal") else "")
           + sub("How we'll measure success")
           + table(["Measure", "Starting point", "Target", "By"], [[f"<b>{c(m.get('measure'))}</b>", c(m.get("start")), c(m.get("target")), c(m.get("by"))] for m in ms])
           + sub("Who does what")
           + table(["Role", "Who", "Responsible for"], [[f"<b>{c(r.get('role'))}</b>", "Named in week 1" if not str(r.get("name") or "").strip() or same_line(r.get("name"), r.get("role")) else c(r.get("name")), c(r.get("does"))]
                                                       for r in pl.get("roles") or [] if isinstance(r, dict)])
           + sub("The plan")
           + '<div class="phases" style="grid-template-columns:repeat(' + str(max(1, min(len(pl.get("phases") or []), 4))) + ',1fr)">' + "".join(f'<div class="phase"><div class="k">{c(p.get("weeks"))}</div><b>{c(p.get("name"))}</b>'
                                              + (f'<div class="ms">Milestone, signed off by the sponsor: {c(p["milestone"])}</div>' if p.get("milestone") else "")
                                              + "</div>" for p in pl.get("phases") or []) + "</div>")
    p1b = (sub("Week by week")
           + table(["Week", "What I do", "What your team does", "What you receive"],
                   [[f"<b>{t(w['week'])}</b>" + (f'<div class="muted">{c(w["phase"])}</div>' if w.get("phase") else ""), c(w.get("i_do")), c(w.get("team")), c(w.get("receive"))]
                    for w in pl.get("weeks") or []])
           + f'<div class="grid2"><div>{sub("What is in")}{lst(pl.get("scope_in"))}</div><div>{sub("What is not")}{lst(pl.get("scope_out"))}</div></div>')
    p1c = (sub("How we meet")
           + table(["Meeting", "When", "Who", "What it covers"], [[f"<b>{c(m.get('what'))}</b>", c(m.get("when")), c(m.get("who")), c(m.get("covers"))]
                                                                  for m in pl.get("meet") or [] if isinstance(m, dict)])
           + sub("How we handle the hard moments") + ('<ul class="clean">' + "".join(
               "<li>" + (f"<b>{t(x['label'])}:</b> " if isinstance(x, dict) and x.get("label") else "") + f"{c(txt(x))}</li>"
               for x in pl.get("rules") or [] if str(txt(x)).strip()) + "</ul>" if pl.get("rules") else "")
           + (sub("Payment by phase") + f"<p>{c(pl['payment'])}</p>" if pl.get("payment") else ""))
    part1 = (page("Part 1", "The engagement plan", p1a) + page("Part 1", "The engagement plan, week by week", p1b)
             + page("Part 1", "How we work together", p1c))
    # Part 2: the kick-off pack
    ag = [x for x in ko.get("agenda") or [] if isinstance(x, dict)]
    p2 = (sub("Kick-off meeting agenda: 60 minutes")
          + table(["Minutes", "Item", "Who"], [[t(a.get("minutes")), c(a.get("item")), c(a.get("who"))] for a in ag])
          + f'<div class="grid2"><div>{sub("Who attends")}{lst(ko.get("attendees"))}</div><div>{sub("The decisions to leave with")}{lst(ko.get("decisions"))}</div></div>'
          + sub("The data and access we need")
          + table(["What", "Who on your side", "Needed by"], [[c(x.get("item")), c(x.get("owner")), c(x.get("by"))] for x in ko.get("data") or [] if isinstance(x, dict)]))
    part2 = (page("Part 2", "The kick-off pack", p2)
             + page("Part 2", "Your week 1 checklist", '<ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in ko.get("checklist") or []) + "</ol>", private=True))
    # Part 3: running it
    wk = rn.get("weekly") or {}
    mail = ('<div class="copybox"><div class="ck">Ready to copy: week 1 as an example</div>'
            + (f"<p><b>Subject:</b> {c(wk.get('subject'))}</p>" if wk.get("subject") else "")
            + "".join(f"<p><b>{lab}</b></p>{lst(wk.get(k))}" for lab, k in (("What's done", "done"), ("What's next", "next"),
                                                                             ("What I need from you", "need"), ("The measures so far", "measures")) if wk.get(k))
            + f"<p>{t(d.name)}</p></div>")
    sp = rn.get("sponsor") or {}
    spon = ('<div class="copybox"><div class="ck">One page for the sponsor</div>'
            + table(["Measure", "Now", "Target"], [[c(x.get("measure")), c(x.get("now")), c(x.get("target"))] for x in sp.get("numbers") or [] if isinstance(x, dict)])
            + table(["Milestone", "Where it stands"], [[c(x.get("milestone")), c(x.get("status"))] for x in sp.get("milestones") or [] if isinstance(x, dict)])
            + (f"<p><b>One decision needed:</b> {c(sp['decision'])}</p>" if sp.get("decision") else "")
            + (f"<p><b>Risk:</b> {c(sp['risk'])}</p>" if sp.get("risk") else "") + "</div>")
    mid = (f'<div class="grid2"><div>{sub("Agenda")}{lst(rn.get("mid_agenda"))}</div><div>{sub("What will be judged")}{lst(rn.get("mid_judged"))}</div></div>'
           f'<div class="pull" style="font-size:13pt">{t(E.MID_RULE)}</div>')
    res = (table(["Measure", "Starting point", "Target", "Result"], [[c(m.get("measure")), c(m.get("start")), c(m.get("target")) + (f"<div class='muted'>By: {re.sub(r'^by ', '', c(m['by']), flags=re.I)}</div>" if m.get("by") else ""), ""]
                                                                   for m in ms])
           + sub("What's next") + lst(rn.get("results_next")))
    part3 = (page("Part 3", "Running it: the weekly update", mail + sub("The sponsor update, every two weeks") + spon)
             + page("Part 3", "Running it: the reviews", sub("The mid-point review") + mid + sub("The results review") + res))
    # Part 4: when it gets hard
    sc = hd.get("scope") or {}
    note = ('<div class="copybox"><div class="ck">Ready to send</div>'
            + "".join(f"<p><b>{lab}</b> {c(sc.get(k))}</p>" for lab, k in (("What's asked:", "asked"), ("Why it matters:", "why"), ("What it changes in time:", "time"),
                                                                           ("In fee:", "fee"), ("In the outcome:", "outcome")) if sc.get(k))
            + "<p><b>Three options</b></p><ol class='tight'>" + "".join(f"<li><b>{t(o['name'])}.</b> {c(o.get('what'))}</li>" for o in sc.get("options") or []) + "</ol>"
            + (f"<p><b>Who decides:</b> {c(sc.get('decides'))}</p>" if sc.get("decides") else "") + (f"<p><b>By when:</b> {c(sc['by'])}</p>" if sc.get("by") else "") + "</div>")
    blank = ("".join(f'<div style="margin-bottom:8pt"><b>{t(lab)}</b><div class="lines">' + '<div class="l"></div>' * n + "</div></div>"
                     for lab, n in (("What was asked for", 2), ("Why it matters", 1), ("What it changes in time, fee and outcome", 2)))
             + '<p><b>Options:</b> add it now · park it for later · swap it for something in scope, at no extra fee</p>'
             + '<div class="grid2" style="margin-top:14pt"><div><div class="lines"><div class="l"></div></div><div class="guide">Decided by</div></div>'
             '<div><div class="lines"><div class="l"></div></div><div class="guide">By when</div></div></div>')
    bn, pb = hd.get("bad") or {}, hd.get("push") or {}
    bad = ((f'<p class="muted">The bad news most likely: {c(bn["news"])}</p>' if bn.get("news") else "")
           + "<ol class='tight'>" + "".join(f"<li><b>{lab}</b> {c(bn.get(k))}</li>" for lab, k in (("Say it plainly first.", "plainly"), ("The facts.", "facts"),
                                           ("What it means for you.", "means"), ("What I recommend.", "recommend"), ("What I need from you.", "need")) if bn.get(k)) + "</ol>")
    push = table(["", ""], [[f"<b>{lab}</b>", c(pb.get(k))] for lab, k in (("Who", "role"), ("Their likely position", "position"), ("The worry behind it", "worry"),
                                                                       ("The data to show", "data"), ("The small test to propose", "test"),
                                                                       ("When to take it to the sponsor", "escalate")) if pb.get(k)])
    risks = table(["Risk", "Early warning sign", "What I'll do"], [[c(r.get("risk")), c(r.get("sign")), c(r.get("action"))] for r in hd.get("risks") or []])
    part4 = (page("Part 4", "When it gets hard: a change of scope", sub(f"The request you're most likely to get") + note + sub("A blank one, for the next request") + blank, private=True)
             + page("Part 4", "When it gets hard: bad news, pushback, risks", sub("Bad news, prepared") + bad + sub("Pushback, prepared") + push + sub("Risk list") + risks, private=True))
    # Part 5: the handover pack
    part5 = page("Part 5", "The handover pack", f"<p>What {c(client)} receives at the end, to run it without me.</p>"
                 + table(["What you receive", "What it is for"], [[f"<b>{c(x.get('a'))}</b>", c(x.get("b"))] for x in ho.get("items") or [] if isinstance(x, dict)]))
    # Part 6: at a glance
    cal = table(["Week", "Key meeting", "Deliverable", "Decision"], [[f"<b>{t(x['week'])}</b>", c(x.get("meeting")), c(x.get("deliverable")), c(x.get("decision"))]
                                                                   for x in gl.get("calendar") or []])
    pays = table(["Payment milestone", "Invoice date"], [[c(x.get("a")), c(x.get("b"))] for x in gl.get("payments") or [] if isinstance(x, dict)])
    part6 = page("Part 6", "Your engagement at a glance", cal + pays
                 + (sub("Before kick-off") + '<ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in gl.get("before") or []) + "</ol>" if gl.get("before") else "")
                 + (sub("After the handover") + f"<p>{t(gl['next_step'])}</p>" if gl.get("next_step") else ""), private=True)
    cov = cover(d, f"Engagement Kit: {client}", f"Prepared by the Consultant's Office for {d.name or 'you'}")
    return cov + part1 + part2 + part3 + part4 + part5 + part6


def r_profile(d: Doc) -> str:
    """The Profile Kit, five separate files (instructions of 15 Dec 2026): the profile (A4, three pages) is the main PDF; the intro
    slides (16:9), the host's script, the bios and the private guide each download on their own. A4 and slides never share a file."""
    from app.domain.event import profile as P
    c = tclean
    pr, sl, sc, bi, gd = (d.out.get(x, {}) for x in ("profile", "slides", "script", "bios", "guide"))
    h = pr.get("headline") or ""
    from app.domain.event import chain
    # never a silhouette or a stand-in: with no photo the block is left out and the layout closes up (review of 16 Dec, fix A)
    photo = f'<img src="{d.photo()}" alt="{html.escape(d.name or "")}">' if d.photo() else ""
    solo = "" if photo else " solo"
    pic = lambda cls: f'<div class="{cls}">{photo}</div>' if photo else ""
    stages = [x for x in pr.get("framework") or [] if isinstance(x, dict) and x.get("stage")]
    fw_visual = V.stage_flow([x["stage"] for x in stages], d.pal, w=640, h=84) if stages else ""
    case = pr.get("case") or {}
    contact = chain.contacts(d.k)
    nums = "".join(f'<div class="pn"><b>{c(n.get("figure"))}</b><span>{c(n.get("label"))}</span></div>' for n in pr.get("numbers") or [])
    top = str(pr.get("hero") or "").strip() or h            # the customer story, with the feeling in it
    under = next((x for x in (pr.get("oneliner"), h) if x and not P.close_lines(x, top)), "")      # beneath it, and saying something else
    page1 = (f'<section class="doc sheet fit pf"><div class="pf-hero{solo}">{pic("pf-photo")}<div>'
             f'<div class="pf-name">{t(d.name)}</div><div class="pf-practice">{t(d.practice)}</div>'
             f'<h1 class="pf-head">{c(top)}</h1>' + (f'<div class="pf-one">{c(under)}</div>' if under else "") + "</div></div>"
             + (f'<div class="pf-nums">{nums}</div>' if nums else "")
             + (f'<h3 class="sub">About</h3>{cparas(pr.get("about") or [])}' if pr.get("about") else "") + "</section>")
    case_html = "" if not any(case.get(x) for x in ("client", "problem", "did", "figure")) else ('<div class="pf-case"><div><div class="k">A client story</div>'
                 + (f'<p><b>{c(case.get("client"))}.</b> {c(case.get("problem"))}</p>' if case.get("client") or case.get("problem") else "")
                 + (f'<p>{c(case.get("did"))}</p>' if case.get("did") else "") + "</div>"
                 + (f'<div class="pf-big"><b>{c(case["figure"])}</b><span>{c(case.get("figure_label"))}</span></div>' if case.get("figure") else "") + "</div>")
    page2 = (f'<section class="doc sheet fit pf"><div class="pf-top">{t(" · ".join(x for x in (d.name, d.practice) if x))}</div>'
             + (f'<h3 class="sub">How I work</h3><div style="margin:4pt 0 6pt">{fw_visual}</div>' + (f'<div class="pf-stages" style="grid-template-columns:repeat({max(1, min(len(stages), 6))},1fr)">'
                + "".join(f'<div><b>{c(x["stage"])}</b><p>{c(x.get("line"))}</p></div>' for x in stages) + "</div>" if any(x.get("line") for x in stages) else "") if stages else "")
             + case_html
             + (f'<h3 class="sub">What clients get</h3><ol class="tight">' + "".join(f'<li><b>{c(x.get("name"))}.</b> {c(x.get("line"))}</li>' for x in pr.get("offer") or [] if isinstance(x, dict)) + "</ol>"
                if pr.get("offer") else "")
             + ("<h3 class=\"sub\">What people say</h3>" + "".join(f'<div class="quote" style="font-size:12pt">“{c(x.get("a"))}”<div class="qby">{c(x.get("b"))}</div></div>'
                                                              for x in pr.get("testimonials") or [] if isinstance(x, dict)) if pr.get("testimonials") else "")
             + "</section>")
    talks = "".join(f'<div class="pf-talk"><h3>{c(x.get("title"))}</h3><p>{c(x.get("abstract"))}</p>'
                    + (f'<div class="muted">For {c(x["for_whom"]).rstrip(".")}</div>' if x.get("for_whom") else "")
                    + '<div class="pf-formats">' + "".join(f'<span class="chip">{c(fm)}</span>' for fm in x.get("formats") or []) + "</div></div>"
                    for x in pr.get("talks") or [] if isinstance(x, dict))
    page3 = (f'<section class="doc sheet fit pf"><div class="pf-top">{t(" · ".join(x for x in (d.name, d.practice) if x))}</div>'
             f'<h3 class="sub">What I speak and write about</h3><div class="pf-talks">{talks}</div>'
             + (f'<h3 class="sub">What I see coming</h3>{cparas(pr.get("future"))}' if pr.get("future") else "")
             + ('<div class="pf-contact"><div class="pf-cname">' + t(d.name) + (f"<span>{t(d.practice)}</span>" if d.practice else "") + "</div>"
                + "".join(f'<div><span>{t(lab)}</span>{t(v)}</div>' for lab, v in contact) + "</div>" if contact else "")
             + "</section>")
    profile = page1 + page2 + page3
    # the intro slides: six, for two minutes
    ps = sl.get("problem") or {}
    s1 = (f'<div class="sl-me{solo}">{pic("pf-photo big")}<div><div class="pf-name" style="font-size:30pt">{t(d.name)}</div>'
          f'<div class="pf-practice">{t(d.practice)}</div><h2 style="margin-top:8mm">{t(h)}</h2></div></div>')
    s2 = (f'<h2>{c(ps.get("sentence"))}</h2>' + (f'<div class="bignum"><b>{c(ps["figure"])}</b><span>{c(ps.get("label"))}</span></div>' if ps.get("figure") else ""))
    s3 = (f'<h2>How I work</h2><div style="margin:2mm 0 6mm">{V.stage_flow([x["stage"] for x in stages], d.pal, w=900, h=96)}</div>'
          f'<div class="steps" style="grid-template-columns:repeat({max(1, min(len(stages), 6))},1fr)">'
          + "".join(f'<div class="step"><h3>{c(x["stage"])}</h3><p>{c(x.get("line"))}</p></div>' for x in stages) + "</div>") if stages else "<h2>How I work</h2>"
    s4 = ((f'<div class="bignum" style="margin-top:4mm"><b>{c(case["figure"])}</b><span>{c(case.get("figure_label"))}</span></div>' if case.get("figure") else "")
          + f'<h2 style="font-size:26pt">{c(case.get("client"))}</h2><ul class="clean pts">' + "".join(f"<li>{c(case.get(k))}</li>" for k in ("problem", "did") if case.get(k)) + "</ul>")
    s5 = "<h2>What I speak and write about</h2><ol class='clean pts'>" + "".join(f"<li><b>{c(x.get('title'))}</b></li>" for x in pr.get("talks") or [] if isinstance(x, dict)) + "</ol>"
    s6 = (f'<div class="sl-me{solo}">{pic("pf-photo big")}<div><div class="pf-name" style="font-size:28pt">{t(d.name)}</div>'
          + (f'<h2 style="font-size:24pt;margin:5mm 0">{c(pr["oneliner"])}</h2>' if pr.get("oneliner") else "")
          + '<div class="deck-contact">' + "<br>".join(t(v) for _, v in contact) + "</div></div></div>")
    shown = [("", s1), ("The problem I solve", s2), ("", s3)] + ([("One result", s4)] if case_html else []) + [("", s5), ("", s6)]
    deck = "".join(slide(d, kick, inner, i + 1, len(shown), cls="pf-slide") for i, (kick, inner) in enumerate(shown))
    # the host's script, with the organiser's two gaps marked for them
    text = [c(x) for x in sc.get("script") or []]
    fill = lambda s: s.replace(P.EVENT, '<span class="fill">event name<i>for the organiser</i></span>').replace(P.TALK, '<span class="fill">talk title<i>for the organiser</i></span>')
    words = len(" ".join(text).replace(P.EVENT, "event").replace(P.TALK, "talk").split())
    script = (f'<section class="doc sheet"><div class="doc-head"><div class="for">For the organiser to read aloud</div><h1>Introducing {t(d.name)}</h1></div>'
              f'<div class="time">About {round(words / 2.4)} seconds, read aloud</div>'
              + (f'<p class="muted"><b>How to say the name:</b> {t(sc["pronounce"])}</p>' if sc.get("pronounce") else "")
              + '<div class="script" style="margin-top:10pt">' + "".join(f"<p>{fill(p)}</p>" for p in text) + "</div></section>")
    bios = (f'<section class="doc sheet"><div class="doc-head"><div class="for">Ready to copy into brochures, LinkedIn and websites</div><h1>{t(d.name)}: bios</h1></div>'
            + "".join(f'<div class="copybox"><div class="ck">{lab}</div>{cparas(bi.get(k))}</div>'
                      for lab, k in (("50 words", "b50"), ("100 words", "b100"), ("200 words", "b200")) if bi.get(k)) + "</section>")
    notes = list((sl.get("notes") or [])[:6])
    if not case_html and len(notes) > 3:
        notes.pop(3)                                    # no client story, so no slide for one
    guide = ('<section class="doc sheet"><div class="doc-head"><div class="for private">Private: for you only</div><h1>How to use your Profile Kit</h1></div>'
             '<table class="t"><tr><th>When you get</th><th>Send</th></tr>' + "".join(f"<tr><td><b>{t(x['a'])}</b></td><td>{t(x['b'])}</td></tr>" for x in gd.get("send") or []) + "</table>"
             + f'<p style="margin-top:8pt"><b>When to update it:</b> {t(gd.get("update") or P.UPDATE)}</p>'
             + (f'<h3 class="sub">Before you send</h3><ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in gd["before"]) + "</ol>" if gd.get("before") else "")
             + ('<h3 class="sub">What to say on each slide: two minutes</h3><table class="t">' + "".join(f"<tr><td style='width:12%'><b>Slide {i + 1}</b></td><td>{c(x)}</td></tr>" for i, x in enumerate(notes)) + "</table>" if notes else "")
             + "</section>")
    parts = {"slides": deck, "script": script, "bios": bios, "guide": guide}
    if d.part in parts:
        return parts[d.part]
    if getattr(d, "target", "screen") == "pdf":
        return profile                                  # the profile alone: every other file downloads on its own
    return profile + deck + script + bios + guide


def r_negotiation(d: Doc) -> str:
    """The Negotiation Prep Pack: private, the deal on one page first, then the sections; the questions as cards easy to scan in the
    room (instructions of 15 Dec 2026)."""
    from app.domain.event import negotiation as N
    pk = d.out.get("pack", {})
    c = tclean
    client = d.dream.get("company") or "the client"
    sub = lambda x: f'<h3 class="sub">{t(x)}</h3>'
    lst = lambda v: cbullets([x for x in v or [] if str(x).strip()]) if v else ""

    def page(title, inner):
        return (f'<section class="doc sheet fit"><div class="doc-head"><div class="for private">Private: never goes to the client · {t(client)}</div>'
                f'<h1>{t(title)}</h1></div>{inner}</section>')

    def table(cols, rows):
        return ('<table class="t"><tr>' + "".join(f"<th>{t(x)}</th>" for x in cols) + "</tr>"
                + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</table>") if rows else ""

    dl = pk.get("deal") or {}
    deal = ('<div class="ng-deal">'
            + "".join(f'<div class="ng-k">{t(lab)}</div><div>{v}</div>' for lab, v in (
                ("What I'm proposing", "<b>" + c(dl.get("level")) + "</b>" + (f". {c(dl['scope'])}" if dl.get("scope") else "")),
                ("The fee", f'<b class="ng-fee">{c(dl.get("fee"))}</b>' + (f' · {c(dl["share"])} of the first-year value' if dl.get("share") else "")),
                ("The value to them", c(dl.get("value"))),
                ("My walk-away point", f"<b>{c(dl.get('walkaway'))}</b>" + (f'<div class="ng-say">“{c(dl["walkaway_sentence"])}”</div>' if dl.get("walkaway_sentence") else "")),
                ("If there's no deal", c(dl.get("alternative")))) if v and v != "<b></b>")
            + "</div>" + sub("Three things I protect") + '<div class="grid3">'
            + "".join(f'<div class="tile"><b>{c(x)}</b></div>' for x in dl.get("protect") or []) + "</div>"
            + sub("Before you go in") + '<ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in pk.get("take") or []) + "</ol>")
    wn = pk.get("who") or {}
    who = ((f"<p><b>Who decides:</b> {c(wn.get('decider'))}</p>" if wn.get("decider") else "")
           + (f"<p><b>The four dials:</b> {c(wn.get('dials'))}</p>" if wn.get("dials") else "")
           + (f"<p><b>What that means for you:</b> {c(wn.get('style'))}</p>" if wn.get("style") else "")
           + table(["Who else may join", "What they care about", "How they usually push"],
                   [[f"<b>{c(x.get('who'))}</b>", c(x.get("cares")), c(x.get("pushes"))] for x in wn.get("others") or [] if isinstance(x, dict)]))
    by = {}
    for b in pk.get("buying") or []:
        if isinstance(b, dict) and b.get("point"):
            by.setdefault(str(b.get("topic") or "").lower(), []).append(b)
    buying = "".join(sub(N.TOPICS[tp]) + "<ul class='clean'>" + "".join(
        f'<li>{c(b["point"])}' + (f' <span class="chip">{N.TYPICAL}</span>' if b.get("inferred") else _src(d, b)) + "</li>" for b in by[tp]) + "</ul>"
        for tp in N.TOPICS if tp in by)
    groups = {}
    for q in pk.get("questions") or []:
        groups.setdefault(q["group"], []).append(q)
    n = 0
    qcards = ""
    for g in N.GROUPS:
        if g not in groups:
            continue
        cards = ""
        for q in groups[g]:
            n += 1
            cards += (f'<div class="ng-q"><div class="ng-qq"><span class="rnum">{n}</span>“{c(q.get("q"))}”</div>'
                      + (f'<div class="muted">Why: {c(q["why"])}</div>' if q.get("why") else "")
                      + f'<div class="ng-a">{c(q.get("answer"))}</div>'
                      + (f'<div class="ng-t"><b>Trade:</b> {c(q["trade"])}</div>' if q.get("trade") else "") + "</div>")
        qcards += sub(g) + f'<div class="ng-qs">{cards}</div>'
    trades = table(["If they ask for", "I can offer", "In return for", "Never"],
                   [[c(r.get("ask")), f"<b>{c(r.get('offer'))}</b>", c(r.get("get")), f'<span class="muted">{c(r.get("never"))}</span>'] for r in pk.get("trades") or []])
    ladder = ('<ol class="ng-ladder">' + "".join(f'<li><b>{c(x.get("give"))}</b><span>in return for {c(x.get("get"))}</span></li>' for x in pk.get("ladder") or [])
              + '<li class="never"><b>Never: a lower fee for the same scope.</b></li></ol>')
    moves = "".join(f'<p><b>{t(m["move"])}.</b> {c(m["words"])}</p>' for m in pk.get("moves") or [])
    sig = table(["Signal", "What it usually means", "What to do"], [[f"<b>{c(x.get('signal'))}</b>", c(x.get("means")), c(x.get("do"))]
                                                                   for x in pk.get("signals") or [] if isinstance(x, dict)])
    tough = table(["If", "Do this"], [[f"<b>{c(x.get('a'))}</b>", c(x.get("b"))] for x in pk.get("tough") or [] if isinstance(x, dict)])
    ph = pk.get("phrases") or {}
    phrases = (f'<div class="grid2"><div><div class="ng-k">Use</div>{lst(ph.get("use"))}</div>'
               f'<div><div class="ng-k" style="color:#B4462F">Avoid</div>{lst(ph.get("avoid"))}</div></div>')
    cl = pk.get("close") or {}
    close = ((f"<p><b>How to close:</b> {c(cl.get('how'))}</p>" if cl.get("how") else "")
             + '<div class="copybox"><div class="ck">The follow-up email, ready to send</div>'
             + (f"<p><b>Subject:</b> {c(cl.get('email_subject'))}</p>" if cl.get("email_subject") else "")
             + cmail(d, cl.get("email")) + "</div>"
             + (f"<p><b>If there's no deal:</b> “{c(cl.get('no_deal'))}”" + (f" Follow up: {c(cl['follow_up'])}." if cl.get("follow_up") else "") + "</p>" if cl.get("no_deal") else ""))
    check_html = (sub("Defaults to confirm, and gaps") + '<ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in pk["checklist"]) + "</ol>") if pk.get("checklist") else ""
    return _inline_cites(d, page("The deal on one page", deal)
            + page("Who you're negotiating with", who + buying)
            + page("The likely questions and pushbacks", qcards)
            + page("What you'll trade, and what you won't", sub("Your trade table") + trades + sub("The concession ladder") + ladder)
            + page("In the room", sub("Moves") + moves + sub("Signals to read") + sig + sub("When it turns") + tough)
            + page("Words, and the close", sub("Phrases to use, and phrases to avoid") + phrases + sub("Closing and after") + close + check_html))


def r_retainer(d: Doc) -> str:
    """The Retainer Proposal (client-facing, four pages after the cover, ready to sign) and the private Retainer Playbook, its own
    file (instructions of 15 Dec 2026)."""
    from app.domain.event import retainer as R
    pr, pb = d.out.get("proposal", {}), d.out.get("playbook", {})
    c = tclean
    client = d.dream.get("company") or "you"
    sub = lambda x: f'<h3 class="sub">{t(x)}</h3>'
    me = " · ".join(x for x in (d.name, d.practice) if x)

    def page(title, inner, private=False):
        lab = "Private: for you only" if private else me
        return (f'<section class="doc sheet{"" if private else " fit"}"><div class="doc-head"><div class="for{" private" if private else ""}">{t(lab)}</div>'
                f'<h1>{t(title)}</h1></div>{inner}</section>')

    def table(cols, rows):
        return ('<table class="t"><tr>' + "".join(f"<th>{t(x)}</th>" for x in cols) + "</tr>"
                + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</table>") if rows else ""

    ach = pr.get("achieved") or []
    p1 = ((sub("Results so far" if pr.get("so_far") else "What we achieved together")
           + '<div class="rt-res" style="grid-template-columns:repeat(' + str(max(1, min(len(ach), 3))) + ',1fr)">' + "".join(f'<div><div class="k">{c(x.get("measure"))}</div><div class="rt-ba"><span>{c(x.get("before"))}</span>'
                                              f'<b>{c(x.get("after"))}</b></div></div>' for x in ach) + "</div>") if ach else "")
    p1 += (sub("What's at risk without ongoing care") + '<div class="grid3">'
           + "".join(f'<div class="tile">{c(x.get("risk"))}' + (f'<div class="rt-cost">{c(x["cost"])}</div>' if x.get("cost") else "") + "</div>"
                     for x in pr.get("risks") or [] if isinstance(x, dict)) + "</div>")
    p1 += (sub("What's next") + cbullets(pr.get("next"))) if pr.get("next") else ""
    cards = "".join(f'<div class="rt-opt{" rec" if o["recommended"] else ""}">' + ('<div class="recb">Recommended</div>' if o["recommended"] else "")
                    + f'<div class="nm">{t(o["name"])}</div><div class="ln">{t(o["line"])}</div>'
                    + (f'<div class="fee">{t(o["fee"])}</div>' if o.get("fee") else "")
                    + cbullets(o.get("includes"), "clean check") + (f'<div class="muted">Suits: {c(o["suits"])}</div>' if o.get("suits") else "") + "</div>"
                    for o in pr.get("options") or [])
    year = ('<div class="rt-year">' + "".join(f'<div class="m{" q" if m["review"] else ""}"><b>Month {m["month"]}</b><span>Working sessions</span>'
                                              + ("<span class=rv>Quarterly review</span>" if m["review"] else "")
                                              + "</div>"
                                              for m in pr.get("year") or []) + "</div>"
            + '<div class="rt-q">' + "".join(f'<div><b>Quarter {i // 3 + 1}</b> {c(m["improvement"])}</div>' for i, m in enumerate(pr.get("year") or []) if m.get("improvement")) + "</div>")
    p2 = f'<div class="rt-opts">{cards}</div>' + sub("A year with us") + year
    mo = pr.get("month") or {}
    tm = pr.get("terms") or {}
    p3 = (sub("Every month") + table(["", ""], [[f"<b>{lab}</b>", c(mo.get(k))] for lab, k in (("Working sessions", "sessions"), ("The monthly review report", "report"),
                                                                                       ("Fixes and small changes", "fixes"), ("Urgent issues", "urgent")) if mo.get(k)])
          + (sub("What's included every month") + cbullets(pr.get("monthly"), "clean check") if pr.get("monthly") else "")
          + (sub("Every quarter") + f"<p>{c(pr['quarterly'])}</p>" if pr.get("quarterly") else "")
          + sub("Service levels") + f"<p><b>Response:</b> {c(tm.get('response'))}." + (f" <b>Your contact:</b> {c(pr['contact'])}" if pr.get("contact") else "") + "</p>"
          + (sub("What we need from you") + cbullets(pr.get("from_you")) if pr.get("from_you") else "")
          + sub("What's not included") + cbullets(pr.get("not_included")))
    fees = "; ".join(f'{o["name"]}: {o["fee"]}' for o in pr.get("options") or [] if o.get("fee"))
    terms = table(["", ""], [[f"<b>{lab}</b>", v] for lab, v in (("Fee", t(fees)), ("Minimum term", c(tm.get("min_term"))), ("Notice", c(tm.get("notice"))),
                                                               ("Invoicing and payment", c(tm.get("invoicing"))), ("Fee review", c(tm.get("fee_review"))),
                                                               ("Confidentiality", c(pr.get("confidentiality"))), ("Who owns the work", c(pr.get("ownership")))) if v])
    accept = ('<div class="rt-accept"><div class="k">Acceptance</div><div class="grid2">'
              + "".join(f'<div><div class="lines"><div class="l"></div></div><div class="guide">{t(x)}</div></div>' for x in (
                  "Option chosen", "Start date", f"Signed for {client}: name and role", "Date", f"Signed for {d.practice or d.name}", "Date")) + "</div></div>")
    p4 = (terms + sub("How to start") + '<ol class="tight"><li>Confirm the option you would like.</li><li>Sign below.</li>'
          '<li>We agree the date of the first working session.</li></ol>' + accept)
    proposal = (cover(d, c_raw(pr.get("title")) or f"A monthly partnership with {client}",
                      "A monthly partnership proposal" + (f" for {pr['for_whom']}" if pr.get("for_whom") else ""))
                + page("Where we are, and why it matters", p1) + page("The partnership", p2) + page("How it works", p3) + page("Terms and acceptance", p4))
    jn = pb.get("journey") or {}
    pb1 = (sub("Where this fits in your client journey")
           + '<div class="rt-path">' + "".join(f'<span class="{"on" if x == "Retainer" else ""}">{x}</span>' for x in ("Diagnostic", "Engagement", "Retainer", "Renewal", "Referral")) + "</div>"
           + "".join(f"<p>{t(x)}</p>" for x in (jn.get("year"), jn.get("dream")) if x)
           + sub("When to use it") + f"<p><b>The right moment:</b> {t(pb.get('moment'))}</p>"
           + (f"<p><b>Signals {t(client)} is ready:</b></p>" + cbullets(pb.get("signals")) if pb.get("signals") else "")
           + f"<p><b>When not to use it:</b> {t(pb.get('not_now'))}</p>"
           + sub("How to prepare") + (f"<p><b>Gather the proof</b></p>{cbullets(pb.get('proof'))}" if pb.get("proof") else "")
           + (f"<p><b>The risks of slipping back</b></p>{cbullets(pb.get('slips'))}" if pb.get("slips") else "")
           + (f"<p><b>Why this option:</b> {c(pb['why_option'])}</p>" if pb.get("why_option") else "")
           + ("<p><b>Rehearse three sentences</b></p><ol class='tight'>" + "".join(f"<li><b>{t(x.get('label'))}.</b> {t(x.get('text'))}</li>" for x in pb.get("three") or [] if isinstance(x, dict)) + "</ol>" if pb.get("three") else "")
           + f"<p><b>Your walk-away point:</b> {t(pb.get('walkaway'))}</p>")
    em = pb.get("email") or {}
    pb2 = (sub("How to present it") + "<p class=muted>In the results review or a dedicated 30-minute conversation. Never by email first.</p>"
           + "".join(f'<p><b>{c(x.get("move"))}.</b> {c(x.get("words"))}</p>' for x in pb.get("flow") or [] if isinstance(x, dict))
           + '<div class="copybox"><div class="ck">The follow-up email, ready to send with the proposal attached</div>'
           + (f"<p><b>Subject:</b> {c(em.get('subject'))}</p>" if em.get("subject") else "") + cmail(d, em.get("body")) + "</div>"
           + sub("Objections, and what to say") + table(["They say", "You say"], [[f"<b>“{c(x.get('a'))}”</b>", c(x.get("b"))] for x in pb.get("objections") or [] if isinstance(x, dict)]))
    pb3 = (sub("Keeping and renewing it") + (f"<p><b>The monthly report:</b></p>{cbullets(pb.get('report'))}" if pb.get("report") else "")
           + (f"<p><b>The quarterly review agenda:</b></p>{cbullets(pb.get('review'))}" if pb.get("review") else "")
           + (f"<p><b>Renewal:</b> {c(pb['renewal'])}</p>" if pb.get("renewal") else "")
           + (f"<p><b>Asking for a referral:</b> {c(pb['referral'])}</p>" if pb.get("referral") else "")
           + sub("Before you send") + '<ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in pb.get("before") or []) + "</ol>")
    playbook = page("Retainer Playbook: when and how", pb1, True) + page("Retainer Playbook: presenting it", pb2, True) + page("Retainer Playbook: keeping it", pb3, True)
    if d.part == "playbook":
        return playbook
    if getattr(d, "target", "screen") == "pdf":
        return proposal                              # ready to send: the playbook is its own private file
    return proposal + playbook


def r_findings(d: Doc) -> str:
    """The Findings Deck (16:9, ten to twelve slides), its private presenter guide and the one-page leave-behind, three files
    (instructions of 15 Dec 2026). A slide with nothing to say is left out, never shown with a gap."""
    dk, gd = d.out.get("deck", {}), d.out.get("guide", {})
    c = tclean
    fs = [x for x in dk.get("findings") or [] if isinstance(x, dict)]
    an, lk, co, wt, rc, rd, de = (dk.get(x) if isinstance(dk.get(x), dict) else {} for x in
                                  ("answer", "looked", "cost", "waiting", "recommend", "roadmap", "decision"))
    title = dk.get("title") or an.get("message") or "What we found"
    h2 = lambda x: f"<h2>{c(x)}</h2>"
    block = lambda lab, v: f'<div><div class="k">{lab}</div><p>{c(v)}</p></div>' if v else ""
    S = [("title", None, "")]
    S.append(("answer", "The answer", h2(an.get("message") or title) + '<ol class="fd-lines">' + "".join(f"<li>{c(x)}</li>" for x in an.get("lines") or []) + "</ol>"
              + '<div class="cols two">' + block("We recommend", an.get("recommendation")) + block("The decision we need", an.get("decision")) + "</div>"))
    look = "".join(block(lab, lk.get(k)) for lab, k in (("Scope", "scope"), ("Data reviewed", "data"), ("People we spoke to", "people"), ("Period", "period")))
    if look:
        S.append(("looked", "What we looked at", h2(lk.get("title") or "What this is based on") + f'<div class="cols two">{look}</div>'))
    for i, x in enumerate(fs):
        ex = x.get("exhibit") or {}
        chart = V.exhibit(ex, d.pal) if ex.get("items") else ""
        src = f'<div class="fd-src">Source: {c(x["source"])}</div>' if x.get("source") else ""
        S.append((f"finding{i + 1}", f"Finding {i + 1} of {len(fs)}", h2(x.get("title"))
                  + (f'<div class="fd-ex"><div class="fd-lab">{c(ex.get("label"))}</div>{chart}{src}</div>' if chart else "")
                  + '<div class="cols">' + block("What", x.get("what")) + block("Why", x.get("why")) + block("So what", x.get("so_what")) + "</div>" + ("" if chart else src)))
    if co.get("rows"):
        S.append(("cost", "What it is costing", h2(co.get("title") or "What this costs in a year")
                  + (f'<div class="bignum"><b>{c(co["total"])}</b><span>{c(co.get("total_label"))} (an estimate)</span></div>' if co.get("total") else "")
                  + '<table class="t deck-t"><tr><th>Finding</th><th>How it is worked out</th><th>A year</th></tr>'
                  + "".join(f'<tr><td>{c(r.get("item"))}</td><td>{c(r.get("working"))}</td><td><b>{c(r.get("amount"))}</b></td></tr>' for r in co["rows"]) + "</table>"))
    if wt.get("title") or wt.get("points"):
        S.append(("waiting", "The cost of waiting", h2(wt.get("title")) + (f'<div class="bignum"><b>{c(wt["big"])}</b><span>{c(wt.get("big_label"))}</span></div>' if wt.get("big") else "")
                  + cbullets(wt.get("points"), "clean pts")))
    if rc.get("items"):
        S.append(("recommend", "What we recommend", h2(rc.get("title")) + '<div class="fd-rec"><ol class="fd-lines">'
                  + "".join(f'<li>{c(x["action"])}<span>Fixes finding {x.get("fixes")}</span></li>' for x in rc["items"]) + f'</ol><div>{V.effort_grid(rc["items"], d.pal)}</div></div>'))
    st = [x for x in rd.get("stages") or [] if isinstance(x, dict)]
    if st:
        S.append(("roadmap", "The roadmap", h2(rd.get("title")) + '<div class="cols">' + "".join(
            f'<div><div class="fd-when">{c(x.get("when"))}</div><p><b>{c(x.get("milestone"))}</b></p><p class="deck-small">Measured by: {c(x.get("measure"))}</p></div>' for x in st[:3]) + "</div>"))
    if de.get("decision"):
        S.append(("decision", "The decision we need", h2(de.get("title")) + f'<div class="fd-ask">{c(de["decision"])}</div><div class="cols two">'
                  + block("Who decides", de.get("owner")) + block("By when", de.get("date")) + "</div>"))
    if dk.get("appendix"):
        S.append(("appendix", "Appendix", h2("Method and assumptions") + cbullets(dk["appendix"], "clean pts small")))
    n = len(S)
    deck = title_slide(d, c_raw(title), made(d), n)
    deck += "".join(slide(d, kick, inner, i + 2, n, cls="fd") for i, (_, kick, inner) in enumerate(S[1:]))
    # the private guide
    say = {str(x.get("slide") or "").strip().lower(): x.get("say") for x in gd.get("notes") or [] if isinstance(x, dict)}
    head_p = lambda lab, ti, private: (f'<div class="doc-head"><div class="for{" private" if private else ""}">{t(lab)}</div><h1>{t(ti)}</h1></div>')
    g1 = ('<section class="doc sheet">' + head_p("Private: for you only", "Presenting your findings: 20 minutes", True)
          + '<table class="t"><tr><th>Show</th><th>Time</th><th>How</th></tr>' + "".join(f'<tr><td><b>{t(x["a"])}</b></td><td class="nowrap">{t(x["t"])}</td><td>{t(x["b"])}</td></tr>' for x in gd.get("run") or []) + "</table>"
          + '<h3 class="sub">What to say on each slide</h3><table class="t">'
          + "".join(f'<tr><td style="width:24%"><b>{i + 1}. {t(kick or "Title")}</b></td><td>{c(say[key])}</td></tr>' for i, (key, kick, _) in enumerate(S) if say.get(key)) + "</table></section>")
    em = gd.get("email") if isinstance(gd.get("email"), dict) else {}
    g2 = ('<section class="doc sheet">' + head_p("Private: for you only", "Questions, pushback and after", True)
          + '<h3 class="sub">Likely questions</h3>' + "".join(f'<p><b>“{c(x.get("a"))}”</b> {c(x.get("b"))}</p>' for x in gd.get("qa") or [] if isinstance(x, dict))
          + (f'<h3 class="sub">If they question the data</h3><p>{c(gd["pushback"])}</p>' if gd.get("pushback") else "")
          + '<div class="copybox"><div class="ck">The follow-up email, ready to send</div>' + (f'<p><b>Subject:</b> {c(em["subject"])}</p>' if em.get("subject") else "")
          + cmail(d, em.get("body")) + "</div>"
          + ('<h3 class="sub">Before you present</h3><ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in gd["before"]) + "</ol>" if gd.get("before") else "") + "</section>")
    # the leave-behind: slide 2, on one A4 page
    lv = ('<section class="doc sheet fit">' + head_p(" · ".join(x for x in (d.name, d.practice) if x), c_raw(title), False)
          + '<h3 class="sub">What we found</h3><ol class="tight">' + "".join(f"<li>{c(x)}</li>" for x in an.get("lines") or []) + "</ol>"
          + (f'<p><b>What it costs:</b> about {c(co["total"])} {c(co.get("total_label"))} (an estimate).</p>' if co.get("rows") and co.get("total") else "")
          + (f'<h3 class="sub">What we recommend</h3><p>{c(an["recommendation"])}</p>' if an.get("recommendation") else "")
          + (f'<h3 class="sub">The decision we need</h3><p>{c(de.get("decision") or an.get("decision"))}' + (f' <b>Who:</b> {c(de["owner"])}.' if de.get("owner") else "")
             + (f' <b>By:</b> {c(de["date"])}.' if de.get("date") else "") + "</p>" if de.get("decision") or an.get("decision") else "")
          + f'<div class="contact-line">{html.escape(d.contact_line())}</div></section>')
    if d.part == "guide":
        return g1 + g2
    if d.part == "leave":
        return lv
    if d.target == "pdf":
        return deck                                  # slides only: the guide and the leave-behind are their own files
    return deck + g1 + g2 + lv


def c_raw(s) -> str:
    """tclean for a helper that escapes by itself."""
    return html.unescape(tclean(s))


def r_outlook(d: Doc) -> str:
    """The Outlook Paper (client-facing, up to ten A4 pages, sources numbered once) and its private kit, two files (instructions of
    15 Dec 2026)."""
    from app.domain.event import outlook as O
    pp, kt = d.out.get("paper", {}), d.out.get("kit", {})
    c = tclean
    y0, y1 = (pp.get("years") or list(O.horizon(d.inputs)))[:2]
    title = c_raw(pp.get("title"))
    sub = lambda x: f'<h3 class="sub">{t(x)}</h3>'
    who = " · ".join(x for x in (d.name, d.practice) if x)

    def page(kick, ti, inner, private=False):
        return (f'<section class="doc sheet{" fit" if kick != "The next 12 months" and not private else ""}"><div class="doc-head"><div class="for{" private" if private else ""}">{t(kick)}</div><h1>{c(ti)}</h1></div>{inner}</section>')

    def cite(rows):
        return "<p>" + " ".join(c(x.get("text")) + _src(d, x) for x in rows or []) + "</p>" if rows else ""

    nums = "".join(f'<div><b>{c(x.get("figure"))}</b><span>{c(x.get("label"))}{_src(d, x)}</span></div>' for x in pp.get("numbers") or [])
    p2 = page("The argument in one page", title, f'<div class="ol-thesis">{cparas(pp.get("thesis"))}</div>' + (f'<div class="ol-nums">{nums}</div>' if nums else "")
              + sub("What leaders should do this year") + '<ol class="ol-do">' + "".join(f"<li>{c(x)}</li>" for x in pp.get("actions") or []) + "</ol>")

    def exhibit(ex):
        items = ex.get("items") or []
        if not items:
            return ""
        refs = "".join(dict.fromkeys(_src(d, i) for i in items))
        names = "; ".join(dict.fromkeys(x for x in ((d.src.get(i["source"]) or {}).get("publisher") or (d.src.get(i["source"]) or {}).get("host") or "" for i in items) if x))
        line = f'<div class="ol-src">Source: {t(names)}{refs}</div>' if names or refs else ""
        unit = str(ex.get("unit") or "").strip()
        if len(items) == 1:
            v = f"{items[0]['value']:,.10g}"
            v = f"{v}%" if unit.lower().startswith(("%", "percent")) else f"₹{v}{unit.replace('₹', ' ').rstrip()}" if unit.startswith("₹") else f"{v} {unit}".strip()
            return f'<div class="ol-ex one"><b>{t(v)}</b><span>{c(items[0]["label"])}. {c(ex.get("label"))}</span>{line}</div>'
        return f'<div class="ol-ex"><div class="ol-lab">{c(ex.get("label"))}</div>{V.exhibit(ex, d.pal)}{line}</div>'

    trends = "".join(page(f"Trend {i + 1} of {len(pp.get('trends') or [])}", x.get("title"),
                          (sub("Globally") + cite(x.get("globally")) if x.get("globally") else "") + (sub("In India") + cite(x.get("india")) if x.get("india") else "")
                          + exhibit(x.get("exhibit") or {})
                          + f'<div class="callout"><b>What it means for you</b><p>{c(x.get("means"))}</p>' + (f'<p>{c(x["example"])}</p>' if x.get("example") else "") + "</div>"
                          + (f'<p><b>What to watch:</b> {c(x["watch"])}</p>' if x.get("watch") else ""))
                     for i, x in enumerate(pp.get("trends") or []))
    sg = pp.get("signal") or {}
    p6 = page("The weak signal", sg.get("title") or "One small thing worth watching", f'<div class="ol-pull">{c(sg.get("what"))}</div>'
              + (sub("Why it matters") + f"<p>{c(sg['why'])}</p>" if sg.get("why") else "") + (sub("Where it is already happening") + f"<p>{c(sg['example'])}{_src(d, sg)}</p>" if sg.get("example") else "")
              + (sub("What would confirm it in the next 12 months") + cbullets(sg.get("confirm")) if sg.get("confirm") else "")) if sg.get("what") else ""
    sc = pp.get("scenarios") or {}
    its = sc.get("items") or []
    side = lambda x: (f'<div class="ol-sc"><h2>{c(x.get("name"))}</h2><p><b>In {y1}:</b> {c(x.get("looks"))}</p>' + (f'<p><b>What would have to be true:</b> {c(x["must"])}</p>' if x.get("must") else "")
                      + (f"<p><b>Early signs:</b></p>{cbullets(x.get('signs'))}" if x.get("signs") else "") + "</div>")
    p7 = page("Two scenarios", f"Two ways {y0} to {y1} could go", f'<div class="ol-q"><span>{c(its[0].get("name"))}</span><div><i>It turns on one question</i>{c(sc.get("uncertainty"))}</div><span>{c(its[1].get("name"))}</span></div>'
              f'<div class="grid2">{side(its[0])}{side(its[1])}</div>' + (sub("Moves that work in both") + cbullets(sc.get("both"), "clean check") if sc.get("both") else "")) if len(its) == 2 else ""
    rd = pp.get("ready") or {}
    p8 = page("A readiness check", "Where does your business stand?", "<p>Score each question: 0 for no, 1 for partly, 2 for yes. Then add them up.</p>"
              '<table class="t ol-ready">' + "".join(f'<tr><td><b>{i + 1}</b></td><td>{c(q)}</td><td class="nowrap">' + "".join(f'<span class="pip">{v}</span>' for v in (0, 1, 2)) + "</td></tr>"
                                                    for i, q in enumerate(rd.get("questions") or [])) + "</table>"
              + ('<div class="grid3">' + "".join(f'<div class="tile"><div class="ol-band">{b["from"]} to {b["to"]}</div><b>{c(b.get("name"))}</b><p>{c(b.get("means"))}</p><p><b>First:</b> {c(b.get("first"))}</p></div>'
                                                for b in rd["bands"]) + "</div>" if rd.get("bands") else "")) if rd.get("questions") else ""
    ag = pp.get("agenda") or {}
    p9 = page("The next 12 months", "An agenda for the next 12 months", '<div class="grid3">' + "".join(
        f'<div class="ol-ag"><h2>{lab}</h2>{cbullets(ag.get(key), "clean check")}</div>' for lab, key in (("First 90 days", "d90"), ("By six months", "m6"), ("By twelve months", "m12"))) + "</div>@@") if ag else ""
    photo = f'<img src="{d.photo()}" alt="">' if d.photo() else ""
    mail, phone, li = d.k.get("email") or "", d.k.get("phone") or "", d.k.get("linkedin") or ""
    reach = f"write to me at {mail}" if mail else f"call or message me on {phone}" if phone else f"message me on LinkedIn ({li})" if li else ""
    from app.domain.event import chain
    contact = " · ".join(t(v) for lab, v in chain.contacts(d.k) if lab != "City")
    about = (f'<div class="ol-bio">{photo}<div>{cparas(pp.get("bio"))}</div></div>'
               + (f'<div class="callout"><p>If you\'d like to talk through where your business stands, {t(reach)}. I set aside a few 30-minute conversations each month for '
                  f'leaders who have read this paper.</p><p>{contact}</p></div>' if reach else f"<p>{contact}</p>") + d.sources())
    d.sourced = True
    # the agenda and the author share a page: neither fills one alone
    p9 = p9.replace("@@", f'<h2 class="ol-about">About the author: {t(d.name)}</h2>{about}') if p9 else page("About the author", d.name or "The author", about)
    cov = cover(d, title, f"An outlook for {y0} to {y1}").replace('<div class="foot"><div>', f'<div class="foot"><div>{photo.replace("<img", "<img class=ol-face") if photo else ""}', 1)
    paper = cov + p2 + trends + p6 + p7 + p8 + p9
    # the kit
    msg = lambda x: (f'<div class="copybox"><div class="ck">{t(x["name"])}</div>' + (f'<p><b>Subject:</b> {c(x["subject"])}</p>' if x.get("subject") else "") + cparas(x.get("body")) + "</div>")
    tk = kt.get("talk") or {}
    priv = "Private: how to use your paper"
    k1 = page(priv, "Your paper opens doors", "<p>Use it in your first 90 days to start conversations with your network, on LinkedIn, and when you speak at events.</p>"
              + (sub("Where it appears in your First 90 Days") + cbullets(kt.get("plan")) if kt.get("plan") else "")
              + sub("Who to send it to, and how") + '<table class="t"><tr><th>Who</th><th>How</th><th>When</th></tr>' + "".join(f"<tr><td><b>{t(a)}</b></td><td>{t(b)}</td><td>{t(w)}</td></tr>" for a, b, w in O.WHO) + "</table>"
              + sub("Messages, ready to send") + "<p class=muted>Before each email, add one personal line at the top: something only the two of you would know.</p>" + "".join(msg(x) for x in kt.get("messages") or []), True)
    k2 = page(priv, "Six LinkedIn posts", "<p class=muted>Most of your network isn't ready to buy today, so posts keep them warm until they are. Two a week, in this order.</p>"
              + "".join(f'<div class="copybox"><div class="ck">{t(x["when"])} · {t(x["about"])}</div><p><b>{c(x.get("hook"))}</b></p>{cparas(x.get("lines"))}<p>{c(x.get("question"))}</p></div>' for x in kt.get("posts") or []), True)
    k3 = page(priv, "The talk, and when someone replies", (sub("The 20-minute talk" + (f": {c_raw(tk['title'])}" if tk.get("title") else "")) + (f'<div class="callout"><b>Open with</b><p>{c(tk["opening"])}</p></div>' if tk.get("opening") else "")
              + '<table class="t">' + "".join(f'<tr><td class="nowrap"><b>{t(x.get("minutes"))} min</b></td><td>{c(x.get("what"))}</td></tr>' for x in tk.get("outline") or [] if isinstance(x, dict)) + "</table>"
              + "<p><b>Slide headlines</b></p><ol class='tight'>" + "".join(f"<li>{c(x)}</li>" for x in tk.get("headlines") or []) + "</ol>" if tk else "")
              + sub("When someone replies") + cbullets(kt.get("first")) + (f"<p><b>When they ask, “Can you help us with this?”</b> {c(kt['help'])}</p>" if kt.get("help") else "")
              + sub("Keep it fresh") + f"<p>{t(O.FRESH)}</p>" + (sub("Notes on sources") + bullets(kt.get("notes")) if kt.get("notes") else ""), True)
    kit = k1 + k2 + k3
    if d.part == "kit":
        d.src_order = []
        return kit
    return paper if d.target == "pdf" else paper + kit


def r_ninety(d: Doc) -> str:
    """The Launch Plan: a poster first, then the maths, what to finish before launch, the blocks, the weeks, the hours, the messages and
    the tracker; the one-page wall plan is its own file (instructions of 15 Dec 2026)."""
    from app.domain.event import ninety as N
    pl = d.out.get("plan", {})
    c = tclean
    m = pl.get("maths") or {}
    practice = pl.get("practice") or d.practice
    launch = nice_date(pl.get("launch"))
    weeks = [w for w in pl.get("weeks") or [] if isinstance(w, dict)]
    sub = lambda x: f'<h3 class="sub">{t(x)}</h3>'
    s_ = lambda v, one, many: f"{v} {one if v == 1 else many}"

    def page(title, inner):
        return f'<section class="doc sheet fit"><div class="doc-head"><div class="for private">Private: my launch plan · {t(practice)}</div><h1>{t(title)}</h1></div>{inner}</section>'

    def table(cols, rows, cls=""):
        return (f'<table class="t {cls}">' + ("<tr>" + "".join(f"<th>{t(x)}</th>" for x in cols) + "</tr>" if cols else "")
                + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</table>") if rows else ""

    targets = f"write to {m.get('contacts', 0)} people, hold {m.get('talks', 0)} conversations and win {s_(m.get('paid', 0), 'paid diagnostic', 'paid diagnostics')}"
    help_ = c(pl.get("help")).rstrip(".")
    declare = f"I, {t(d.name)}, launch {t(practice)} on {launch}. " + (help_ + ". " if help_ else "") + f"In the next 90 days I will {targets}."
    tiles = lambda rows: '<div class="nd-tiles">' + "".join(f"<div><b>{v}</b><span>{t(lab)}</span></div>" for v, lab in rows) + "</div>"
    activity = tiles([(m.get("contacts", 0), "messages sent"), (m.get("talks", 0), "conversations held"), (m.get("proposed", 0), "diagnostics proposed"), (26, "posts published"), (1, "talk booked")])
    results = tiles([(m.get("paid", 0), "paid diagnostics" if m.get("paid") != 1 else "paid diagnostic"), (m.get("paid", 0), "proposals sent"),
                     (m.get("wins", 0), "engagement signed" if m.get("wins") == 1 else "engagements signed")] + ([(t(m["money"]), "signed, plus GST")] if m.get("money") else []))
    dream = (f"My dream number is {m['dream']} a year. One client through all my levels is worth {m['client']}, so that is {s_(m['clients'], 'client', 'clients')} a year."
             if m.get("dream") and m.get("client") else f"One client through all my levels is worth {m['client']}." if m.get("client") else "")
    p1 = (f'<section class="doc sheet fit nd-poster"><div class="nd-pr">{t(practice)}</div><div class="nd-date">Launching {launch}</div>'
          f'<div class="nd-say">“{declare}”</div>' + (f'<p class="nd-dream">{t(dream)}</p>' if dream else "")
          + sub("What I will do in 90 days") + activity + sub("What I am working towards") + results
          + f'<div class="nd-three"><div class="k">{t(str(pl.get("hours") or ""))} hours a week, and every week, whatever happens</div>{cbullets(pl.get("three"), "clean check")}</div>'
          + V.roadmap(launch, d.pal) + "</section>")
    al = m.get("alone") or {}
    chain = ('<div class="nd-chain">' + "".join(f"<div><b>{v}</b><span>{t(lab)}</span></div>" for v, lab in (
        (m.get("contacts", 0), "people contacted"), (m.get("talks", 0), "conversations"), (m.get("proposed", 0), "diagnostics proposed"), (m.get("paid", 0), "bought")))
        + (f'<div><b>{t(m["money"])}</b><span>signed</span></div>' if m.get("money") else "") + "</div>")
    versions = table(["", "My network only", "My network, LinkedIn and speaking"],
                     [["<b>People contacted</b>", al.get("contacts", 0), m.get("contacts", 0)], ["<b>Conversations</b>", al.get("talks", 0), m.get("talks", 0)],
                      ["<b>Diagnostics proposed</b>", al.get("proposed", 0), m.get("proposed", 0)], ["<b>Diagnostics bought</b>", al.get("paid", 0), m.get("paid", 0)]])
    p2 = page("The maths", f"<p>Worked backwards from {s_(m.get('paid', 0), 'paid diagnostic', 'paid diagnostics')}"
              + (f" and {s_(m['wins'], 'engagement', 'engagements')}" if m.get("wins") else "")
              + (f" ({t(pl.get('diagnostic'))} at {t(m['fee1'])}" + (f", and the next level at {t(m['fee2'])}" if m.get("wins") and m.get("fee2") else "") + ", plus GST)" if m.get("fee1") else "") + ".</p>"
              + chain + sub("Planning assumptions: adjust them after week 4") + bullets(N.ASSUME)
              + f"<p>So {m.get('least', 0)} warm contacts is the least that could work, and {m.get('contacts', 0)} is the number to plan for.</p>"
              + sub("Two versions") + versions
              + (f"<p>My network covers {min(m['network'], m['contacts'])} of the {m['contacts']}." + (f" The other {m['elsewhere']} come from LinkedIn, introductions and events, which is why they start in week 1." if m.get("elsewhere") else "") + "</p>" if m.get("network") else "")
              + (sub("What this adds up to") + f"<p>These 90 days bring {t(m['money'])}, which is {m['share']}% of my dream number of {t(m['dream'])} a year.</p>" if m.get("share") else "")
              + (sub("To add") + '<ol class="tight todo">' + "".join(f"<li>{t(x)}</li>" for x in pl["gaps"]) + "</ol>" if pl.get("gaps") else ""))
    p3 = page("Before launch", table(["", "To finish", "By"], [['<span class="box"></span>', f"<b>{t(x['task'])}</b>" + (f'<div class="muted">{t(x["from"])}</div>' if x.get("from") else ""), short_date(x.get("by"))]
                                                               for x in pl.get("before") or []]))
    bl = pl.get("blocks") or []
    ck = pl.get("checks") or []
    p4 = page("The three blocks", "".join(
        f'<div class="nd-block"><div class="k">{lab}</div><h2>{t(name)}</h2>' + (f"<p>{c(b.get('goal'))}</p>" if b.get("goal") else "")
        + (f"<p><b>Done means:</b> {c(b['done'])}</p>" if b.get("done") else "")
        + (f"<p><b>By day {k['day']}:</b> {k['sent']} messages sent, {s_(k['talks'], 'conversation', 'conversations')}, {s_(k['proposed'], 'diagnostic', 'diagnostics')} proposed, {k['paid']} bought.</p>" if k else "")
        + (f"<p class=muted>Using: {', '.join(c(x) for x in b['assets'])}</p>" if b.get("assets") else "") + "</div>"
        for (lab, name, _), b, k in zip(N.BLOCKS, bl, ck + [None] * 3)))
    short = ["outreach", "conversations", "selling", "content", "review"]

    def week(w):
        hrs = " · ".join(f"{h} {n}" for h, n in zip(w.get("hours") or [], short) if h)
        tr = "".join(f"<div><b>{lab}</b> {c(w.get(key))}</div>" for lab, key in (("Outreach", "outreach"), ("Conversations", "conversations"), ("Selling or delivery", "selling"), ("Visibility", "visibility")) if w.get(key))
        return (f'<div class="nd-week"><div><div class="nd-w">Week {w["week"]}</div><div class="muted">{short_date(w.get("date"))}</div></div>'
                f'<div><div class="nd-f">{c(w.get("focus"))}</div><div class="nd-tr">{tr}</div>' + (f'<div class="muted">Using: {c(w["asset"])}</div>' if w.get("asset") else "") + "</div>"
                f'<div class="nd-done"><b><span class="box"></span>Done by Friday</b><div>{t(w.get("friday"))}</div>' + (f'<div class="muted">Hours: {t(hrs)}</div>' if hrs else "") + "</div></div>")
    p5 = "".join(page(f"{lab}: {name.lower()}", (("<p class=muted>From here on, at least three prospects move at the same time.</p>" if i == 1 else "") + "".join(week(weeks[n]) for n in rng if n < len(weeks))))
                 for i, (lab, name, rng) in enumerate(N.BLOCKS))
    p8 = page("My week", table(["Hours", "On"], [[f"<b>{h}</b>", t(n)] for h, n in zip(pl.get("budget") or [], N.TRACKS)], "nd-hours")
              + (sub("When it happens") + table(["When", "What"], [[f"<b>{c(x.get('a'))}</b>", c(x.get("b"))] for x in pl.get("when") or [] if isinstance(x, dict)]) if pl.get("when") else ""))
    p9 = page("Messages, ready to send", "".join(
        f'<div class="copybox"><div class="ck">{t(x["name"])}</div>' + (f'<p><b>Subject:</b> {c(x["subject"])}</p>' if x.get("subject") else "") + cparas(x.get("body")) + "</div>"
        for x in pl.get("messages") or []))
    known = [[t(x["name"]), t(x["group"])] for x in pl.get("names") or []] or [["", t(g)] for g in N.GROUPS for _ in range(2)]
    rows = (known + [["", ""]] * max(0, 12 - len(known)))[:24]
    tracker = table(N.COLS, [r + [""] * 8 for r in rows], "nd-track")
    ckt = table(["", "Messages", "Conversations", "Proposed", "Bought", "Which assumption to change, and what to do more of"],
                [[f"<b>Day {k['day']}</b>", f"__ of {k['sent']}", f"__ of {k['talks']}", f"__ of {k['proposed']}", f"__ of {k['paid']}", ""] for k in ck], "nd-ck")
    p10 = (page("The pipeline tracker", tracker)
           + page("Reviews, and when things go off plan", sub("Every Friday") + cbullets(pl.get("review"), "clean check") + sub("Day 30, 60 and 90: targets against actuals") + ckt
                  + "<p><b>Day 90:</b> what the results were, what I learnt, and the plan for the next quarter.</p>" + sub("When things go off plan")
                  + table(["If", "Then"], [[f"<b>{c(x.get('a'))}</b>", c(x.get("b"))] for x in pl.get("off") or [] if isinstance(x, dict)])))
    wall = (f'<section class="doc sheet fit nd-wall"><div class="nd-pr">{t(practice)}</div><div class="nd-date">Launching {launch} · 13 weeks</div>'
            + '<div class="nd-grid">' + "".join(f'<div class="b{0 if w["week"] < 5 else 1 if w["week"] < 10 else 2}"><div class="nd-w"><span class="box"></span>Week {w["week"]} <i>{short_date(w.get("date"))}</i></div>'
                                                f'<b>{c(w.get("focus"))}</b><div>{t(w.get("friday"))}</div></div>' for w in weeks) + "</div>"
            + f'<div class="nd-three"><div class="k">Every week, whatever happens</div>{cbullets(pl.get("three"), "clean check")}</div></section>')
    if d.part == "wall":
        return wall
    plan = p1 + p2 + p3 + p4 + p5 + p8 + p9 + p10
    return plan if d.target == "pdf" else plan + wall


RENDER = {"origin_story": r_origin, "client_brief": r_client_brief, "meeting_brief": r_meeting, "diagnostic": r_diagnostic, "proposal": r_proposal,
          "fee_sheet": r_fee, "engagement_plan": r_engagement, "profile_pack": r_profile, "negotiation": r_negotiation, "retainer": r_retainer,
          "findings": r_findings, "outlook": r_outlook, "ninety_days": r_ninety}


# ---------------- whole documents ----------------

def page(d: Doc, inner: str, target: str, title: str) -> str:
    meta = (f'<div class="meta-strings" data-practice="{html.escape(d.practice, quote=True)}" data-title="{html.escape(title, quote=True)}" '
            f'data-contact="{html.escape(d.contact_line(), quote=True)}"></div>')
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
            f"<meta name='viewport' content='width=device-width'><style>{font_css(target)}{css(d.pal)}</style></head><body>{meta}{inner}</body></html>")


async def images(ctx, version, inputs, target) -> dict:
    """The cover picture, the participant's photo and the practice logo: data: URLs for the PDF (WeasyPrint fetches nothing
    else), our own links on screen."""
    from app.integrations import vendors
    ws = await ctx.ws()
    out = {}

    async def data_url(key, mime="image/png"):
        try:
            b = await vendors.storage_get(key)
            return f"data:{mime};base64," + base64.b64encode(b).decode() if b else None
        except Exception:
            return None
    for name, uid in (("cover", version.get("cover")), ("photo", await _photo_id(ctx, inputs))):
        if not uid:
            continue
        up = await ctx.data.uploads.get(uid)
        if up:
            out[name] = (await data_url(up["key"], _mime(up)) if target == "pdf" else f"/api/uploads/{uid}")
    lk = (ws.get("theme") or {}).get("logo_key")
    if lk:
        out["logo"] = await data_url(lk, "image/png")
    return {k: v for k, v in out.items() if v}


def _mime(up) -> str:
    n = (up.get("name") or up.get("key") or "").lower()
    return "image/jpeg" if n.endswith((".jpg", ".jpeg")) else "image/webp" if n.endswith(".webp") else "image/png"


async def _photo_id(ctx, inputs):
    """The participant's photo: from this feature's form, else the one given in the Origin Story."""
    if (inputs or {}).get("photo"):
        return inputs["photo"]
    d = await ctx.data.event_docs.find_one({"feature": "origin_story"})
    return ((d or {}).get("inputs") or {}).get("photo")


async def build(ctx, key: str, target="screen", version_n=None, part=None) -> str:
    """One feature's documents as a whole HTML page (the screen preview, or the PDF's source)."""
    from app.domain.event import engine
    from app.domain.event.visuals import palette
    f = BY_KEY[key]
    docs = await engine.docs_by_key(ctx)
    doc = docs.get(key) or {}
    v = engine.current(doc)
    if version_n:
        v = next((x for x in doc.get("versions") or [] if x["n"] == version_n), v)
    if not v:
        return ""
    k = await engine.known(ctx)
    ws = await ctx.ws()
    pal = palette((ws.get("theme") or {}).get("primary"))
    inputs, dream = written_from(v, doc, docs)
    imgs = await images(ctx, v, inputs, target)
    dg = engine.current(docs.get("diagnostic"))
    if dg:
        out = dg.get("outputs") or {}
        docs.setdefault("diagnostic", {})["_stages"] = (out.get("guide") or out.get("diagnostic") or {}).get("stages")
    d = Doc(f, v, inputs, k, pal, imgs, dream, docs, part)
    d.target = target
    title = (f.get("parts") or {}).get(part) or f["name"]
    if f["key"] == "diagnostic":                       # a client document: the product's name, never the event's "My Diagnostic"
        from app.domain.event.diagnostic import product_name
        title = (f.get("parts") or {}).get(part) or product_name(inputs)
    return page(d, body(d), target, title)


def written_from(v: dict, doc: dict, docs: dict):
    """The notes and dream client a version was written from: a document keeps its own cover and details when the
    notes change later (a new company typed in, say). Versions saved before these were kept use the notes as they are."""
    from app.domain.event import engine
    return (v.get("inputs") if v.get("inputs") is not None else (doc.get("inputs") or {}),
            v.get("dream") if v.get("dream") is not None else engine.dream_client(docs))


async def book(ctx, target="pdf") -> str:
    """My Practice Book: every ready document, bound in order, with a cover, contents and a divider for each day."""
    from app.domain.event import engine
    from app.domain.event.visuals import palette
    docs = await engine.docs_by_key(ctx)
    k = await engine.known(ctx)
    ws = await ctx.ws()
    pal = palette((ws.get("theme") or {}).get("primary"))
    ready = [f for f in FEATURES if engine.current(docs.get(f["key"]))]
    if not ready:
        return ""
    dg = engine.current(docs.get("diagnostic"))
    if dg:
        out = dg.get("outputs") or {}
        docs["diagnostic"]["_stages"] = (out.get("guide") or out.get("diagnostic") or {}).get("stages")
    parts, toc = [], []
    first = None
    for day in sorted({f["day"] for f in ready}):
        parts.append(f'<section class="divider"><div class="day"><div class="d">{html.escape(DAYS[day].split(" · ")[0])}</div>'
                     f'<h1>{html.escape(DAYS[day].split(" · ")[1])}</h1></div></section>')
        toc.append(f'<div class="day">{html.escape(DAYS[day])}</div>')
        for f in [x for x in ready if x["day"] == day]:
            doc = docs[f["key"]]
            v = engine.current(doc)
            inputs, dream = written_from(v, doc, docs)
            imgs = await images(ctx, v, inputs, target)
            d = Doc(f, v, inputs, k, pal, imgs, dream, docs)
            d.target = target
            first = first or d
            parts.append(f'<div id="f-{f["key"]}"></div>' + body(d))
            toc.append(f'<div class="row"><a href="#f-{f["key"]}">{html.escape(f["name"])}</a></div>')
    photo = first.photo()
    pic = f'<img src="{photo}" alt="">' if photo else V.cover_pattern(pal, seed=3)
    cov = (f'<section class="cover"><div class="art">{pic}</div><div class="band"></div><div class="body"><div class="for">{html.escape(k.get("practice") or "")}</div>'
           f'<h1>My practice book</h1><div class="sub">Everything I built at the Gandhinagar programme, 16 to 19 December 2026</div></div>'
           f'<div class="foot"><div><b>{html.escape(k.get("name") or "")}</b>{html.escape(k.get("practice") or "")}</div></div></section>')
    contents = f'<section class="toc sheet"><h1>Contents</h1>{"".join(toc)}</section>'
    return page(Doc(ready[0], {}, {}, k, pal, {}, {}, docs), cov + contents + "".join(parts), target, "My practice book")


def same_line(a, b) -> bool:
    """The same sentence, whatever its full stop and capitals: never printed twice, one under the other."""
    from app.domain.event import check
    return check._norm(str(a or "")) == check._norm(str(b or ""))


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", s or "").strip("-")[:60] or "document"
