"""The Content Strategist's week, done properly: research what works in the niche, plan, write, design.

1. Research (treg.to): LinkedIn posts and YouTube videos on the brief's topics, ranked by how people responded.
2. Plan (Claude): what those have in common, and three posts for this consultant: hook, angle, format, which client
   problem each speaks to. Then the posts themselves, in the consultant's voice, checked like every client-facing draft
   (never-say lines, no numbers that aren't theirs) and ending with an invitation to talk.
3. Design (GPT Image through treg.to): one clean visual per post, kept in our storage (the provider's links expire).
The posts land in Content as drafts with their images; nothing is posted until the consultant approves.
Every step is shown live in the research view (research_runs).
"""
import asyncio
import re
import base64
import json
import logging
from datetime import timedelta

import httpx

from app.agents import compose
from app.core import limits
from app.core.util import AppError, IST, now
from app.domain.registry import STAFF, P, action
from app.integrations import llm, treg, vendors

log = logging.getLogger("app.content")
IMAGE_STYLE = ("Modern, premium editorial style, deep indigo and warm gold on an off-white background, generous space, square 1:1. "
               "No other text, no logos, no watermarks, no real people's faces.")
IMAGE_FORMATS = ["quote card", "stat card", "simple diagram", "editorial illustration"]
# Picked by a bake-off on staging, 10 Dec 2026 (scripts/image_bakeoff.py, docs/evidence/images): same quality as GPT Image at
# medium with the new brief, and faster with 50 at once (p95 24 s against 34 s). GPT Image is the fallback.
IMAGE_TOOL, IMAGE_MODEL = "google-ai.image-gen.gemini-nano-banana-2-1", "gemini-nano-banana-2.1"


def image_prompt(p: dict) -> str:
    """The picture brief: format, the few words to print (only words from the post itself) and the scene."""
    words = (p.get("image_text") or "").strip()
    body = p.get("body") or ""
    if words and any(n not in body for n in re.findall(r"\d[\d,.]*", words)):
        words = ""                     # a number the post doesn't state never goes on the picture
    fmt = p.get("image_format") if p.get("image_format") in IMAGE_FORMATS else "editorial illustration"
    say = f'The only words in the image, spelled exactly: "{words}". Large, clear, legible type. ' if words else "No words or letters. "
    return f"A LinkedIn post image for an independent business consultant. Format: {fmt}. {p.get('image_prompt') or ''}. {say}{IMAGE_STYLE}"


def _post_cards(out):
    rows = (out or {}).get("elements") or []
    def score(e):
        g = e.get("engagement") or {}
        return (g.get("likes") or 0) + 2 * (g.get("comments") or 0) + 3 * (g.get("shares") or 0)
    rows = sorted(rows, key=score, reverse=True)[:8]
    cards = []
    for e in rows:
        a, g = e.get("author") or {}, e.get("engagement") or {}
        cards.append({"title": a.get("name") or "A LinkedIn post", "sub": " ".join(str(e.get("content") or "").split())[:160],
                      "badge": f"{g.get('likes') or 0} likes · {g.get('comments') or 0} comments", "url": e.get("linkedinUrl") or "",
                      "image": ((a.get("avatar") or {}).get("url") or ""), "text": str(e.get("content") or "")[:1200]})
    return cards


def _video_cards(out):
    rows = sorted((out or {}).get("videos") or [], key=lambda v: v.get("views") or 0, reverse=True)[:6]
    return [{"title": v.get("title") or "A video", "sub": f"{v.get('channel') or ''} · {(v.get('views') or 0):,} views".strip(" ·"),
             "image": f"https://i.ytimg.com/vi/{v['video_id']}/mqdefault.jpg" if v.get("video_id") else "", "url": v.get("url") or "",
             "wide": True} for v in rows]


def _fake_posts(kw):
    return {"elements": [{"id": f"p{i}", "linkedinUrl": "", "content": f"A post about {kw}, number {i + 1}: what we learned the hard way.",
                          "author": {"name": f"Author {i + 1}"}, "engagement": {"likes": 120 - 10 * i, "comments": 30 - 2 * i, "shares": 4}}
                         for i in range(6)]}


