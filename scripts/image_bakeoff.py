"""Post-image bake-off through treg: today's GPT Image (low) against GPT Image medium and the Nano Banana models, on six
typical consultant posts, then 50 at once for the event. Run with staging's environment (the token is never printed):

    railway run -s consultant-ic-hub -e staging backend/.venv/Scripts/python.exe scripts/image_bakeoff.py [--load MODEL]

Writes docs/evidence/images/<variant>-<n>.png, results.json and index.html (the grid)."""
import asyncio
import base64
import json
import os
import statistics
import sys
import time
from pathlib import Path

import httpx

OUT = Path(__file__).resolve().parent.parent / "docs" / "evidence" / "images"
H = {"X-Treg-Token": os.environ.get("TREG_TOKEN", ""), "X-Treg-Meta": "customer=bakeoff,feature=content_image,env=staging",
     "X-Treg-Route-Max-Cost": "0.2000"}
OLD_STYLE = ("Clean, modern editorial illustration on a plain white background, indigo and warm gold accents, flat shapes, "
             "lots of space. No words or letters, no logos, no real people's faces.")

# What the Content Strategist would write for each post: a format, the few words on the image (from the post), the scene.
POSTS = [
    {"idea": "a founder juggling every sales call alone", "format": "editorial illustration", "text": "You can't be the only salesperson",
     "scene": "a tired founder at a desk with five ringing phones, warm light, one empty chair beside them"},
    {"idea": "revenue stuck at the same level for three years", "format": "stat card", "text": "3 years. Same revenue.",
     "scene": "a flat line chart with three yearly markers, one small upward arrow at the end"},
    {"idea": "pricing by the hour caps what you earn", "format": "quote card", "text": "Price the outcome, not the hour",
     "scene": "an hourglass beside a rising bar of results"},
    {"idea": "a 90-day plan to a repeatable sales process", "format": "simple diagram", "text": "Diagnose → Design → Hire",
     "scene": "three connected steps from left to right, each with a simple icon"},
    {"idea": "family businesses handing over to the next generation", "format": "editorial illustration", "text": "Succession is a plan, not a date",
     "scene": "an older and a younger hand passing a key over a factory floor plan"},
    {"idea": "most CRMs are graveyards of old leads", "format": "quote card", "text": "Your CRM isn't a filing cabinet",
     "scene": "a tidy pipeline of cards moving right, one dusty drawer closed"},
]


def new_prompt(p):
    words = f'The only words in the image, spelled exactly: "{p["text"]}". Large, clear, legible type.'
    return (f"A LinkedIn post image for an independent business consultant. Format: {p['format']}. {p['scene']}. {words} "
            "Modern, premium editorial style, deep indigo and warm gold on an off-white background, generous space, square 1:1. "
            "No other text, no logos, no watermarks, no real people's faces.")


async def gpt(c, prompt, quality):
    r = await c.post("https://treg.to/call/reapi.image-gen.gpt-image-2-5", headers=H,
                     json={"model": "gpt-image-2.5-flare-official", "prompt": prompt, "size": "1024x1024", "quality": quality, "n": 1})
    cost = int(r.headers.get("X-Treg-Cost-Micro") or 0)
    tid = (r.json() or {}).get("id") if r.status_code < 300 else None
    if not tid:
        return None, cost, f"submit {r.status_code}"
    for _ in range(60):
        await asyncio.sleep(2)
        t = await c.get("https://treg.to/call/reapi.tasks.get", headers=H, params={"id": tid})
        j = t.json() if t.status_code < 300 else {}
        if j.get("status") == "completed":
            url = ((j.get("output") or {}).get("image_urls") or [None])[0]
            img = await c.get(url)
            return img.content, cost, ""
        if j.get("status") == "failed":
            return None, cost, "failed"
    return None, cost, "timeout"


