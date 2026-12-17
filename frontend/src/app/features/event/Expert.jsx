// The Niche Expert: for the admin and the speaker only (users.niche_expert). Pick a participant; the expert knows their niche from the
// basics to the most advanced, reads their Brain and event documents, searches the web for facts and leads, and shows every source.
// Data: /api/expert (backend/app/domain/event/expert.py). It reads a participant's work; it never changes or sends anything.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { Activity, ArrowLeft, ArrowRight, BookOpen, Building2, CheckCircle2, Circle, Command, Copy, Database, Download, ExternalLink, FileText, Globe, GraduationCap, Handshake, ListChecks, Loader2, Lock, PenLine, Play, Plus, Search, Sparkles, Trash2 } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { get, post } from "@/shared/api";
import { ErrorCard, Skeleton, cx, toast } from "@/app/ui";
import { useMe } from "@/app/layout/AppShell";

export default function Expert() {
  const me = useMe();
  if (me.isLoading) return <Skeleton className="h-[300px] rounded-frame" />;
  if (!me.data?.user?.niche_expert) return <Locked />;
  return <Page />;
}

const CAN = [
  ["Knows your niche end to end", "From the basics to MBA level: how your clients make money, who decides, the numbers, the rules and where the sector is going."],
  ["Finds real leads", "Companies that fit now, why now, and who to approach, each with its source."],
  ["Drafts what you send", "Proposals, first emails, LinkedIn posts and talks, in your voice and with your fees."],
  ["Prepares the hard moments", "Pricing, objections and negotiation: the exact words to say."],
  ["Never guesses", "Every fact comes from a live search with its link. What it can't find, it says so."],
];

/** What a participant sees: the expert, with a lock on it. Nothing here calls the expert (the server refuses them too). */
function Locked() {
  return (
    <div className="rise mx-auto max-w-[920px]">
      <Link to="/event" className="mb-2 inline-flex items-center gap-1.5 text-[13.5px] text-ivory-70 hover:text-ivory"><ArrowLeft size={14} aria-hidden />1.5Cr Consultant Blueprint</Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="display flex items-center gap-2 text-[32px] leading-tight"><Sparkles size={24} className="text-gold" aria-hidden />Niche Expert</h1>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-hairline px-3 py-1 text-[13px] text-ivory-70"><Lock size={13} aria-hidden />Locked</span>
      </div>
      <p className="mt-2 max-w-[70ch] text-[15.5px] text-ivory-70">An expert in your niche who works for you: the market, your buyers, leads, proposals and pricing, all built on your Brain and your event documents.</p>
      <div className="relative mt-8 overflow-hidden rounded-frame border border-hairline bg-panel">
        <ul className="grid gap-px bg-hairline sm:grid-cols-2">
          {CAN.map(([t, d]) => (
            <li key={t} className="bg-panel p-5">
              <p className="text-[16px] font-medium">{t}</p>
              <p className="mt-1 text-[14px] text-ivory-70">{d}</p>
            </li>
          ))}
          <li className="grid place-items-center bg-panel p-5 text-center">
            <span className="grid h-12 w-12 place-items-center rounded-full border border-gold/40 text-gold"><Lock size={20} aria-hidden /></span>
            <p className="mt-3 text-[15px] font-medium">Locked during the event</p>
            <p className="mt-1 text-[13.5px] text-ivory-70">Your event team can open it for you.</p>
          </li>
        </ul>
      </div>
    </div>
  );
}

function Page() {
  const q = useQuery({ queryKey: ["expert", "participants"], queryFn: () => get("/api/expert/participants") });
  const [pick, setPick] = useState(() => sessionStorage.getItem("expert.pick") || "");
  useEffect(() => { if (pick) sessionStorage.setItem("expert.pick", pick); }, [pick]);
  if (q.isLoading) return <Skeleton className="h-[300px] rounded-frame" />;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  const ps = q.data.participants || [];
  const chosen = ps.find((p) => p.id === pick);
  return (
    <div className="rise mx-auto max-w-[1320px]">
      <Link to="/event" className="mb-3 inline-flex items-center gap-1.5 text-[13.5px] text-ivory-70 hover:text-ivory"><ArrowLeft size={14} aria-hidden />1.5Cr Consultant Blueprint</Link>
      {chosen ? <Workspace key={chosen.id} p={chosen} ps={ps} setPick={setPick} /> : <Choose ps={ps} setPick={setPick} />}
    </div>
  );
}

