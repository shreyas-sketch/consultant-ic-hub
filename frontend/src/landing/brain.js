// "One brain. Thirteen employees.": the practice's brain in the centre, the 13 AI
// employees around it, and the owner ("You") below. When the section first comes
// into view the brain ignites and briefs all 13 at once. After that it keeps
// working: briefings stream out to the employees, finished work streams back, and
// only now and then does something travel down to You. The brain picture and its
// node/edge graph come from the Business Brain plate (nodes are in a 1200 x 628
// space with the picture placed at x 238, y 40, 718 x 520).
import { createElement, User } from "lucide";
import { AGENTS } from "./agents.js";
import GRAPH from "./brain-data.json";
import brainUrl from "./brain.webp";

export const KNOWS = [
  { k: "services", label: "Your services and fees" },
  { k: "packages", label: "Your three packages" },
  { k: "clients", label: "Your clients and their history" },
  { k: "tone", label: "Your tone of voice" },
  { k: "calendar", label: "Your calendar and free times" },
  { k: "notes", label: "Meeting notes and promises" },
  { k: "money", label: "Invoices and payments" },
  { k: "results", label: "Your results and your book" },
];
// what the brain briefs each employee with, what they finish on their own,
// and (for some) what they bring to the owner
const WORK = {
  "Chief of Staff": { sends: ["calendar", "money", "clients"], done: "Chief of Staff sent your 7:45 am plan." },
  "Content Strategist": { sends: ["tone", "results", "notes"], done: "Content Strategist posted this week's article." },
  "Book and PR Manager": { sends: ["results", "tone"], done: "Book and PR Manager sent 5 book notes." },
  "Case Study Writer": { sends: ["results", "clients"], done: "Case Study Writer published a success story." },
  "Lead Manager": { sends: ["tone", "services", "calendar"], done: "Lead Manager replied to Ananya Rao in 14 minutes.", needs: "Lead Manager needs you: Rao Pharma is asking for a discount." },
  "Follow-up Executive": { sends: ["clients", "tone"], done: "Follow-up Executive nudged Kapoor Foods." },
  "Proposal Specialist": { sends: ["packages", "notes", "services"], done: "Proposal Specialist sent Sharma Logistics 3 packages." },
  "Accounts Manager": { sends: ["money", "clients"], done: "Accounts Manager sent an invoice to Verma Retail.", needs: "Accounts Manager needs you: did ₹2,25,000 reach your bank?" },
  "Client Growth Manager": { sends: ["clients", "results", "packages"], done: "Client Growth Manager prepared a next-level offer.", needs: "Client Growth Manager needs you: offer Premium to Iyer Textiles?" },
  "Engagement Manager": { sends: ["notes", "clients"], done: "Engagement Manager shared a plan with Verma Retail." },
  "Reporting Analyst": { sends: ["notes", "clients", "results"], done: "Reporting Analyst sent 6 Friday updates." },
  "Project Coordinator": { sends: ["notes", "calendar"], done: "Project Coordinator logged 3 promises from today's call.", needs: "Project Coordinator needs you: your cost sheet for Sharma is due tomorrow." },
  "Research Analyst": { sends: ["notes", "clients"], done: "Research Analyst found 2 new problems to solve." },
};
const COLOUR = { office: "#f2eee6", auth: "#e0c06a", rev: "#3fe6c8", succ: "#f2aabd" };
const GOLD = "#f0d98a";
const IMG = { x: 238, y: 40, w: 718, h: 520 };

