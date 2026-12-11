// One event feature: the participant's notes (saved as they type, kept on this device too if the Wi-Fi drops), the one
// button that writes the document, the writing itself (watched live), and the finished document: preview, edit,
// write again, versions, PDF. Data: event.get / save_inputs / create / regenerate / edit_section / restore, research.run.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { AlertCircle, ArrowLeft, Check, CloudOff, Copy, Download, ExternalLink, History, PenLine, RotateCcw, Sparkles } from "lucide-react";
import { act, useAct, tabWorkspace } from "@/shared/api";
import { employeeName } from "@/app/lib/office";
import { Button, ErrorCard, Sheet, SkeletonList, Textarea, cx, toast } from "@/app/ui";
import { FieldBlock } from "./fields";
import { DocFrame, EASE, StatusChip, speakSeconds } from "./shared";
import { SectionEditor } from "./editor";

const BY_AGENT = { origin_story: "content_strategist", client_brief: "research", meeting_brief: "meeting", diagnostic: "engagement", proposal: "proposal",
  fee_sheet: "proposal", engagement_plan: "engagement", profile_pack: "book_pr", negotiation: "proposal", retainer: "client_growth", findings: "reporting",
  outlook: "research", ninety_days: "daily_brief" };

const localKey = (key) => `event:${tabWorkspace() || "ws"}:${key}`;

export default function EventFeature() {
  const { key } = useParams();
  const q = useAct("event.get", { key }, { refetchInterval: (query) => (query.state.data?.status === "writing" ? 2500 : false) });
  if (q.isLoading) return <SkeletonList rows={6} />;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  return <Feature key={key} data={q.data} refetch={q.refetch} />;
}

