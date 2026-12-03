// The replay at /an/: the real screens, answered from a recording of the demo instead of the server.
//
// Every page under /an/ is the same page as the live site; only where the data comes from differs.
// The recording (/an/replay.json, made by scripts/record_replay.py) holds each /api answer the screens
// gave, stage by stage. A click that moved the demo on (Approve, Send, Mark step complete, a booking on
// the phone) moves the replay to the next stage, with the same wait the real Office takes. Tabs share the
// stage (localStorage), so the phone and the consultant's screen move together.
//
// Nothing here talks to the server's /api: the replay works even if the live site's backend is down.

export const REPLAY = typeof location !== "undefined" && /^\/an(\/|$)/.test(location.pathname);
export const BASE = REPLAY ? "/an" : "";

const KEY = "an:stage:";
let rec = null;
let loading = null;
const listeners = new Set();

function load() {
  if (rec) return Promise.resolve(rec);
  if (!loading) {
    loading = fetch("/an/replay.json", { cache: "no-cache" }).then((r) => r.json()).then(prepare);
  }
  return loading;
}

function prepare(d) {
  const r = { at: Date.parse(d.recorded_at), entries: d.entries, events: d.events, order: {}, wsScreen: {}, slugScreen: {}, firstWs: {} };
  // The stages of each screen, in the order they were recorded.
  const last = {};
  for (const e of d.events) {
    const o = (r.order[e.screen] ||= []);
    if (!o.includes(e.name)) o.push(e.name);
    e.after_stage = last[e.screen];
    last[e.screen] = e.name;
  }
  // What the click that moved the demo on was: its path, and the item it acted on.
  for (const ev of d.events) {
    if (!ev.after) continue;
    const hit = d.entries.find((x) => x.i >= ev.at && x.screen === ev.screen && stripQ(x.path) === stripQ(ev.after));
    ev.after_id = hit?.body?.id || null;
  }
  for (const e of d.entries) {
    if (e.ws) { r.wsScreen[e.ws] = e.screen; r.firstWs[e.screen] ||= e.ws; }
    const m = e.path.match(/^\/api\/public\/([^/?]+)\//);
    if (m && !["d", "f", "i", "t", "logo", "brand", "domain-check"].includes(m[1])) r.slugScreen[m[1]] = e.screen;
  }
  // The recording was made on a test server: nothing on screen may say so.
  for (const e of d.entries) {
    if (e.resp && typeof e.resp === "object" && !Array.isArray(e.resp)) {
      delete e.resp.qa_code;
      if (e.path.startsWith("/api/auth/me")) e.resp.qa = false;
    }
  }
  rec = r;
  return r;
}

/** For the control page: each screen's stages and where it is now. */
export async function replayStages() {
  const r = await load();
  return Object.keys(r.order).sort().map((screen) => ({ screen, stages: r.order[screen], current: stageOf(screen), ws: r.firstWs[screen] || "",
    slug: Object.keys(r.slugScreen).find((k) => r.slugScreen[k] === screen) || "" }));
}

/** Paths recorded for a screen (to open its pages from the control page). */
export async function replayForms(screen) {
  const r = await load();
  const out = new Set();
  for (const e of r.entries) {
    const m = e.screen === screen && e.path.match(/^\/api\/public\/([^/]+)\/(form|book)\/([^/?]+)$/);
    if (m && e.method === "GET") out.add(`/c/${m[1]}/${m[2]}/${m[3]}`);
  }
  return [...out];
}

export function stageOf(screen) {
  const o = (rec?.order[screen]) || [];
  const s = localStorage.getItem(KEY + screen);
  return s && o.includes(s) ? s : o[0];
}

// When this stage began, here and in the recording: times on screen keep the same distance from "now".
function entered(screen, name) {
  const k = `an:at:${screen}:${name}`;
  let t = Number(localStorage.getItem(k));
  if (!t) { t = Date.now(); localStorage.setItem(k, String(t)); }
  return t;
}

// Past times from the last day and a half move with the clock ("2 min ago" stays true); booked calls and free slots stay put.
function timing(screen) {
  const cur = stageOf(screen);
  const ev = rec.events.find((e) => e.screen === screen && e.name === cur);
  const was = ev?.clock ? Date.parse(ev.clock) : rec.at;
  return { delta: entered(screen, cur) - was, from: was - 36 * 3600e3, upto: was + 120e3 };
}

function setStage(screen, name) {
  localStorage.setItem(`an:at:${screen}:${name}`, String(Date.now()));
  localStorage.setItem(KEY + screen, name);
  localStorage.setItem("an:tick", String(Date.now()));
  listeners.forEach((f) => f(screen, name));
  scheduleAuto(screen);
}

export function resetReplay(screen) {
  for (const k of Object.keys(localStorage)) {
    if ((k.startsWith(KEY) && (!screen || k === KEY + screen)) || (k.startsWith("an:at:") && (!screen || k.startsWith(`an:at:${screen}:`)))) localStorage.removeItem(k);
  }
  localStorage.setItem("an:tick", String(Date.now()));
  listeners.forEach((f) => f(screen, null));
}

export function jumpTo(screen, name) { setStage(screen, name); }

/** Called when the replay moves on (in this tab or another one). */
export function onReplayChange(f) {
  listeners.add(f);
  return () => listeners.delete(f);
}

if (REPLAY && typeof window !== "undefined") {
  window.addEventListener("storage", (e) => {
    if (e.key !== "an:tick") return;
    if (rec) Object.keys(rec.order).forEach(scheduleAuto);
    listeners.forEach((f) => f(null, null));
  });
}

// A stage that follows on its own (the reply going out a few seconds after the enquiry arrives).
const timers = {};
function scheduleAuto(screen) {
  if (!rec) return;
  const cur = stageOf(screen);
  const next = rec.events.find((e) => e.screen === screen && e.auto_ms && e.after_stage === cur);
  clearTimeout(timers[screen]);
  if (next) timers[screen] = setTimeout(() => { if (stageOf(screen) === cur) setStage(screen, next.name); }, next.auto_ms);
}

function screenFor(path, ws) {
  if (ws && rec.wsScreen[ws]) return rec.wsScreen[ws];
  const m = path.match(/^\/api\/public\/([^/?]+)\//);
  if (m && rec.slugScreen[m[1]]) return rec.slugScreen[m[1]];
  return sessionStorage.getItem("an:who") === "new" ? "1" : "2";
}

const stripQ = (p) => p.split("?")[0];
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
function bodyScore(rb, eb) {
  if (same(rb, eb)) return 3;
  if (rb && eb && typeof rb === "object" && typeof eb === "object") {
    const ka = Object.keys(rb).sort().join(","), kb = Object.keys(eb).sort().join(",");
    const ids = ["id", "project_id", "engine", "month", "status", "key", "agent", "section", "side", "tab"];
    const idsMatch = ids.every((k) => !(k in rb) || same(rb[k], eb[k]));
    if (ka === kb && idsMatch) return 2;
    if (idsMatch) return 1;
  }
  return 0;
}

// How much of a form is filled in (to answer a half-filled form with the recording of a half-filled form).
function leaves(v) {
  if (v === null || v === undefined || v === "") return 0;
  if (Array.isArray(v)) return v.reduce((n, x) => n + leaves(x), 0);
  if (typeof v === "object") return Object.values(v).reduce((n, x) => n + leaves(x), 0);
  return 1;
}

function cmp(a, b) {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i];
  return 0;
}

function find(screen, method, path, body, upTo) {
  const order = rec.order[screen] || [];
  const k = upTo === undefined ? order.indexOf(stageOf(screen)) : upTo;
  const cands = rec.entries.filter((e) => e.screen === screen && e.method === method && (e.path === path || stripQ(e.path) === stripQ(path)));
  if (!cands.length) return null;
  let best = null, bestKey = null;
  for (const e of cands) {
    const si = order.indexOf(e.name);
    const reach = si <= k ? 1 : 0;
    const key = [reach, reach ? si : -si, e.path === path ? 1 : 0, bodyScore(body, e.body), -Math.abs(leaves(body) - leaves(e.body)), e.i];
    if (!bestKey || cmp(key, bestKey) > 0) { best = e; bestKey = key; }
  }
  return best;
}

const ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})?$/;
function shift(v, t0) {
  const { delta, from, upto } = t0;
  if (typeof v === "string") {
    if (ISO.test(v)) {
      const t = Date.parse(/Z|[+-]\d{2}:?\d{2}$/.test(v) ? v : v + "Z");
      if (!isNaN(t) && t >= from && t <= upto) return new Date(t + delta).toISOString();
    }
    return v;
  }
  if (Array.isArray(v)) return v.map((x) => shift(x, t0));
  if (v && typeof v === "object") {
    const o = {};
    for (const k in v) o[k] = shift(v[k], t0);
    return o;
  }
  return v;
}

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const reply = (status, data) => ({ ok: status < 400, status, headers: { get: () => null }, json: async () => data });