export function mountBrain(root, reduced) {
  const stage = root.querySelector("[data-brain-stage]");
  const canvas = root.querySelector("[data-brain-canvas]");
  const ring = root.querySelector("[data-brain-ring]");
  const feed = root.querySelector("[data-brain-feed]");
  const knowsList = root.querySelector("[data-brain-knows]");
  const doneEl = root.querySelector("[data-brain-done]");
  const needEl = root.querySelector("[data-brain-need]");
  const ctx = canvas.getContext("2d");
  const img = new Image();
  img.src = brainUrl;

  const knowEls = {};
  KNOWS.forEach((it) => {
    const li = document.createElement("li");
    li.textContent = it.label;
    knowsList.appendChild(li);
    knowEls[it.k] = li;
  });

  const icon = (node) => { const s = createElement(node); s.setAttribute("aria-hidden", "true"); return s; };
  const nodes = AGENTS.map((a, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "bn";
    b.style.setProperty("--c", COLOUR[a.engine]);
    const dot = document.createElement("span");
    dot.className = "bn-dot";
    dot.appendChild(icon(a.icon));
    const name = document.createElement("span");
    name.className = "bn-name";
    name.textContent = a.role;
    b.append(dot, name);
    b.setAttribute("aria-label", `Brief the ${a.role}`);
    b.addEventListener("click", () => brief(i, true));
    ring.appendChild(b);
    return b;
  });
  const you = document.createElement("div");
  you.className = "bn-you";
  you.innerHTML = '<span class="bn-dot"></span><span class="you-text"><span class="bn-name">You</span><span class="you-sub">Only what needs you</span></span>';
  you.firstChild.appendChild(icon(User));
  ring.appendChild(you);

  // ---------- geometry ----------
  let W = 0, H = 0, dpr = 1, cx = 0, cy = 0, bw = 0, bh = 0;
  const pts = GRAPH.nodes.map(([x, y]) => ({ u: (x * GRAPH.w - IMG.x) / IMG.w, v: (y * GRAPH.h - IMG.y) / IMG.h, x: 0, y: 0 }));
  const adj = pts.map(() => []);
  GRAPH.edges.forEach(([a, b]) => { adj[a].push(b); adj[b].push(a); });
  const spots = [];   // where each employee sits, and the brain node its line leaves from
  let youAt = { x: 0, y: 0 };
  // the 13 sit round the brain, leaving a gap at the top for You; the Chief of Staff sits next to You
  const ANG = AGENTS.map((_, k) => {
    const slot = (k + 12) % AGENTS.length;
    return ((300 + slot * (300 / (AGENTS.length - 1))) * Math.PI) / 180;
  });
  function layout() {
    const r = stage.getBoundingClientRect();
    dpr = Math.min(2, window.devicePixelRatio || 1);
    W = r.width; H = r.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.width = `${W}px`; canvas.style.height = `${H}px`;
    const narrow = W < 620;
    cx = W / 2; cy = H * (narrow ? 0.55 : 0.53);
    bw = Math.min(W * (narrow ? 0.56 : 0.4), 470); bh = bw * (IMG.h / IMG.w);
    const rx = W / 2 - (narrow ? 30 : 175), ry = H * (narrow ? 0.35 : 0.4);
    pts.forEach((p) => { p.x = cx - bw / 2 + p.u * bw; p.y = cy - bh / 2 + p.v * bh; });
    nodes.forEach((b, i) => {
      const t = ANG[i];
      const x = cx + Math.cos(t) * rx, y = cy + Math.sin(t) * ry;
      b.style.left = `${x}px`; b.style.top = `${y}px`;
      b.dataset.side = Math.abs(Math.sin(t)) > 0.95 ? "c" : Math.cos(t) >= 0 ? "r" : "l";
      let best = 0, bd = -1e9;
      pts.forEach((p, j) => { const d = (p.x - cx) * Math.cos(t) + (p.y - cy) * Math.sin(t); if (d > bd) { bd = d; best = j; } });
      spots[i] = { x, y, from: best, t };
    });
    youAt = { x: cx, y: narrow ? 34 : 44 };
    you.style.left = `${youAt.x}px`; you.style.top = `${youAt.y}px`;
  }

  // ---------- what is moving ----------
  let fires = [], packets = [], rings = [], t0 = 0, ignited = false, glow = 0, youGlow = 0;
  let done = 0, needed = 0, lastSpark = 0, lastBrief = 0, lastNeed = 0, nextNeed = 6;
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
  // a packet travels from one point to another, leaving a trail. Along a wire (an employee's line
  // to the brain) it runs straight down the line and lights it up; otherwise it takes a gentle curve.
  function send(from, to, colour, dur, size, onArrive, at = now(), wire = false) {
    const mx = (from.x + to.x) / 2, my = (from.y + to.y) / 2;
    const dx = to.x - from.x, dy = to.y - from.y, len = Math.hypot(dx, dy) || 1;
    const bend = wire ? 0 : (Math.random() < 0.5 ? -1 : 1) * Math.min(60, len * 0.18);
    packets.push({ from, to, c: { x: mx - (dy / len) * bend, y: my + (dx / len) * bend }, colour, s: at, d: dur, size, onArrive, wire });
  }
  const bez = (p, k) => {
    const u = 1 - k;
    return { x: u * u * p.from.x + 2 * u * k * p.c.x + k * k * p.to.x, y: u * u * p.from.y + 2 * u * k * p.c.y + k * k * p.to.y };
  };

  function setKnows(role) {
    const sends = (WORK[role] && WORK[role].sends) || [];
    Object.entries(knowEls).forEach(([k, el]) => el.classList.toggle("sent", sends.includes(k)));
  }
  function log(text, kind) {
    const li = document.createElement("li");
    li.className = kind;
    li.textContent = text;
    feed.prepend(li);
    while (feed.children.length > 3) feed.lastChild.remove();
  }
  const bump = (el, v) => { el.textContent = v.toLocaleString("en-IN"); el.classList.remove("tick"); void el.offsetWidth; el.classList.add("tick"); };

  // the brain briefs one employee: its neurons fire, then the brief runs out along the employee's
  // line to the node; the employee does the work and sends it back down the same line into the brain
  function brief(i, byHand = false, at = now()) {
    const a = AGENTS[i], sp = spots[i];
    cascade(sp.from, 4, at, 1.3);
    setKnows(a.role);
    if (byHand) log(`The brain briefed your ${a.role}.`, "brief");
    send(pts[sp.from], sp, COLOUR[a.engine], 0.85, 4.5, () => {
      nodes[i].classList.add("got");
      setTimeout(() => nodes[i].classList.remove("got"), 600);
      // the work comes back to the brain, finished
      setTimeout(() => send(sp, pts[sp.from], COLOUR[a.engine], 0.9, 3.5, () => {
        done += 1; bump(doneEl, done);
        if (byHand || Math.random() < 0.35) log(`${WORK[a.role].done} Done on its own.`, "done");
        glow = Math.min(0.14, glow + 0.03);
        cascade(sp.from, 5, now(), 1.2);
      }, now(), true), 350 + Math.random() * 400);
    }, at + 0.22, true);
  }
  // now and then, one thing needs the owner
  function askOwner() {
    const askers = AGENTS.map((a, i) => i).filter((i) => WORK[AGENTS[i].role].needs);
    const i = askers[rnd(askers.length)];
    const sp = spots[i];
    send(sp, youAt, GOLD, 1.3, 5.5, () => {
      needed += 1; bump(needEl, needed);
      you.classList.add("got");
      youGlow = 1;
      setTimeout(() => you.classList.remove("got"), 1200);
      log(WORK[AGENTS[i].role].needs, "need");
    });
  }

  // the opening: shockwave, the brain lights up, all 13 briefed at once
  function ignite() {
    ignited = true;
    t0 = now();
    rings.push({ s: t0, d: 1.6 }, { s: t0 + 0.25, d: 1.8 });
    for (let k = 0; k < 10; k++) cascade(rnd(pts.length), 6, t0 + 0.15 + k * 0.05, 1.5);
    nodes.forEach((b, i) => setTimeout(() => brief(i, false, now()), 700 + i * 70));
    setTimeout(() => log("The brain briefed all 13 employees.", "brief"), 900);
    lastBrief = t0 + 2.5;
    lastNeed = t0 + 2;
  }

  // ---------- drawing ----------
  function draw() {
    const t = now();
    const age = ignited ? t - t0 : 0;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    // the lines out to the employees and down to You
    spots.forEach((sp, i) => {
      const p = pts[sp.from];
      const shown = reduced ? 1 : Math.max(0, Math.min(1, (age - 0.6 - i * 0.07) / 0.35));
      if (!shown) return;
      ctx.strokeStyle = `rgba(242,238,230,${0.12 * shown})`;
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + (sp.x - p.x) * shown, p.y + (sp.y - p.y) * shown); ctx.stroke();
    });
    ctx.setLineDash([3, 6]);
    ctx.strokeStyle = "rgba(240,217,138,0.22)";
    ctx.beginPath(); ctx.moveTo(cx, cy - bh / 2); ctx.lineTo(youAt.x, youAt.y + 34); ctx.stroke();
    ctx.setLineDash([]);
    // a soft gold spotlight on You, the owner
    const spot = ctx.createRadialGradient(youAt.x, youAt.y, 0, youAt.x, youAt.y, 140);
    spot.addColorStop(0, `rgba(240,217,138,${0.16 + youGlow * 0.3})`); spot.addColorStop(1, "rgba(240,217,138,0)");
    ctx.fillStyle = spot; ctx.beginPath(); ctx.arc(youAt.x, youAt.y, 140, 0, Math.PI * 2); ctx.fill();
    youGlow *= 0.97;

    // the brain, breathing; it starts dark and lights up as it ignites
    const lit = reduced ? 1 : Math.min(1, age / 1.1);
    const breathe = 1 + Math.sin(t * 1.3) * 0.012;
    glow = Math.max(glow * 0.96, 0);
    const halo = ctx.createRadialGradient(cx, cy, 0, cx, cy, bw * 0.75);
    halo.addColorStop(0, `rgba(63,230,200,${0.10 + 0.14 * lit + glow})`);
    halo.addColorStop(0.5, `rgba(63,230,200,${0.05 * lit})`);
    halo.addColorStop(1, "rgba(63,230,200,0)");
    ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(cx, cy, bw * 0.75, 0, Math.PI * 2); ctx.fill();
    if (img.complete && img.naturalWidth) {
      ctx.save();
      ctx.translate(cx, cy); ctx.scale(breathe, breathe); ctx.translate(-cx, -cy);
      ctx.globalAlpha = 0.2 + 0.7 * lit;
      ctx.drawImage(img, cx - bw / 2, cy - bh / 2, bw, bh);
      ctx.restore();
    }

    // shockwaves
    rings = rings.filter((r) => t < r.s + r.d);
    for (const r of rings) {
      if (t < r.s) continue;
      const k = (t - r.s) / r.d;
      ctx.strokeStyle = `rgba(63,230,200,${0.5 * (1 - k)})`;
      ctx.lineWidth = 2 + 6 * (1 - k);
      ctx.beginPath(); ctx.ellipse(cx, cy, bw * (0.3 + k * 1.2), bh * (0.3 + k * 1.2), 0, 0, Math.PI * 2); ctx.stroke();
    }

    ctx.globalCompositeOperation = "lighter";
    // signals running along the brain's own connections
    fires = fires.filter((f) => t < f.s + f.d + 0.6);
    ctx.lineCap = "round";
    for (const f of fires) {
      if (t < f.s) continue;
      const k = Math.min(1, (t - f.s) / f.d);
      const fade = t > f.s + f.d ? 1 - (t - f.s - f.d) / 0.6 : 1;
      const A = pts[f.a], B = pts[f.b];
      const x = A.x + (B.x - A.x) * k, y = A.y + (B.y - A.y) * k;
      ctx.strokeStyle = `rgba(160,255,235,${0.5 * fade * f.k})`;
      ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(x, y); ctx.stroke();
      ctx.fillStyle = `rgba(255,255,255,${0.95 * fade})`;
      ctx.beginPath(); ctx.arc(x, y, 1.9, 0, Math.PI * 2); ctx.fill();
    }
    // packets, with comet trails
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
      if (p.wire) {
        // the stretch of line the signal has covered glows, brightest just behind the signal
        const lineGlow = ctx.createLinearGradient(p.from.x, p.from.y, head.x, head.y);
        lineGlow.addColorStop(0, "rgba(0,0,0,0)"); lineGlow.addColorStop(1, p.colour);
        ctx.globalAlpha = 0.7 * (k < 1 ? 1 : 0);
        ctx.strokeStyle = lineGlow; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(p.from.x, p.from.y); ctx.lineTo(head.x, head.y); ctx.stroke();
        ctx.globalAlpha = 1;
      }
      const g = ctx.createRadialGradient(head.x, head.y, 0, head.x, head.y, p.size * 5);
      g.addColorStop(0, p.colour); g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(head.x, head.y, p.size * 5, 0, Math.PI * 2); ctx.fill();
      if (k >= 1) { p.gone = true; glow = Math.min(0.12, glow + 0.02); p.onArrive && p.onArrive(); }
    }
    ctx.globalCompositeOperation = "source-over";

    if (reduced || !ignited) return;
    // keeps working: background sparks, a steady stream of briefings, and the occasional question for You
    if (t - lastSpark > 0.22) { lastSpark = t; cascade(rnd(pts.length), 3, t, 0.7); }
    if (t - lastBrief > 0.55) { lastBrief = t; brief(rnd(AGENTS.length)); }
    if (t - lastNeed > nextNeed) { lastNeed = t; nextNeed = 6 + Math.random() * 4; askOwner(); }
  }

  let raf = 0;
  const loop = () => { draw(); raf = requestAnimationFrame(loop); };
  layout();
  new ResizeObserver(() => { layout(); if (reduced) draw(); }).observe(stage);
  img.onload = () => { if (reduced) draw(); };
  if (reduced) {
    setKnows("Lead Manager");
    doneEl.textContent = "All day"; needEl.textContent = "Only when it matters";
    log(WORK["Accounts Manager"].needs, "need");
    log(`${WORK["Lead Manager"].done} Done on its own.`, "done");
    draw();
    return;
  }
  new IntersectionObserver((e) => {
    cancelAnimationFrame(raf);
    if (e[0].isIntersecting) {
      if (!ignited) ignite();
      loop();
    }
  }, { threshold: 0.3 }).observe(stage);
}