function Feature({ data, refetch }) {
  const f = data.feature;
  const qc = useQueryClient();
  const nav = useNavigate();
  const hasDoc = !!data.version;
  const [tab, setTab] = useState(hasDoc && data.status === "ready" ? "doc" : "notes");
  const [inputs, setInputs] = useState(() => restore(f.key, data));
  const [save, setSave] = useState("saved");      // saved | saving | offline
  const [busy, setBusy] = useState(false);
  const prev = useRef(data.status);
  const reduce = useReducedMotion();

  // When the writing finishes, show the document (once, as it lands).
  useEffect(() => {
    if (prev.current === "writing" && data.status === "ready") { setTab("doc"); qc.invalidateQueries({ queryKey: ["event.list"] }); }
    if (prev.current === "writing" && data.status !== "writing") qc.invalidateQueries({ queryKey: ["event.list"] });
    prev.current = data.status;
  }, [data.status]); // eslint-disable-line

  // Save as they type: on the server after a short pause, and on this device at once (replayed when back online).
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return undefined; }
    const at = new Date().toISOString();
    try { localStorage.setItem(localKey(f.key), JSON.stringify({ at, inputs })); } catch { /* storage full or off */ }
    setSave("saving");
    const t = setTimeout(async () => {
      try { await act("event.save_inputs", { key: f.key, inputs, at }); setSave("saved"); } catch { setSave("offline"); }
    }, 800);
    return () => clearTimeout(t);
  }, [inputs]); // eslint-disable-line
  useEffect(() => {
    const on = async () => {
      try { await act("event.save_inputs", { key: f.key, inputs, at: new Date().toISOString() }); setSave("saved"); } catch { /* still offline */ }
    };
    window.addEventListener("online", on);
    return () => window.removeEventListener("online", on);
  }, [inputs, f.key]);

  async function create(instruction) {
    setBusy(true);
    try {
      await act(hasDoc && instruction !== undefined ? "event.regenerate" : "event.create", { key: f.key, inputs, instruction: instruction || "" });
      setSave("saved");
      await refetch();
      window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
    } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }

  const writing = data.status === "writing";
  const n = f.fields.length;
  return (
    <div className="mx-auto max-w-[1180px]">
      <Link to="/event" className="inline-flex h-10 items-center gap-1.5 text-[14px] font-bold text-ivory-70 hover:text-ivory"><ArrowLeft size={16} aria-hidden />My event work</Link>
      <header className="mt-2 flex flex-wrap items-end justify-between gap-4 border-b border-hairline pb-5">
        <div className="min-w-0">
          <p className="text-[14px] font-semibold text-ivory-70">Day {f.day}, by {f.by} · {f.n} of 13{f.private ? " · Private: for your eyes only" : ""}</p>
          <h1 className="display mt-1 text-[34px] leading-[1.06] md:text-[44px]">{f.name}</h1>
          <p className="mt-2 max-w-[62ch] text-[15.5px] text-ivory-70">{f.purpose}</p>
        </div>
        <StatusChip status={data.open ? data.status : "locked"} />
      </header>

      {hasDoc && !writing && (
        <div role="tablist" aria-label="Notes or document" className="mt-5 inline-flex rounded-full border border-hairline bg-panel p-1">
          {[["doc", "Your document"], ["notes", "Your notes"]].map(([k, l]) => (
            <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
              className={cx("h-10 rounded-full px-5 pt-px text-[14.5px] font-bold transition-colors", tab === k ? "bg-[#151B42] text-white" : "text-ivory-70 hover:text-ivory")}>{l}</button>
          ))}
        </div>
      )}

      <AnimatePresence mode="wait" initial={false}>
        {writing ? (
          <motion.div key="writing" initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? undefined : { opacity: 0 }} transition={{ duration: 0.3, ease: EASE }}>
            <Writing runId={data.run_id} f={f} />
          </motion.div>
        ) : tab === "doc" && hasDoc ? (
          <motion.div key="doc" initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reduce ? undefined : { opacity: 0 }} transition={{ duration: 0.2 }}>
            <Document data={data} refetch={refetch} onRewrite={(ins) => create(ins)} busy={busy} />
          </motion.div>
        ) : (
          <motion.div key="notes" initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reduce ? undefined : { opacity: 0 }} transition={{ duration: 0.2 }}
            className="mt-6 grid gap-8 lg:grid-cols-[1fr_320px]">
            <div className="min-w-0">
              {data.status === "needs_more" && data.questions.length > 0 && <NeedsMore questions={data.questions} />}
              {data.status === "failed" && <Failed error={data.error} onRetry={() => create()} busy={busy} />}
              {!data.open && <p className="mb-4 rounded-card bg-panel-raised px-4 py-3 text-[15px] text-ivory-70">This opens on Day {f.day}. You can write your notes now; the button works once it opens.</p>}
              <div className="rounded-card border border-hairline bg-panel px-4 pb-2 pt-4 sm:px-6">
                {f.fields.map((fld, i) => (
                  <FieldBlock key={fld.key} n={i + 1} f={fld} value={inputs[fld.key]} all={inputs} tactics={data.tactics}
                    set={(v) => setInputs((s) => ({ ...s, [fld.key]: v }))} />
                ))}
              </div>
              <div className="sticky bottom-[76px] z-20 mt-5 flex flex-wrap items-center gap-3 rounded-card border border-hairline bg-panel/95 px-4 py-3 shadow-float backdrop-blur md:bottom-4">
                <Button variant="primary" size="lg" busy={busy} disabled={!data.open} onClick={() => create()} icon={Sparkles}>
                  {hasDoc ? `Create my ${f.doc} again` : `Create my ${f.doc}`}</Button>
                <SaveState state={save} />
                <span className="text-[13px] text-ivory-35">{n} {n === 1 ? "box" : "boxes"} · about two minutes{f.research ? " (a little longer: it reads public sources)" : ""}</span>
              </div>
            </div>
            <Knows items={data.knows} onEdit={(to) => nav(to)} />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function restore(key, data) {
  try {
    const local = JSON.parse(localStorage.getItem(localKey(key)) || "null");
    if (local && (!data.updated_at || local.at > new Date(data.updated_at).toISOString())) return { ...data.inputs, ...local.inputs };
  } catch { /* nothing kept */ }
  return data.inputs || {};
}

