// The participant's Brain, at the top of the Event work page and nowhere else: the two documents they bring (Niche
// Recommendation and Credibility Score), uploaded once. They are read in the background; every feature then fills what the
// participant leaves empty from them. Data: event.brain, event.brain_upload (backend/app/domain/event/brain_docs.py).
import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Brain, Check, ChevronDown, FileText, RotateCcw, ShieldCheck, TriangleAlert, Upload } from "lucide-react";
import { useAct } from "@/shared/api";
import { Button, Skeleton, cx } from "@/app/ui";
import { MAX_MB, sendDocument, useSends } from "./brainUpload";

const ACCEPT = ".pdf,.docx,.md,.markdown,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/markdown,text/plain";

/** One document is enough, and some participants have only one. Open until the first is in; then one quiet line that opens to add the other, see what was learned or replace one. */
export default function BrainPanel() {
  const qc = useQueryClient();
  const q = useAct("event.brain", {}, { refetchInterval: (query) => (query.state.data?.reading ? 4000 : false) });
  const [open, setOpen] = useState(false);
  const sendOf = useSends();
  const reading = q.data?.reading;
  useEffect(() => { if (reading === false) { qc.invalidateQueries({ queryKey: ["event.list"] }); qc.invalidateQueries({ queryKey: ["event.get"] }); } }, [reading]); // eslint-disable-line
  if (q.isLoading) return <Skeleton className="mb-8 h-[230px] rounded-frame" />;
  if (q.error || !q.data) return (
    <p className="mb-8 rounded-frame border border-hairline bg-panel px-5 py-4 text-[14.5px] text-ivory-70">Your Brain didn't load. <button onClick={() => q.refetch()} className="font-medium text-gold hover:underline">Try again</button></p>
  );
  const d = q.data;
  const used = d.docs.filter((x) => x.in_use), missing = d.docs.filter((x) => !x.in_use);
  const sending = d.docs.some((x) => sendOf(x.kind));   // on its way, or didn't go: never folded away
  const settled = !sending && used.length > 0 && d.docs.every((x) => (x.in_use ? x.status === "ready" : x.status === "none"));
  const shown = !settled || open;
  return (
    <section id="brain" aria-label="Brain" className="mb-8 scroll-mt-24 rounded-frame border border-gold/40 bg-gold/[0.05] p-5 sm:p-6">
      <div className="flex items-start gap-4">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-gold/10 text-gold"><Brain size={21} aria-hidden /></span>
        <div className="min-w-0 flex-1">
          <h2 className="display text-[24px] leading-tight">Brain</h2>
          <p className="mt-1 text-[14.5px] text-ivory-70">{!used.length ? "Upload the document you brought. One is enough; with both, more is filled in for you. A one-line answer in a form will then do."
            : !missing.length ? "Both documents are in. Anything you leave empty, or answer in a line, is filled from them."
              : `Your ${used[0].label} is in. Anything you leave empty, or answer in a line, is filled from it. If you also have your ${missing[0].label}, add it any time.`}</p>
        </div>
        {settled && <button onClick={() => setOpen((v) => !v)} aria-expanded={open} className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-[10px] px-2.5 text-[14px] font-medium text-gold hover:bg-gold/10">
          {open ? "Close" : missing.length ? "Add the other" : "See or replace"}<ChevronDown size={16} className={cx("transition-transform", open && "rotate-180")} aria-hidden /></button>}
      </div>
      {shown && <>
        <div className="mt-5 grid gap-4 md:grid-cols-2">{d.docs.map((x) => <Slot key={x.kind} d={x} sent={sendOf(x.kind)} done={() => qc.refetchQueries({ queryKey: ["event.brain"] })} />)}</div>
        {d.reading && <p className="mt-4 text-[14px] text-ivory-70">You can start below. Reading continues while you work.</p>}
        <p className="mt-4 flex items-start gap-2 text-[13px] text-ivory-70"><ShieldCheck size={15} className="mt-0.5 shrink-0" aria-hidden />
          Only your practice uses these. Your score is never put in a client document, and no story or number is made up.</p>
      </>}
    </section>
  );
}

