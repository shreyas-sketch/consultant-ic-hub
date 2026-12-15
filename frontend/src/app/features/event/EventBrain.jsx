// The participant's Brain: the two documents they bring (Niche Recommendation and Credibility Score), uploaded once.
// They are read in the background; every feature then fills what the participant leaves empty from them.
// Data: event.brain, event.brain_upload (backend/app/domain/event/brain_docs.py).
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Brain, Check, FileText, ShieldCheck, TriangleAlert, Upload } from "lucide-react";
import { act, fileToDataUrl, tabWorkspace, useAct } from "@/shared/api";
import { Button, ErrorCard, Skeleton, cx, toast } from "@/app/ui";
import { PageHead } from "@/app/ui/lamp";

const ACCEPT = ".pdf,.docx,.md,.markdown,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/markdown,text/plain";
const MAX_MB = 8;
const seenKey = () => `event:brain-seen:${tabWorkspace() || "me"}`;

/** Shown on its own once, on the first visit; after that it is a link in the menu and a card on the event page. */
export function brainSeen() { try { return localStorage.getItem(seenKey()) === "1"; } catch { return true; } }
function markSeen() { try { localStorage.setItem(seenKey(), "1"); } catch { /* storage off */ } }

export default function EventBrain() {
  const qc = useQueryClient();
  const q = useAct("event.brain", {}, { refetchInterval: (query) => (query.state.data?.reading ? 3000 : false) });
  useEffect(markSeen, []);
  const reading = q.data?.reading;
  useEffect(() => { if (reading === false) { qc.invalidateQueries({ queryKey: ["event.list"] }); qc.invalidateQueries({ queryKey: ["event.get"] }); } }, [reading]); // eslint-disable-line
  if (q.isLoading) return <div className="mx-auto max-w-[1080px] space-y-5"><Skeleton className="h-[120px] rounded-frame" /><div className="grid gap-5 md:grid-cols-2"><Skeleton className="h-[260px] rounded-frame" /><Skeleton className="h-[260px] rounded-frame" /></div></div>;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  const d = q.data;
  const started = d.have || d.reading;
  return (
    <div className="rise mx-auto max-w-[1080px]">
      <PageHead title="Your Brain" back={{ to: "/event", label: "My event work" }}
        line="Upload the two documents you brought. Everything you make here is written from them, so a one-line answer is enough: the rest is filled in for you." />
      <div className="grid gap-5 md:grid-cols-2">
        {d.docs.map((x) => <Slot key={x.kind} d={x} refetch={q.refetch} />)}
      </div>
      <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-3">
        <Link to="/event" className={cx("inline-flex h-12 items-center gap-2 rounded-[12px] px-5 text-[15px] font-semibold transition",
          started ? "bg-gold text-ink hover:shadow-[0_0_28px_rgb(var(--c-gold)/0.3)]" : "border border-hairline text-ivory-70 hover:text-ivory")}>
          {started ? "Go to my event work" : "Skip for now"}<ArrowRight size={17} aria-hidden /></Link>
        {d.reading && <p className="text-[14.5px] text-ivory-70">You can carry on. Reading continues while you work.</p>}
      </div>
      <p className="mt-8 flex items-start gap-2 text-[13.5px] text-ivory-70"><ShieldCheck size={16} className="mt-0.5 shrink-0" aria-hidden />
        Only your practice uses these. Your score itself is never put in a client document, and nothing is made up: a story or a number is used only if it is in your documents.</p>
    </div>
  );
}