function SaveState({ state }) {
  const m = { saved: [Check, "Saved", "text-ivory-70"], saving: [null, "Saving…", "text-ivory-35"], offline: [CloudOff, "Offline: kept on this device", "text-[#7A5200]"] }[state];
  const [Icon, label, cls] = m;
  return <span className={cx("inline-flex items-center gap-1.5 text-[13.5px] font-semibold", cls)} role="status" aria-live="polite">{Icon && <Icon size={14} aria-hidden />}{label}</span>;
}

function Knows({ items, onEdit }) {
  if (!items?.length) return null;
  return (
    <aside className="lg:sticky lg:top-24 lg:self-start" aria-label="The Office already knows">
      <h2 className="text-[15px] font-bold">The Office already knows</h2>
      <p className="mt-1 text-[13.5px] text-ivory-70">Used for you, so you don't type it again.</p>
      <ul className="mt-3 divide-y divide-hairline rounded-card border border-hairline bg-panel">
        {items.map((k) => (
          <li key={k.label} className="flex items-start gap-3 px-4 py-3">
            <span className="min-w-0 flex-1">
              <span className="block text-[12.5px] font-bold text-ivory-70">{k.label}</span>
              <span className={cx("mt-0.5 block text-[14.5px] leading-snug", k.missing && "font-semibold text-[#7A5200]")}>{k.value}</span>
            </span>
            {k.edit && <button onClick={() => onEdit(k.edit)} className="shrink-0 pt-0.5 text-[13px] font-bold text-gold hover:underline">Edit</button>}
          </li>
        ))}
      </ul>
    </aside>
  );
}

function NeedsMore({ questions }) {
  return (
    <div className="mb-5 rounded-card border border-gold-light/50 bg-gold-light/10 px-5 py-4" role="status">
      <p className="flex items-center gap-2 text-[16px] font-bold"><AlertCircle size={18} className="text-[#B07800]" aria-hidden />A little more, please</p>
      <p className="mt-1 text-[14.5px] text-ivory-70">To write it well, the Office needs these. Add them to your notes below, then press the button again.</p>
      <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-[15.5px]">{questions.map((q) => <li key={q}>{q}</li>)}</ol>
    </div>
  );
}

function Failed({ error, onRetry, busy }) {
  return (
    <div className="mb-5 flex flex-wrap items-center gap-4 rounded-card border border-alert/30 bg-alert/5 px-5 py-4" role="alert">
      <div className="min-w-0 flex-1">
        <p className="text-[16px] font-bold text-alert">It didn't finish</p>
        <p className="mt-0.5 text-[14.5px] text-ivory-70">{error || "Something went wrong."} Everything you typed is kept.</p>
      </div>
      <Button variant="danger" busy={busy} icon={RotateCcw} onClick={onRetry}>Try again</Button>
    </div>
  );
}

// ---------------- the writing moment ----------------

const FALLBACK = ["Reading your notes", "Writing", "Checking every number and section"];

