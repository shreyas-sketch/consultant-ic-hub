"""Pictures drawn in code for the event documents: inline SVG, so they print sharp and never invent anything.

Every picture is built only from what the participant entered (stages, weeks, scenarios) or from the structure of the
document; none carries a number nobody gave. One accent colour per practice, ink for every word (text never wears the
accent), thin marks, quiet structure. They render the same in WeasyPrint and in a browser.
"""
import html
import math

INK, INK2, MUTED, RULE, WASH = "#151B42", "#454B66", "#7A7F96", "#DCDFEC", "#F4F5FA"


def x(s) -> str:
    return html.escape(str(s or ""), quote=True)


def _hex(c: str):
    c = (c or "").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (35, 48, 138)


def _lum(rgb) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    la, lb = sorted((_lum(_hex(a)), _lum(_hex(b))), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(c: str, with_: str = "#FFFFFF", t: float = 0.5) -> str:
    a, b = _hex(c), _hex(with_)
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * t):02X}" for i in range(3))


def palette(primary: str) -> dict:
    """The practice's accent, a darker one dark enough for small marks on paper, and its tints. The untouched default
    gold of new practices reads weak on white, so neel indigo stands in for it."""
    p = (primary or "").upper()
    if not p.startswith("#") or p in ("#C9A84C", "#FFFFFF", "#000000") or contrast(p, "#FFFFFF") < 1.6:
        p = "#23308A"
    deep = p
    for _ in range(12):
        if contrast(deep, "#FFFFFF") >= 4.5:
            break
        deep = mix(deep, "#000000", 0.18)
    return {"accent": p, "deep": deep, "t10": mix(p, "#FFFFFF", 0.90), "t20": mix(p, "#FFFFFF", 0.80), "t40": mix(p, "#FFFFFF", 0.60),
            "t60": mix(p, "#FFFFFF", 0.40)}


def _wrap(text: str, width: int, lines: int = 3) -> list:
    words, out, cur = str(text or "").split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            out.append(cur)
            cur = w
            if len(out) == lines:
                break
        else:
            cur = (cur + " " + w).strip()
    if cur and len(out) < lines:
        out.append(cur)
    if len(out) == lines and len(" ".join(out)) < len(" ".join(words)):
        out[-1] = out[-1].rstrip(".,;") + "…"
    return out


def _tspans(lines, xpos, y0, lh) -> str:
    return "".join(f'<tspan x="{xpos}" y="{y0 + i * lh}">{x(t)}</tspan>' for i, t in enumerate(lines))


SANS = "font-family:Manrope,'DejaVu Sans',sans-serif"
SERIF = "font-family:Newsreader,'DejaVu Serif',serif"


def story_arc(pal: dict, w=520, h=96) -> str:
    """Feature 1: the shape of the story. It falls to the tension and rises to the resolution (labels are set under it)."""
    p0, p1, p2 = (8, 30), (w / 2, h - 14), (w - 8, 12)
    d = f"M{p0[0]},{p0[1]} C{w * 0.2},{p0[1] + 4} {w * 0.32},{p1[1]} {p1[0]},{p1[1]} C{w * 0.68},{p1[1]} {w * 0.8},{p2[1] + 6} {p2[0]},{p2[1]}"
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Problem, tension, resolution">',
           f'<line x1="0" y1="{h - 2}" x2="{w}" y2="{h - 2}" stroke="{RULE}" stroke-width="1"/>',
           f'<path d="{d}" fill="none" stroke="{pal["t60"]}" stroke-width="2.2" stroke-linecap="round"/>']
    for i, (px, py) in enumerate((p0, p1, p2)):
        out.append(f'<circle cx="{px}" cy="{py}" r="{6 if i < 2 else 7}" fill="{"#fff" if i < 2 else pal["deep"]}" stroke="{pal["deep"]}" stroke-width="2"/>')
    out.append("</svg>")
    return "".join(out)