async def banana(c, tool, model, prompt):
    r = await c.post(f"https://treg.to/call/{tool}", headers=H,
                     params={"model": model, "fields": "candidates(content(parts(text,inlineData)),finishReason),usageMetadata"},
                     json={"contents": [{"parts": [{"text": prompt}]}],
                           "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"imageSize": "1K", "aspectRatio": "1:1"}}})
    cost = int(r.headers.get("X-Treg-Cost-Micro") or 0)
    if r.status_code >= 300:
        return None, cost, f"{r.status_code} {r.text[:120]}"
    for part in ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []:
        data = (part.get("inlineData") or {}).get("data")
        if data:
            return base64.b64decode(data), cost, ""
    return None, cost, "no image"


VARIANTS = {
    "gpt-low-today": lambda c, p: gpt(c, f"{p['idea']}. {OLD_STYLE}", "low"),
    "gpt-medium": lambda c, p: gpt(c, new_prompt(p), "medium"),
    "nano-2.1": lambda c, p: banana(c, "google-ai.image-gen.gemini-nano-banana-2-1", "gemini-nano-banana-2.1", new_prompt(p)),
    "nano-3": lambda c, p: banana(c, "google-ai.image-gen.gemini-nano-banana-3", "gemini-nano-banana-3", new_prompt(p)),
    "nano-pro": lambda c, p: banana(c, "google-ai.image-gen.gemini-3-pro-image", "gemini-3-pro-image", new_prompt(p)),
}


async def timed(c, name, i, p):
    t0 = time.monotonic()
    try:
        img, cost, err = await VARIANTS[name](c, p)
    except Exception as e:  # noqa: BLE001 - a failure is a result here
        img, cost, err = None, 0, type(e).__name__
    secs = round(time.monotonic() - t0, 1)
    if img:
        (OUT / f"{name}-{i}.png").write_bytes(img)
    return {"variant": name, "post": i, "secs": secs, "usd": cost / 1e6, "ok": bool(img), "error": err}


def summary(rows):
    out = {}
    for name in dict.fromkeys(r["variant"] for r in rows):
        rs = [r for r in rows if r["variant"] == name]
        ok = [r["secs"] for r in rs if r["ok"]]
        out[name] = {"ok": f"{len(ok)}/{len(rs)}", "p50_s": statistics.median(ok) if ok else None,
                     "p95_s": sorted(ok)[max(0, int(len(ok) * 0.95) - 1)] if ok else None,
                     "usd_each": round(sum(r["usd"] for r in rs) / max(1, len(rs)), 4),
                     "errors": sorted({r["error"] for r in rs if r["error"]})}
    return out


async def main():
    if not H["X-Treg-Token"]:
        sys.exit("Run with staging's environment (railway run ...): TREG_TOKEN is missing.")
    OUT.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=120) as c:
        if "--load" in sys.argv:
            name = sys.argv[sys.argv.index("--load") + 1]
            t0 = time.monotonic()
            rows = await asyncio.gather(*(timed(c, name, f"load{k}", POSTS[k % len(POSTS)]) for k in range(50)))
            res = {"load": name, "wall_s": round(time.monotonic() - t0, 1), **summary(rows)[name]}
            (OUT / f"load-{name}.json").write_text(json.dumps(res, indent=1))
            print(json.dumps(res, indent=1))
            return
        rows = await asyncio.gather(*(timed(c, name, i, p) for name in VARIANTS for i, p in enumerate(POSTS)))
    res = summary(rows)
    (OUT / "results.json").write_text(json.dumps({"summary": res, "rows": rows}, indent=1))
    cells = "".join(f"<tr><th>{n}<br><small>{res[n]}</small></th>" + "".join(
        f"<td><img src='{n}-{i}.png' width=240 alt='{n} post {i}'></td>" for i in range(len(POSTS))) + "</tr>" for n in VARIANTS)
    heads = "".join("<th>" + p["text"] + "</th>" for p in POSTS)
    (OUT / "index.html").write_text(f"<!doctype html><meta charset=utf-8><title>Post image bake-off</title><table>"
                                    f"<tr><th></th>{heads}</tr>{cells}</table>", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