function Writing({ runId, f }) {
  const reduce = useReducedMotion();
  const [steps, setSteps] = useState([]);
  const after = useRef(0);
  const t0 = useRef(Date.now());
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    let live = true;
    async function poll() {
      try {
        const r = await act("research.run", { id: runId, after: after.current });
        if (!live) return;
        if (r.steps?.length) {
          setSteps((s) => {
            const m = new Map(s.map((x) => [x.seq, x]));
            r.steps.forEach((x) => m.set(x.seq, x));
            return [...m.values()].sort((a, b) => a.seq - b.seq);
          });
        }
        after.current = r.cursor ?? after.current;
      } catch { /* keep trying */ }
    }
    poll();
    const id = setInterval(poll, 1200);
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => { live = false; clearInterval(id); clearInterval(tick); };
  }, [runId]);
  // What is being done, in plain words: never a tool's or a provider's name (a lookup's raw label can carry one).
  const said = (s) => (s.kind !== "call" ? s.label : String(s.tool || "").startsWith("Image") ? `Drawing ${s.query || "the cover picture"}`
    : s.tool === "web_search" ? (s.query || "Looking it up on the public web") : "Looking it up");
  const lines = steps.filter((s) => s.kind !== "found" || s.lane === "result").map((s) => ({ seq: s.seq, label: said(s), done: s.status !== "running", items: s.items, chips: s.chips }));
  const shown = lines.length ? lines : [{ seq: 0, label: FALLBACK[0], done: false }];
  const secs = Math.round((now - t0.current) / 1000);
  const agent = BY_AGENT[f.key];
  return (
    <section className="mx-auto mt-8 max-w-[720px] overflow-hidden rounded-frame border border-hairline bg-panel shadow-float" aria-live="polite" aria-busy="true">
      <div className="relative h-1 overflow-hidden bg-panel-raised">
        {!reduce && <motion.div className="absolute inset-y-0 w-1/3 rounded-full bg-teal" animate={{ x: ["-100%", "300%"] }} transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }} />}
      </div>
      <div className="px-6 pb-7 pt-6 sm:px-8">
        <p className="flex items-center gap-2 text-[14px] font-semibold text-teal"><Sparkles size={15} aria-hidden />{employeeName(agent)} is on it</p>
        <h2 className="display mt-2 text-[30px] leading-tight">Writing your {f.doc}</h2>
        <ol className="mt-6 space-y-3">
          <AnimatePresence initial={false}>
            {shown.map((s) => (
              <motion.li key={s.seq} initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28, ease: EASE }}
                className="flex items-start gap-3">
                <span className={cx("mt-1 grid h-5 w-5 shrink-0 place-items-center rounded-full", s.done ? "bg-teal text-white" : "border-2 border-teal/40")}>
                  {s.done ? <Check size={12} aria-hidden /> : <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-teal" />}
                </span>
                <span className="min-w-0">
                  <span className={cx("block text-[16px]", s.done ? "text-ivory-70" : "font-bold")}>{s.label}{!s.done && "…"}</span>
                  {s.items?.length > 0 && s.label !== `Your ${f.doc} is ready` && (
                    <span className="mt-1.5 flex flex-wrap gap-1.5">{s.items.slice(0, 4).map((it, i) => (
                      <span key={i} className="inline-flex max-w-full items-center gap-1.5 truncate rounded-md bg-panel-raised px-2 py-1 text-[12.5px] text-ivory-70">
                        {it.image && <img src={it.image} alt="" className="h-3.5 w-3.5 rounded-sm" referrerPolicy="no-referrer" />}<span className="truncate">{it.sub || it.title}</span></span>
                    ))}</span>
                  )}
                </span>
              </motion.li>
            ))}
          </AnimatePresence>
        </ol>
        <p className="mt-7 text-[13.5px] text-ivory-35">{secs < 100 ? `${secs} seconds` : `${Math.floor(secs / 60)} min ${secs % 60} s`} · you can leave this page; it keeps going.</p>
      </div>
    </section>
  );
}

// ---------------- the finished document ----------------