/** Before anything: who the expert works for. */
function Choose({ ps, setPick }) {
  const [find, setFind] = useState("");
  const f = find.trim().toLowerCase();
  const shown = f ? ps.filter((p) => `${p.name} ${p.practice} ${p.niche}`.toLowerCase().includes(f)) : ps;
  return (
    <div>
      <div className="flex items-center gap-4">
        <Orb />
        <div><h1 className="display text-[32px] leading-tight">Niche Expert</h1>
          <p className="text-[15px] text-ivory-70">An agent that becomes the expert in a participant's niche. Choose who it works for.</p></div>
      </div>
      <label className="mt-6 flex max-w-md items-center gap-2 rounded-input border border-hairline bg-panel px-3">
        <Search size={15} className="text-ivory-35" aria-hidden />
        <input value={find} onChange={(e) => setFind(e.target.value)} placeholder={`Find among ${ps.length} participants`} aria-label="Find a participant" className="h-11 w-full bg-transparent text-[15px] focus:outline-none" />
      </label>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((p) => (
          <button key={p.id} onClick={() => setPick(p.id)} className="group rounded-[14px] border border-hairline bg-panel p-4 text-left transition hover:border-gold/50">
            <span className="block text-[16px] font-medium">{p.name || "Unnamed"}</span>
            <span className="mt-0.5 block text-[13.5px] text-ivory-70">{p.niche || p.practice || "No niche yet"}</span>
            <Has p={p} />
            <span className="mt-2 flex justify-end text-[12.5px]"><span className="inline-flex items-center gap-1 text-gold opacity-0 transition group-hover:opacity-100">Deploy the expert<ArrowRight size={13} aria-hidden /></span></span>
          </button>))}
        {!shown.length && <p className="text-ivory-70">No one matches.</p>}
      </div>
    </div>
  );
}

/** What the expert has to work from for this participant: their two Brain documents and their event documents. */
function Has({ p }) {
  const row = [["Niche Recommendation", p.niche_doc], ["Credibility Code", p.cred_doc], [`${p.documents} of ${p.of || 13} event documents`, p.documents > 0]];
  return (
    <span className="mt-2 flex flex-wrap gap-1.5 text-[12px]">
      {row.map(([t, on]) => (
        <span key={t} className={cx("inline-flex items-center gap-1 rounded-full border px-2 py-0.5", on ? "border-teal/40 text-ivory" : "border-hairline text-ivory-35")}>
          {on ? <CheckCircle2 size={11} className="text-teal" aria-hidden /> : <Circle size={11} aria-hidden />}{t}</span>))}
    </span>
  );
}

export function Orb({ working, size = 52 }) {
  return (
    <span className="relative grid shrink-0 place-items-center rounded-full" style={{ width: size, height: size }} aria-hidden>
      <span className={cx("absolute inset-0 rounded-full", working ? "bg-teal/15" : "bg-gold/10")} />
      {working && <span className="absolute inset-0 animate-ping rounded-full border border-teal/50" />}
      <span className={cx("absolute inset-[5px] rounded-full border", working ? "animate-spin border-teal/60 border-t-transparent [animation-duration:2.4s]" : "border-gold/40")} />
      <Sparkles size={size * 0.38} className={working ? "text-teal" : "text-gold"} />
    </span>
  );
}

const TASKS = [
  { icon: Building2, title: "Find leads", line: "Real companies that fit now, who to approach, and why.",
    text: "Find five real companies in this niche that fit now. For each: what they do, size, why now, the role to approach, and the source." },
  { icon: FileText, title: "Draft a proposal", line: "From their documents, with their options and fees.",
    text: "Draft a one-page proposal for my dream client from my documents: the problem, the approach, my three options with fees, and the next step." },
  { icon: Handshake, title: "Prepare a meeting", line: "What the buyer will ask, and the exact words to answer.",
    text: "Prepare me for a first meeting with the managing director of a company in this niche: what they will ask, what worries them, and exactly what to say." },
  { icon: GraduationCap, title: "Map the market", line: "From the basics to MBA level, every figure sourced.",
    text: "Explain this niche to me from the basics to MBA level: how these businesses make money, who decides, the key numbers, and where it is going." },
];
const KIND = { read: BookOpen, plan: ListChecks, search: Globe, db: Database, write: PenLine, done: CheckCircle2, think: Sparkles };
const PHASES = ["Understand", "Plan", "Research", "Analyse", "Deliver"];

