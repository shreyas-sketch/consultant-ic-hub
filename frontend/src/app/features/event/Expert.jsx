// The Niche Expert: for the admin and the speaker only (users.niche_expert). Pick a participant; the expert knows their niche from the
// basics to the most advanced, reads their Brain and event documents, searches the web for facts and leads, and shows every source.
// Data: /api/expert (backend/app/domain/event/expert.py). It reads a participant's work; it never changes or sends anything.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { ArrowLeft, ArrowRight, BookOpen, Building2, CheckCircle2, ChevronRight, Database, ExternalLink, FileText, Globe, GraduationCap, Handshake, Loader2, Lock, PenLine, Play, Search, Sparkles, Trash2 } from "lucide-react";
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
      <Link to="/event" className="mb-2 inline-flex items-center gap-1.5 text-[13.5px] text-ivory-70 hover:text-ivory"><ArrowLeft size={14} aria-hidden />My event work</Link>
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
    <div className="rise mx-auto max-w-[1180px]">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <Link to="/event" className="mb-2 inline-flex items-center gap-1.5 text-[13.5px] text-ivory-70 hover:text-ivory"><ArrowLeft size={14} aria-hidden />My event work</Link>
          <h1 className="display flex items-center gap-2 text-[32px] leading-tight"><Sparkles size={24} className="text-gold" aria-hidden />Niche Expert</h1>
          <p className="mt-1 max-w-[70ch] text-[15px] text-ivory-70">Pick a participant. The expert takes on their niche, reads their Brain and their event documents, and searches the web for every fact, with the source shown. It never sends anything.</p>
        </div>
      </div>
      <div className="grid gap-6 lg:grid-cols-[300px_1fr]">
        <People ps={ps} pick={pick} setPick={setPick} />
        {chosen ? <Conversation key={chosen.id} p={chosen} /> : (
          <div className="grid min-h-[360px] place-items-center rounded-frame border border-dashed border-hairline p-8 text-center text-ivory-70">
            <p>Pick a participant on the left. The expert becomes the expert in their niche.</p>
          </div>
        )}
      </div>
    </div>
  );
}

function People({ ps, pick, setPick }) {
  const [find, setFind] = useState("");
  const shown = useMemo(() => {
    const f = find.trim().toLowerCase();
    return f ? ps.filter((p) => `${p.name} ${p.practice} ${p.niche}`.toLowerCase().includes(f)) : ps;
  }, [ps, find]);
  return (
    <aside className="self-start rounded-frame border border-hairline bg-panel p-3 lg:sticky lg:top-20">
      <label className="flex items-center gap-2 rounded-input border border-hairline bg-bg px-3">
        <Search size={15} className="text-ivory-35" aria-hidden />
        <input value={find} onChange={(e) => setFind(e.target.value)} placeholder={`Find among ${ps.length} participants`} aria-label="Find a participant"
          className="h-11 w-full bg-transparent text-[15px] focus:outline-none" />
      </label>
      <ul className="mt-2 max-h-[62vh] space-y-1 overflow-y-auto pr-1">
        {shown.map((p) => (
          <li key={p.id}>
            <button onClick={() => setPick(p.id)} aria-pressed={pick === p.id}
              className={cx("w-full rounded-[12px] px-3 py-2.5 text-left transition", pick === p.id ? "bg-gold/15 ring-1 ring-gold/50" : "hover:bg-panel-raised")}>
              <span className="block text-[15px] font-medium">{p.name || "Unnamed"}</span>
              <span className="block truncate text-[13px] text-ivory-70">{p.niche || p.practice || "No niche yet"}</span>
              <span className="mt-0.5 block text-[12px] text-ivory-35">{p.documents} document{p.documents === 1 ? "" : "s"} · {p.brain ? "Brain uploaded" : "No Brain yet"}</span>
            </button>
          </li>
        ))}
        {!shown.length && <li className="px-3 py-6 text-center text-[14px] text-ivory-35">No one matches.</li>}
      </ul>
    </aside>
  );
}

const TASKS = [
  { icon: Building2, title: "Find leads", line: "Real companies that fit now, who to approach, and why.",
    text: "Find five real companies in this niche that fit now. For each: what they do, size, why now, the role to approach, and the source." },
  { icon: FileText, title: "Draft a proposal", line: "From their documents, with their options and fees.",
    text: "Draft a one-page proposal for my dream client from my documents: the problem, the approach, my three options with fees, and the next step." },
  { icon: Handshake, title: "Prepare a meeting", line: "What the buyer will ask, and the exact words to answer.",
    text: "Prepare me for a first meeting with the managing director of a company in this niche: what they will ask, what worries them, and exactly what to say." },
  { icon: GraduationCap, title: "Explain the market", line: "From the basics to MBA level, every figure sourced.",
    text: "Explain this niche to me from the basics to MBA level: how these businesses make money, who decides, the key numbers, and where it is going." },
];
const KIND = { read: BookOpen, search: Globe, db: Database, write: PenLine, done: CheckCircle2, think: Sparkles };