def stage_flow(stages: list, pal: dict, w=560, h=96, light=False) -> str:
    """The framework, stage by stage (a real sequence, so the stages are numbered)."""
    stages = [s for s in stages if str(s or "").strip()][:6] or ["Stage one", "Stage two", "Stage three"]
    n = len(stages)
    gap = 10
    bw = (w - gap * (n - 1)) / n
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Framework stages">']
    for i, s in enumerate(stages):
        x0 = i * (bw + gap)
        tip = 12 if i < n - 1 else 0
        notch = 12 if i > 0 else 0
        fill = mix(pal["accent"], "#FFFFFF", 0.86 - 0.5 * i / max(1, n - 1)) if not light else pal["t10"]
        txt = INK if contrast(fill, INK) >= 4.5 else "#FFFFFF"
        pts = f"{x0},{18} {x0 + bw - tip},{18} {x0 + bw},{18 + 30} {x0 + bw - tip},{78} {x0},{78} {x0 + notch},{48}"
        out.append(f'<polygon points="{pts}" fill="{fill}"/>')
        out.append(f'<text x="{x0 + notch + 10}" y="12" style="{SANS};font-size:9px;font-weight:700" fill="{MUTED}">{i + 1}</text>')
        lines = _wrap(s, max(8, int(bw / 6.4)), 2)
        y0 = 50 - (len(lines) - 1) * 7 + 4
        out.append(f'<text style="{SANS};font-size:11px;font-weight:700" fill="{txt}">{_tspans(lines, x0 + notch + 10, y0, 14)}</text>')
    out.append("</svg>")
    return "".join(out)


def week_strip(n: int, pal: dict, labels=None, w=560, h=58) -> str:
    """Feature 7 and 10: the weeks of the plan as a strip, darker as the work goes on."""
    n = max(1, min(int(n or 1), 26))
    gap = 3
    bw = (w - gap * (n - 1)) / n
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{n} weeks">']
    for i in range(n):
        x0 = i * (bw + gap)
        fill = mix(pal["accent"], "#FFFFFF", 0.82 - 0.62 * i / max(1, n - 1))
        out.append(f'<rect x="{x0:.1f}" y="8" width="{bw:.1f}" height="22" rx="3" fill="{fill}"/>')
        if n <= 14 or i % 2 == 0:
            lab = (labels[i] if labels and i < len(labels) else f"W{i + 1}")
            out.append(f'<text x="{x0 + bw / 2:.1f}" y="46" text-anchor="middle" style="{SANS};font-size:9px;font-weight:600" fill="{INK2}">{x(lab)}</text>')
    out.append("</svg>")
    return "".join(out)


def roadmap(launch_label: str, pal: dict, w=560, h=118) -> str:
    """Feature 13: three blocks of 30 days, thirteen weeks, starting on the launch date."""
    blocks = [("Days 1 to 30", "Open doors"), ("Days 31 to 60", "Convert"), ("Days 61 to 90", "Win and be seen")]
    bw = (w - 16) / 3
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="The first 90 days">']
    for i, (lab, word) in enumerate(blocks):
        x0 = i * (bw + 8)
        fill = [pal["t20"], pal["t40"], pal["t60"]][i]
        out.append(f'<rect x="{x0:.1f}" y="30" width="{bw:.1f}" height="44" rx="6" fill="{fill}"/>')
        out.append(f'<text x="{x0 + 12:.1f}" y="50" style="{SERIF};font-size:15px;font-weight:600" fill="{INK}">{x(word)}</text>')
        out.append(f'<text x="{x0 + 12:.1f}" y="66" style="{SANS};font-size:9.5px;font-weight:600" fill="{INK2}">{x(lab)}</text>')
    for k in range(14):
        tx = k * w / 13
        tx = min(max(tx, 1), w - 1)
        out.append(f'<line x1="{tx:.1f}" y1="84" x2="{tx:.1f}" y2="{90 if k % 4 else 94}" stroke="{MUTED}" stroke-width="1"/>')
    out.append(f'<line x1="0" y1="84" x2="{w}" y2="84" stroke="{RULE}" stroke-width="1"/>')
    out.append(f'<circle cx="4" cy="16" r="4" fill="{pal["deep"]}"/>'
               f'<text x="14" y="20" style="{SANS};font-size:10px;font-weight:700" fill="{INK}">Launch {x(launch_label)}</text>')
    out.append(f'<text x="0" y="110" style="{SANS};font-size:9px" fill="{MUTED}">Week 1</text>'
               f'<text x="{w}" y="110" text-anchor="end" style="{SANS};font-size:9px" fill="{MUTED}">Week 13</text>')
    out.append("</svg>")
    return "".join(out)