/** Which phase the work is in, from its steps: 0 Understand … 4 Deliver, 5 done. */
function phaseOf(steps, live) {
  const kinds = steps.map((s) => s.kind);
  if (kinds.includes("done") || !live) return 5;
  if (kinds.includes("write")) return 4;
  const last = steps[steps.length - 1];
  if (last?.kind === "plan" && last.state === "doing") return 1;
  const researching = steps.some((s) => (s.kind === "search" || s.kind === "db") && s.state === "doing");
  if (researching) return 2;
  if (kinds.some((k) => k === "search" || k === "db")) return 3;
  return kinds.includes("plan") ? 2 : 0;
}

const mmss = (sec) => `${Math.floor(Math.max(0, sec) / 60)}:${String(Math.floor(Math.max(0, sec) % 60)).padStart(2, "0")}`;
const hostOf = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return ""; } };

function useClock(startIso, serverNowIso, running) {
  const offset = useMemo(() => (serverNowIso ? Date.parse(serverNowIso) - Date.now() : 0), [serverNowIso]);
  const [, tick] = useState(0);
  useEffect(() => { if (!running) return undefined; const t = setInterval(() => tick((x) => x + 1), 1000); return () => clearInterval(t); }, [running]);
  return startIso ? (Date.now() + offset - Date.parse(startIso)) / 1000 : 0;
}

