// One event feature: the participant's notes (saved as they type, kept on this device too if the Wi-Fi drops), the one
// button that writes the document, the writing itself (watched live), and the finished document: preview, edit,
// write again, versions, PDF. Data: event.get / save_inputs / create / regenerate / edit_section / restore, research.run.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowLeft, Brain, Lightbulb, Check, CloudOff, Copy, Download, ExternalLink, PenLine, RotateCcw, Route, Sparkles } from "lucide-react";
import { act, useAct, tabWorkspace } from "@/shared/api";
import { employeeName } from "@/app/lib/office";
import { Button, ErrorCard, Sheet, SkeletonList, Textarea, cx, toast } from "@/app/ui";
import { FieldBlock } from "./fields";
import { EASE, PageStage, StatusChip, speakSeconds } from "./shared";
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
  const [marks, setMarks] = useState(data.filled || {});      // the boxes filled from their Brain
  const [filling, setFilling] = useState(false);
  const [save, setSave] = useState("saved");      // saved | saving | offline
  const [busy, setBusy] = useState(false);
  const prev = useRef(data.status);
  const reduce = useReducedMotion();

  // When the writing finishes, show the document (once, as it lands).
  useEffect(() => {
    if (prev.current === "writing" && data.status === "ready") { setTab("doc"); qc.invalidateQueries({ queryKey: ["event.list"] }); }
    if (prev.current === "writing" && data.status !== "writing") { setInputs(data.inputs || {}); setMarks(data.filled || {}); }      // what was filled in for them while writing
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

  async function fill() {
    setFilling(true);
    try {
      const r = await act("event.fill", { key: f.key, inputs });
      setInputs(r.inputs); setMarks(r.filled);
      toast(Object.keys(r.filled).length ? "Filled from your Brain. Check it and change anything." : "Your Brain had nothing to add here.");
    } catch (e) { toast(e.message, "error"); } finally { setFilling(false); }
  }

  const writing = data.status === "writing";
  const n = f.fields.length;
  return (
    <div className="mx-auto max-w-[1180px]">
      <Link to="/event" className="inline-flex h-10 items-center gap-1.5 text-[14px] font-bold text-ivory-70 hover:text-ivory"><ArrowLeft size={16} aria-hidden />1.5Cr Consultant Blueprint</Link>
      <header className="mt-3 flex flex-wrap items-end justify-between gap-5">
        <div className="min-w-0">
          <p className="text-[13.5px] text-ivory-70">Day {f.day}, by {f.by} · {f.n} of 13{f.private ? " · Private: for your eyes only" : ""}</p>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1 className="display text-[36px] leading-[1.04] md:text-[50px]">{f.name}</h1>
            <StatusChip status={data.open ? data.status : "locked"} />
          </div>
          <p className="mt-2.5 max-w-[62ch] text-[16px] leading-relaxed text-ivory-70">{f.purpose}</p>
        </div>
        {hasDoc && !writing && (
          <div role="tablist" aria-label="Notes or document" className="relative inline-flex rounded-[12px] border border-hairline bg-panel p-1">
            {[["notes", "Your notes"], ["doc", "Your document"]].map(([k, l]) => (
              <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                className={cx("relative h-10 rounded-[9px] px-5 text-[14.5px] font-medium transition-colors", tab === k ? "text-ivory" : "text-ivory-70 hover:text-ivory")}>
                {tab === k && <motion.span layoutId="feature-tab" className="absolute inset-0 rounded-[9px] bg-panel-raised ring-1 ring-hairline" transition={{ duration: 0.25, ease: EASE }} />}
                <span className="relative">{l}</span></button>
            ))}
          </div>
        )}
      </header>

      {!hasDoc && !writing && <JourneyStep feature={f.key} version={0} />}
      <AnimatePresence mode="wait" initial={false}>
        {writing ? (
          <motion.div key="writing" initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? undefined : { opacity: 0 }} transition={{ duration: 0.3, ease: EASE }}>
            <Writing runId={data.run_id} f={f} />
          </motion.div>
        ) : tab === "doc" && hasDoc ? (
          <motion.div key="doc" initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reduce ? undefined : { opacity: 0 }} transition={{ duration: 0.2 }}>
            <JourneyStep feature={f.key} version={data.version?.n} />
            <Document data={data} refetch={refetch} onRewrite={(ins) => create(ins)} busy={busy} />
          </motion.div>
        ) : (
          <motion.div key="notes" initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reduce ? undefined : { opacity: 0 }} transition={{ duration: 0.2 }}
            className="mt-8 grid gap-6 lg:grid-cols-[1fr_340px]">
            <div className="min-w-0">
              {data.status === "needs_more" && data.questions.length > 0 && <NeedsMore questions={data.questions} hint={data.questions_hint} />}
              {data.status === "failed" && <Failed error={data.error} onRetry={() => create()} busy={busy} />}
              {!data.open && <p className="mb-4 rounded-card border border-hairline bg-panel px-5 py-4 text-[15px] text-ivory-70">This opens on Day {f.day}. You can write your notes now; the button works once it opens.</p>}
              {data.open && data.writes_left != null && <WriteOnce left={data.writes_left} doc={f.doc} />}
              <div className="space-y-4">
                {f.fields.map((fld, i) => (
                  <FieldBlock key={fld.key} n={i + 1} f={fld} value={inputs[fld.key]} all={inputs} tactics={data.tactics} mark={marks[fld.key]}
                    set={(v) => { setInputs((s) => ({ ...s, [fld.key]: v })); setMarks((m) => ({ ...m, [fld.key]: undefined })); }} />
                ))}
              </div>
              <div className="sticky bottom-[76px] z-20 mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-frame border border-hairline bg-panel/90 px-4 py-3 shadow-float backdrop-blur-xl md:bottom-5">
                <Button variant="primary" size="lg" busy={busy} disabled={!data.open || filling || data.writes_left === 0} onClick={() => create()} icon={Sparkles}>
                  {data.writes_left === 0 ? `Your ${f.doc} is written` : hasDoc ? `Create my ${f.doc} again` : `Create my ${f.doc}`}</Button>
                {data.brain && <Button variant="quiet" size="lg" busy={filling} disabled={busy} onClick={fill} icon={Brain}>{filling ? "Filling…" : "Fill from my Brain"}</Button>}
                <SaveState state={save} />
                <span className="ml-auto hidden text-[13px] text-ivory-35 sm:inline">{n} {n === 1 ? "box" : "boxes"} · about two minutes{f.research ? " (a little longer: it reads public sources)" : ""}</span>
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
  const m = { saved: [Check, "Saved", "text-ivory-70"], saving: [null, "Saving…", "text-ivory-35"], offline: [CloudOff, "Offline: kept on this device", "text-gold-light"] }[state];
  const [Icon, label, cls] = m;
  return <span className={cx("inline-flex items-center gap-1.5 text-[13.5px] font-medium", cls)} role="status" aria-live="polite">{Icon && <Icon size={14} aria-hidden />}{label}</span>;
}

function Knows({ items, onEdit }) {
  if (!items?.length) return null;
  return (
    <aside className="lg:sticky lg:top-24 lg:self-start lg:border-l lg:border-hairline lg:pl-8" aria-label="The Office already knows">
      <div className="flex items-start justify-between gap-3">
        <h2 className="display text-[21px] leading-tight">The Office already knows</h2>
        <Sparkles size={18} className="mt-1 shrink-0 text-gold" aria-hidden />
      </div>
      <p className="mt-1 text-[13.5px] text-ivory-70">Used for you, so you don't type it again.</p>
      <ul className="mt-4 divide-y divide-hairline">
        {items.map((k) => (
          <li key={k.label} className="flex items-start gap-3 py-3.5 first:pt-0 last:pb-0">
            <span className="min-w-0 flex-1">
              <span className="block text-[12.5px] text-ivory-35">{k.label}</span>
              <span className={cx("mt-0.5 block text-[14.5px] leading-snug", k.missing ? "text-gold" : k.value === "Ready" && "text-teal")}>{k.value === "Ready" ? "● Ready" : k.value}</span>
            </span>
            {k.edit && <button onClick={() => onEdit(k.edit)} className="shrink-0 pt-0.5 text-[13px] font-medium text-gold hover:underline">Edit</button>}
          </li>
        ))}
      </ul>
    </aside>
  );
}

function NeedsMore({ questions, hint }) {
  return (
    <div className="mb-5 rounded-frame border border-gold/35 bg-gold/[0.06] px-5 py-4" role="status">
      <p className="flex items-center gap-2 text-[16px] font-semibold text-gold"><Lightbulb size={18} aria-hidden />A little more, please</p>
      <p className="mt-1 text-[14.5px] text-ivory-70">{hint || "To write it well, the Office needs these. Add them to your notes below, then press the button again."}</p>
      <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-[15.5px]">{questions.map((q) => <li key={q}>{q}</li>)}</ol>
    </div>
  );
}

/** What this activity does on their client journey: what it lights up, the impact, and the trust before and after. Before it
    is done, what will happen; after, what did. */
function JourneyStep({ feature, version }) {
  const q = useAct("event.journey", {}, { queryKey: ["event.journey", feature, version], staleTime: 0 });
  const s = q.data?.steps?.find((x) => x.key === feature);
  if (!s) return null;
  return (
    <section aria-label="Your client journey" className={cx("mt-6 rounded-frame border p-5", s.done ? "border-gold/45 bg-gold/[0.07]" : "border-dashed border-hairline bg-panel")}>
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <p className="display text-[21px] leading-tight">{s.done ? "Your client journey moved" : "What this does for your client journey"}</p>
          <p className="mt-1.5 text-[15px]">{q.data.clients.replace(/^y/, "Y")} trust: <span className="font-semibold text-gold">{s.from} to {s.to} of 7</span>{s.earns.length > 0 && <span className="text-ivory-70"> · {s.earns.join(", ")}</span>}</p>
        </div>
        <Link to="/event/journey" className="inline-flex h-11 shrink-0 items-center gap-2 self-start rounded-[12px] border border-gold/50 px-4 text-[14.5px] font-semibold text-gold transition hover:bg-gold/10">
          See your journey<Route size={16} aria-hidden /></Link>
      </div>
      {s.gains.length > 0 && (
        <ul className="mt-4 grid gap-4 md:grid-cols-2">
          {s.gains.map((g) => <li key={g.id}><span className="block text-[15.5px] font-semibold">{g.title}</span><span className="mt-0.5 block text-[14px] leading-relaxed text-ivory-70">{g.impact}</span></li>)}
        </ul>
      )}
      {s.note && <p className="mt-3 text-[14px] text-gold">{s.note}</p>}
    </section>
  );
}

function WriteOnce({ left, doc }) {
  return (
    <p className="mb-4 rounded-card border border-hairline bg-panel px-5 py-4 text-[15px] text-ivory-70">
      {left === 0 ? `Your ${doc} is written, and it can be written once. Change any part of it with "Edit the text" on the document. If it needs writing again, ask your coach.`
        : `Your ${doc} can be written once${left > 1 ? ` (${left} times now, your coach allowed more)` : ""}, so check your notes before you press the button.`}
    </p>
  );
}

function Failed({ error, onRetry, busy }) {
  return (
    <div className="mb-5 flex flex-wrap items-center gap-4 rounded-frame border border-alert/35 bg-alert/[0.06] px-5 py-4" role="alert">
      <div className="min-w-0 flex-1">
        <p className="text-[16px] font-semibold text-alert">It didn't finish</p>
        <p className="mt-0.5 text-[14.5px] text-ivory-70">{error || "Something went wrong."} Everything you typed is kept.</p>
      </div>
      <Button variant="danger" busy={busy} icon={RotateCcw} onClick={onRetry}>Try again</Button>
    </div>
  );
}

// ---------------- the writing moment ----------------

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
  const lines = steps.filter((s) => s.kind !== "found" || s.lane === "result").map((s) => ({ seq: s.seq, label: said(s), done: s.status !== "running", items: s.items }));
  // The steps still to come, so the whole journey is visible from the first second.
  const plan = ["Reading your notes", ...(f.research ? ["Looking it up on the public web"] : []), `Writing your ${f.doc}`, "Checking every number and section"];
  const seen = lines.map((l) => l.label.toLowerCase());
  const todo = plan.filter((p) => !seen.some((x) => x.startsWith(p.toLowerCase().slice(0, 12)))).map((label, k) => ({ seq: `todo-${k}`, label, todo: true }));
  const shown = [...(lines.length ? lines : [{ seq: 0, label: plan[0], done: false }]), ...todo.filter((t) => t.label !== plan[0] || lines.length)];
  const secs = Math.round((now - t0.current) / 1000);
  const agent = BY_AGENT[f.key];
  const doneN = lines.filter((l) => l.done).length;
  const pct = Math.min(0.92, (doneN + 0.5) / Math.max(plan.length + 1, shown.length));
  return (
    <div className="relative mt-8">
      <div className="pointer-events-none absolute inset-x-0 -top-6 bottom-0 rounded-frame bg-[radial-gradient(ellipse_at_center,rgb(var(--c-teal)/0.08),transparent_65%)]" aria-hidden />
      <motion.section initial={reduce ? false : { opacity: 0, scale: 0.98, y: 8 }} animate={{ opacity: 1, scale: 1, y: 0 }} transition={{ duration: 0.4, ease: EASE }}
        className="relative mx-auto max-w-[640px] overflow-hidden rounded-frame border border-teal/40 bg-panel glow-teal" aria-live="polite" aria-busy="true">
        <div className="relative h-[3px] bg-panel-raised">
          <motion.div className="absolute inset-y-0 left-0 rounded-full bg-teal" initial={{ width: "4%" }} animate={{ width: `${pct * 100}%` }} transition={{ duration: 0.8, ease: EASE }} />
          {!reduce && <motion.div className="absolute inset-y-0 w-24 bg-gradient-to-r from-transparent via-white/40 to-transparent" animate={{ x: ["-6rem", "40rem"] }} transition={{ duration: 1.8, repeat: Infinity, ease: "easeInOut" }} />}
        </div>
        <div className="px-6 pb-7 pt-7 sm:px-9">
          <p className="flex items-center gap-2 text-[13.5px] font-medium text-teal"><span className="pulse-dot h-1.5 w-1.5 rounded-full bg-teal" aria-hidden />{employeeName(agent)} is on it</p>
          <h2 className="display mt-2.5 text-[34px] leading-[1.08]">Writing your {f.doc}</h2>
          <ol className="mt-7 space-y-4">
            <AnimatePresence initial={false}>
              {shown.map((s) => (
                <motion.li key={s.seq} layout={!reduce} initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, ease: EASE }}
                  className="flex items-start gap-3.5">
                  <span className={cx("mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full border",
                    s.todo ? "border-hairline" : s.done ? "border-teal/50 bg-teal/15 text-teal" : "border-teal bg-teal/20")}>
                    {s.todo ? <span className="h-1 w-1 rounded-full bg-ivory-35" /> : s.done ? <Check size={13} aria-hidden /> : <span className="pulse-dot h-2 w-2 rounded-full bg-teal" />}
                  </span>
                  <span className="min-w-0">
                    <span className={cx("block text-[16px] leading-snug", s.todo ? "text-ivory-35" : s.done ? "text-ivory" : "font-medium text-ivory")}>{s.label}{!s.done && !s.todo && "…"}</span>
                    {s.items?.length > 0 && !/ is ready$/.test(s.label) && (
                      <span className="mt-2 flex flex-wrap gap-1.5">{s.items.slice(0, 4).map((it, i) => (
                        <span key={i} className="inline-flex max-w-full items-center gap-1.5 truncate rounded-full border border-hairline bg-panel-raised px-2.5 py-1 text-[12.5px] text-ivory-70">
                          {it.image && <img src={it.image} alt="" className="h-3.5 w-3.5 rounded-sm" referrerPolicy="no-referrer" />}<span className="truncate">{it.sub || it.title}</span></span>
                      ))}</span>
                    )}
                  </span>
                </motion.li>
              ))}
            </AnimatePresence>
          </ol>
          <p className="mt-8 border-t border-hairline pt-5 text-[13.5px] text-ivory-70">{secs < 100 ? `${secs} seconds` : `${Math.floor(secs / 60)} min ${secs % 60} s`} · you can leave this page; it keeps going.</p>
        </div>
      </motion.section>
    </div>
  );
}

