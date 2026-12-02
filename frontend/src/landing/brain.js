// "One brain, thirteen employees": the practice's brain in the centre, the 13 AI
// employees around it. The brain fires along its own connections, then sends what
// one employee needs down that employee's line. The brain picture and its node/edge
// graph come from the Business Brain plate (nodes are in a 1200 x 628 space with the
// picture placed at x 238, y 40, 718 x 520).
import { createElement } from "lucide";
import { AGENTS } from "./agents.js";
import GRAPH from "./brain-data.json";
import brainUrl from "./brain.webp";

// What the brain holds about the consultant's practice.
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
// What the brain sends each employee, by role.
const SENDS = {
  "Chief of Staff": ["calendar", "money", "clients"],
  "Content Strategist": ["tone", "results", "notes"],
  "Book and PR Manager": ["results", "tone"],
  "Case Study Writer": ["results", "clients"],
  "Lead Manager": ["tone", "services", "calendar"],
  "Follow-up Executive": ["clients", "tone"],
  "Proposal Specialist": ["packages", "notes", "services"],
  "Accounts Manager": ["money", "clients"],
  "Client Growth Manager": ["clients", "results", "packages"],
  "Engagement Manager": ["notes", "clients"],
  "Reporting Analyst": ["notes", "clients", "results"],
  "Project Coordinator": ["notes", "calendar"],
  "Research Analyst": ["notes", "clients"],
};
const ENGINE_COLOUR = { office: "#f2eee6", auth: "#c9a84c", rev: "#2ed3b7", succ: "#e3a3b2" };
const IMG = { x: 238, y: 40, w: 718, h: 520 };

const lower = (s) => s.charAt(0).toLowerCase() + s.slice(1);
const listOf = (items) => items.join("; ");