function Workspace({ p, ps, setPick }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["expert", "chat", p.id], queryFn: () => get(`/api/expert/chat/${p.id}`) });
  const key = `expert.run.${p.id}`;
  const [runId, setRunId] = useState(() => sessionStorage.getItem(key) || "");
  const [run, setRun] = useState(null);
  const [text, setText] = useState("");
  const [view, setView] = useState(null);           // null: the running task, or the latest one; else a task's index
  const box = useRef(null);
  const busy = !!runId;
  useEffect(() => { runId ? sessionStorage.setItem(key, runId) : sessionStorage.removeItem(key); }, [runId, key]);
  useEffect(() => {
    if (!runId) return undefined;
    let stop = false;
    const tick = async () => {
      try {
        const r = await get(`/api/expert/run/${runId}`);
        if (stop) return;
        setRun(r);
        if (r.status !== "running") {
          if (r.status === "failed") toast(r.error || "The expert couldn't finish that task. Please run it again.", "error");
          await qc.invalidateQueries({ queryKey: ["expert", "chat", p.id] });
          setRunId(""); setRun(null); setView(null);
          return;
        }
      } catch {
        if (!stop) { setRunId(""); setRun(null); }
        return;
      }
      if (!stop) setTimeout(tick, 700);
    };
    tick();
    return () => { stop = true; };
  }, [runId]); // eslint-disable-line
  async function send(t = text) {
    if (!t.trim() || busy) return;
    setText("");
    try {
      const r = await post("/api/expert/ask", { ws_id: p.id, message: t });
      setRun({ status: "running", message: t, steps: [], text: "", plan: [], started: new Date().toISOString(), now: new Date().toISOString() });
      setRunId(r.run_id); setView(null);
    } catch (e) {
      toast(e.message, "error"); setText(t);
    }
  }
  async function clear() {
    await post(`/api/expert/clear/${p.id}`);
    setView(null);
    qc.invalidateQueries({ queryKey: ["expert", "chat", p.id] });
  }
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  const who = q.data?.who || {};
  const msgs = q.data?.messages || [];
  const tasks = [];
  for (let i = 0; i < msgs.length; i++) {
    if (msgs[i].role === "user" && msgs[i + 1]?.role === "assistant") tasks.push({ ask: msgs[i].content, done: msgs[i + 1] });
  }
  const shown = view === null ? (busy && run ? "live" : tasks.length - 1) : view;
  const docs = who.documents ?? p.documents;
  return (
    <div>
      {/* the agent */}
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-frame border border-hairline bg-panel p-4 md:p-5">
        <div className="flex min-w-0 items-center gap-4">
          <Orb working={busy} />
          <div className="min-w-0">
            <p className="flex items-center gap-2 text-[13px]"><span className={cx("h-2 w-2 rounded-full", busy ? "animate-pulse bg-teal" : "bg-gold")} aria-hidden />
              <span className={busy ? "text-teal" : "text-gold"}>Niche Expert · {busy ? "working" : "standing by"}</span></p>
            <p className="display truncate text-[24px] leading-tight">{who.niche || p.niche || "Their niche"}</p>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 text-[13.5px] text-ivory-70">
              <span>Agent for</span>
              <select value={p.id} onChange={(e) => setPick(e.target.value)} disabled={busy} aria-label="Who the expert works for"
                className="rounded-[8px] border border-hairline bg-bg px-2 py-1 text-[13.5px] text-ivory disabled:opacity-60">
                {ps.map((x) => <option key={x.id} value={x.id}>{x.name || "Unnamed"}</option>)}
              </select>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5 text-[12.5px] text-ivory-70">
          {[["Niche Recommendation", BookOpen, who.niche_doc ?? p.niche_doc], ["Credibility Code", BookOpen, who.cred_doc ?? p.cred_doc],
            [`${docs} of ${p.of || 13} event documents`, FileText, docs > 0], ["Web search", Globe, true], ["Company database", Database, true]].map(([t, I, on]) => (
            <span key={t} className={cx("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1", on ? "border-teal/40 text-ivory" : "border-hairline text-ivory-35")}>
              <I size={12} className={on ? "text-teal" : ""} aria-hidden />{t}</span>))}
        </div>
      </header>

      <div className="mt-5 grid gap-5 lg:grid-cols-[250px_1fr]">
        {/* the task list */}
        <aside className="self-start rounded-frame border border-hairline bg-panel p-3 lg:sticky lg:top-20">
          <button onClick={() => { setView(null); box.current?.focus(); }} disabled={busy}
            className="flex h-10 w-full items-center justify-center gap-2 rounded-[10px] bg-gold text-[14px] font-semibold text-ink disabled:opacity-40"><Plus size={16} aria-hidden />New task</button>
          <p className="mb-1 mt-4 px-2 text-[12px] uppercase tracking-wide text-ivory-35">Tasks</p>
          <ul className="space-y-1">
            {busy && run && <TaskRow on={shown === "live"} onClick={() => setView(null)} title={run.message} live run={run} />}
            {tasks.map((t, i) => i).reverse().map((i) => (
              <TaskRow key={i} on={shown === i} onClick={() => setView(i)} title={tasks[i].ask} done={tasks[i].done} />))}
            {!tasks.length && !busy && <li className="px-2 py-2 text-[13px] text-ivory-35">No tasks yet.</li>}
          </ul>
          {tasks.length > 0 && !busy && <button onClick={clear} className="mt-3 inline-flex items-center gap-1.5 px-2 text-[12.5px] text-ivory-35 hover:text-ivory"><Trash2 size={13} aria-hidden />Clear tasks</button>}
        </aside>

        <main className="min-w-0 space-y-5">
          {/* the command bar */}
          <form className="rounded-frame border border-hairline bg-panel p-3" onSubmit={(e) => { e.preventDefault(); send(); }}>
            <div className="flex gap-2">
              <span className="mt-3 pl-1 text-gold" aria-hidden><Command size={17} /></span>
              <textarea ref={box} value={text} onChange={(e) => setText(e.target.value)} rows={1} disabled={busy}
                placeholder={busy ? "The expert is on a task. You can give it the next one when it's done." : "Give the expert a task…"} aria-label="Give the expert a task"
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
                className="min-h-[44px] flex-1 resize-none bg-transparent px-1 py-2.5 text-[15.5px] placeholder:text-ivory-35 focus:outline-none disabled:opacity-60" />
              <button disabled={busy || !text.trim()} className="inline-flex h-11 shrink-0 items-center gap-2 rounded-[10px] bg-gold px-4 text-[14.5px] font-semibold text-ink disabled:opacity-40"><Play size={15} aria-hidden />Run</button>
            </div>
            {!busy && (
              <div className="mt-2 flex flex-wrap gap-1.5 pl-8">
                {TASKS.map((t) => <button key={t.title} type="button" onClick={() => send(t.text)} className="inline-flex items-center gap-1.5 rounded-full border border-hairline px-3 py-1.5 text-[13px] text-ivory-70 hover:border-gold/50 hover:text-ivory"><t.icon size={13} className="text-gold" aria-hidden />{t.title}</button>)}
              </div>)}
          </form>

          {q.isLoading ? <Skeleton className="h-64 rounded-frame" /> : shown === "live" && run ? <RunView ask={run.message} live={run} />
            : typeof shown === "number" && shown >= 0 && tasks[shown] ? <RunView ask={tasks[shown].ask} done={tasks[shown].done} />
              : <Board name={(who.name || p.name || "").split(" ")[0]} send={send} />}
        </main>
      </div>
    </div>
  );
}