/** The replay's answer to one /api call: { ok, status, headers.get, json() }, like fetch's. */
export async function replayFetch(method, url, body, ws) {
  await load();
  const path = url.replace(/^https?:\/\/[^/]+/, "");
  const screen = screenFor(path, ws);
  const cur = stageOf(screen);
  const order = rec.order[screen] || [];
  // A click that moves the demo on: the nearest later stage this click starts (a skipped step doesn't block it).
  const here = order.indexOf(cur);
  const step = rec.events.find((e) => e.screen === screen && e.after && order.indexOf(e.name) > here && stripQ(e.after) === stripQ(path)
    && (!e.after_id || e.after_id === body?.id));
  if (step) {
    const e = find(screen, method, path, body) || find(screen, method, path, body, order.length);
    await wait(step.delay_ms ?? 400);
    if (path.startsWith("/api/auth/") && path.includes("verify")) sessionStorage.setItem("an:who", screen === "1" ? "new" : "owner");
    setStage(screen, step.name);
    return reply(e ? e.status : 200, e ? shift(e.resp, timing(screen)) : { ok: true });
  }
  scheduleAuto(screen);
  const e = find(screen, method, path, body);
  await wait(60 + Math.random() * 90);
  if (!e) {
    const isList = /\.(list|search|followups|suggested)$/.test(path);
    return reply(200, method === "GET" ? {} : isList ? [] : { ok: true });
  }
  return reply(e.status, shift(e.resp, timing(screen)));
}

