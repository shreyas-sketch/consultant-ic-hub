import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { History, Pencil, Undo2, Upload } from "lucide-react";
import { act, fileToDataUrl, useAct, useRefresh } from "@/shared/api";
import { dt } from "@/shared/lib/format";
import { Button, Card, Chip, Kicker, Loadable, Sheet, Textarea, ThinkingDots, cx, toast } from "@/app/ui";

/** The fields shown on the brief card, in order. The rest are kept but not shown here. */
const SHOWN = ["positioning", "headline", "who", "problems", "offers", "method", "outcomes", "sponsor_sentence", "proof",
  "stop_saying", "never_claim", "pricing_rules", "constraints", "targets", "plan_90", "first_actions", "keywords"];
const TEXT = ["positioning", "headline", "sponsor_sentence", "consultant_name", "practice_name"];
const LIST = ["stop_saying", "never_claim", "pricing_rules", "constraints", "outcomes", "first_actions", "keywords"];

const isEmpty = (v) => v == null || v === "" || (Array.isArray(v) && !v.length) ||
  (typeof v === "object" && !Array.isArray(v) && Object.values(v).every(isEmpty));

/** One field's value, readable. */
export function Value({ field, v }) {
  if (isEmpty(v)) return <p className="text-[14px] text-ivory-35">Not in your document yet.</p>;
  if (typeof v === "string") return <p className={cx("text-[15px]", field === "positioning" && "font-serif text-[17px] italic")}>{v}</p>;
  if (field === "problems") return <ul className="space-y-1.5">{v.map((p, i) => <li key={i} className="border-l-2 border-gold/50 pl-3 text-[15px] italic">“{p.quote}”{p.label && <span className="ml-2 text-[12px] not-italic text-ivory-35">{p.label}</span>}</li>)}</ul>;
  if (field === "offers") return <div className="divide-y divide-hairline">{v.map((o, i) => (
    <div key={i} className="flex justify-between gap-3 py-1.5 text-[14px]"><span className="min-w-0"><b>{o.name}</b>{o.stage && <span className="text-ivory-35"> · {o.stage}</span>}{o.what && <span className="block text-ivory-70">{o.what}</span>}</span>
      <b className="tnum shrink-0 text-gold">{o.price || "No price yet"}</b></div>))}</div>;
  if (field === "who") return <div className="space-y-1 text-[14px]">
    {v.buyers?.length > 0 && <p><b>Buyers:</b> {v.buyers.join(", ")}</p>}
    {v.segments?.length > 0 && <ul className="list-disc pl-5">{v.segments.map((s, i) => <li key={i}><b>{s.name}</b>{s.priority && <span className="text-ivory-35"> ({s.priority})</span>}{s.why && ` — ${s.why}`}</li>)}</ul>}
    {v.company_size && <p><b>Company size:</b> {v.company_size}</p>}
    {v.locations?.length > 0 && <p><b>Where:</b> {v.locations.join(", ")}</p>}</div>;
  if (field === "method") return <div className="text-[14px]">{v.name && <b className="mb-1 block">{v.name}</b>}
    <div className="flex flex-wrap items-center gap-1">{(v.steps || []).map((s, i) => <span key={i} className="flex items-center gap-1"><Chip tone="teal">{s.name}</Chip>{i < v.steps.length - 1 && <span className="text-ivory-35">→</span>}</span>)}</div></div>;
  if (field === "proof") return <ul className="space-y-2 text-[14px]">{v.map((p, i) => <li key={i}><b>{p.title}</b>{p.when && <span className="text-ivory-35"> · {p.when}</span>}{p.role && <Chip className="ml-2">{p.role === "led" ? "You led" : "You contributed"}</Chip>}
    <span className="block text-ivory-70">{p.story}</span></li>)}</ul>;
  if (field === "targets") return <div className="grid grid-cols-3 gap-2 text-[14px]">{[["current", "Today"], ["six_months", "In 6 months"], ["two_years", "In 2 years"]].map(([k, l]) => <div key={k}><span className="block text-[12px] text-ivory-35">{l}</span><b className="text-gold">{v[k] || "—"}</b></div>)}</div>;
  if (field === "plan_90") return <div className="grid gap-2 md:grid-cols-3">{v.map((p, i) => <div key={i} className="rounded-input bg-panel-raised p-2.5 text-[13px]"><b className="block">{p.days} · {p.focus}</b><ul className="mt-1 list-disc pl-4 text-ivory-70">{(p.items || []).map((x, j) => <li key={j}>{x}</li>)}</ul></div>)}</div>;
  if (field === "self_scores") return <div className="text-[14px]">{v.map((s, i) => <div key={i} className="flex justify-between"><span>{s.skill}</span><b className="tnum">{s.score}/5</b></div>)}</div>;
  if (field === "keywords") return <div className="flex flex-wrap gap-1">{v.map((k, i) => <Chip key={i}>{k}</Chip>)}</div>;
  if (Array.isArray(v)) return <ul className="list-disc space-y-0.5 pl-5 text-[14px]">{v.map((x, i) => <li key={i}>{typeof x === "string" ? x : Object.values(x).filter((y) => typeof y === "string").join(" — ")}</li>)}</ul>;
  return <p className="text-[14px]">{Object.values(v).filter((y) => typeof y === "string" && y).join(" · ")}</p>;
}

