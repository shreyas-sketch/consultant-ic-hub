// The brain's live activity, as the screen hears it: which employee started, who handed work to whom, what
// finished. The server keeps the log (backend/app/agents/activity.py, read with brain.activity); this file is
// the one place the screen listens to it. Today it asks every few seconds; to move to server-sent events or a
// websocket, change connectActivity and nothing else: everything above it takes the same AgentEvent entries.
//
// AgentEvent: { id, seq, at, kind, agent, to, summary, project_id, project_name, run_id, approvals, source }
//   kind: "started" | "handoff" | "finished" | "needs_approval" | "failed"
//   agent / to: employee keys, as in people.js (to only on a handoff)
import { useEffect, useRef, useState } from "react";
import { act } from "@/shared/api";

export const KINDS = ["started", "handoff", "finished", "needs_approval", "failed"];
export const ENDS = new Set(["finished", "needs_approval", "failed"]);

/**
 * Listen to the activity log. onEvents(batch, { working, first }) gets new entries oldest first; the first call
 * carries the recent history (first: true) so the screen can show it without playing it. Returns a stop function.
 */
export function connectActivity(onEvents, { every = 3000 } = {}) {
  let cursor = null, stopped = false, timer = 0, first = true, wait = every;
  const tick = async () => {
    if (stopped) return;
    if (!document.hidden) {
      try {
        const r = await act("brain.activity", cursor ? { after: cursor, limit: 50 } : { limit: 30 });
        if (stopped) return;
        cursor = r.cursor || cursor;
        onEvents([...(r.events || [])].reverse(), { working: r.working || [], first });
        first = false;
        wait = every;
      } catch {
        wait = Math.min(wait * 2, 30_000);   // the server is away: ask less often until it's back
      }
    }
    timer = setTimeout(tick, wait);
  };
  tick();
  return () => { stopped = true; clearTimeout(timer); };
}

/**
 * The live activity for a screen: the newest entries (newest first), who is working now, and a queue of
 * entries that arrived while the screen was open, for the brain to play in order (take() empties it).
 */
export function useAgentActivity({ enabled = true, every = 3000, keep = 30 } = {}) {
  const [events, setEvents] = useState([]);
  const [working, setWorking] = useState([]);
  const [tick, setTick] = useState(0);
  const queue = useRef([]);
  useEffect(() => {
    if (!enabled) return undefined;
    return connectActivity((batch, { working: w, first }) => {
      setWorking(w);
      if (!batch.length) return;
      if (!first) { queue.current.push(...batch); setTick((n) => n + 1); }
      setEvents((old) => {
        const seen = new Set(old.map((e) => e.id));
        return [...batch.filter((e) => !seen.has(e.id)).reverse(), ...old].slice(0, keep);
      });
    }, { every });
  }, [enabled, every, keep]);
  const take = () => queue.current.splice(0, queue.current.length);
  return { events, working, tick, take };
}

/** One entry in plain words, for the activity feed: "Lead Manager handed the work to the Proposal Specialist".
 * The client it's about goes on the line under it (project_name). */
export function sentence(e, name) {
  const who = name(e.agent);
  switch (e.kind) {
    case "started": return `${who} started work`;
    case "handoff": return `${who} handed the work to the ${name(e.to)}`;
    case "needs_approval": return `${who} finished. It waits for your OK`;
    case "failed": return `${who} stopped`;
    default: return `${who} finished`;
  }
}
