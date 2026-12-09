// Research you can watch, in the style of a recorded agent run: what the employee is doing, step by step, counters
// that tick up, and lanes that fill with logos, people and fit scores. Plain words only: no costs, providers or tools.
// Data: research.run (backend/app/domain/authority/research_runs.py). Steps arrive in batches; they are revealed one
// by one so the work reads as it happened. Replay plays a finished run again from the start.
import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, Building2, Check, ExternalLink, Image as ImageIcon, Mail, Newspaper, Play, Search, Sparkles, Square, Users, Youtube, X } from "lucide-react";
import { act } from "@/shared/api";
import { employeeName } from "@/app/lib/office";
import { PERSON, INK_COLOUR } from "@/app/features/brain/people";
import { Chip, cx } from "@/app/ui";

const TOOL_ICON = { "Company search": Building2, "People search": Users, "Work email finder": Mail, "Company news": Newspaper,
  "YouTube search": Youtube, "LinkedIn post search": Search, "Image generation (GPT Image)": ImageIcon };
// What each lookup is called on screen: what the employee is doing, never the tool or the provider behind it.
const DOING = { "Company search": "Looking for companies", "People search": "Finding the decision-makers", "Work email finder": "Finding the work email",
  "Company news": "Reading the company's news", "YouTube search": "Watching what's popular on YouTube", "LinkedIn post search": "Reading what's working on LinkedIn",
  "Image generation (GPT Image)": "Designing the image" };
const doing = (s) => (s.kind === "call" ? DOING[s.tool] || "Looking it up" : s.label);
const LANES = { scanned: "Scanned", shortlist: "Shortlisted", people: "Decision-makers", result: "Your list", posts: "Posts that worked",
  videos: "Videos that worked", drafts: "Your posts", images: "Pictures" };

const initials = (n) => (n || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();

/** A number that counts up to its value. */
function useCount(target, ms = 600) {
  const [v, setV] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const a = from.current, t0 = performance.now();
    let raf = 0;
    const f = (t) => {
      const k = Math.min(1, (t - t0) / ms);
      const x = a + (target - a) * (1 - (1 - k) ** 3);
      setV(x); from.current = x;
      if (k < 1) raf = requestAnimationFrame(f);
    };
    raf = requestAnimationFrame(f);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}

function Stat({ label, value, fmt = (x) => Math.round(x).toLocaleString("en-IN"), live }) {
  const v = useCount(value);
  return (
    <div className="min-w-[92px]">
      <div className={cx("tnum display text-[28px] leading-none", live && "text-teal")}>{fmt(v)}</div>
      <div className="mt-1 text-[11px] uppercase tracking-[0.12em] text-ivory-35">{label}</div>
    </div>
  );
}

function Logo({ it, size = 9 }) {
  const [broken, setBroken] = useState(false);
  const cls = `h-${size} w-${size}`;
  return it.image && !broken
    ? <img src={it.image} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setBroken(true)} className={cx(cls, "shrink-0 rounded-md bg-white object-contain p-0.5")} />
    : <span className={cx(cls, "grid shrink-0 place-items-center rounded-full bg-teal/15 text-[11px] font-bold text-teal")}>{initials(it.avatar || it.title)}</span>;
}

function Item({ it, i }) {
  const [w, setW] = useState(0);
  useEffect(() => { const t = setTimeout(() => setW(it.score || 0), 120 + i * 30); return () => clearTimeout(t); }, [it.score, i]);
  if (it.wide && it.image) {        // a picture or a video: shown large, with its line under it
    const pic = (
      <div className="rise overflow-hidden rounded-input border border-hairline bg-panel" style={{ animationDelay: `${Math.min(i, 20) * 60}ms` }}>
        <img src={it.image} alt="" loading="lazy" referrerPolicy="no-referrer" className="aspect-video w-full bg-panel-raised object-cover" />
        <div className="p-2"><b className="line-clamp-2 block text-[13px]">{it.title}</b>{it.sub && <span className="block truncate text-[11.5px] text-ivory-70">{it.sub}</span>}</div>
      </div>
    );
    return it.url ? <a href={it.url} target="_blank" rel="noreferrer noopener" className="block min-w-0">{pic}</a> : pic;
  }
  const body = (
    <div className="rise flex min-w-0 items-start gap-2.5 rounded-input border border-hairline bg-panel p-2" style={{ animationDelay: `${Math.min(i, 20) * 40}ms` }}>
      <Logo it={it} />
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-1"><b className="truncate text-[13px]">{it.title}</b>{it.url && <ExternalLink size={11} className="shrink-0 text-ivory-35" />}</span>
        {it.sub && <span className="line-clamp-2 block text-[11.5px] leading-snug text-ivory-70">{it.sub}</span>}
        {it.score != null && (
          <span className="mt-1 flex items-center gap-2">
            <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-panel-raised"><span className="block h-full rounded-full bg-teal transition-[width] duration-700 ease-out" style={{ width: `${w}%` }} /></span>
            <span className="tnum text-[11px] font-semibold text-teal">{it.score}</span>
          </span>
        )}
      </span>
    </div>
  );
  return it.url ? <a href={it.url} target="_blank" rel="noreferrer noopener" className="block min-w-0">{body}</a> : body;
}

