// The live brain as a building block: the data it plays, and the canvas with You and the 13 employees.
// It plays the employees' live activity when there is some (useAgentActivity, in activity.js) and, when the
// office is quiet, replays their recent work so the brain never sits still.
import { useEffect, useMemo, useRef, useState } from "react";
import { User } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { plural } from "@/shared/lib/format";
import { useRole } from "@/app/layout/AppShell";
import { cx } from "@/app/ui";
import { mountBrain } from "./engine";
import { ENGINE_COLOUR, PEOPLE, PERSON } from "./people";
import { employeeName } from "@/app/lib/office";
import { getTheme } from "@/app/lib/theme";

// The brain in Night studio: teal wiring (the AI at work), saffron for you. On paper (light mode), the same in deeper inks.
export const BRAIN_COLOURS = { office: "#8B93A5", authority: "#E0A84F", revenue: "#6C9CFF", success: "#E8806F" };
const SKINS = {
  dark: { tint: "#3FB8AF", halo: "63,184,175", wire: "63,184,175", spark: "242,163,58", line: "63,184,175", you: "242,163,58", gold: "#F2A33A",
    colours: BRAIN_COLOURS, blend: "lighter", alpha: 0.9, cy: 0.56, size: 0.4, max: 500, phone: 0.56, ring: true },
  light: { tint: "#0A7C74", halo: "10,124,116", wire: "10,124,116", spark: "176,98,8", line: "10,124,116", you: "214,132,20", gold: "#B06208",
    colours: BRAIN_COLOURS, blend: "source-over", alpha: 0.95, cy: 0.56, size: 0.4, max: 500, phone: 0.56, ring: true },
};
export function useBrainSkin(over = {}) {
  const [t, setT] = useState(getTheme());
  useEffect(() => { const on = () => setT(getTheme()); window.addEventListener("themechange", on); return () => window.removeEventListener("themechange", on); }, []);
  return useMemo(() => ({ ...SKINS[t], ...over }), [t]); // eslint-disable-line react-hooks/exhaustive-deps
}

// A brain with no practice behind it (the sign-in page): the 13 at work, playing a loop of typical work.
const DEMO_WORK = [["lead", 1], ["research", 0], ["proposal", 1], ["content_strategist", 1], ["collections", 1], ["meeting", 0], ["book_pr", 1],
  ["followup", 1], ["engagement", 0], ["reporting", 1], ["client_growth", 1], ["case_study", 0], ["daily_brief", 0]];
export function useDemoBrainData() {
  return useMemo(() => ({
    byKey: Object.fromEntries(PEOPLE.map((p) => [p.key, { agent: p.key, label: employeeName(p.key), enabled: true, available: true, autonomy: "draft" }])),
    waiting: { lead: 2, proposal: 1, collections: 2, book_pr: 3, followup: 1 },
    work: DEMO_WORK.map(([agent, approvals], i) => ({ id: `demo${i}`, agent, approvals, summary: "" })),
    pending: 9, ready: true,
  }), []);
}

// The same loop with no counts: for a participant whose office is closed, where nothing is waiting for anyone.
export function useQuietBrainData() {
  const demo = useDemoBrainData();
  return useMemo(() => ({ ...demo, waiting: {}, pending: 0, work: demo.work.map((w) => ({ ...w, approvals: 0 })) }), [demo]);
}

export function useBrainData() {
  const role = useRole();
  const team = useAct("agents.list", {}, { refetchInterval: 60_000 });
  const brain = useAct("brain.get", {}, { retry: false, staleTime: 60_000, enabled: !!role && role !== "member" && role !== "collaborator" });
  const appr = useAct("approvals.list", { status: "pending" }, { refetchInterval: 30_000 });
  const byKey = useMemo(() => Object.fromEntries((team.data?.agents || []).map((a) => [a.agent, a])), [team.data]);
  const waiting = useMemo(() => {
    const m = {};
    for (const a of appr.data || []) if (a.agent) m[a.agent] = (m[a.agent] || 0) + 1;
    return m;
  }, [appr.data]);
  const work = useMemo(() => {
    const rows = [];
    for (const a of team.data?.agents || []) {
      if (!(a.agent in PERSON)) continue;
      for (const r of a.runs || []) rows.push({ ...r, agent: a.agent, who: a.label });
    }
    return rows.sort((x, y) => (y.at || "").localeCompare(x.at || "")).slice(0, 24);
  }, [team.data]);
  return { role, team, brain, appr, byKey, waiting, work, pending: appr.data?.length || 0, ready: !!team.data };
}

const LIVE_QUIET = 25_000;   // after live activity, wait this long before the replay of recent work starts again

/**
 * The brain with You on top and the employees round it. activity (from useAgentActivity) plays live: a start
 * sends the brief out and the employee keeps pulsing, a handoff runs from one employee through the brain to the
 * next, and the end brings the work back (on to You when it waits for an OK). onLive(event) for each one played.
 * Without live activity it replays recent work: onLand(work) as each piece comes back.
 */