function Document({ data, refetch, onRewrite, busy }) {
  const f = data.feature;
  const v = data.version;
  const [frameKey, setFrameKey] = useState(0);
  const [again, setAgain] = useState(false);
  const [edit, setEdit] = useState(false);
  const [hist, setHist] = useState(false);
  const [ins, setIns] = useState("");
  const reduce = useReducedMotion();
  const src = `/api/event/doc/${f.key}/preview?v=${v.n}.${v.rev || 0}.${frameKey}`;
  const spoken = f.outputs.filter((o) => o.speak).map((o) => ({ o, text: ((v.outputs[o.key] || {}).script || []).join("\n\n") })).filter((x) => x.text);
  const gaps = [...new Set([...(v.placeholders || [])])];
  return (
    <div className="mt-6">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="primary" icon={Download} onClick={() => { location.href = `/api/event/doc/${f.key}/pdf`; }}>Download PDF</Button>
        <Button icon={PenLine} onClick={() => setEdit(true)}>Edit the text</Button>
        <Button icon={RotateCcw} onClick={() => setAgain(true)}>Write it again</Button>
        {data.versions.length > 1 && <Button variant="quiet" icon={History} onClick={() => setHist(true)}>Versions</Button>}
        <a href={src} target="_blank" rel="noreferrer" className="ml-auto inline-flex h-11 items-center gap-1.5 px-2 text-[14px] font-bold text-gold hover:underline"><ExternalLink size={15} aria-hidden />Full size</a>
      </div>

      {(v.notes || []).map((n) => <p key={n} className="mt-4 rounded-card bg-gold-light/10 px-4 py-3 text-[14.5px] text-[#6B4A00]">{n}</p>)}
      {gaps.length > 0 && (
        <div className="mt-4 rounded-card border border-gold-light/50 bg-gold-light/10 px-5 py-4">
          <p className="text-[15px] font-bold">Fill these in</p>
          <p className="mt-0.5 text-[13.5px] text-ivory-70">The Office never guesses a fact or a number. Use Edit the text to fill each gap.</p>
          <div className="mt-2.5 flex flex-wrap gap-1.5">{gaps.map((g) => <span key={g} className="rounded-md bg-[#FFF1C9] px-2 py-1 text-[13.5px] font-semibold text-[#6B4A00]">{g}</span>)}</div>
        </div>
      )}

      {spoken.map(({ o, text }) => <Spoken key={o.key} title={o.title} text={text} />)}

      <motion.div className="mt-5" initial={reduce ? false : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45, ease: EASE }}>
        <DocFrame key={frameKey} src={src} title={`${f.name} preview`} />
      </motion.div>
      {(v.sources || []).length > 0 && <p className="mt-3 text-[13px] text-ivory-35">Facts about the company come from {v.sources.length} public source{v.sources.length > 1 ? "s" : ""}, listed at the end of the document.</p>}

      <Sheet open={again} onClose={() => setAgain(false)} title="Write it again">
        <p className="text-[15px] text-ivory-70">It writes a new version from your notes. The last three versions are kept, so you can go back.</p>
        <label className="mt-4 block"><span className="mb-1 block text-[14px] font-bold">What should change? (optional)</span>
          <Textarea value={ins} onChange={(e) => setIns(e.target.value)} rows={3} placeholder="Make it shorter. Use the second example. A warmer opening." /></label>
        <Button variant="primary" className="mt-4" busy={busy} icon={Sparkles} onClick={() => { setAgain(false); onRewrite(ins); setIns(""); }}>Write it again</Button>
      </Sheet>
      <Sheet open={edit} onClose={() => setEdit(false)} title="Edit the text" wide>
        <SectionEditor feature={f} version={v} onSaved={() => { refetch(); setFrameKey((k) => k + 1); }} />
      </Sheet>
      <Sheet open={hist} onClose={() => setHist(false)} title="Versions">
        <ul className="divide-y divide-hairline">
          {[...data.versions].reverse().map((x) => (
            <li key={x.n} className="flex items-center gap-3 py-3">
              <span className="min-w-0 flex-1"><span className="block text-[15px] font-bold">Version {x.n}{x.n === v.n && <span className="ml-2 text-[13px] font-semibold text-gold">Showing</span>}</span>
                <span className="block text-[13px] text-ivory-70">{new Date(x.made_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}{x.instruction ? ` · “${x.instruction}”` : ""}</span></span>
              {x.n !== v.n && <Button size="sm" onClick={async () => { await act("event.restore", { key: f.key, n: x.n }); setHist(false); await refetch(); setFrameKey((k) => k + 1); toast(`Back to version ${x.n}`); }}>Use this one</Button>}
            </li>
          ))}
        </ul>
      </Sheet>
    </div>
  );
}

function Spoken({ title, text }) {
  const secs = speakSeconds(text);
  return (
    <section className="mt-5 rounded-card border border-hairline bg-panel px-5 py-5 sm:px-7">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="text-[16px] font-bold">{title}</h2><p className="text-[13.5px] text-ivory-70">About {secs} seconds, read aloud</p></div>
        <Button size="sm" icon={Copy} onClick={async () => { await navigator.clipboard.writeText(text); toast("Copied"); }}>Copy text</Button>
      </div>
      <div className="mt-4 max-w-[64ch] space-y-3 font-[Georgia,serif] text-[18px] leading-[1.65]">{text.split("\n\n").map((p, i) => <p key={i}>{p}</p>)}</div>
    </section>
  );
}