function Slot({ d, refetch }) {
  const input = useRef(null);
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const reading = d.status === "reading";
  const locked = busy || reading;

  async function send(file) {
    if (!file || locked) return;
    if (file.size > MAX_MB * 1024 * 1024) { toast(`That file is over ${MAX_MB} MB. Save a smaller PDF and upload that.`, "error"); return; }
    setBusy(true);
    try { await act("event.brain_upload", { kind: d.kind, data_url: await fileToDataUrl(file), name: file.name }); await refetch(); }
    catch (e) { toast(e.message, "error"); }
    finally { setBusy(false); if (input.current) input.current.value = ""; }
  }

  return (
    <section aria-label={d.label}
      onDragOver={(e) => { e.preventDefault(); if (!locked) setOver(true); }} onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); send(e.dataTransfer.files?.[0]); }}
      className={cx("flex flex-col rounded-frame border bg-panel p-6 transition-colors", over ? "border-gold bg-gold/[0.06]" : d.in_use ? "border-hairline" : "border-dashed border-gold/40")}>
      <div className="flex items-start justify-between gap-3">
        <span className={cx("grid h-11 w-11 shrink-0 place-items-center rounded-full", d.in_use ? "bg-teal/15 text-teal" : "bg-gold/10 text-gold")}>
          {d.in_use ? <Check size={20} aria-hidden /> : <FileText size={20} aria-hidden />}</span>
        {locked && <span className="inline-flex h-7 items-center gap-2 rounded-full bg-teal/10 px-2.5 text-[12.5px] font-medium text-teal"><span className="pulse-dot h-1.5 w-1.5 rounded-full bg-teal" aria-hidden />{busy ? "Uploading" : "Reading"}</span>}
      </div>
      <h2 className="display mt-4 text-[24px] leading-tight">{d.label}</h2>
      <p className="mt-1 text-[14.5px] text-ivory-70">{d.line}</p>
      {d.name && <p className="mt-3 truncate text-[13.5px] text-ivory-70" title={d.name}>{d.name}</p>}

      <div role="status" aria-live="polite">
        {reading && <p className="mt-3 text-[14.5px] text-teal">Reading every page. This usually takes a minute or two.</p>}
        {d.status === "failed" && <p className="mt-3 flex items-start gap-2 text-[14.5px] text-alert"><TriangleAlert size={16} className="mt-0.5 shrink-0" aria-hidden />
          <span>{d.error}{d.in_use && " What was read before is still used."}</span></p>}
      </div>
      {!reading && d.learned.length > 0 && (
        <dl className="mt-4 space-y-3 border-t border-hairline pt-4">
          {d.learned.map((x) => <div key={x.label}><dt className="text-[12.5px] text-ivory-35">{x.label}</dt><dd className="mt-0.5 line-clamp-3 text-[14.5px] leading-snug">{x.value}</dd></div>)}
        </dl>
      )}

      <div className="mt-auto pt-5">
        <input ref={input} type="file" accept={ACCEPT} className="hidden" aria-label={`Choose your ${d.label}`} onChange={(e) => send(e.target.files?.[0])} />
        <Button variant={d.in_use ? "quiet" : "primary"} icon={Upload} busy={busy} disabled={reading} onClick={() => input.current?.click()}>
          {d.in_use ? "Upload a newer one" : `Upload your ${d.label}`}</Button>
        {!d.in_use && !locked && <p className="mt-2 text-[13px] text-ivory-35">PDF or Word, up to {MAX_MB} MB. You can also drop it here.</p>}
      </div>
    </section>
  );
}

/** On the event page: a prompt until both documents are in, then nothing (the menu has the link). */
export function BrainCard({ brain }) {
  const left = (brain?.docs || []).filter((x) => !x.in_use && x.status !== "reading");
  if (!brain || (!left.length && !brain.reading)) return null;
  return (
    <Link to="/event/brain" className="group mb-6 flex flex-col gap-4 rounded-frame border border-gold/40 bg-gold/[0.06] p-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 items-start gap-4">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-gold/10 text-gold"><Brain size={21} aria-hidden /></span>
        <div className="min-w-0">
          <p className="text-[16px] font-medium">{left.length === 2 ? "Start with your Brain" : left.length ? `Add your ${left[0].label} to your Brain` : "Your Brain is reading"}</p>
          <p className="mt-1 text-[14px] text-ivory-70">{left.length === 2 ? "Upload your Niche Recommendation and your Credibility Score. Then every form is filled from them, and a one-line answer is enough."
            : left.length ? "The more it knows about you, the less you type." : "You can carry on. What it learns is used as soon as it finishes."}</p>
        </div>
      </div>
      <span className="inline-flex h-11 shrink-0 items-center gap-2 self-start rounded-[12px] border border-gold/50 px-4 text-[14.5px] font-semibold text-gold transition group-hover:bg-gold/10 sm:self-center">
        Open my Brain<ArrowRight size={16} aria-hidden /></span>
    </Link>
  );
}