def fork(names: list, horizon: str, pal: dict, w=560, h=150) -> str:
    """Feature 12: today, and the two ways the next years could go."""
    a, b = (list(names) + ["Scenario one", "Scenario two"])[:2]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Two scenarios">',
           f'<path d="M40,75 C{w * 0.35},75 {w * 0.4},30 {w - 200},30" fill="none" stroke="{pal["deep"]}" stroke-width="2"/>',
           f'<path d="M40,75 C{w * 0.35},75 {w * 0.4},120 {w - 200},120" fill="none" stroke="{pal["t60"]}" stroke-width="2" stroke-dasharray="5 4"/>',
           f'<circle cx="40" cy="75" r="7" fill="{INK}"/>',
           f'<text x="40" y="100" text-anchor="middle" style="{SANS};font-size:10px;font-weight:700" fill="{INK}">Today</text>']
    for y, name, c in ((30, a, pal["deep"]), (120, b, pal["t60"])):
        out.append(f'<circle cx="{w - 200}" cy="{y}" r="6" fill="#fff" stroke="{c}" stroke-width="2"/>')
        out.append(f'<text style="{SERIF};font-size:13px;font-weight:600" fill="{INK}">{_tspans(_wrap(name, 26, 2), w - 186, y + 4, 15)}</text>')
    out.append(f'<text x="{w * 0.5:.0f}" y="146" text-anchor="middle" style="{SANS};font-size:9px" fill="{MUTED}">{x(horizon)}</text>')
    out.append("</svg>")
    return "".join(out)


def scale_boxes(low: str, high: str, pal: dict, w=300, h=40) -> str:
    """A 1 to 5 answer, to tick by hand."""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" role="img" aria-label="Scale from 1 to 5">']
    bw, gap = 34, 10
    x0 = (w - (5 * bw + 4 * gap)) / 2
    for i in range(5):
        xi = x0 + i * (bw + gap)
        out.append(f'<rect x="{xi:.1f}" y="2" width="{bw}" height="20" rx="4" fill="#fff" stroke="{pal["t40"]}" stroke-width="1.2"/>'
                   f'<text x="{xi + bw / 2:.1f}" y="16" text-anchor="middle" style="{SANS};font-size:10px;font-weight:700" fill="{INK2}">{i + 1}</text>')
    out.append(f'<text x="{x0}" y="36" style="{SANS};font-size:8.5px" fill="{MUTED}">{x(" ".join(str(low).split()[:5]))}</text>'
               f'<text x="{x0 + 5 * bw + 4 * gap}" y="36" text-anchor="end" style="{SANS};font-size:8.5px" fill="{MUTED}">{x(" ".join(str(high).split()[:5]))}</text>')
    out.append("</svg>")
    return "".join(out)


def score_rows(stages: list, pal: dict, w=520) -> str:
    """Feature 4's report: a row per stage with five boxes to shade after the diagnostic."""
    stages = [s for s in stages if str(s or "").strip()][:6]
    rh = 30
    h = rh * len(stages) + 18
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Score for each stage">']
    for i, s in enumerate(stages):
        y = i * rh + 4
        out.append(f'<text x="0" y="{y + 15}" style="{SANS};font-size:11px;font-weight:700" fill="{INK}">{x(" ".join(str(s).split()[:5]))}</text>')
        for k in range(5):
            xi = 220 + k * 58
            out.append(f'<rect x="{xi}" y="{y + 3}" width="52" height="16" rx="3" fill="{pal["t10"]}" stroke="{pal["t40"]}" stroke-width="1"/>')
        out.append(f'<line x1="0" y1="{y + rh - 3}" x2="{w}" y2="{y + rh - 3}" stroke="{RULE}" stroke-width="0.8"/>')
    for k in range(5):
        out.append(f'<text x="{220 + k * 58 + 26}" y="{h - 2}" text-anchor="middle" style="{SANS};font-size:8.5px" fill="{MUTED}">{k + 1}</text>')
    out.append("</svg>")
    return "".join(out)