def _fake_videos(kw):
    return {"videos": [{"title": f"{kw}: a short explainer {i + 1}", "channel": "A channel", "views": 50000 - 4000 * i, "video_id": ""}
                       for i in range(4)]}


PLAN_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["patterns", "posts"], "properties": {
    "patterns": {"type": "array", "items": {"type": "string"}},
    "posts": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                         "required": ["title", "format", "hook", "body", "problem", "image_format", "image_text", "image_prompt"],
                                         "properties": {"title": {"type": "string"}, "format": {"type": "string"}, "hook": {"type": "string"},
                                                        "body": {"type": "string"}, "problem": {"type": "string"},
                                                        "image_format": {"type": "string", "enum": IMAGE_FORMATS},
                                                        "image_text": {"type": "string"}, "image_prompt": {"type": "string"}}}}}}


async def plan(ctx, brief, posts, videos, problems=None):
    v = await compose.voice(ctx)
    fake = {"patterns": ["Open with the reader's problem", "One idea per post", "End with a question"],
            "posts": [{"title": f"Post {i + 1}", "format": "short story", "hook": (brief.get("positioning") or "")[:80],
                       "body": (brief.get("positioning") or "Here is how I help.") + "\n\nIf this sounds like you, send me a message.",
                       "problem": ((brief.get("problems") or [{}])[0] or {}).get("quote", ""), "image_format": "editorial illustration", "image_text": "", "image_prompt": "A simple path from tangled to straight"}
                      for i in range(3)]}
    research = {"linkedin_posts": [{"author": p["title"], "response": p["badge"], "text": p.get("text", "")} for p in posts],
                "youtube_videos": [{"title": x["title"], "seen": x["sub"]} for x in videos]}
    you = {k: brief.get(k) for k in ("positioning", "headline", "method", "outcomes")}
    you["problems_clients_may_say"] = [p.get("quote") for p in brief.get("problems") or []]
    you["proof"] = [{"title": p.get("title"), "story": p.get("story")} for p in brief.get("proof") or []]
    data, res = await llm.complete_json(
        "large", compose.system_prompt(v) + "\n\nYou are also their content strategist. First say, in 3 short lines, what the best-received "
        "posts and videos in <research> have in common (hook, format, length, tone). Then write 3 LinkedIn posts for this consultant "
        "that use those patterns for their own niche. Each: a title (internal), the format, the opening hook line, the full post "
        "(120 to 220 words, short paragraphs, plain words, no hashtags, no emojis, ending with an easy invitation to message them), "
        "the client problem it speaks to, and its picture: image_format (a quote card or stat card for a sharp line or a number the post "
        "states, a simple diagram for steps, an editorial illustration for a story), image_text (at most 8 words to print on it, taken "
        "from the post itself, or empty), and image_prompt (the scene in one line). Rules: write only "
        "from <you>; never copy a line from <research>; never invent a number, client, result or credential; the problem sentences "
        "are what clients might say, so never present them as a real client's words; follow every never-claim rule."
        + (f"\nYour last attempt had these problems; fix them:\n- " + "\n- ".join(problems) if problems else ""),
        f"<you>{json.dumps(you, ensure_ascii=False)}</you>\n<research>{json.dumps(research, ensure_ascii=False)}</research>",
        fake, max_tokens=5000, schema=PLAN_SCHEMA, effort="medium")
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    return data or fake