function Slot({ d, sent, done }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const busy = sent?.state === "sending" || sent?.state === "retrying", failed = sent?.state === "failed";
  const reading = d.status === "reading" && !busy;
  const locked = busy || reading;

  async function send(file) {
    if (!file || locked) return;
    if (input.current) input.current.value = "";   // so the same file can be chosen again
    await sendDocument({ kind: d.kind, label: d.label, file, done });
  }

  return (
    <section aria-label={d.label}
      onDragOver={(e) => { e.preventDefault(); if (!locked) setOver(true); }} onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); send(e.dataTransfer.files?.[0]); }}
      className={cx("flex flex-col rounded-card border bg-panel p-5 transition-colors", over ? "border-gold bg-gold/[0.06]" : failed ? "border-alert/60" : d.in_use ? "border-hairline" : "border-dashed border-gold/40")}>
      <div className="flex items-start justify-between gap-3">
        <span className={cx("grid h-11 w-11 shrink-0 place-items-center rounded-full", d.in_use ? "bg-teal/15 text-teal" : "bg-gold/10 text-gold")}>
          {d.in_use ? <Check size={20} aria-hidden /> : <FileText size={20} aria-hidden />}</span>
        {locked && <span className="inline-flex h-7 items-center gap-2 rounded-full bg-teal/10 px-2.5 text-[12.5px] font-medium text-teal"><span className="pulse-dot h-1.5 w-1.5 rounded-full bg-teal" aria-hidden />{sent?.state === "retrying" ? "Trying again" : busy ? "Uploading" : "Reading"}</span>}
      </div>
      <h3 className="display mt-3 text-[20px] leading-tight">{d.label}</h3>
      <p className="mt-1 text-[14.5px] text-ivory-70">{d.line}</p>
      {(sent?.file.name || d.name) && <p className="mt-3 truncate text-[13.5px] text-ivory-70" title={sent?.file.name || d.name}>{sent?.file.name || d.name}</p>}

      <div role="status" aria-live="polite">
        {reading && <p className="mt-3 text-[14.5px] text-teal">Reading every page. This usually takes a minute or two.</p>}
        {busy && <p className="mt-3 text-[14.5px] text-teal">{sent.state === "retrying" ? "The connection dropped. Trying again by itself." : "Uploading. Keep the Hub open until it's in."}</p>}
        {failed && <p className="mt-3 flex items-start gap-2 text-[14.5px] text-alert"><TriangleAlert size={16} className="mt-0.5 shrink-0" aria-hidden />
          <span><strong className="font-semibold">This didn't upload.</strong> {sent.error}{d.in_use && " What was read before is still used."}</span></p>}
        {d.status === "failed" && !sent && <p className="mt-3 flex items-start gap-2 text-[14.5px] text-alert"><TriangleAlert size={16} className="mt-0.5 shrink-0" aria-hidden />
          <span>{d.error}{d.in_use && " What was read before is still used."}</span></p>}
      </div>
      {!reading && d.learned.length > 0 && (
        <dl className="mt-4 space-y-3 border-t border-hairline pt-4">
          {d.learned.map((x) => <div key={x.label}><dt className="text-[12.5px] text-ivory-35">{x.label}</dt><dd className="mt-0.5 line-clamp-3 text-[14.5px] leading-snug">{x.value}</dd></div>)}
        </dl>
      )}

      <div className="mt-auto pt-5">
        <input ref={input} type="file" accept={ACCEPT} className="hidden" aria-label={`Choose your ${d.label}`} onChange={(e) => send(e.target.files?.[0])} />
        {failed && sent.again && <Button variant="primary" className="mb-2 mr-2" icon={RotateCcw} aria-label={`Try again: upload your ${d.label}`} onClick={() => send(sent.file)}>Try again</Button>}
        <Button variant={d.in_use || (failed && sent.again) ? "quiet" : "primary"} icon={Upload} busy={busy} disabled={locked} aria-label={`${failed ? "Choose another file for your" : d.in_use ? "Upload a newer" : "Upload your"} ${d.label}`} onClick={() => input.current?.click()}>
          {failed ? "Choose another file" : d.in_use ? "Upload a newer one" : "Upload"}</Button>
        {!d.in_use && !locked && <p className="mt-2 text-[13px] text-ivory-35">PDF or Word, up to {MAX_MB} MB. You can also drop it here.</p>}
      </div>
    </section>
  );
}