export function mountBrain(root, reduced) {
  const stage = root.querySelector("[data-brain-stage]");
  const canvas = root.querySelector("[data-brain-canvas]");
  const ring = root.querySelector("[data-brain-ring]");
  const caption = root.querySelector("[data-brain-caption]");
  const knowsList = root.querySelector("[data-brain-knows]");
  const ctx = canvas.getContext("2d");
  const img = new Image();
  img.src = brainUrl;

  // what the brain knows, as a list that lights up as items are sent
  const knowEls = {};
  KNOWS.forEach((it) => {
    const li = document.createElement("li");
    li.textContent = it.label;
    knowsList.appendChild(li);
    knowEls[it.k] = li;
  });

  // the 13 employees around the brain
  const nodes = AGENTS.map((a, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `bn ag-${a.engine}`;
    b.style.setProperty("--c", ENGINE_COLOUR[a.engine]);
    const dot = document.createElement("span");
    dot.className = "bn-dot";
    const svg = createElement(a.icon);
    svg.setAttribute("aria-hidden", "true");
    dot.appendChild(svg);
    const name = document.createElement("span");
    name.className = "bn-name";
    name.textContent = a.role;
    b.append(dot, name);
    b.setAttribute("aria-label", `See what the brain sends the ${a.role}`);
    b.addEventListener("click", () => { hold = true; dispatch(i); queue(); });
    ring.appendChild(b);
    return b;
  });

  // ---------- geometry ----------
  let W = 0, H = 0, dpr = 1, cx = 0, cy = 0, bw = 0, bh = 0, rx = 0, ry = 0;
  const pts = GRAPH.nodes.map(([x, y]) => ({ u: (x * GRAPH.w - IMG.x) / IMG.w, v: (y * GRAPH.h - IMG.y) / IMG.h, x: 0, y: 0 }));
  const adj = pts.map(() => []);
  GRAPH.edges.forEach(([a, b], i) => { adj[a].push({ o: b, e: i }); adj[b].push({ o: a, e: i }); });
  const anchors = [];
  function layout() {
    const r = stage.getBoundingClientRect();
    dpr = Math.min(2, window.devicePixelRatio || 1);
    W = r.width; H = r.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.width = `${W}px`; canvas.style.height = `${H}px`;
    cx = W / 2; cy = H / 2;
    const narrow = W < 560;
    bw = Math.min(W * (narrow ? 0.5 : 0.42), 380); bh = bw * (IMG.h / IMG.w);
    rx = W / 2 - (narrow ? 34 : 170); ry = H / 2 - (narrow ? 30 : 40);
    pts.forEach((p) => { p.x = cx - bw / 2 + p.u * bw; p.y = cy - bh / 2 + p.v * bh; });
    nodes.forEach((b, i) => {
      const t = -Math.PI / 2 + (i / nodes.length) * Math.PI * 2;
      const x = cx + Math.cos(t) * rx, y = cy + Math.sin(t) * ry;
      b.style.left = `${x}px`; b.style.top = `${y}px`;
      // labels sit outside the ring; only the one at the very top is centred above its dot
      b.dataset.side = Math.sin(t) < -0.95 ? "c" : Math.cos(t) >= 0 ? "r" : "l";
      // where this employee's line leaves the brain: the brain node nearest that direction
      let best = 0, bd = -1e9;
      pts.forEach((p, j) => { const d = (p.x - cx) * Math.cos(t) + (p.y - cy) * Math.sin(t); if (d > bd) { bd = d; best = j; } });
      anchors[i] = { t, x, y, from: best };
    });
  }

  // ---------- signals ----------
  // fires: one edge lighting up, from node a to node b, starting at time s for d seconds
  let fires = [], beam = null, cur = -1, lastSpark = 0;
  const now = () => performance.now() / 1000;
  function cascade(seed, depth, t0, strength = 1) {
    let frontier = [{ n: seed, t: t0 }];
    const seen = new Set([seed]);
    for (let d = 0; d < depth; d++) {
      const next = [];
      for (const f of frontier) {
        const links = adj[f.n].filter((l) => !seen.has(l.o));
        const branches = d === 0 ? 3 : 1 + ((Math.random() * 2) | 0);
        for (let k = 0; k < branches && links.length; k++) {
          const pick = links.splice((Math.random() * links.length) | 0, 1)[0];
          seen.add(pick.o);
          const dur = 0.16 + Math.random() * 0.14;
          fires.push({ a: f.n, b: pick.o, s: f.t, d: dur, k: strength });
          next.push({ n: pick.o, t: f.t + dur * 0.7 });
        }
      }
      frontier = next;
      if (!frontier.length) break;
    }
  }

  function dispatch(i) {
    cur = i;
    const a = AGENTS[i];
    const t = now();
    // the whole brain lights up, converging on the exit towards this employee
    for (let k = 0; k < 4; k++) cascade((Math.random() * pts.length) | 0, 5, t + k * 0.08, 1.2);
    cascade(anchors[i].from, 4, t, 1.4);
    beam = { i, s: t + 0.55, d: 0.75 };
    nodes.forEach((b, j) => b.classList.toggle("on", j === i));
    const sends = SENDS[a.role] || [];
    Object.entries(knowEls).forEach(([k, el]) => el.classList.toggle("sent", sends.includes(k)));
    const what = listOf(sends.map((k) => lower(KNOWS.find((x) => x.k === k).label)));
    caption.textContent = `The brain sends your ${a.role}: ${what}.`;
    caption.style.setProperty("--c", ENGINE_COLOUR[a.engine]);
  }

  // ---------- drawing ----------
  function draw() {
    const t = now();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    // the lines out to the employees
    anchors.forEach((an, i) => {
      const p = pts[an.from];
      const on = i === cur;
      ctx.strokeStyle = on ? ENGINE_COLOUR[AGENTS[i].engine] : "rgba(242,238,230,0.14)";
      ctx.lineWidth = on ? 2 : 1;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(an.x, an.y); ctx.stroke();
    });
    // the brain picture
    if (img.complete && img.naturalWidth) { ctx.globalAlpha = 0.85; ctx.drawImage(img, cx - bw / 2, cy - bh / 2, bw, bh); ctx.globalAlpha = 1; }
    // a soft light in the middle of the brain
    const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, bw * 0.6);
    glow.addColorStop(0, "rgba(46,211,183,0.10)"); glow.addColorStop(1, "rgba(46,211,183,0)");
    ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(cx, cy, bw * 0.6, 0, Math.PI * 2); ctx.fill();
    // signals running along the brain's own connections
    fires = fires.filter((f) => t < f.s + f.d + 0.5);
    ctx.lineCap = "round";
    for (const f of fires) {
      if (t < f.s) continue;
      const k = Math.min(1, (t - f.s) / f.d);
      const fade = t > f.s + f.d ? 1 - (t - f.s - f.d) / 0.5 : 1;
      const A = pts[f.a], B = pts[f.b];
      const x = A.x + (B.x - A.x) * k, y = A.y + (B.y - A.y) * k;
      ctx.strokeStyle = `rgba(246,241,228,${0.55 * fade * f.k})`;
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(x, y); ctx.stroke();
      ctx.fillStyle = `rgba(255,255,255,${0.9 * fade})`;
      ctx.beginPath(); ctx.arc(x, y, 1.8, 0, Math.PI * 2); ctx.fill();
    }
    // the message travelling out to the employee
    if (beam && t >= beam.s) {
      const k = Math.min(1, (t - beam.s) / beam.d);
      const an = anchors[beam.i], p = pts[an.from];
      const x = p.x + (an.x - p.x) * k, y = p.y + (an.y - p.y) * k;
      const col = ENGINE_COLOUR[AGENTS[beam.i].engine];
      ctx.fillStyle = col; ctx.shadowColor = col; ctx.shadowBlur = 16;
      ctx.beginPath(); ctx.arc(x, y, 5, 0, Math.PI * 2); ctx.fill();
      ctx.shadowBlur = 0;
      if (k >= 1) { nodes[beam.i].classList.add("got"); setTimeout(() => nodes.forEach((b) => b.classList.remove("got")), 500); beam = null; }
    }
    // a little background life between dispatches
    if (!reduced && t - lastSpark > 0.35) { lastSpark = t; cascade((Math.random() * pts.length) | 0, 3, t, 0.6); }
  }

  let raf = 0, inView = false, timer = 0, hold = false;
  const STEP = 3400;
  const loop = () => { draw(); raf = requestAnimationFrame(loop); };
  function queue() {
    clearTimeout(timer);
    if (!inView || reduced || document.hidden) return;
    timer = setTimeout(() => { dispatch((cur + 1) % AGENTS.length); queue(); }, hold ? STEP * 2 : STEP);
    hold = false;
  }
  layout();
  new ResizeObserver(() => { layout(); if (reduced) draw(); }).observe(stage);
  img.onload = () => draw();
  dispatch(0);
  if (reduced) { draw(); return; }
  new IntersectionObserver((e) => {
    inView = e[0].isIntersecting;
    cancelAnimationFrame(raf);
    if (inView) { loop(); queue(); } else clearTimeout(timer);
  }, { threshold: 0.15 }).observe(stage);
  document.addEventListener("visibilitychange", queue);
}