function Lane({ name, items, live }) {
  const n = useCount(items.length, 400);
  return (
    <div className="flex min-h-[220px] min-w-0 flex-col rounded-card border border-hairline bg-panel-raised/40 p-2.5">
      <div className="mb-2 flex items-center justify-between px-0.5">
        <span className="text-[12px] font-semibold uppercase tracking-[0.12em] text-ivory-70">{name}</span>
        <span className={cx("tnum rounded-full px-2 text-[13px] font-bold", live ? "bg-teal/15 text-teal" : "bg-panel text-ivory-70")}>{Math.round(n)}</span>
      </div>
      <div className="flex max-h-[420px] flex-col gap-1.5 overflow-y-auto pr-0.5">
        {items.map((it, i) => <Item key={`${it.title}:${i}`} it={it} i={i} />)}
        {!items.length && <span className="skeleton h-12" />}
      </div>
    </div>
  );
}

function LogLine({ s, last }) {
  const Icon = s.kind === "think" ? Sparkles : TOOL_ICON[s.tool] || Search;
  const run = s.status === "running";
  return (
    <div className="rise flex items-start gap-2 py-0.5 text-[13px] leading-5">
      <Icon size={13} className={cx("mt-1 shrink-0", s.kind === "think" ? "text-teal" : "text-ivory-70")} />
      <span className="min-w-0 flex-1">
        <span className="text-ivory">{doing(s)}</span>
        {s.query && <span className="text-ivory-70"> · {s.query}</span>}
        {s.chips?.length > 0 && <span className="text-teal"> → {s.chips.join(" · ")}</span>}
        {run && last && <span className="ml-1 inline-block h-3 w-1.5 animate-pulse bg-teal align-middle" />}
      </span>
      <span className="shrink-0 text-ivory-35">
        {run ? "…" : s.status === "failed" ? <X size={13} className="inline text-alert" /> : <Check size={13} className="inline text-teal" />}
      </span>
    </div>
  );
}

