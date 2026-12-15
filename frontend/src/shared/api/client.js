// Transport: one fetch wrapper for every call to the backend. Same origin, cookie auth.

export class ApiError extends Error {
  constructor(code, message, status, extra, requestId) {
    super(message);
    this.code = code;
    this.status = status;
    this.extra = extra || {};
    this.requestId = requestId;
  }
}

import { BASE, REPLAY, replayFetch } from "@/shared/replay";

const PLAIN = "Something went wrong. Please try again.";
const PUBLIC_PREFIXES = ["/login", "/signup", "/c/", "/admin/login", "/an/signup", "/an/login", "/an/c/"];

function goToLogin() {
  const here = location.pathname + location.search;
  if (PUBLIC_PREFIXES.some((p) => location.pathname.startsWith(p))) return;
  // The Admin screen has its own (email) sign-in; everything else uses the phone-code login.
  if (location.pathname.startsWith("/admin")) location.href = "/admin/login";
  else if (REPLAY) location.href = `${BASE}/signup`;
  else location.href = `/login?next=${encodeURIComponent(here)}`;
}

// The practice this browser tab works in. Each tab keeps its own, so two practices can be open side by side.
export function tabWorkspace() {
  try { return sessionStorage.getItem("ws") || ""; } catch { return ""; }
}

export function setTabWorkspace(id) {
  try { if (id) sessionStorage.setItem("ws", id); else sessionStorage.removeItem("ws"); } catch { /* ignore */ }
}

export async function req(method, url, body, { signal } = {}) {
  let r;
  const ws = tabWorkspace();
  try {
    r = REPLAY ? await replayFetch(method, url, body, ws) : await fetch(url, {
      method,
      credentials: "include",
      headers: { ...(body !== undefined ? { "Content-Type": "application/json" } : {}), ...(ws ? { "X-Workspace": ws } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch {
    throw new ApiError("network", "You seem to be offline. Check your connection and try again.", 0);
  }
  let data = null;
  try {
    data = await r.json();
  } catch {
    data = null;
  }
  if (ws && r.status === 403 && data?.error?.code === "no_workspace") {
    // This tab remembered a practice the person no longer belongs to (or another login): use the session's.
    setTabWorkspace("");
    return req(method, url, body, { signal });
  }
  const failed = r.headers.get("x-send-failures");
  if (failed) {
    // A message this action tried to send didn't go out. The admin screens show it as a warning.
    try { window.dispatchEvent(new CustomEvent("send-failed", { detail: JSON.parse(failed) })); } catch { /* ignore */ }
  }
  if (!r.ok) {
    const e = data?.error || {};
    if (r.status === 401) goToLogin();
    throw new ApiError(e.code || "error", e.message || PLAIN, r.status, e.extra, e.request_id || r.headers.get("x-request-id"));
  }
  return data;
}

/** Run one backend action: POST /api/a/<name>. */
export const act = (name, body = {}, opts) => req("POST", `/api/a/${name}`, body, opts);
export const get = (url) => req("GET", url);
export const post = (url, body = {}) => req("POST", url, body);