/** The brief, field by field. With `onEdit`, simple fields can be changed by hand; with `onWrite`, any field by AI. */
export function BriefCard({ brief, labels, onEdit, onWrite, hideEmpty }) {
  const page = (f) => (brief.sources || []).find((s) => s.field === f || s.field.startsWith(`${f}.`))?.page;
  return (
    <div className="space-y-3">
      {SHOWN.filter((f) => labels[f] && !(hideEmpty && isEmpty(brief[f]))).map((f) => (
        <Card key={f} className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-[13px] font-bold text-ivory-70">{labels[f]}{page(f) > 0 && <span className="font-normal text-ivory-35">page {page(f)}</span>}</div>
            <div className="flex gap-1">
              {onEdit && (TEXT.includes(f) || LIST.includes(f)) && <Button size="sm" variant="quiet" icon={Pencil} onClick={() => onEdit(f)} aria-label={`Edit ${labels[f]}`}>Edit</Button>}
              {onWrite && <Button size="sm" variant="ai" onClick={() => onWrite(f)}>Write with AI</Button>}
            </div>
          </div>
          <Value field={f} v={brief[f]} />
        </Card>
      ))}
    </div>
  );
}

/** Proposed changes, before → after, each with a tick. */
export function Changes({ changes, picked, setPicked }) {
  return (
    <div className="space-y-3">
      {changes.map((c) => (
        <label key={c.field} className="block cursor-pointer rounded-input border border-hairline p-3">
          <div className="mb-2 flex items-center gap-2 text-[14px] font-bold">
            <input type="checkbox" checked={picked.includes(c.field)} onChange={(e) => setPicked(e.target.checked ? [...picked, c.field] : picked.filter((x) => x !== c.field))} />
            {c.label}{c.why && <span className="font-normal text-ivory-35">· {c.why}</span>}
          </div>
          <div className="grid gap-2 md:grid-cols-2">
            <div className="rounded-input bg-panel-raised p-2.5 opacity-70"><Kicker className="mb-1">Before</Kicker><Value field={c.field} v={c.before} /></div>
            <div className="rounded-input border border-teal/40 p-2.5"><Kicker ai className="mb-1">After</Kicker><Value field={c.field} v={c.after} /></div>
          </div>
        </label>
      ))}
    </div>
  );
}

/** Upload button that reads a niche document. Calls onRead with the brief.read answer. */
export function UploadDoc({ onRead, label = "Upload your niche document", variant = "ai" }) {
  const input = useRef(null);
  const [busy, setBusy] = useState(false);
  const [long, setLong] = useState(false);
  useEffect(() => {
    if (!busy) { setLong(false); return undefined; }
    const t = setTimeout(() => setLong(true), 75000);
    return () => clearTimeout(t);
  }, [busy]);
  async function pick(file) {
    if (!file) return;
    setBusy(true);
    try { onRead(await act("brief.read", { data_url: await fileToDataUrl(file), name: file.name })); }
    catch (e) { toast(e.message, "error"); }
    finally { setBusy(false); if (input.current) input.current.value = ""; }
  }
  return (
    <>
      <input ref={input} type="file" accept=".pdf,.md,.markdown,.txt,application/pdf,text/markdown,text/plain" className="hidden" onChange={(e) => pick(e.target.files?.[0])} />
      <Button variant={variant} icon={busy ? undefined : Upload} busy={busy} onClick={() => input.current?.click()}>{busy ? "Reading your document…" : label}</Button>
      {busy && <p className="mt-2 flex items-start gap-2 font-mono text-[13px] text-teal" role="status" aria-live="polite"><ThinkingDots />
        <span>{long ? "Still reading. Many consultants are setting up at once, so it can take a few minutes. Keep this page open." : "Reading every page. This usually takes about a minute."}</span></p>}
    </>
  );
}