/** Watch one research run. onDone(run) is called once when it finishes. */
export default function ResearchRun({ id, onDone }) {
  const [run, setRun] = useState(null);
  const [steps, setSteps] = useState([]);
  const [visible, setVisible] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [clock, setClock] = useState(Date.now());
  const cursor = useRef(0);
  const done = useRef(false);
  const log = useRef(null);
  useEffect(() => {
    let stop = false, timer = 0, first = true;
    cursor.current = 0; done.current = false; setSteps([]); setRun(null); setVisible(0);
    const tick = async () => {
      try {
        const r = await act("research.run", { id, after: cursor.current });
        if (stop) return;
        cursor.current = r.cursor;
        setRun(r.run);
        setSteps((old) => { const m = new Map(old.map((s) => [s.seq, s])); r.steps.forEach((s) => m.set(s.seq, s)); return [...m.values()].sort((a, b) => a.seq - b.seq); });
        if (first && r.run.status !== "running") setVisible(r.steps.length);   // a finished run opens finished; Replay plays it
        first = false;
        if (r.run.status !== "running") { if (!done.current) { done.current = true; onDone?.(r.run); } return; }
      } catch { /* a missed poll: try again */ }
      timer = setTimeout(tick, 700);
    };
    tick();
    return () => { stop = true; clearTimeout(timer); };
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  // Reveal steps one at a time, at the pace they ran (quicker for cards), so a batch never lands all at once.
  useEffect(() => {
    if (visible >= steps.length) { if (playing) setPlaying(false); return undefined; }
    const s = steps[visible];
    const wait = playing ? Math.min(900, Math.max(140, (s?.ms || 300) / 3)) : s?.kind === "found" ? 160 : 220;
    const t = setTimeout(() => setVisible((v) => v + 1), wait);
    return () => clearTimeout(t);
  }, [visible, steps, playing]);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight, behavior: "smooth" }); }, [visible]);
  const working = run?.status === "running" || visible < steps.length;
  useEffect(() => {
    if (!working) return undefined;
    const t = setInterval(() => setClock(Date.now()), 200);
    return () => clearInterval(t);
  }, [working]);

  const view = useMemo(() => {
    const shown = steps.slice(0, visible);
    const calls = shown.filter((s) => s.kind === "call");
    const lanes = new Map();
    for (const s of shown.filter((x) => x.kind === "found")) {
      const k = s.lane || "result";
      const have = lanes.get(k) || [];
      const seen = new Set(have.map((x) => x.title));
      lanes.set(k, k === "shortlist" || k === "result" ? s.items : [...have, ...s.items.filter((x) => !seen.has(x.title))]);
    }
    if (lanes.has("result")) lanes.delete("people");             // the buyer check replaces the raw people found
    const stages = [];
    for (const s of shown) {
      const name = s.kind === "found" ? null : doing(s);
      if (name && stages[stages.length - 1] !== name) { if (!stages.includes(name)) stages.push(name); }
    }
    const current = shown.length ? doing(shown[shown.length - 1]) : null;
    return { shown, calls, lanes, stages, current };
  }, [steps, visible]);

  if (!run) return <div className="rounded-frame border border-hairline bg-panel p-6 text-teal">Starting…</div>;
  const p = PERSON[run.agent];
  const Icon = p?.icon || Search;
  const end = run.finished_at && !working ? new Date(run.finished_at).getTime() : clock;
  // A replay shows the run's own pace (the time its steps took), not the clock since it first ran.
  const elapsed = playing || (run.status !== "running" && working)
    ? view.shown.reduce((n, s) => n + (s.kind === "found" ? 0 : s.ms || 0), 0) / 1000
    : Math.max(0, (end - new Date(run.started_at).getTime()) / 1000);
  function replay() { setPlaying(true); setVisible(0); }
  if (!working && run.status === "failed" && !steps.length) {
    // It never got going (no brief yet, the research allowance used up...): say why plainly, no empty counters.
    return (
      <div className="flex flex-wrap items-start gap-3 rounded-frame border border-hairline bg-panel p-4 shadow-card md:p-5" role="status">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-white" style={{ background: INK_COLOUR[p?.engine] || "#23308A" }}><Icon size={19} /></span>
        <div className="min-w-0 flex-1 basis-[220px]">
          <div className="kicker">{employeeName(run.agent)}</div>
          <b className="block text-[17px]">{run.title}</b>
          <p className="mt-1 text-[15px]">{run.summary || "This didn't start."} <Chip tone="alert">Didn't start</Chip></p>
        </div>
      </div>
    );
  }
  return (
    <div className="space-y-4 rounded-frame border border-teal/40 bg-panel p-4 shadow-teal md:p-5">
      <div className="flex flex-wrap items-center gap-3">
        <span className={cx("grid h-11 w-11 place-items-center rounded-full text-white", working && "motion-safe:animate-pulse")} style={{ background: INK_COLOUR[p?.engine] || "#23308A" }}><Icon size={19} /></span>
        <div className="min-w-0 flex-1"><div className="kicker kicker-ai">{employeeName(run.agent)}{working ? " · working" : ""}</div><b className="block text-[17px]">{run.title}</b></div>
        {!working && steps.length > 0 && <button onClick={replay} className="inline-flex items-center gap-1.5 rounded-full border border-teal/60 px-3 py-1.5 text-[13px] font-semibold text-teal hover:bg-teal/10"><Play size={13} />Replay the run</button>}
        {playing && <button onClick={() => { setPlaying(false); setVisible(steps.length); }} className="inline-flex items-center gap-1.5 rounded-full border border-hairline px-3 py-1.5 text-[13px] font-semibold"><Square size={12} />Stop</button>}
      </div>

      <div className="flex flex-wrap gap-x-7 gap-y-3 border-y border-hairline py-3">
        {[...view.lanes.entries()].map(([k, items]) => <Stat key={k} label={(LANES[k] || k).toLowerCase()} value={items.length} live={working} />)}
        {!view.lanes.size && <Stat label="found so far" value={0} live={working} />}
        <Stat label="seconds" value={elapsed} fmt={(x) => x.toFixed(0)} live={working} />
      </div>

      {view.stages.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          {view.stages.map((s, i) => (
            <span key={s} className="flex items-center gap-1.5">
              <span className={cx("rounded-full border px-2.5 py-1 text-[12px] transition", s === view.current && working ? "border-teal bg-teal/15 font-semibold text-teal shadow-teal" : "border-hairline text-ivory-70")}>{s}</span>
              {i < view.stages.length - 1 && <ArrowRight size={12} className="text-ivory-35" />}
            </span>
          ))}
        </div>
      )}

      {view.lanes.size > 0 && (
        <div className={cx("grid gap-3", view.lanes.size >= 3 ? "lg:grid-cols-3" : view.lanes.size === 2 ? "md:grid-cols-2" : "")}>
          {[...view.lanes.entries()].map(([k, items]) => <Lane key={k} name={LANES[k] || k} items={items} live={working} />)}
        </div>
      )}

      <div ref={log} className="max-h-[240px] overflow-y-auto rounded-card border border-hairline bg-bg px-3 py-2">
        {view.shown.filter((s) => s.kind !== "found").map((s, i, a) => <LogLine key={s.seq} s={s} last={i === a.length - 1} />)}
        {working && <div className="text-[12px] text-teal">▍</div>}
      </div>
      {!working && run.summary && <p className="rise text-[15px] font-semibold">{run.summary} <Chip tone={run.status === "done" ? "gold" : "alert"}>{run.status === "done" ? "Done" : "Stopped"}</Chip></p>}
    </div>
  );
}