function Conversation({ p }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["expert", "chat", p.id], queryFn: () => get(`/api/expert/chat/${p.id}`) });
  const key = `expert.run.${p.id}`;
  const [runId, setRunId] = useState(() => sessionStorage.getItem(key) || "");
  const [run, setRun] = useState(null);
  const [text, setText] = useState("");
  const end = useRef(null);
  const msgs = q.data?.messages || [];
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
          if (r.status === "failed") toast(r.error || "The expert couldn't finish that task. Please try again.", "error");
          await qc.invalidateQueries({ queryKey: ["expert", "chat", p.id] });
          setRunId(""); setRun(null);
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
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [msgs.length, run?.steps?.length, !!run?.text]);
  async function send(t = text) {
    if (!t.trim() || busy) return;
    setText("");
    try {
      const r = await post("/api/expert/ask", { ws_id: p.id, message: t });
      setRun({ status: "running", message: t, steps: [], text: "" });
      setRunId(r.run_id);
    } catch (e) {
      toast(e.message, "error"); setText(t);
    }
  }
  async function clear() {
    await post(`/api/expert/clear/${p.id}`);
    qc.invalidateQueries({ queryKey: ["expert", "chat", p.id] });
  }
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  const who = q.data?.who || {};
  const docs = who.documents ?? p.documents;
  const tasks = [];
  for (let i = 0; i < msgs.length; i++) {
    if (msgs[i].role === "user") tasks.push({ ask: msgs[i].content, done: msgs[i + 1]?.role === "assistant" ? msgs[i + 1] : null });
  }
  return (
    <section className="flex min-h-[560px] flex-col rounded-frame border border-hairline bg-panel">
      <header className="border-b border-hairline p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            <span className={cx("relative grid h-11 w-11 shrink-0 place-items-center rounded-full border", busy ? "border-teal/60 text-teal" : "border-gold/50 text-gold")}>
              <Sparkles size={19} aria-hidden />
              {busy && <span className="absolute inset-0 animate-ping rounded-full border border-teal/40" aria-hidden />}
            </span>
            <div className="min-w-0">
              <p className="flex items-center gap-2 text-[13px]">
                <span className={cx("h-2 w-2 rounded-full", busy ? "animate-pulse bg-teal" : "bg-gold")} aria-hidden />
                <span className={busy ? "text-teal" : "text-gold"}>{busy ? "Working on your task" : "Ready for a task"}</span>
              </p>
              <p className="display text-[22px] leading-tight">{who.niche || p.niche || "Their niche"}</p>
              <p className="mt-1 text-[13.5px] text-ivory-70">Working for {who.name || p.name}{who.practice ? `, ${who.practice}` : ""}</p>
            </div>
          </div>
          {tasks.length > 0 && !busy && <button onClick={clear} className="inline-flex h-10 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] text-ivory-70 hover:bg-panel-raised"><Trash2 size={15} aria-hidden />Start again</button>}
        </div>
        <div className="mt-3 flex flex-wrap gap-1.5 text-[12.5px] text-ivory-70">
          {[["Their profile", BookOpen], [who.brain ? "Their Brain" : "No Brain yet", BookOpen], [`${docs} document${docs === 1 ? "" : "s"}`, FileText], ["Live web search", Globe], ["Company database", Database]].map(([t, I]) => (
            <span key={t} className="inline-flex items-center gap-1.5 rounded-full border border-hairline px-2.5 py-1"><I size={12} aria-hidden />{t}</span>))}
        </div>
      </header>
      <div className="flex-1 space-y-8 overflow-y-auto p-5" aria-live="polite">
        {q.isLoading ? <Skeleton className="h-24" /> : !tasks.length && !busy ? (
          <div>
            <p className="display text-[20px]">Give the expert a task</p>
            <p className="mt-1 text-[14.5px] text-ivory-70">It plans the work, reads their Brain and documents, searches the company database and the web, and shows every step and source.</p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {TASKS.map((t) => (
                <button key={t.title} onClick={() => send(t.text)} className="group rounded-[14px] border border-hairline bg-bg p-4 text-left transition hover:border-gold/50">
                  <span className="flex items-center gap-2 text-[15px] font-medium"><t.icon size={17} className="text-gold" aria-hidden />{t.title}</span>
                  <span className="mt-1 block text-[13.5px] text-ivory-70">{t.line}</span>
                  <span className="mt-2 inline-flex items-center gap-1 text-[13px] text-gold opacity-80 group-hover:opacity-100">Run this task<ArrowRight size={14} aria-hidden /></span>
                </button>))}
            </div>
          </div>
        ) : null}
        {tasks.map((t, i) => <Task key={i} ask={t.ask} done={t.done} />)}
        {busy && run && <Task ask={run.message} live={run} />}
        <div ref={end} />
      </div>
      <form className="flex gap-2 border-t border-hairline p-4" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} disabled={busy}
          placeholder={busy ? "The expert is working on your task…" : "Give the expert a task: find leads, draft a proposal, prepare a meeting…"} aria-label="Give the expert a task"
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
          className="min-h-[52px] flex-1 resize-y rounded-input border border-hairline bg-bg px-3.5 py-3 text-[15px] focus:border-gold focus:outline-none disabled:opacity-60" />
        <button disabled={busy || !text.trim()} className="inline-flex h-[52px] shrink-0 items-center gap-2 self-end rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink disabled:opacity-40">
          <Play size={16} aria-hidden />Run</button>
      </form>
    </section>
  );
}