/** Settings › Practice brief: see it, improve it with AI, re-upload, undo. */
export default function BriefScreen() {
  const q = useAct("brief.get");
  const refresh = useRefresh();
  const event = !!useAct("workspace.get", {}, { staleTime: 60_000 }).data?.event?.on;      // their documents are uploaded on the Event work page only
  const [ask, setAsk] = useState("");
  const [prop, setProp] = useState(null);
  const [picked, setPicked] = useState([]);
  const [busy, setBusy] = useState(false);
  const [write, setWrite] = useState(null);       // {field, label, options, notes}
  const [edit, setEdit] = useState(null);         // {field, text}
  const [history, setHistory] = useState(false);
  const done = (msg) => { toast(msg, "ai"); refresh("brief", "workspace"); };
  const showProposal = (p) => { setProp(p); setPicked((p.changes || []).map((c) => c.field)); };
  async function suggest() {
    setBusy(true);
    try { showProposal(await act("brief.suggest", { instruction: ask })); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  async function accept() {
    setBusy(true);
    try { const r = await act("brief.accept", { proposal_id: prop.proposal_id, fields: picked }); setProp(null); setAsk(""); done(`Saved as version ${r.version}. Your team uses it from their next task.`); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  async function openWrite(field) {
    setWrite({ field, label: labels[field], options: null, notes: "" });
  }
  async function runWrite() {
    setWrite((w) => ({ ...w, busy: true }));
    try { const r = await act("brief.write_field", { field: write.field, notes: write.notes }); setWrite((w) => ({ ...w, busy: false, options: r.options })); }
    catch (e) { toast(e.message, "error"); setWrite((w) => ({ ...w, busy: false })); }
  }
  async function setField(field, value) {
    try { const r = await act("brief.set", { field, value }); setWrite(null); setEdit(null); done(`Saved as version ${r.version}.`); } catch (e) { toast(e.message, "error"); }
  }
  async function undo() {
    try { const r = await act("brief.undo"); done(`Back to the previous version (saved as version ${r.version}).`); } catch (e) { toast(e.message, "error"); }
  }
  const labels = Object.fromEntries((q.data?.fields || []).map((f) => [f.field, f.label]));
  return (
    <Loadable q={q}>
      {(d) => !d.brief ? (
        <Card ai className="space-y-3">
          <Kicker ai>Practice brief</Kicker>
          <p className="text-[15px]">{event ? "Upload your Niche Recommendation in the Brain, on your 1.5Cr Consultant Blueprint page." : "Upload the niche document from your coach."} Your AI team reads it and works from it: who you serve, the problems in your clients' words, your offers, your method and what you never say.</p>
          {event ? <Link to="/event" className="inline-block font-medium text-gold hover:underline">Go to the 1.5Cr Consultant Blueprint</Link>
            : <UploadDoc onRead={() => toast("Finish setting up from the setup page.", "ai")} />}
        </Card>
      ) : (
        <div className="space-y-4">
          <Card ai className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div><Kicker ai>Improve with AI</Kicker><p className="text-[13px] text-ivory-35">Version {d.version}{d.source?.name ? ` · from ${d.source.name}` : ""}. Nothing changes until you accept.</p></div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="quiet" icon={History} onClick={() => setHistory(true)}>Versions</Button>
                {d.versions.length > 1 && <Button size="sm" variant="quiet" icon={Undo2} onClick={undo}>Undo last change</Button>}
              </div>
            </div>
            <form onSubmit={(e) => { e.preventDefault(); if (ask.trim()) suggest(); }} className="space-y-2">
              <Textarea ai rows={2} value={ask} onChange={(e) => setAsk(e.target.value)}
                placeholder="Say what to change. “Lead with insurers, not banks.” “Add my 2023 SAP rollout as a case study: …” “I now charge ₹3 lakh for the health check.”" />
              <div className="flex flex-wrap gap-2">
                <Button variant="ai" busy={busy && !prop} disabled={!ask.trim()}>Suggest the change</Button>
                {!event && <UploadDoc variant="quiet" label="Upload a revised document" onRead={(r) => r.changes ? showProposal(r) : toast("Nothing changed.", "ai")} />}
              </div>
            </form>
          </Card>
          <BriefCard brief={d.brief} labels={labels} onWrite={openWrite}
            onEdit={(f) => { const t = Array.isArray(d.brief[f]) ? d.brief[f].join("\n") : d.brief[f] || ""; setEdit({ field: f, text: t, orig: t }); }} />

          <Sheet open={!!prop} onClose={() => setProp(null)} title="Suggested changes" wide ai>
            {prop && (prop.changes.length ? <Changes changes={prop.changes} picked={picked} setPicked={setPicked} /> : <p className="text-[15px]">No change to suggest.</p>)}
            {prop?.refused?.length > 0 && <div className="mt-3 rounded-input border border-alert/40 p-3 text-[14px]">{prop.refused.map((r, i) => <p key={i}>{r}</p>)}</div>}
            {prop?.changes.length > 0 && <div className="mt-4 flex justify-end gap-2"><Button variant="quiet" onClick={() => setProp(null)}>Not now</Button><Button variant="ai" busy={busy} disabled={!picked.length} onClick={accept}>Accept {picked.length} change{picked.length === 1 ? "" : "s"}</Button></div>}
          </Sheet>

          <Sheet open={!!write} onClose={() => setWrite(null)} title={`Write with AI: ${write?.label || ""}`} wide ai>
            {write && (
              <div className="space-y-3">
                <Textarea ai rows={2} value={write.notes} onChange={(e) => setWrite({ ...write, notes: e.target.value })} placeholder="Anything to use or aim for? (optional) “Shorter.” “Mention the Jakarta turnaround.” Your own facts only." />
                <Button variant="ai" busy={write.busy} onClick={runWrite}>{write.options ? "Try again" : "Write options"}</Button>
                {write.options && !write.options.length && <p className="text-[14px] text-ivory-70">No good option this time. Add a note and try again.</p>}
                {(write.options || []).map((o, i) => (
                  <Card key={i} className="space-y-2"><Value field={write.field} v={o.value} />{o.why && <p className="text-[12px] text-ivory-35">{o.why}</p>}
                    <Button size="sm" variant="ai" onClick={() => setField(write.field, o.value)}>Use this</Button></Card>
                ))}
              </div>
            )}
          </Sheet>

          <Sheet open={!!edit} onClose={() => setEdit(null)} title={`Edit: ${edit ? labels[edit.field] : ""}`}>
            {edit && (
              <div className="space-y-3">
                <Textarea autoFocus rows={LIST.includes(edit.field) ? 6 : 4} value={edit.text} onChange={(e) => setEdit({ ...edit, text: e.target.value })} />
                {LIST.includes(edit.field) && <p className="text-[12px] text-ivory-35">One per line.</p>}
                <Button variant="primary" disabled={edit.text.trim() === edit.orig.trim()} onClick={() => setField(edit.field, LIST.includes(edit.field) ? edit.text.split("\n").map((x) => x.trim()).filter(Boolean) : edit.text.trim())}>Save</Button>
              </div>
            )}
          </Sheet>

          <Sheet open={history} onClose={() => setHistory(false)} title="Versions">
            <ul className="divide-y divide-hairline">{d.versions.map((v) => <li key={v.version} className="flex justify-between gap-3 py-2 text-[14px]"><span><b>Version {v.version}</b> · {v.note}</span><span className="shrink-0 text-ivory-35">{v.current ? "In use" : dt(v.at)}</span></li>)}</ul>
          </Sheet>
        </div>
      )}
    </Loadable>
  );
}