def exhibit(ex: dict, pal: dict, w=1000) -> str:
    """One chart, one series: the bar that matters in the accent, the rest grey, each labelled with its own value (no legend needed).
    kind: bars or before_after (from a shared baseline), or waterfall (the parts laid end to end, then their total)."""
    items = [i for i in ex.get("items") or [] if float(i.get("value") or 0) >= 0]
    if len(items) < 2:
        return ""
    fall = ex.get("type") == "waterfall"
    num = lambda v: f"{v:,.10g}"
    unit = str(ex.get("unit") or "").strip()
    show = lambda v: (f"₹{num(v)}{unit.replace('₹', ' ').rstrip()}" if unit.startswith("₹") else f"{num(v)}%" if unit.lower().startswith(("%", "percent")) else f"{num(v)} {unit}".strip())
    rows = [(i["label"], float(i["value"]), bool(i.get("highlight")), 0.0) for i in items]
    if fall:
        at, out = 0.0, []
        for lab, v, hi, _ in rows:
            out.append((lab, v, hi, at))
            at += v
        rows = out + [("Total", at, None, 0.0)]
    top = max(v + at for _, v, _, at in rows) or 1
    lw, rh, bh = 300, 50, 22
    plot = w - lw - 150
    h = rh * len(rows) + 8
    grey = "#C5C9D6"
    text = f'role="img" aria-label="{x(ex.get("label"))}: {x("; ".join(f"{r[0]} {show(r[1])}" for r in rows))}"'
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" {text}>',
         f'<line x1="{lw}" y1="2" x2="{lw}" y2="{h - 4}" stroke="#9AA0B4" stroke-width="1"/>']
    for n, (lab, v, hi, at) in enumerate(rows):
        y = n * rh + (rh - bh) / 2 + 2
        x0, bw = lw + plot * at / top, max(2.0, plot * v / top)
        fill = pal["accent"] if hi else "#6A6F88" if hi is None else grey
        r = min(4, bw / 2)
        s.append(f'<path d="M{x0:.1f},{y} h{bw - r:.1f} q{r},0 {r},{r} v{bh - 2 * r} q0,{r} -{r},{r} h-{bw - r:.1f} z" fill="{fill}"/>')
        lines = _wrap(lab, 34, 2)
        s.append(f'<text text-anchor="end" style="{SANS};font-size:16px;font-weight:{700 if hi else 500}" fill="{INK}">'
                 + _tspans(lines, lw - 14, y + bh / 2 + 5 - (len(lines) - 1) * 9, 18) + "</text>")
        s.append(f'<text x="{x0 + bw + 10:.1f}" y="{y + bh / 2 + 6}" style="{SANS};font-size:17px;font-weight:700" fill="{INK}">{x(show(v))}</text>')
        if fall and n < len(rows) - 2:                 # carries the running total to the next part
            xe = x0 + bw
            s.append(f'<line x1="{xe:.1f}" y1="{y + bh}" x2="{xe:.1f}" y2="{y + rh}" stroke="#9AA0B4" stroke-width="1"/>')
    return "".join(s) + "</svg>"


def effort_grid(items: list, pal: dict, w=430, h=380) -> str:
    """Benefit against effort, 1 to 5 each: the actions as numbered dots. Two in one spot sit side by side."""
    l, b, r, t0 = 46, 44, 12, 12
    pw, ph = w - l - r, h - b - t0
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Benefit against effort">',
         f'<rect x="{l}" y="{t0}" width="{pw / 2}" height="{ph / 2}" fill="{pal["t10"]}"/>',
         f'<path d="M{l},{t0} V{t0 + ph} H{l + pw}" fill="none" stroke="#9AA0B4"/>',
         f'<path d="M{l + pw / 2},{t0} V{t0 + ph} M{l},{t0 + ph / 2} H{l + pw}" stroke="#DADDE7" fill="none"/>',
         f'<text x="{l + 8}" y="{t0 + ph / 2 - 8}" style="{SANS};font-size:13px;font-weight:700" fill="{MUTED}">Do first</text>',
         f'<text x="{l + pw / 2}" y="{h - 14}" text-anchor="middle" style="{SANS};font-size:14px;font-weight:600" fill="{MUTED}">Effort, low to high</text>',
         f'<text transform="translate(20,{t0 + ph / 2}) rotate(-90)" text-anchor="middle" style="{SANS};font-size:14px;font-weight:600" fill="{MUTED}">Benefit, low to high</text>']
    seen = {}
    for n, i in enumerate(items):
        e, bf = int(i.get("effort") or 1), int(i.get("benefit") or 1)
        k = seen[(e, bf)] = seen.get((e, bf), -1) + 1
        cx = l + pw * (e - 0.5) / 5 + k * 34 - (34 if e == 5 and k else 0) * 2
        cy = t0 + ph * (5.5 - bf) / 5
        txt = "#FFFFFF" if contrast(pal["accent"], "#FFFFFF") >= 4.5 else INK
        s.append(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="15" fill="{pal["accent"]}" stroke="#fff" stroke-width="2"/>'
                 f'<text x="{cx:.0f}" y="{cy + 5:.0f}" text-anchor="middle" style="{SANS};font-size:15px;font-weight:700" fill="{txt}">{n + 1}</text>')
    return "".join(s) + "</svg>"


