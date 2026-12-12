// The Brain's drawing: the practice's brain in the middle, the 13 employees round it, You at the top.
// Adapted from the sales page's brain (src/landing/brain.js), but it plays the practice's real work:
// the screen calls brief(i, { needs }) for each piece of work, the brain fires, the brief runs out along
// that employee's line, the work comes back, and work that waits for an OK travels on up to You.
// The picture and its node/edge graph come from the Business Brain plate (1200 x 628, picture at 238,40 718x520).
import GRAPH from "@/landing/brain-data.json";
import brainUrl from "@/landing/brain.webp";
import { ENGINE_COLOUR, GOLD, PEOPLE } from "./people";

const IMG = { x: 238, y: 40, w: 718, h: 520 };
const TEAL = "63,230,200";

// skin: how to colour it. tint prints the brain in one ink (for light pages); halo, wire, spark and line are
// "r,g,b"; colours maps an engine to its packet colour; blend "lighter" for dark pages, "source-over" for light.
const NIGHT = { tint: null, halo: TEAL, wire: "160,255,235", spark: "255,255,255", line: "237,234,227", you: "240,217,138", gold: GOLD, colours: ENGINE_COLOUR, blend: "lighter", alpha: 0.9, cy: 0.54, size: 0.42, max: 440 };