function TaskRow({ on, onClick, title, live, run, done }) {
  const secs = useClock(run?.started, run?.now, !!live);
  return (
    <li>
      <button onClick={onClick} aria-current={on ? "true" : undefined}
        className={cx("flex w-full items-start gap-2 rounded-[10px] px-2 py-2 text-left transition", on ? "bg-gold/[0.1]" : "hover:bg-panel-raised")}>
        <span className="mt-0.5 shrink-0">{live ? <Loader2 size={14} className="animate-spin text-teal" aria-hidden /> : <CheckCircle2 size={14} className="text-gold" aria-hidden />}</span>
        <span className="min-w-0">
          <span className="line-clamp-2 block text-[13.5px] leading-snug">{title}</span>
          <span className="mt-0.5 block text-[12px] text-ivory-35">{live ? `Working · ${mmss(secs)}` : done?.at ? `Done · ${new Date(done.at).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })}` : "Done"}</span>
        </span>
      </button>
    </li>
  );
}

/** Nothing run yet: the kinds of task it takes. */
function Board({ name, send }) {
  return (
    <div className="rounded-frame border border-dashed border-hairline p-6">
      <p className="display text-[22px]">What should the expert work on{name ? ` for ${name}` : ""}?</p>
      <p className="mt-1 max-w-[70ch] text-[14.5px] text-ivory-70">It plans the work, reads their Brain and documents, searches the company database and the web, weighs what it finds, and delivers a document. You watch every step.</p>
      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {TASKS.map((t) => (
          <button key={t.title} onClick={() => send(t.text)} className="group rounded-[14px] border border-hairline bg-panel p-4 text-left transition hover:border-gold/50">
            <span className="flex items-center gap-2 text-[15px] font-medium"><t.icon size={17} className="text-gold" aria-hidden />{t.title}</span>
            <span className="mt-1 block text-[13.5px] text-ivory-70">{t.line}</span>
            <span className="mt-2 inline-flex items-center gap-1 text-[13px] text-gold opacity-80 group-hover:opacity-100">Deploy<ArrowRight size={14} aria-hidden /></span>
          </button>))}
      </div>
    </div>
  );
}