def arrow(pal: dict) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 12" width="20" height="10" aria-hidden="true">'
            f'<path d="M1 6h19M15 1l6 5-6 5" fill="none" stroke="{pal["deep"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def rail(n: int, pal: dict, h_each=1) -> list:
    """Feature 3: the colour of each question's marker, light for broad openers, deep for money and decisions."""
    return [mix(pal["accent"], "#FFFFFF", 0.75 - 0.75 * i / max(1, n - 1)) for i in range(n)]


def month_grid(pal: dict, rows: list, w=560, h=70) -> str:
    """Feature 10: a typical month, four weeks across."""
    # The writer sometimes adds a header row ("Week", "What happens"): it is not a week.
    rows = [r for r in rows if r and str(r[0]).strip().lower() not in ("week", "when", "timing", "period")]
    rows = rows[:4] or [["Week 1", ""], ["Week 2", ""], ["Week 3", ""], ["Week 4", ""]]
    bw = (w - 18) / 4
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="A typical month">']
    for i in range(4):
        x0 = i * (bw + 6)
        out.append(f'<rect x="{x0:.1f}" y="4" width="{bw:.1f}" height="{h - 8}" rx="6" fill="{pal["t10"] if i % 2 else "#fff"}" stroke="{pal["t20"]}"/>')
        label = str(rows[i][0]).strip() if i < len(rows) and rows[i] and str(rows[i][0]).strip() else f"Week {i + 1}"
        out.append(f'<text x="{x0 + 10:.1f}" y="22" style="{SANS};font-size:9.5px;font-weight:700" fill="{pal["deep"]}">{x(label[:int(bw / 5.2)])}</text>')
        text = rows[i][1] if i < len(rows) and len(rows[i]) > 1 else ""
        out.append(f'<text style="{SANS};font-size:9.5px" fill="{INK}">{_tspans(_wrap(text, int(bw / 5.6), 3), x0 + 10, 38, 12)}</text>')
    out.append("</svg>")
    return "".join(out)


def monogram(name: str, pal: dict, size=64) -> str:
    """A participant with no photo or logo gets their initials, set in the serif."""
    ini = "".join(w[0] for w in str(name or "").split()[:2]).upper() or "•"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}" role="img" aria-label="{x(name)}">'
            f'<circle cx="{size / 2}" cy="{size / 2}" r="{size / 2 - 1}" fill="{pal["t10"]}" stroke="{pal["t40"]}"/>'
            f'<text x="{size / 2}" y="{size / 2 + size * 0.14}" text-anchor="middle" style="{SERIF};font-size:{size * 0.4:.0f}px;font-weight:600" fill="{pal["deep"]}">{x(ini)}</text></svg>')


def cover_pattern(pal: dict, w=1200, h=700, seed=7) -> str:
    """The cover when no picture came: quiet concentric arcs in the practice's colour (never a stock picture)."""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice" width="100%" height="100%">',
           f'<rect width="{w}" height="{h}" fill="{pal["t10"]}"/>']
    cx, cy = w * 0.78, h * 0.62
    for i in range(14):
        r = 60 + i * 46
        op = 0.55 - i * 0.035
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{pal["accent"]}" stroke-opacity="{max(op, 0.06):.2f}" stroke-width="{1.4 if i % 3 else 2.4}"/>')
    ang = (seed % 7) / 7 * math.pi
    out.append(f'<circle cx="{cx + 60 * math.cos(ang):.0f}" cy="{cy - 60 * math.sin(ang):.0f}" r="10" fill="{pal["deep"]}"/>')
    out.append("</svg>")
    return "".join(out)