export function mountBrain({ stage, canvas, nodes, you, reduced, onBack, onNeed, labels = () => true, skin: skinIn }) {
  const ctx = canvas.getContext("2d");
  const skin = { ...NIGHT, ...(skinIn || {}) };
  const img = new Image();
  img.src = brainUrl;
  let art = img;
  img.addEventListener("load", () => {
    if (!skin.tint) return;
    const c = document.createElement("canvas");
    c.width = img.naturalWidth; c.height = img.naturalHeight;
    const g = c.getContext("2d");
    g.drawImage(img, 0, 0);
    g.globalCompositeOperation = "source-in";
    g.fillStyle = skin.tint; g.fillRect(0, 0, c.width, c.height);
    art = c;
  });

  let W = 0, H = 0, dpr = 1, cx = 0, cy = 0, bw = 0, bh = 0;
  const pts = GRAPH.nodes.map(([x, y]) => ({ u: (x * GRAPH.w - IMG.x) / IMG.w, v: (y * GRAPH.h - IMG.y) / IMG.h, x: 0, y: 0 }));
  const adj = pts.map(() => []);
  GRAPH.edges.forEach(([a, b]) => { adj[a].push(b); adj[b].push(a); });
  const spots = [];
  let youAt = { x: 0, y: 0 };
  // Where each employee sits, as a share of the stage's width and height (in PEOPLE's order): Client Success
  // down the left, Authority then Revenue down the right, the Accounts Manager at the bottom, the Chief of
  // Staff near You. Neighbours are staggered so the names never sit on top of each other.
  const SLOT = [
    [0.31, 0.25], [0.69, 0.25], [0.79, 0.36], [0.84, 0.48], [0.84, 0.60], [0.80, 0.72], [0.68, 0.83],
    [0.50, 0.92], [0.32, 0.83], [0.20, 0.72], [0.16, 0.60], [0.16, 0.48], [0.21, 0.36],
  ];
  // ring: the employees on an oval a clear gap outside the brain (six down each side, the Accounts Manager
  // at the bottom), each name growing outward from its icon, so no name ever lies over the brain.
  // Angles in degrees, clockwise from the right, in PEOPLE's order.
  const ANGLE = [-120, -60, -36, -12, 12, 36, 60, 90, 120, 144, 168, 192, 216];
  function layout() {
    const r = stage.getBoundingClientRect();
    dpr = Math.min(2, window.devicePixelRatio || 1);
    W = r.width; H = r.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.width = `${W}px`; canvas.style.height = `${H}px`;
    const narrow = (skin.ring ? W < 860 : W < 700) || !labels();
    stage.dataset.compact = narrow ? "1" : "";
    stage.dataset.ring = skin.ring ? "1" : "";
    const spread = Math.min(W - 40, H * 1.5);
    cx = W / 2; cy = H * skin.cy;
    bw = Math.min(W < 700 ? W * (skin.phone || 0.62) : narrow ? spread * 0.5 : W * skin.size, skin.max); bh = bw * (IMG.h / IMG.w);
    const gap = narrow ? 30 : 58;
    const rx = bw / 2 + gap, ry = bh / 2 + gap * 1.25;
    // On the ring, centre the whole picture (You above, the Accounts Manager below) in the stage.
    if (skin.ring) cy = H / 2 + 16;
    pts.forEach((p) => { p.x = cx - bw / 2 + p.u * bw; p.y = cy - bh / 2 + p.v * bh; });
    nodes.forEach((b, i) => {
      if (!b) return;
      let x, y;
      if (skin.ring) {
        const a = (ANGLE[i] * Math.PI) / 180;
        x = cx + Math.cos(a) * rx;
        y = cy + Math.sin(a) * ry + (ANGLE[i] === 90 ? gap * 0.6 : 0);
      } else {
        const [u, v] = SLOT[i];
        x = narrow ? cx + (u - 0.5) * spread * 0.92 : u * W; y = v * H;
      }
      b.style.left = `${x}px`; b.style.top = `${y}px`;
      b.dataset.side = skin.ring && Math.abs(x - cx) < bw * 0.12 ? "c" : x >= cx ? "r" : "l";
      const t = Math.atan2(y - cy, x - cx);
      let best = 0, bd = -1e9;
      pts.forEach((p, j) => { const d = (p.x - cx) * Math.cos(t) + (p.y - cy) * Math.sin(t); if (d > bd) { bd = d; best = j; } });
      spots[i] = { x, y, from: best };
    });
    youAt = { x: cx, y: skin.ring ? Math.max(28, cy - ry - (narrow ? 44 : 66)) : narrow ? 30 : 38 };
    if (you) { you.style.left = `${youAt.x}px`; you.style.top = `${youAt.y}px`; }
  }

  let fires = [], packets = [], rings = [], glow = 0, youGlow = 0, lastSpark = 0, started = 0;
  const now = () => performance.now() / 1000;
  const rnd = (n) => (Math.random() * n) | 0;

  function cascade(seed, depth, at, k = 1) {
    let frontier = [{ n: seed, t: at }];
    const seen = new Set([seed]);
    for (let d = 0; d < depth; d++) {
      const next = [];
      for (const f of frontier) {
        const links = adj[f.n].filter((o) => !seen.has(o));
        const branches = d === 0 ? 3 : 1 + rnd(2);
        for (let j = 0; j < branches && links.length; j++) {
          const o = links.splice(rnd(links.length), 1)[0];
          seen.add(o);
          const dur = 0.14 + Math.random() * 0.12;
          fires.push({ a: f.n, b: o, s: f.t, d: dur, k });
          next.push({ n: o, t: f.t + dur * 0.7 });
        }
      }
      frontier = next;
      if (!frontier.length) break;
    }
  }
  function send(from, to, colour, dur, size, onArrive, at = now(), wire = false) {
    const mx = (from.x + to.x) / 2, my = (from.y + to.y) / 2;
    const dx = to.x - from.x, dy = to.y - from.y, len = Math.hypot(dx, dy) || 1;
    const bend = wire ? 0 : -Math.min(70, len * 0.2);
    packets.push({ from, to, c: { x: mx - (dy / len) * bend, y: my + (dx / len) * bend }, colour, s: at, d: dur, size, onArrive, wire });
  }
  const bez = (p, k) => {
    const u = 1 - k;
    return { x: u * u * p.from.x + 2 * u * k * p.c.x + k * k * p.to.x, y: u * u * p.from.y + 2 * u * k * p.c.y + k * k * p.to.y };
  };
  const flash = (el, cls, ms) => { if (!el) return; el.classList.add(cls); setTimeout(() => el.classList.remove(cls), ms); };

  /** One piece of work: brief out to employee i, the work comes back; if it needs an OK, it goes on to You. */
  function brief(i, { needs = false } = {}) {
    const sp = spots[i];
    if (!sp) return;
    const colour = skin.colours[PEOPLE[i].engine];
    if (reduced) { onBack && onBack(i); if (needs) onNeed && onNeed(i); return; }
    cascade(sp.from, 4, now(), 1.3);
    send(pts[sp.from], sp, colour, 0.8, 4.5, () => {
      flash(nodes[i], "got", 700);
      setTimeout(() => send(sp, pts[sp.from], colour, 0.85, 3.5, () => {
        glow = Math.min(0.14, glow + 0.03);
        cascade(sp.from, 5, now(), 1.2);
        onBack && onBack(i);
        if (needs) {
          setTimeout(() => send(pts[sp.from], youAt, skin.gold, 1.1, 5.5, () => { youGlow = 1; flash(you, "got", 1100); onNeed && onNeed(i); }), 200);
        }
      }, now(), true), 500 + Math.random() * 300);
    }, now() + 0.2, true);
  }

  // ---- Live work, played from the activity log (see useAgentActivity in kit.jsx) ----
  const busy = new Set();
  /** Employee i is working (on) or has stopped (off): a slow pulse round their icon, a spark along their line. */
  function work(i, on = true) {
    if (!spots[i]) return;
    if (on) busy.add(i); else busy.delete(i);
    nodes[i] && nodes[i].classList.toggle("working", on);
  }
  /** Employee i hands work to employee j: it goes back into the brain along i's line, fires there, and runs out to j. */
  function handoff(i, j, onArrive) {
    const a = spots[i], b = spots[j];
    if (!a || !b) return;
    if (reduced) { onArrive && onArrive(j); return; }
    const colour = skin.colours[PEOPLE[i].engine], to = skin.colours[PEOPLE[j].engine];
    flash(nodes[i], "sent", 900);
    send(a, pts[a.from], colour, 0.75, 4.5, () => {
      cascade(a.from, 5, now(), 1.4);
      glow = Math.min(0.16, glow + 0.04);
      send(pts[a.from], pts[b.from], colour, 0.6, 3.8, () => {
        cascade(b.from, 4, now(), 1.3);
        send(pts[b.from], b, to, 0.75, 4.5, () => { flash(nodes[j], "got", 900); onArrive && onArrive(j); }, now(), true);
      });
    }, now(), true);
  }
  /** Employee i finished: the work comes back into the brain, and goes on to You when it waits for an OK. */
  function finish(i, { needs = false } = {}) {
    const sp = spots[i];
    if (!sp) return;
    work(i, false);
    if (reduced) { onBack && onBack(i); if (needs) onNeed && onNeed(i); return; }
    const colour = skin.colours[PEOPLE[i].engine];
    send(sp, pts[sp.from], colour, 0.85, 3.5, () => {
      glow = Math.min(0.14, glow + 0.03);
      cascade(sp.from, 5, now(), 1.2);
      onBack && onBack(i);
      if (needs) setTimeout(() => send(pts[sp.from], youAt, skin.gold, 1.1, 5.5, () => { youGlow = 1; flash(you, "got", 1100); onNeed && onNeed(i); }), 200);
    }, now(), true);
  }
  /** Employee i starts: the brief runs out to them and they keep working until finish(i). */
  function start(i) {
    const sp = spots[i];
    if (!sp) return;
    work(i, true);
    if (reduced) return;
    cascade(sp.from, 4, now(), 1.3);
    send(pts[sp.from], sp, skin.colours[PEOPLE[i].engine], 0.8, 4.5, () => flash(nodes[i], "got", 700), now() + 0.1, true);
  }

  function draw() {
    const t = now();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const age = t - started;

    spots.forEach((sp, i) => {
      if (!sp) return;
      const shown = reduced ? 1 : Math.max(0, Math.min(1, (age - 0.3 - i * 0.05) / 0.35));
      if (!shown) return;
      const p = pts[sp.from];
      ctx.strokeStyle = `rgba(${skin.line},${(skin.tint ? 0.22 : 0.11) * shown})`;
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + (sp.x - p.x) * shown, p.y + (sp.y - p.y) * shown); ctx.stroke();
    });
    // working employees: their line carries a slow spark, and a soft ring breathes round them
    busy.forEach((i) => {
      const sp = spots[i];
      if (!sp) return;
      const p = pts[sp.from];
      const colour = skin.colours[PEOPLE[i].engine];
      const k = reduced ? 0.5 : ((t * 0.55 + i * 0.13) % 1);
      ctx.strokeStyle = colour; ctx.globalAlpha = 0.35; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(sp.x, sp.y); ctx.stroke();
      ctx.globalAlpha = 0.9; ctx.fillStyle = colour;
      ctx.beginPath(); ctx.arc(p.x + (sp.x - p.x) * k, p.y + (sp.y - p.y) * k, 2.6, 0, Math.PI * 2); ctx.fill();
      const pulse = reduced ? 0.5 : (Math.sin(t * 3 + i) + 1) / 2;
      ctx.globalAlpha = 0.18 + pulse * 0.25; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(sp.x, sp.y, 22 + pulse * 6, 0, Math.PI * 2); ctx.stroke();
      ctx.globalAlpha = 1;
    });
    ctx.setLineDash([3, 6]);
    ctx.strokeStyle = `rgba(${skin.you},0.4)`;
    ctx.beginPath(); ctx.moveTo(cx, cy - bh / 2 + 6); ctx.lineTo(youAt.x, youAt.y + 22); ctx.stroke();
    ctx.setLineDash([]);
    const spot = ctx.createRadialGradient(youAt.x, youAt.y, 0, youAt.x, youAt.y, 130);
    spot.addColorStop(0, `rgba(${skin.you},${0.1 + youGlow * 0.28})`); spot.addColorStop(1, `rgba(${skin.you},0)`);
    ctx.fillStyle = spot; ctx.beginPath(); ctx.arc(youAt.x, youAt.y, 130, 0, Math.PI * 2); ctx.fill();
    youGlow *= 0.97;

    const lit = reduced ? 1 : Math.min(1, age / 1.1);
    const breathe = reduced ? 1 : 1 + Math.sin(t * 1.3) * 0.012;
    glow = Math.max(glow * 0.96, 0);
    const halo = ctx.createRadialGradient(cx, cy, 0, cx, cy, bw * 0.75);
    halo.addColorStop(0, `rgba(${skin.halo},${0.08 + 0.12 * lit + glow})`);
    halo.addColorStop(0.5, `rgba(${skin.halo},${0.04 * lit})`);
    halo.addColorStop(1, `rgba(${skin.halo},0)`);
    ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(cx, cy, bw * 0.75, 0, Math.PI * 2); ctx.fill();
    if (img.complete && img.naturalWidth && (art !== img || !skin.tint)) {
      ctx.save();
      ctx.translate(cx, cy); ctx.scale(breathe, breathe); ctx.translate(-cx, -cy);
      ctx.globalAlpha = (0.25 + 0.65 * lit) * skin.alpha / 0.9;
      ctx.drawImage(art, cx - bw / 2, cy - bh / 2, bw, bh);
      ctx.restore();
    }
    rings = rings.filter((r) => t < r.s + r.d);
    for (const r of rings) {
      if (t < r.s) continue;
      const k = (t - r.s) / r.d;
      ctx.strokeStyle = `rgba(${skin.halo},${0.45 * (1 - k)})`;
      ctx.lineWidth = 2 + 5 * (1 - k);
      ctx.beginPath(); ctx.ellipse(cx, cy, bw * (0.3 + k * 1.1), bh * (0.3 + k * 1.1), 0, 0, Math.PI * 2); ctx.stroke();
    }

    ctx.globalCompositeOperation = skin.blend;
    fires = fires.filter((f) => t < f.s + f.d + 0.6);
    ctx.lineCap = "round";
    for (const f of fires) {
      if (t < f.s) continue;
      const k = Math.min(1, (t - f.s) / f.d);
      const fade = t > f.s + f.d ? 1 - (t - f.s - f.d) / 0.6 : 1;
      const A = pts[f.a], B = pts[f.b];
      const x = A.x + (B.x - A.x) * k, y = A.y + (B.y - A.y) * k;
      ctx.strokeStyle = `rgba(${skin.wire},${0.5 * fade * f.k})`;
      ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(x, y); ctx.stroke();
      ctx.fillStyle = `rgba(${skin.spark},${0.9 * fade})`;
      ctx.beginPath(); ctx.arc(x, y, 1.8, 0, Math.PI * 2); ctx.fill();
    }
    packets = packets.filter((p) => !p.gone);
    for (const p of packets) {
      if (t < p.s) continue;
      const k = Math.min(1, (t - p.s) / p.d);
      const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      for (let j = 7; j >= 0; j--) {
        const q = bez(p, Math.max(0, e - j * 0.025));
        ctx.globalAlpha = (1 - j / 8) * 0.55;
        ctx.fillStyle = p.colour;
        ctx.beginPath(); ctx.arc(q.x, q.y, p.size * (1 - j / 10), 0, Math.PI * 2); ctx.fill();
      }
      ctx.globalAlpha = 1;
      const head = bez(p, e);
      if (p.wire && k < 1) {
        const lg = ctx.createLinearGradient(p.from.x, p.from.y, head.x, head.y);
        lg.addColorStop(0, "rgba(0,0,0,0)"); lg.addColorStop(1, p.colour);
        ctx.globalAlpha = 0.7; ctx.strokeStyle = lg; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(p.from.x, p.from.y); ctx.lineTo(head.x, head.y); ctx.stroke();
        ctx.globalAlpha = 1;
      }
      const g = ctx.createRadialGradient(head.x, head.y, 0, head.x, head.y, p.size * 5);
      g.addColorStop(0, p.colour); g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(head.x, head.y, p.size * 5, 0, Math.PI * 2); ctx.fill();
      if (k >= 1) { p.gone = true; p.onArrive && p.onArrive(); }
    }
    ctx.globalCompositeOperation = "source-over";
    if (!reduced && t - lastSpark > 0.3) { lastSpark = t; cascade(rnd(pts.length), 3, t, 0.6); }
  }

  let raf = 0, running = false;
  const loop = () => { draw(); raf = requestAnimationFrame(loop); };
  layout();
  const ro = new ResizeObserver(() => { layout(); if (reduced) draw(); });
  ro.observe(stage);
  img.onload = () => draw();
  started = now();
  let io = null;
  if (reduced) draw();
  else {
    rings.push({ s: started + 0.1, d: 1.6 });
    for (let k = 0; k < 8; k++) cascade(rnd(pts.length), 6, started + 0.1 + k * 0.05, 1.4);
    io = new IntersectionObserver((e) => {
      cancelAnimationFrame(raf);
      running = e[0].isIntersecting;
      if (running) loop();
    }, { threshold: 0.15 });
    io.observe(stage);
  }

  return {
    brief,
    start,
    work,
    handoff,
    finish,
    get busy() { return [...busy]; },
    layout,
    get running() { return running || reduced; },
    destroy() { cancelAnimationFrame(raf); ro.disconnect(); io && io.disconnect(); },
  };
}