// ---------------- the finished document ----------------

function Document({ data, refetch, onRewrite, busy }) {
  const f = data.feature;
  const v = data.version;
  const [frameKey, setFrameKey] = useState(0);
  const [again, setAgain] = useState(false);
  const [edit, setEdit] = useState(false);
  const [ins, setIns] = useState("");
  const reduce = useReducedMotion();
  const src = `/api/event/doc/${f.key}/preview?v=${v.n}.${v.rev || 0}.${frameKey}`;
  // Each part written to be said aloud (a section marked speak, or a spoken output's script), and each part to copy and send
  // yourself (marked copy: the Client Brief's introduction request and approach letter), each with its Copy button.
  const spoken = f.outputs.flatMap((o) => {
    const got = v.outputs[o.key] || {};
    const secs = (o.sections || []).filter((s) => s.speak || s.copy);
    const parts = secs.length ? secs.map((s) => ({ key: `${o.key}.${s.key}`, title: s.title || o.title, value: got[s.key], copy: !s.speak }))
      : o.speak ? [{ key: o.key, title: o.title, value: got.script }] : [];
    return parts.map((x) => ({ ...x, text: copyText(x.value), line: o.speak ? got.line : "" }));
  }).filter((x) => x.text);
  const gaps = [...new Set([...(v.placeholders || [])])];
  const when = (d) => new Date(d).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
  return (
    <div className="mt-8">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="primary" icon={Download} onClick={() => { location.href = `/api/event/doc/${f.key}/pdf`; }}>Download PDF</Button>
        {Object.entries(f.parts || {}).map(([part, title]) => (
          <Button key={part} icon={Download} onClick={() => { location.href = `/api/event/doc/${f.key}/pdf?part=${part}`; }}>{title.startsWith("Private") ? `Download the ${title.toLowerCase()}` : `Download the ${title.toLowerCase()} to send`}</Button>))}
        <Button icon={PenLine} onClick={() => setEdit(true)}>Edit the text</Button>
        {data.writes_left !== 0 && <Button icon={RotateCcw} onClick={() => setAgain(true)}>Write it again</Button>}
        <a href={src} target="_blank" rel="noreferrer" className="ml-auto inline-flex h-11 items-center gap-1.5 px-2 text-[14px] font-medium text-gold hover:underline"><ExternalLink size={15} aria-hidden />Full size</a>
      </div>

      <div className="mt-6 grid gap-x-10 gap-y-8 xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="min-w-0 space-y-5">
          {(v.notes || []).map((n) => (
            <div key={n} className="rounded-frame border border-gold/30 bg-gold/[0.06] px-5 py-3.5 text-[14.5px] text-gold">
              <p>{n}</p>
              {n.includes("Settings › Levels") && (
                <Link to="/settings/levels" className="mt-2 inline-flex h-10 items-center gap-1.5 rounded-[10px] border border-gold/50 px-3.5 text-[14px] font-semibold hover:bg-gold/10">Check my levels</Link>)}
            </div>))}
          {spoken.map((x) => <Spoken key={x.key} title={x.title} text={x.text} line={x.line} copy={x.copy} />)}
          <motion.div initial={reduce ? false : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45, ease: EASE }}>
            <div className="lamp"><div className="relative"><PageStage key={frameKey} src={src} title={`${f.name} preview`} /></div></div>
          </motion.div>
        </div>

        <aside className="space-y-8 xl:sticky xl:top-24 xl:self-start xl:border-l xl:border-hairline xl:pl-8">
          {gaps.length > 0 && (
            <section>
              <h2 className="display flex items-center gap-2 text-[19px] leading-tight"><span className="numeral grid h-6 min-w-6 place-items-center rounded-full bg-gold px-1.5 text-[13px] text-ink">{gaps.length}</span>Fill these in</h2>
              <p className="mt-1 text-[13.5px] text-ivory-70">The Office never guesses a fact or a number. Use Edit the text to fill each gap.</p>
              <ul className="mt-3 divide-y divide-hairline border-y border-hairline">{gaps.map((g) => <li key={g} className="border-l-2 border-gold/70 py-2.5 pl-3 text-[14px] leading-snug text-ivory">{g.replace(/^\[|\]$/g, "")}</li>)}</ul>
            </section>
          )}
          <section>
            <h2 className="display text-[19px] leading-tight">Versions</h2>
            <p className="mt-1 text-[13.5px] text-ivory-70">The last three are kept.</p>
            <ol className="mt-3 space-y-1">
              {[...data.versions].reverse().map((x) => (
                <li key={x.n}>
                  <button disabled={x.n === v.n} onClick={async () => { await act("event.restore", { key: f.key, n: x.n }); await refetch(); setFrameKey((k) => k + 1); toast(`Back to version ${x.n}`); }}
                    className={cx("w-full rounded-[10px] px-3 py-2.5 text-left transition-colors", x.n === v.n ? "bg-panel-raised ring-1 ring-hairline" : "hover:bg-panel-raised")}>
                    <span className="flex items-center justify-between gap-2 text-[14px] font-medium">Version {x.n}{x.n === v.n ? <span className="text-[12.5px] font-normal text-gold">Showing</span> : <span className="text-[12.5px] font-normal text-ivory-35">Use this</span>}</span>
                    <span className="mt-0.5 block truncate text-[12.5px] text-ivory-35">{when(x.made_at)}{x.instruction ? ` · “${x.instruction}”` : ""}</span>
                  </button>
                </li>
              ))}
            </ol>
          </section>
          {(v.sources || []).length > 0 && (
            <section>
              <h2 className="display text-[19px] leading-tight">Sources</h2>
              <p className="mt-1 text-[13.5px] text-ivory-70">Every researched fact comes from a public page, listed at the end of the document.</p>
              <ul className="mt-3 flex flex-wrap gap-1.5">{[...new Set(v.sources.map((x) => x.host))].map((h) => (
                <li key={h} className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-panel-raised px-2.5 py-1 text-[12.5px] text-ivory-70">
                  <img src={`https://www.google.com/s2/favicons?domain=${h}&sz=32`} alt="" className="h-3.5 w-3.5 rounded-sm" referrerPolicy="no-referrer" />{h}</li>))}</ul>
            </section>
          )}
        </aside>
      </div>

      <Sheet open={again} onClose={() => setAgain(false)} title="Write it again">
        <p className="text-[15px] text-ivory-70">It writes a new version from your notes. The last three versions are kept, so you can go back.</p>
        <label className="mt-4 block"><span className="mb-1.5 block text-[14px] font-medium">What should change? (optional)</span>
          <Textarea value={ins} onChange={(e) => setIns(e.target.value)} rows={3} placeholder="Make it shorter. Use the second example. A warmer opening." /></label>
        <div className="mt-3 flex flex-wrap gap-1.5">{["Make it shorter", "A warmer opening", "More direct", "New cover picture"].map((x) => (
          <button key={x} onClick={() => setIns(x)} className="rounded-full border border-hairline px-3 py-1.5 text-[13px] text-ivory-70 hover:border-gold/40 hover:text-ivory">{x}</button>))}</div>
        <Button variant="primary" className="mt-5" busy={busy} icon={Sparkles} onClick={() => { setAgain(false); onRewrite(ins); setIns(""); }}>Write it again</Button>
      </Sheet>
      <Sheet open={edit} onClose={() => setEdit(false)} title="Edit the text" wide>
        <SectionEditor feature={f} version={v} onSaved={() => { refetch(); setFrameKey((k) => k + 1); }} />
      </Sheet>
    </div>
  );
}