async def image_bytes(ctx, prompt, trace, ask, aspect="1:1", feature="content_image"):
    """One picture as PNG bytes: Nano Banana first (answers in one call), GPT Image if it fails. None if neither comes."""
    data = None
    try:
        r = await treg.call(ctx.ws_id, IMAGE_TOOL, {"contents": [{"parts": [{"text": prompt}]}],
                                                    "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"imageSize": "1K", "aspectRatio": aspect}}},
                            query={"model": IMAGE_MODEL, "fields": "candidates(content(parts(inlineData))),usageMetadata"},
                            feature=feature, fake={}, max_cost_usd=0.08, trace=trace, ask=ask,
                            user_id=getattr(ctx, "user_id", None))
        for part in (((r["output"] or {}).get("candidates") or [{}])[0].get("content") or {}).get("parts") or []:
            if (part.get("inlineData") or {}).get("data"):
                data = base64.b64decode(part["inlineData"]["data"])
                break
        if r.get("fake"):
            return None
    except AppError as e:
        if e.code == "limit":
            raise
    if data is None:
        size = {"1:1": "1024x1024", "16:9": "1536x1024", "3:2": "1536x1024", "4:3": "1536x1024", "2:3": "1024x1536"}.get(aspect, "1024x1024")
        data = await _gpt_image(ctx, prompt, trace, ask, size=size, feature=feature)
    return data or None


async def _image(ctx, prompt, trace, n):
    """One picture into our storage (see image_bytes). None if no picture came."""
    data = await image_bytes(ctx, prompt, trace, f"the picture for post {n}")
    if not data:
        return None
    key = await vendors.storage_put(ctx.ws_id, f"post-{n}.png", data, "image/png")
    up = await ctx.data.uploads.insert({"key": key, "name": f"Post {n} image", "kind": "content_image", "project_id": None,
                                        "client_visible": False, "by_client": False})
    return up["_id"]


async def _gpt_image(ctx, prompt, trace, ask, size="1024x1024", feature="content_image"):
    """The fallback: GPT Image at medium quality. Submit, wait (checking is free), download."""
    r = await treg.call(ctx.ws_id, "reapi.image-gen.gpt-image-2-5", {"model": "gpt-image-2.5-flare-official", "prompt": prompt,
                                                                     "size": size, "quality": "medium", "n": 1},
                        feature=feature, fake={"id": "", "status": "completed"}, max_cost_usd=0.05, trace=trace,
                        ask=ask, user_id=getattr(ctx, "user_id", None))
    tid = (r["output"] or {}).get("id")
    if r.get("fake") or not tid:
        return None
    url = None
    for _ in range(30):            # usually ready in about 15 seconds
        await asyncio.sleep(3)
        t = await treg.call(ctx.ws_id, "reapi.tasks.get", {"id": tid}, method="GET", feature=feature, user_id=getattr(ctx, "user_id", None))
        st = (t["output"] or {}).get("status")
        if st == "completed":
            url = (((t["output"] or {}).get("output") or {}).get("image_urls") or [None])[0]
            break
        if st == "failed":
            return None
    if not url:
        return None
    async with httpx.AsyncClient(timeout=60) as c:
        img = await c.get(url)
    return img.content if img.status_code < 300 else None


async def ask_ok(ctx, piece):
    """Each post waits in Needs your OK as its own item, so it can be approved (or skipped) by itself. One per post:
    the key is the post's, so a retried run never asks twice."""
    from app.agents.employees import rich_preview
    from app.domain.workspace.approvals import create_approval
    a = await create_approval(ctx, "content.publish", {"id": piece["_id"]}, await rich_preview(ctx, "content.publish", {"id": piece["_id"]}),
                              "Your Content Strategist wrote it from your brief and what's working in your niche this week.",
                              source="agent", agent="content_strategist", idem=f"content:{piece['_id']}", agent_run_id=None)
    if not a.get("on_skip"):     # skipping it in Needs your OK skips the post too, so it doesn't wait on the Content page
        await ctx.data.approvals.update({"_id": a["_id"]}, {"on_skip": {"action": "content.update", "args": {"id": piece["_id"], "skip": True}}})
    return a


async def weekly_pack(ctx, trace) -> dict:
    from app.domain.authority.content import week_of
    done = await ctx.data.content_pieces.find({"run_id": trace.run_id}, sort=[("planned_for", 1)])
    if done:                     # this run was taken over after a worker stopped: its posts are already written
        for d in done:
            await ask_ok(ctx, d)
        return {"pieces": [d["_id"] for d in done], "patterns": []}
    ws = await ctx.ws()
    brief = (ws.get("setup") or {}).get("brief")
    if not brief:
        raise AppError("no_brief", "Upload your niche document first, so I know what you're known for.", 409)
    sid = await trace.step("think", "Choosing what to research from your brief")
    kws = [k for k in brief.get("keywords") or [] if k][:2] or [brief.get("headline") or brief.get("positioning", "")[:60]]
    await trace.end(sid, chips=kws)
    uid = getattr(ctx, "user_id", None)
    posts, videos = [], []
    for kw in kws:
        r = await treg.call(ctx.ws_id, "harvestapi.linkedin.post.search", {"search": kw, "page": 1}, method="GET", feature="content_research",
                            fake=_fake_posts(kw), max_cost_usd=0.02, user_id=uid, trace=trace, ask=kw,
                            preview=lambda out: [{k: v for k, v in c.items() if k != "text"} for c in _post_cards(out)], lane="posts")
        posts += _post_cards(r["output"])
    r = await treg.call(ctx.ws_id, "treg.youtube.search.videos", {"q": kws[0]}, feature="content_research", fake=_fake_videos(kws[0]),
                        max_cost_usd=0.02, user_id=uid, trace=trace, ask=kws[0], preview=_video_cards, lane="videos")
    videos = _video_cards(r["output"])
    sid = await trace.step("think", "Finding what makes these work, and writing your three posts")
    allowed = json.dumps(brief, ensure_ascii=False)
    v = await compose.voice(ctx)
    pl, problems = await plan(ctx, brief, posts[:10], videos), []
    good = []
    for p in pl.get("posts") or []:
        probs = compose.check([p["body"]], allowed_text=allowed, max_words=260, never_say=v.get("never_say"))
        (good if not probs else problems).append(p if not probs else f"{p.get('title')}: {probs[0]}")
    if problems and len(good) < 3:              # one more try for the ones that broke a rule
        again = await plan(ctx, brief, posts[:10], videos, problems)
        for p in again.get("posts") or []:
            if len(good) < 3 and not compose.check([p["body"]], allowed_text=allowed, max_words=260, never_say=v.get("never_say")):
                good.append(p)
    await trace.end(sid, chips=pl.get("patterns") or [])
    await trace.found(f"{len(good)} posts written", [{"title": p["title"], "sub": p["hook"], "badge": p["format"]} for p in good], lane="drafts")
    wk = week_of(now().astimezone(IST).date() + timedelta(days=1))
    async def picture(i, p):
        try:
            return await _image(ctx, image_prompt(p), trace, i)
        except AppError:
            return None
    pics = await asyncio.gather(*(picture(i, p) for i, p in enumerate(good[:3], 1)))     # the three pictures at once
    made = []
    for i, (p, img) in enumerate(zip(good[:3], pics), 1):
        day = now().astimezone(IST).date() + timedelta(days=2 * i)
        doc = await ctx.data.content_pieces.insert({"week": wk, "key": f"{ctx.ws_id}:{wk}:studio:{trace.run_id}:{i}", "run_id": trace.run_id,
                                                    "title": p["title"][:120],
                                                    "body": p["body"][:3000], "hook": p["hook"][:300], "format": p["format"][:60], "channel": "linkedin",
                                                    "status": "draft", "planned_for": day.isoformat(), "image_upload_id": img,
                                                    "sources": ["Your brief", "What's working in your niche this week"],
                                                    "drafted_by": "agent:content_strategist", "posted_at": None, "posted_how": None, "post_url": None})
        made.append(doc)
    for doc in made:
        await ask_ok(ctx, doc)
    imgs = [m for m in made if m.get("image_upload_id")]
    if imgs:
        await trace.found(f"{len(imgs)} pictures designed", [{"title": m["title"], "image": f"/api/uploads/{m['image_upload_id']}", "wide": True}
                                                             for m in imgs], lane="images")
    return {"pieces": [m["_id"] for m in made], "patterns": pl.get("patterns") or []}


def _summary(out):
    n = len(out["pieces"])
    return f"Researched what's working in your niche and wrote {n} post{'s' if n != 1 else ''} with pictures. Each waits for your OK."


async def start(ctx, wait=False):
    from app.domain.authority.research_runs import start as start_run
    return await start_run(ctx, "content_strategist", "This week's posts: researching your niche", "content_week", wait=wait)


@action("content.studio_start", "internal", roles=STAFF, agent_ok=False,
        desc="Research what's working in your niche and draft this week's three posts with pictures (watch it in Research).")
async def content_studio_start(ctx, p):
    return {"run_id": await start(ctx)}
