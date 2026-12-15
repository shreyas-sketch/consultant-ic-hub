// Sending a Brain document. Event Wi-Fi drops: a dropped upload is sent again by itself, and one that still fails stays on
// its card until it is sent again. Kept outside the page, so opening another activity meanwhile loses neither.
import { useSyncExternalStore } from "react";
import { act, fileToDataUrl, tabWorkspace } from "@/shared/api";
import { toast } from "@/app/ui";

export const MAX_MB = 8;
const WAITS = [2000, 5000, 10000];   // before the 2nd, 3rd and 4th try
const STUCK_MS = 180000;             // a connection that hangs never fails by itself

const sends = new Map();             // practice:kind -> { state: "sending" | "retrying" | "failed", file, error, again }
const watchers = new Set();
let snapshot = {};

const id = (kind) => `${tabWorkspace()}:${kind}`;
function put(key, value) {
  if (value) sends.set(key, value); else sends.delete(key);
  snapshot = Object.fromEntries(sends);
  watchers.forEach((f) => f());
}
const watch = (f) => { watchers.add(f); return () => watchers.delete(f); };

/** What is being sent, or failed to send, for this practice: (kind) => send or undefined. */
export function useSends() {
  const all = useSyncExternalStore(watch, () => snapshot);
  return (kind) => all[id(kind)];
}

const dropped = (e) => e.code === "network" || [502, 503, 504].includes(e.status);

async function post(body) {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), STUCK_MS);
  try { return await act("event.brain_upload", body, { signal: stop.signal }); }
  catch (e) { e.stuck = stop.signal.aborted; throw e; }
  finally { clearTimeout(timer); }
}

/** Upload one document. done() runs once it is in, and is awaited before the card stops saying "Uploading". */
export async function sendDocument({ kind, label, file, done }) {
  const key = id(kind);
  if (!file || ["sending", "retrying"].includes(sends.get(key)?.state)) return;
  const fail = (error, again) => {
    put(key, { state: "failed", file, error, again });
    toast(`Your ${label} didn't upload.`, "error");
  };
  if (file.size > MAX_MB * 1024 * 1024) return fail(`That file is over ${MAX_MB} MB. Save a smaller PDF and upload that.`, false);
  put(key, { state: "sending", file });
  let body;
  try { body = { kind, data_url: await fileToDataUrl(file), name: file.name }; }
  catch { return fail("That file couldn't be opened. Choose it again.", false); }
  for (let n = 0; ; n++) {
    try {
      await post(body);
      try { await done?.(); } finally { put(key, null); }
      return;
    } catch (e) {
      if (dropped(e) && !e.stuck && n < WAITS.length) {
        put(key, { state: "retrying", file });
        await new Promise((r) => setTimeout(r, WAITS[n]));
        continue;
      }
      return fail(dropped(e) ? "The connection dropped. Check your Wi-Fi, then try again." : e.message, dropped(e) || e.status >= 500);
    }
  }
}