// A section as plain text to copy: paragraphs, or a letter's parts in order.
function copyText(v) {
  if (!v) return "";
  if (typeof v === "string") return v;
  if (Array.isArray(v)) return v.filter(Boolean).join("\n\n");
  if (!("why_company" in v)) {
    // any other copy box (the insight, the short version, the follow-up note): its parts in order, lists as bullets
    const label = { subject: "Subject: ", heard: "What I heard:\n", questions: "Three questions:\n" };
    return Object.entries(v).filter(([k, x]) => typeof x === "string" || Array.isArray(x))
      .filter(([k]) => !["source", "url"].includes(k))
      .map(([k, x]) => Array.isArray(x) ? (x.filter(Boolean).length ? (label[k] || "") + x.filter(Boolean).map((y) => `- ${y}`).join("\n") : "")
        : x ? (label[k] || "") + x : "")
      .filter(Boolean).join("\n\n");
  }
  const discuss = (v.discuss || []).filter(Boolean);
  return [v.greeting, v.why_company, v.why_you, discuss.length ? "I would like to discuss:\n" + discuss.map((d) => `- ${d}`).join("\n") : "", v.next_step, v.close]
    .filter(Boolean).join("\n\n");
}

// A paragraph to say aloud: [pause] as a small mark, and their sentence in bold.
function SpokenLine({ text, line }) {
  const out = [];
  String(text).split(/(\[pause\])/i).forEach((part, i) => {
    if (/^\[pause\]$/i.test(part)) { out.push(<span key={i} className="mx-1 rounded-full border border-gold/40 px-2 align-middle text-[11px] font-bold uppercase tracking-wider text-gold">pause</span>); return; }
    const at = line ? part.indexOf(line) : -1;
    if (at < 0) { out.push(<span key={i}>{part}</span>); return; }
    out.push(<span key={i}>{part.slice(0, at)}<b className="font-semibold">{line}</b>{part.slice(at + line.length)}</span>);
  });
  return out;
}

function Spoken({ title, text, line, copy }) {
  const secs = speakSeconds(text.replace(/\[pause\]/gi, " "));
  return (
    <section className="rounded-frame border border-hairline bg-panel px-5 py-5 sm:px-7">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="display text-[19px] leading-tight">{title}</h2><p className="mt-0.5 text-[13.5px] text-ivory-70">{copy ? "Ready to copy. Nothing is sent from here." : `About ${secs} seconds, read aloud`}</p></div>
        <Button size="sm" icon={Copy} onClick={async () => { await navigator.clipboard.writeText(text); toast("Copied"); }}>Copy text</Button>
      </div>
      <div className="mt-4 max-w-[64ch] space-y-3 text-[18px] leading-[1.7] text-ivory">{text.split("\n\n").map((p, i) => <p key={i}><SpokenLine text={p} line={line} /></p>)}</div>
    </section>
  );
}