/** Inside the replay, links to "/x" stay inside it ("/an/x"). */
export function keepLinksInside() {
  if (!REPLAY) return;
  const u = new URL(location.href);
  if (u.searchParams.get("ws")) {        // /an/?ws=<practice>: this tab shows that screen
    sessionStorage.setItem("ws", u.searchParams.get("ws"));
    sessionStorage.setItem("an:who", "owner");
    u.searchParams.delete("ws");
    history.replaceState(null, "", u.pathname + u.search);
  }
  document.addEventListener("click", (ev) => {
    const a = ev.target.closest?.("a[href]");
    if (!a) return;
    const h = a.getAttribute("href");
    if (h && h.startsWith("/") && !h.startsWith("/an/") && !h.startsWith("/api/") && h !== "/an") a.setAttribute("href", "/an" + h);
  }, true);
  if (!sessionStorage.getItem("ws") && sessionStorage.getItem("an:who") !== "new" && !/^\/an\/(signup|login|onboarding|c\/|_)/.test(location.pathname)) {
    load().then((r) => { if (!sessionStorage.getItem("ws") && r.firstWs["2"]) { sessionStorage.setItem("ws", r.firstWs["2"]); location.reload(); } });
  }
  if (/^\/an\/(signup|onboarding)/.test(location.pathname)) sessionStorage.setItem("an:who", sessionStorage.getItem("an:who") || "new");
}