/** One task, as a run: its plan, the phases, live counters, the activity log, what it found, and the deliverable. */
function RunView({ ask, live, done }) {
  const steps = live ? live.steps || [] : done?.steps || [];
  const plan = (live ? live.plan : done?.plan) || [];
  const phase = phaseOf(steps, !!live);
  const started = live ? live.started : done?.started;
  const secs = useClock(started, live?.now, !!live);
  const took = !live && done ? (done.took ?? null) : null;
  const answer = live ? live.text : done?.content;
  const searches = steps.filter((s) => s.kind === "search");
  const companies = steps.filter((s) => s.kind === "db").flatMap((s) => s.items || []);
  const pages = [...new Map(searches.flatMap((s) => s.items || []).filter((x) => x.url).map((x) => [x.url, x])).values()];
  const thinking = live && !steps.some((s) => s.state === "doing") && phase < 4;
  const log = thinking ? [...steps, { kind: "think", label: steps.length > 2 ? "Weighing what it found" : "Getting started", state: "doing" }] : steps;
  // the plan ticks off as the phases go by
  const planDone = phase >= 5 ? plan.length : phase >= 4 ? plan.length - 1 : phase >= 2 ? Math.min(plan.length - 2, 1 + Math.floor((searches.length + companies.length / 5) / 3)) : 0;
  return (
    <section className="space-y-5">
      <div className="rounded-frame border border-hairline bg-panel p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0"><p className="text-[12.5px] uppercase tracking-wide text-ivory-35">Task</p>
            <p className="display mt-0.5 text-[21px] leading-snug">{ask}</p></div>
          <span className={cx("inline-flex shrink-0 items-center gap-2 rounded-full px-3 py-1.5 text-[13px]", live ? "bg-teal/10 text-teal" : "bg-gold/10 text-gold")}>
            {live ? <Loader2 size={13} className="animate-spin" aria-hidden /> : <CheckCircle2 size={13} aria-hidden />}
            {live ? `${PHASES[Math.min(phase, 4)]} · ${mmss(secs)}` : `Delivered${took != null ? ` in ${mmss(took)}` : ""}`}</span>
        </div>
        {/* phases */}
        <ol className="mt-5 grid grid-cols-5 gap-2" aria-label="Progress">
          {PHASES.map((ph, i) => (
            <li key={ph}>
              <div className={cx("h-1.5 rounded-full", i < phase ? "bg-gold" : i === phase ? "animate-pulse bg-teal" : "bg-hairline")} />
              <p className={cx("mt-1.5 truncate text-[10.5px] sm:text-[12.5px]", i < phase ? "text-ivory-70" : i === phase ? "font-medium text-teal" : "text-ivory-35")}>{ph}</p>
            </li>))}
        </ol>
        {/* counters */}
        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[["Web searches", searches.length], ["Pages found", pages.length], ["Companies scanned", companies.length], [live ? "Elapsed" : "Time taken", live ? mmss(secs) : took != null ? mmss(took) : "–"]].map(([lab, v]) => (
            <div key={lab} className="rounded-[12px] border border-hairline bg-bg px-3 py-2.5">
              <div className={cx("numeral text-[24px] leading-none", live && "text-teal")}>{v}</div>
              <div className="mt-1 text-[12px] text-ivory-70">{lab}</div>
            </div>))}
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_1fr]">
        {/* plan + activity */}
        <div className="space-y-5">
          {plan.length > 0 && (
            <div className="rounded-frame border border-hairline bg-panel p-5">
              <p className="mb-3 flex items-center gap-2 text-[14px] font-medium"><ListChecks size={16} className="text-gold" aria-hidden />The plan</p>
              <ol className="space-y-2">
                {plan.map((x, i) => {
                  const ok = i < planDone, now = live && i === planDone;
                  return (
                    <li key={i} className="flex items-start gap-2.5 text-[14px]">
                      <span className="mt-0.5 shrink-0">{ok ? <CheckCircle2 size={15} className="text-gold" aria-hidden /> : now ? <Loader2 size={15} className="animate-spin text-teal" aria-hidden /> : <Circle size={15} className="text-ivory-35" aria-hidden />}</span>
                      <span className={ok ? "text-ivory-70" : now ? "text-ivory" : "text-ivory-35"}>{x}</span>
                    </li>);
                })}
              </ol>
            </div>)}
          <div className="rounded-frame border border-hairline bg-panel p-5">
            <p className="mb-3 flex items-center gap-2 text-[14px] font-medium"><Activity size={16} className="text-gold" aria-hidden />Activity</p>
            <ol className="space-y-2.5">
              {log.map((s, i) => {
                const Icon = KIND[s.kind] || Search;
                const doing = live && s.state === "doing";
                const at = s.at && started ? mmss((Date.parse(s.at) - Date.parse(started)) / 1000) : "";
                return (
                  <li key={i} className="grid grid-cols-[38px_18px_1fr] items-start gap-2">
                    <span className="numeral pt-0.5 text-[12px] text-ivory-35">{at}</span>
                    <span className={cx("mt-0.5 grid h-[18px] w-[18px] place-items-center rounded-full", doing ? "text-teal" : "text-ivory-70")} aria-hidden>
                      {doing ? <Loader2 size={13} className="animate-spin" /> : <Icon size={13} />}</span>
                    <span className="min-w-0">
                      <span className={cx("block text-[14px]", doing ? "text-teal" : "text-ivory")}>{s.label}{doing ? "…" : ""}</span>
                      {s.detail && <span className="block truncate text-[12.5px] text-ivory-70">{s.kind === "search" ? `“${s.detail}”` : s.detail}</span>}
                    </span>
                  </li>);
              })}
            </ol>
          </div>
        </div>
        {/* what it found */}
        <div className="space-y-5">
          <div className="rounded-frame border border-hairline bg-panel p-5">
            <p className="mb-3 flex items-center gap-2 text-[14px] font-medium"><Building2 size={16} className="text-gold" aria-hidden />Companies scanned <span className="numeral text-ivory-35">{companies.length || ""}</span></p>
            {companies.length ? (
              <div className="grid gap-2 sm:grid-cols-2">
                {companies.slice(0, 12).map((c, i) => (
                  <a key={i} href={safe(c.url) ? c.url : undefined} target="_blank" rel="noopener noreferrer nofollow" className="flex items-center gap-2.5 rounded-[10px] border border-hairline bg-bg p-2.5 hover:border-gold/40">
                    <Fav url={c.url} image={c.image} name={c.title} />
                    <span className="min-w-0"><span className="block truncate text-[13.5px]">{c.title}</span><span className="block truncate text-[11.5px] text-ivory-35">{c.sub || hostOf(c.url)}</span></span>
                  </a>))}
              </div>) : <p className="text-[13px] text-ivory-35">{live && phase < 3 ? "Companies appear here as the expert finds them." : "No company-database lookup for this task."}</p>}
          </div>
          <div className="rounded-frame border border-hairline bg-panel p-5">
            <p className="mb-3 flex items-center gap-2 text-[14px] font-medium"><Globe size={16} className="text-gold" aria-hidden />Sources read <span className="numeral text-ivory-35">{pages.length || ""}</span></p>
            {pages.length ? (
              <ul className="max-h-[260px] space-y-1.5 overflow-y-auto pr-1">
                {pages.slice(0, 40).map((x, i) => (
                  <li key={i}><a href={x.url} target="_blank" rel="noopener noreferrer nofollow" className="flex items-center gap-2 text-[13px] text-ivory-70 hover:text-ivory">
                    <Fav url={x.url} image={x.image} name={x.title} small /><span className="truncate">{x.title}</span><span className="shrink-0 text-[11.5px] text-ivory-35">{hostOf(x.url)}</span></a></li>))}
              </ul>) : <p className="text-[13px] text-ivory-35">{live ? "Pages appear here as the expert reads them." : "No web search for this task."}</p>}
          </div>
        </div>
      </div>

      {/* the deliverable */}
      <Deliverable text={answer} live={live} sources={done?.sources} phase={phase} />
    </section>
  );
}