/** One task: what was asked, the work trail (live, or folded once done), then the answer. */
function Task({ ask, done, live }) {
  const steps = live ? live.steps || [] : done?.steps || [];
  const [open, setOpen] = useState(false);
  const answer = live ? live.text : done?.content;
  const searches = steps.filter((s) => s.kind === "search").length;
  return (
    <article className="space-y-3">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full bg-panel-raised text-[12px] text-ivory-70" aria-hidden><Play size={12} /></span>
        <div className="min-w-0"><p className="text-[12.5px] text-ivory-35">Task</p><p className="text-[15.5px] font-medium">{ask}</p></div>
      </div>
      {steps.length > 0 && (live ? <Trail steps={steps} live /> : (
        <div className="ml-10">
          <button onClick={() => setOpen(!open)} className="inline-flex items-center gap-1.5 text-[13px] text-ivory-70 hover:text-ivory" aria-expanded={open}>
            <ChevronRight size={14} className={cx("transition-transform", open && "rotate-90")} aria-hidden />
            How I worked this out · {steps.length} steps{searches ? ` · ${searches} web searches` : ""}
          </button>
          {open && <div className="mt-2"><Trail steps={steps} /></div>}
        </div>))}
      {answer ? (
        <div className="ml-10 border-l-2 border-gold/60 pl-4 text-[15px] leading-relaxed">
          <Md text={answer} />
          {live && <span className="ml-0.5 inline-block h-4 w-[2px] animate-pulse bg-gold align-middle" aria-hidden />}
          {!live && done?.sources?.length > 0 && (
            <details className="mt-3 text-[13px] text-ivory-70">
              <summary className="cursor-pointer text-ivory-35">{done.sources.length} source{done.sources.length === 1 ? "" : "s"}</summary>
              <ul className="mt-2 space-y-1">{done.sources.map((u) => <li key={u}><Ext href={u}>{u}</Ext></li>)}</ul>
            </details>)}
        </div>
      ) : null}
    </article>
  );
}

function Trail({ steps, live }) {
  // between a search and the first line written, the expert is reading and weighing: say so, so the work never looks stuck
  const shown = live && !steps.some((s) => s.state === "doing") && steps.length && steps[steps.length - 1].kind !== "done"
    ? [...steps, { kind: "think", label: steps.length > 1 ? "Weighing what it found" : "Planning the work", state: "doing" }] : steps;
  return (
    <ol className="ml-10 space-y-2 border-l border-hairline pl-4">
      {shown.map((s, i) => {
        const Icon = KIND[s.kind] || Search;
        const doing = live && s.state === "doing";
        return (
          <li key={i} className="relative">
            <span className={cx("absolute -left-[25px] top-0.5 grid h-[18px] w-[18px] place-items-center rounded-full border bg-panel",
              doing ? "border-teal text-teal" : s.kind === "done" ? "border-gold text-gold" : "border-hairline text-ivory-70")} aria-hidden>
              {doing ? <Loader2 size={11} className="animate-spin" /> : <Icon size={10} />}
            </span>
            <p className={cx("text-[14px]", doing ? "text-teal" : "text-ivory")}>{s.label}{doing ? "…" : ""}</p>
            {s.detail && <p className="text-[13px] text-ivory-70">{s.kind === "search" ? `“${s.detail}”` : s.detail}</p>}
            {s.items?.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {s.items.slice(0, 6).map((it, j) => (
                  <a key={j} href={safe(it.url) ? it.url : undefined} target="_blank" rel="noopener noreferrer nofollow" title={it.sub || it.title}
                    className="inline-flex max-w-[220px] items-center gap-1.5 rounded-full border border-hairline bg-bg px-2 py-1 text-[12px] text-ivory-70 hover:border-gold/40 hover:text-ivory">
                    {it.image ? <img src={it.image} alt="" className="h-3.5 w-3.5 rounded-sm bg-white" referrerPolicy="no-referrer" onError={(e) => { e.currentTarget.style.display = "none"; }} /> : null}
                    <span className="truncate">{it.title}</span>
                  </a>))}
                {s.items.length > 6 && <span className="px-1 py-1 text-[12px] text-ivory-35">+{s.items.length - 6} more</span>}
              </div>)}
          </li>);
      })}
    </ol>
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
