// Fewer clicks: what the page you're on is called and what it can do (for ⌘K's "On this page"), the pages you
// pinned and the ones you opened lately (in the sidebar), and keyboard shortcuts that never fire while you type.
import { useEffect, useRef, useSyncExternalStore } from "react";
import { useLocation } from "react-router";

// ---------- a tiny store the shell and the pages share ----------
const state = { title: null, actions: [], pins: [], recent: [], ws: null };
const subs = new Set();
const emit = () => { snapshot = { ...state }; subs.forEach((f) => f()); };
let snapshot = { ...state };
const subscribe = (f) => { subs.add(f); return () => subs.delete(f); };
export const usePlaces = () => useSyncExternalStore(subscribe, () => snapshot);

const key = (what) => `co:${what}:${state.ws || "-"}`;
const load = (what) => { try { return JSON.parse(localStorage.getItem(key(what)) || "[]"); } catch { return []; } };
const save = (what, v) => { try { localStorage.setItem(key(what), JSON.stringify(v)); } catch { /* private mode */ } };

/** Which practice is open: pins and recents are kept per practice. */
export function setPlacesWorkspace(ws) {
  if (!ws || ws === state.ws) return;
  state.ws = ws;
  state.pins = load("pins");
  state.recent = load("recent");
  emit();
}

// Which page this is, for Recent and Pinned: a client's page is one place whichever tab is open.
const PASSING = ["tab", "peek", "compose", "request", "book"];
export function placeOf(loc) {
  const q = new URLSearchParams(loc.search);
  PASSING.forEach((k) => q.delete(k));
  const s = q.toString();
  return loc.pathname + (s ? `?${s}` : "");
}

const RECENT = 6;
/** You opened this page (the shell calls it on every move). label is a fallback until the page names itself. */
export function visit(to, label) {
  if (!state.ws || to === "/" || to.startsWith("/settings") || to.startsWith("/admin")) return;
  const old = state.recent.find((r) => r.to === to);
  state.recent = [{ to, label: old?.label || label }, ...state.recent.filter((r) => r.to !== to)].slice(0, RECENT);
  save("recent", state.recent);
  emit();
}

export function togglePin(to, label) {
  const on = state.pins.some((p) => p.to === to);
  state.pins = on ? state.pins.filter((p) => p.to !== to) : [...state.pins, { to, label }].slice(-8);
  save("pins", state.pins);
  emit();
}

// ---------- what the page you're on registers ----------
/** Name this page ("Rajesh Kamat"), for the breadcrumb, Recent and Pinned. */
export function usePageTitle(title) {
  const to = placeOf(useLocation());
  useEffect(() => {
    if (!title) return undefined;
    state.title = { to, label: title };
    const fix = (xs) => xs.map((x) => (x.to === to ? { ...x, label: title } : x));
    state.recent = fix(state.recent); save("recent", state.recent);
    state.pins = fix(state.pins); save("pins", state.pins);
    emit();
    return () => { if (state.title?.to === to) { state.title = null; emit(); } };
  }, [title, to]);
}

/**
 * What can be done on this page, offered first in ⌘K under "On this page":
 * [{ label: "Send invoice to Rajesh", run, Icon?, hint?, keys? }]. Pass a new array when they change.
 */
export function usePageActions(actions) {
  const ref = useRef(actions);
  ref.current = actions;
  const sig = (actions || []).map((a) => a.label).join("|");
  useEffect(() => {
    state.actions = (ref.current || []).map((a) => ({ ...a, run: (...x) => ref.current.find((b) => b.label === a.label)?.run(...x) }));
    emit();
    return () => { state.actions = []; emit(); };
  }, [sig]);
}

// ---------- keyboard ----------
// When G was just pressed, the next key belongs to "go to" (G then S is Settings, not "skip").
export const sequence = { g: 0 };
export const inSequence = () => Date.now() - sequence.g < 1200;

export const typing = (el = document.activeElement) =>
  !!el && (/INPUT|TEXTAREA|SELECT/.test(el.tagName) || el.isContentEditable);

/**
 * Single-key shortcuts for this page: useKeys({ j: next, k: prev, a: approve }). Ignored while typing, with a
 * modifier held, or when a dialog is open over the page.
 */
export function useKeys(map, enabled = true) {
  const ref = useRef(map);
  ref.current = map;
  useEffect(() => {
    if (!enabled) return undefined;
    const on = (e) => {
      if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || typing() || inSequence()) return;
      if (document.querySelector('[role="dialog"][aria-modal="true"]')) return;
      const f = ref.current[e.key.toLowerCase()];
      if (f) { e.preventDefault(); f(e); }
    };
    document.addEventListener("keydown", on);
    return () => document.removeEventListener("keydown", on);
  }, [enabled]);
}

/** G then a letter: go to a page. The shell's list, shown on the ? sheet too. */
export const GO = [
  ["h", "/", "Home"], ["n", "/approvals", "Needs you"], ["c", "/projects", "Clients"], ["i", "/inbox", "Inbox"],
  ["k", "/calendar", "Calendar"], ["m", "/payments", "Money"], ["e", "/employees", "Employees"], ["t", "/tasks", "Tasks"],
  ["s", "/settings", "Settings"],
];