function Fav({ url, image, name, small }) {
  const [broken, setBroken] = useState(false);
  const sz = small ? "h-4 w-4" : "h-7 w-7";
  return image && !broken
    ? <img src={image} alt="" className={cx(sz, "shrink-0 rounded bg-white object-contain p-px")} referrerPolicy="no-referrer" onError={() => setBroken(true)} />
    : <span className={cx(sz, "grid shrink-0 place-items-center rounded bg-gold/15 text-[10px] font-semibold text-gold")}>{(name || hostOf(url) || "?").slice(0, 1).toUpperCase()}</span>;
}

function Deliverable({ text, live, sources, phase }) {
  const writing = live && phase >= 4;
  function copy() { navigator.clipboard?.writeText(text || "").then(() => toast("Copied")); }
  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text || ""], { type: "text/markdown" }));
    a.download = `niche-expert-${new Date().toISOString().slice(0, 10)}.md`;
    a.click(); URL.revokeObjectURL(a.href);
  }
  return (
    <div className={cx("overflow-hidden rounded-frame border bg-panel", writing ? "border-teal/40" : "border-gold/30")}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline px-5 py-3">
        <p className="flex items-center gap-2 text-[14px] font-medium"><FileText size={16} className="text-gold" aria-hidden />Deliverable
          {writing && <span className="inline-flex items-center gap-1.5 text-[12.5px] text-teal"><PenLine size={12} aria-hidden />writing…</span>}</p>
        {!live && text && <div className="flex gap-1.5">
          <button onClick={copy} className="inline-flex h-9 items-center gap-1.5 rounded-[9px] border border-hairline px-3 text-[13px] text-ivory-70 hover:text-ivory"><Copy size={14} aria-hidden />Copy</button>
          <button onClick={download} className="inline-flex h-9 items-center gap-1.5 rounded-[9px] border border-hairline px-3 text-[13px] text-ivory-70 hover:text-ivory"><Download size={14} aria-hidden />Download</button>
        </div>}
      </div>
      <div className="px-5 py-5 text-[15px] leading-relaxed md:px-8">
        {text ? <><Md text={text} />{writing && <span className="ml-0.5 inline-block h-4 w-[2px] animate-pulse bg-teal align-middle" aria-hidden />}</>
          : <p className="text-[14px] text-ivory-35">{live ? "The deliverable is written once the research is done." : "Nothing was written."}</p>}
        {!live && sources?.length > 0 && (
          <details className="mt-5 border-t border-hairline pt-3 text-[13px] text-ivory-70">
            <summary className="cursor-pointer text-ivory-35">{sources.length} source{sources.length === 1 ? "" : "s"}</summary>
            <ul className="mt-2 space-y-1">{sources.map((u) => <li key={u}><Ext href={u}>{u}</Ext></li>)}</ul>
          </details>)}
      </div>
    </div>
  );
}

