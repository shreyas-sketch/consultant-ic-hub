// The Niche Expert: for the admin and the speaker only (users.niche_expert). Pick a participant; the expert knows their niche from the
// basics to the most advanced, reads their Brain and event documents, searches the web for facts and leads, and shows every source.
// Data: /api/expert (backend/app/domain/event/expert.py). It reads a participant's work; it never changes or sends anything.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { ArrowLeft, ExternalLink, Lock, Search, Send, Sparkles, Trash2 } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { get, post } from "@/shared/api";
import { ErrorCard, Skeleton, ThinkingDots, cx, toast } from "@/app/ui";
import { useMe } from "@/app/layout/AppShell";

const STARTERS = [
  "Explain this niche to me like an MBA professor: its economics, buyers and the problems worth solving.",
  "Find five real companies in this niche that fit now, with the role to approach and the source for each.",
  "Draft a one-page proposal for my dream client, from my documents.",
  "What will a CFO in this sector ask me, and how do I answer?",
];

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

function Conversation({ p }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["expert", "chat", p.id], queryFn: () => get(`/api/expert/chat/${p.id}`) });
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(null);
  const end = useRef(null);
  const msgs = q.data?.messages || [];
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [msgs.length, busy]);
  async function send(t = text) {
    if (!t.trim() || busy) return;
    setPending(t); setText(""); setBusy(true);
    try {
      await post("/api/expert/ask", { ws_id: p.id, message: t });
      await qc.invalidateQueries({ queryKey: ["expert", "chat", p.id] });
    } catch (e) {
      toast(e.message, "error"); setText(t);
    } finally {
      setBusy(false); setPending(null);
    }
  }
  async function clear() {
    await post(`/api/expert/clear/${p.id}`);
    qc.invalidateQueries({ queryKey: ["expert", "chat", p.id] });
  }
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  const who = q.data?.who || {};
  return (
    <section className="flex min-h-[560px] flex-col rounded-frame border border-hairline bg-panel">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-hairline p-5">
        <div className="min-w-0">
          <p className="text-[13px] text-gold">The expert in</p>
          <p className="display text-[22px] leading-tight">{who.niche || p.niche || "their niche"}</p>
          <p className="mt-1 text-[13.5px] text-ivory-70">For {who.name || p.name}{who.practice ? `, ${who.practice}` : ""} · reads {who.documents ?? p.documents} document{(who.documents ?? p.documents) === 1 ? "" : "s"}{who.brain ? " and their Brain" : ""}</p>
        </div>
        {msgs.length > 0 && <button onClick={clear} className="inline-flex h-10 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] text-ivory-70 hover:bg-panel-raised"><Trash2 size={15} aria-hidden />Start again</button>}
      </header>
      <div className="flex-1 space-y-6 overflow-y-auto p-5" aria-live="polite">
        {q.isLoading ? <Skeleton className="h-24" /> : !msgs.length && !pending ? (
          <div className="space-y-3">
            <p className="text-ivory-70">Ask anything about this niche: the market, the buyers, leads, a proposal, pricing, a talk. Every fact comes with its source.</p>
            <div className="flex flex-wrap gap-2">
              {STARTERS.map((s) => <button key={s} onClick={() => send(s)} className="rounded-full border border-gold/40 px-3.5 py-2 text-left text-[13.5px] text-gold hover:bg-gold/10">{s}</button>)}
            </div>
          </div>
        ) : null}
        {msgs.map((m, i) => <Message key={i} m={m} />)}
        {pending && <Message m={{ role: "user", content: pending }} />}
        {busy && <div className="flex items-center gap-3 text-[14px] text-ivory-70"><ThinkingDots />Searching and thinking: a researched answer takes up to a minute or two.</div>}
        <div ref={end} />
      </div>
      <form className="flex gap-2 border-t border-hairline p-4" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} placeholder="Ask the expert…" aria-label="Ask the expert"
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
          className="min-h-[52px] flex-1 resize-y rounded-input border border-hairline bg-bg px-3.5 py-3 text-[15px] focus:border-gold focus:outline-none" />
        <button disabled={busy || !text.trim()} className="grid h-[52px] w-[52px] shrink-0 place-items-center self-end rounded-full bg-gold text-ink disabled:opacity-40" aria-label="Send"><Send size={18} /></button>
      </form>
    </section>
  );
}

function Message({ m }) {
  if (m.role === "user") return <div className="ml-auto max-w-[85%] rounded-[16px_16px_4px_16px] bg-panel-raised px-4 py-2.5 text-[15px]">{m.content}</div>;
  return (
    <div className="max-w-[100%] border-l-2 border-gold/60 pl-4 text-[15px] leading-relaxed">
      <Md text={m.content} />
      {m.sources?.length > 0 && (
        <details className="mt-3 text-[13px] text-ivory-70">
          <summary className="cursor-pointer text-ivory-35">{m.sources.length} source{m.sources.length === 1 ? "" : "s"} searched</summary>
          <ul className="mt-2 space-y-1">{m.sources.map((u) => <li key={u}><Ext href={u}>{u}</Ext></li>)}</ul>
        </details>
      )}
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