export function BrainCanvas({ data, labels = true, className = "", onPick, onLand, onCurrent, onYou, onLive, every = 3600, skin, youLabel, activity }) {
  const { byKey, waiting, work, pending, ready } = data;
  const stageRef = useRef(null), canvasRef = useRef(null), youRef = useRef(null), nodeRefs = useRef([]), engine = useRef(null);
  const [current, setCurrent] = useState(null);
  const lab = useRef(labels);
  lab.current = labels;
  const cb = useRef({});
  cb.current = { onLand, onCurrent, onLive };
  const lastLive = useRef(0);
  const reduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

  useEffect(() => {
    if (!ready) return undefined;
    engine.current = mountBrain({ stage: stageRef.current, canvas: canvasRef.current, nodes: nodeRefs.current, you: youRef.current, reduced, labels: () => lab.current, skin });
    return () => engine.current && engine.current.destroy();
  }, [ready, reduced]);
  useEffect(() => { engine.current && engine.current.layout(); }, [labels]);

  useEffect(() => {
    if (!ready || !work.length) return undefined;
    work.slice(0, 3).reverse().forEach((w) => cb.current.onLand && cb.current.onLand({ ...w, key: `${w.id}:seed` }));
    if (reduced) return undefined;
    let k = 3;
    const play = () => {
      const w = work[k % work.length];
      k += 1;
      const i = PERSON[w.agent].i;
      setCurrent(i);
      cb.current.onCurrent && cb.current.onCurrent(i);
      engine.current && engine.current.brief(i, { needs: w.approvals > 0 });
      setTimeout(() => cb.current.onLand && cb.current.onLand({ ...w, key: `${w.id}:${k}` }), 1900);
    };
    const first = setTimeout(play, 900);
    const quiet = () => Date.now() - lastLive.current > LIVE_QUIET && !(engine.current?.busy || []).length;
    const t = setInterval(() => { if (!document.hidden && engine.current?.running && quiet()) play(); }, every);
    return () => { clearTimeout(first); clearInterval(t); };
  }, [ready, work, reduced, every]);

  // Live: who is working when the screen opens (no animation), then each new entry in order, spaced so a
  // handoff can be followed by eye.
  const tick = activity?.tick, working = activity?.working;
  const busyQueue = useRef([]), playing = useRef(false), timer = useRef(0);
  const playNext = useRef(null);
  playNext.current = () => {
    const e = busyQueue.current.shift();
    if (!e) { playing.current = false; return; }
    playing.current = true;
    lastLive.current = Date.now();
    const i = PERSON[e.agent]?.i;
    const eng = engine.current;
    let gap = 1200;
    if (i !== undefined && eng) {
      if (e.kind === "started") { eng.start(i); setCurrent(i); cb.current.onCurrent && cb.current.onCurrent(i); }
      else if (e.kind === "handoff" && PERSON[e.to]) { eng.handoff(i, PERSON[e.to].i); gap = 2300; }
      else if (e.kind === "needs_approval" || e.kind === "finished" || e.kind === "failed") {
        eng.finish(i, { needs: e.kind === "needs_approval" });
        setCurrent((c) => (c === i ? null : c));
      } else gap = 0;
      cb.current.onLive && cb.current.onLive(e);
    } else gap = 0;     // an employee this screen doesn't draw: skip it
    timer.current = setTimeout(() => playNext.current(), reduced ? 0 : gap);
  };
  useEffect(() => {
    if (!ready || !activity) return;
    busyQueue.current.push(...activity.take());
    if (!playing.current) playNext.current();
  }, [ready, tick]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (!ready || !engine.current || !working) return;
    if (!busyQueue.current.length && !playing.current) {
      PEOPLE.forEach((p, i) => engine.current.work(i, working.includes(p.key)));
    }
  }, [ready, working]);

  const note = youLabel ? youLabel(pending) : pending ? `${pending} need you` : "All clear";
  return (
    <div ref={stageRef} className={cx("relative", className)}>
      <canvas ref={canvasRef} className="absolute inset-0" aria-hidden />
      <button ref={youRef} onClick={onYou} className="byou" aria-label={pending ? `You: ${plural(pending, "thing")} waiting for your OK` : "You: nothing waiting"}>
        <span className="dot"><User size={16} aria-hidden /></span>
        <span>You</span>
        {note && <span className="whitespace-nowrap rounded-full px-2 py-0.5 text-[12px]">{note}</span>}
      </button>
      {PEOPLE.map((p, i) => {
        const a = byKey[p.key];
        const off = a && (!a.enabled || a.autonomy === "off" || !a.available);
        const n = waiting[p.key] || 0;
        const Icon = p.icon;
        return (
          <button key={p.key} ref={(el) => { nodeRefs.current[i] = el; }} type="button" onClick={() => onPick && onPick(p.key)}
            aria-pressed={current === i} title={a?.role} style={{ "--c": (skin?.colours || ENGINE_COLOUR)[p.engine] }}
            className={cx("bnode", off && "off")} aria-label={`${a?.label || p.key}${n ? `, ${n} waiting for your OK` : ""}`}>
            <span className="dot"><Icon size={15} aria-hidden /></span>
            <span className="name">{a?.label}</span>
            {n > 0 && <span className="badge">{n}</span>}
          </button>
        );
      })}
    </div>
  );
}

/** Approve or skip one decision right here; remembers what was decided so the line can show it. */
export function useDecide() {
  const refresh = useRefresh();
  const [state, setState] = useState({});
  async function decide(id, kind = "approve") {
    setState((m) => ({ ...m, [id]: "busy" }));
    try {
      await act(kind === "skip" ? "approvals.skip" : "approvals.approve", { id, edits: null });
      setState((m) => ({ ...m, [id]: kind === "skip" ? "skipped" : "done" }));
      setTimeout(() => refresh("dashboard", "agents"), 1500);
    } catch (e) {
      setState((m) => ({ ...m, [id]: `error:${e.message}` }));
    }
  }
  return { state, decide };
}