const safe = (u) => /^https?:\/\//i.test(u || "");
const Ext = ({ href, children }) => safe(href)
  ? <a href={href} target="_blank" rel="noopener noreferrer nofollow" className="break-words text-gold underline decoration-gold/40 underline-offset-2 hover:decoration-gold">{children}<ExternalLink size={11} className="ml-0.5 inline" aria-hidden /></a>
  : <span>{children}</span>;

/** A small, safe markdown: headings, lists, tables, **bold**, *italic* and [links](https://…). Never raw HTML. */
function inline(s, key = "") {
  const out = [];
  const re = /\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|\*\*([^*]+)\*\*|\*([^*]+)\*|(https?:\/\/[^\s)]+)/g;
  let last = 0, m, i = 0;
  while ((m = re.exec(s))) {
    if (m.index > last) out.push(s.slice(last, m.index));
    if (m[1]) out.push(<Ext key={key + i++} href={m[2]}>{m[1]}</Ext>);
    else if (m[3]) out.push(<strong key={key + i++} className="font-semibold">{m[3]}</strong>);
    else if (m[4]) out.push(<em key={key + i++}>{m[4]}</em>);
    else out.push(<Ext key={key + i++} href={m[5]}>{m[5]}</Ext>);
    last = re.lastIndex;
  }
  if (last < s.length) out.push(s.slice(last));
  return out;
}

function Md({ text }) {
  const lines = String(text || "").split("\n");
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    const h = l.match(/^(#{1,4})\s+(.*)/);
    if (h) { blocks.push(<p key={i} className={cx("font-semibold", h[1].length <= 2 ? "display mt-2 text-[19px]" : "mt-1 text-[16px]")}>{inline(h[2], `h${i}`)}</p>); i++; continue; }
    if (/^\s*\|/.test(l)) {
      const rows = [];
      while (i < lines.length && /^\s*\|/.test(lines[i])) { if (!/^\s*\|?\s*:?-{2,}/.test(lines[i])) rows.push(lines[i].trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim())); i++; }
      blocks.push(
        <div key={`t${i}`} className="overflow-x-auto"><table className="w-full border-collapse text-[14px]">
          <tbody>{rows.map((r, ri) => <tr key={ri} className={ri === 0 ? "font-semibold" : "border-t border-hairline"}>{r.map((c, ci) => <td key={ci} className="px-2 py-1.5 align-top">{inline(c, `t${ri}${ci}`)}</td>)}</tr>)}</tbody>
        </table></div>);
      continue;
    }
    if (/^\s*([-*•]|\d+[.)])\s+/.test(l)) {
      const ordered = /^\s*\d/.test(l);
      const items = [];
      while (i < lines.length && /^\s*([-*•]|\d+[.)])\s+/.test(lines[i])) { items.push(lines[i].replace(/^\s*([-*•]|\d+[.)])\s+/, "")); i++; }
      const L = ordered ? "ol" : "ul";
      blocks.push(<L key={`l${i}`} className={cx("space-y-1 pl-5", ordered ? "list-decimal" : "list-disc")}>{items.map((x, xi) => <li key={xi}>{inline(x, `l${i}${xi}`)}</li>)}</L>);
      continue;
    }
    const para = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|\s*\||\s*([-*•]|\d+[.)])\s+)/.test(lines[i])) { para.push(lines[i]); i++; }
    blocks.push(<p key={`p${i}`}>{inline(para.join(" "), `p${i}`)}</p>);
  }
  return <div className="space-y-3">{blocks}</div>;
}
