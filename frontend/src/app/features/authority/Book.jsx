// Outcome 1: your book reaches new decision-makers every month.
import { useState } from "react";
import { useNavigate } from "react-router";
import { Upload } from "lucide-react";
import { act, fileToDataUrl, parseCsv, post, useAct, useRefresh } from "@/shared/api";
import { date, titleCase } from "@/shared/lib/format";
import { Button, Card, Empty, Field, Input, Loadable, Sheet, Tabs, Textarea, cx, toast } from "@/app/ui";
import { Badge, Desk, Dot, Ledger, MarginBlock, Numerals, PageHead, Row } from "@/app/ui/lamp";
import { sanitize } from "@/shared/lib/safeHtml";
import Prospects from "@/app/features/authority/Prospects";
import ResearchRun from "@/app/features/research/ResearchRun";

const Said = ({ tone = "muted", children }) => <span className={cx("flex items-center gap-2 whitespace-nowrap", tone === "gold" ? "text-gold" : tone === "teal" ? "text-teal" : "text-ivory-70")}><Dot tone={tone} />{children}</span>;
const STATUS_TONE = { draft: "teal", sent: "gold", opened: "gold", replied: "gold", skipped: "muted", failed: "muted" };

export default function Book() {
  const q = useAct("book.get");
  const [tab, setTab] = useState("batch");
  return (
    <div className="rise">
      <PageHead title="Your book, in new hands every month"
        line="Your Research Analyst finds the decision-makers in your niche. Your Book and PR Manager drafts a short personal note with your book for each. Nothing goes until you approve the batch." />
      <Loadable q={q}>
        {(d) => (
          <Desk margin={<BookCard d={d} onSaved={() => q.refetch()} />}>
            <Numerals className="mb-6" items={[
              { value: d.targets, label: "On your list", onClick: () => setTab("targets") },
              { value: d.this_month.sent + d.this_month.opened + d.this_month.replied, label: "Sent this month" },
              { value: d.this_month.opened + d.this_month.replied, label: "Opened" },
              { value: d.this_month.replied, label: "Replied", tone: d.this_month.replied ? "text-teal" : "text-ivory" },
            ]} />
            {!d.inbox.connected && d.inbox.sends_from && <p className="mb-3 text-[14px] text-ivory-70">No inbox is connected, so book notes go from <span className="text-ivory">{d.inbox.sends_from}</span>. Replies come back here.</p>}
            {!d.inbox.connected && !d.inbox.sends_from && (
              <div className="mb-4 flex flex-wrap items-center gap-3 rounded-[14px] border border-gold/40 bg-gold/[0.06] px-4 py-3">
                <p className="min-w-0 flex-1 text-[14.5px]"><span className="font-medium">Connect your inbox to send.</span> <span className="text-ivory-70">Book notes go only from your own Gmail or Outlook, because WhatsApp doesn't allow cold messages.</span></p>
                <Button size="sm" variant="secondary" onClick={() => (location.href = "/settings/connections")}>Connect Gmail or Outlook</Button>
              </div>
            )}
            <p className="mb-8 text-[13.5px] text-ivory-35">Up to {d.cap} notes a month. Nobody gets a second note within {d.gap_days} days. Anyone who opts out is never written to again ({d.opted_out} so far).</p>
            <Tabs value={tab} onChange={setTab} tabs={[{ value: "batch", label: "This month's notes" }, { value: "targets", label: "Your list", count: d.targets }, { value: "find", label: "Find targets" }]} />
            {tab === "batch" && <Batch month={d.month} ready={!!(d.book?.title && d.each_note_links_to)} onChange={() => q.refetch()} />}
            {tab === "targets" && <Targets onChange={() => q.refetch()} />}
            {tab === "find" && <Prospects onAdded={() => q.refetch()} />}
          </Desk>
        )}
      </Loadable>
    </div>
  );
}

function BookCard({ d, onSaved }) {
  const [b, setB] = useState({ title: d.book.title || "", link: d.book.link || "", blurb: d.book.blurb || "",
    note_subject: d.book.note_subject || "", note_body: d.book.note_body || "" });
  const [busy, setBusy] = useState(false);
  async function save(extra = {}) {
    setBusy(true);
    try { await act("book.save", { ...b, ...extra }); toast("Book saved"); onSaved(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <MarginBlock title="Your book">
      <div className="grid gap-3">
        <Field label="Title"><Input value={b.title} onChange={(e) => setB({ ...b, title: e.target.value })} placeholder="The Founder's Exit" /></Field>
        <Field label="Link to the book" hint="A page or a PDF link. Or upload the file below."><Input value={b.link} onChange={(e) => setB({ ...b, link: e.target.value })} placeholder="https://" /></Field>
      </div>
      <Field className="mt-3" label="One line about it" hint="Used in each note."><Textarea rows={2} value={b.blurb} onChange={(e) => setB({ ...b, blurb: e.target.value })} placeholder="How founders of family businesses step out of daily sales" /></Field>
      <details className="group mt-5 border-t border-hairline pt-4">
        <summary className="flex cursor-pointer list-none items-center justify-between text-[15px] font-medium">Your note<span className="text-[13px] text-gold group-open:hidden">Edit</span></summary>
        <p className="mt-1 text-[14px] text-ivory-70">The words each person receives with your book. Write <b>{"{first_name}"}</b>, <b>{"{book_title}"}</b> and <b>{"{my_name}"}</b> and each note fills them in. A link to your book and a way to say "don't write again" are added at the end. Leave it empty to use the standard note.</p>
        <Field className="mt-3" label="Subject"><Input value={b.note_subject} onChange={(e) => setB({ ...b, note_subject: e.target.value })} placeholder="A book for you, {first_name}" /></Field>
        <Field className="mt-3" label="Message"><Textarea rows={12} value={b.note_body} onChange={(e) => setB({ ...b, note_body: e.target.value })} placeholder={"Hi {first_name},\n\nI wrote {book_title}…\n\nWarmly,\n{my_name}"} /></Field>
        <p className="mt-2 text-[13px] text-ivory-70">Notes already prepared keep their words. New notes use this one.</p>
      </details>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button variant="primary" size="sm" busy={busy} onClick={() => save()}>Save</Button>
        <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-[12px] border border-hairline bg-panel px-3 text-[13.5px] font-medium hover:bg-panel-raised">
          <Upload size={14} />{d.book.upload_id ? "Replace the file" : "Upload the book (PDF)"}
          <input type="file" accept="application/pdf" className="hidden" onChange={async (e) => {
            const f = e.target.files?.[0]; if (!f) return;
            try { const r = await post("/api/upload", { data: await fileToDataUrl(f), name: f.name, kind: "book", client_visible: true }); await save({ upload_id: r.id }); }
            catch (x) { toast(x.message, "error"); }
          }} /></label>
        {d.book.upload_id && <span className="flex items-center gap-1.5 text-[13px] text-teal"><Dot tone="teal" />File uploaded</span>}
      </div>
    </MarginBlock>
  );
}

function Batch({ month, ready, onChange }) {
  const q = useAct("outreach.list", { month });
  const ap = useAct("approvals.list", { status: "pending" });
  const nav = useNavigate();
  const refresh = useRefresh();
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(false);
  const waiting = (ap.data || []).find((a) => a.action === "outreach.send_batch");
  const failed = (q.data || []).filter((n) => n.status === "failed").length;
  async function resend() {
    setBusy(true);
    try { const r = await act("outreach.send_batch", { month }); toast(r.summary); refresh("outreach", "book"); onChange(); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  const [runId, setRunId] = useState(null);
  async function prepare() {
    setBusy(true);
    try { setRunId((await act("book.draft_notes")).run_id); }
    catch (e) { toast(e.message, "error"); setBusy(false); }
  }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="ai" size="sm" busy={busy && !!runId} onClick={prepare}>Draft notes now</Button>
        {waiting && <Button size="sm" variant="primary" onClick={() => nav("/approvals")}>Review and approve the batch</Button>}
        {failed > 0 && !waiting && <Button size="sm" variant="primary" busy={busy} onClick={resend}>Send the {failed} that didn't go</Button>}
      </div>
      {runId && <ResearchRun id={runId} onDone={() => { setBusy(false); setRunId(null); q.refetch(); refresh("outreach", "approvals", "book"); onChange(); }} />}
      <Loadable q={q} empty={<Empty title="No notes this month yet" line={ready
        ? "Your Book and PR Manager drafts a note for everyone your Research Analyst adds to your list, as soon as they're added, and again on the 1st of each month."
        : "Add your book's title and a link or file above. Then your Book and PR Manager drafts a note with it for everyone on your list, by itself."} />}>
        {(rows) => (
          <Ledger>
            {rows.map((n) => <Row key={n.id} onClick={() => setOpen(n)} lead={<Badge agent="book_pr" size={28} />} title={n.name} sub={n.company || n.email}
              right={<Said tone={STATUS_TONE[n.status]}>{n.status === "draft" ? "Waiting for your OK" : n.status === "failed" ? "Didn't send" : titleCase(n.status)}</Said>} />)}
          </Ledger>
        )}
      </Loadable>
      <NoteSheet key={open?.id || "none"} n={open} onClose={() => { setOpen(null); q.refetch(); }} />
    </div>
  );
}

function NoteSheet({ n, onClose }) {
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [editing, setEditing] = useState(false);
  if (!n) return null;
  const draft = n.status === "draft" || n.status === "failed";
  async function save(extra = {}) {
    try { await act("outreach.update_note", { id: n.id, ...(editing ? { subject, body } : {}), ...extra }); toast(extra.skip ? "Skipped" : "Saved"); onClose(); }
    catch (e) { toast(e.message, "error"); }
  }
  async function replied() {
    try { const r = await act("outreach.mark_replied", { id: n.id, text: "" }); toast("Added as a lead"); onClose(); if (r.project_id) location.href = `/projects/${r.project_id}`; }
    catch (e) { toast(e.message, "error"); }
  }
  return (
    <Sheet open={!!n} onClose={onClose} title={`Note to ${n.name}`} wide>
      {editing ? (
        <div className="space-y-2"><Input value={subject} onChange={(e) => setSubject(e.target.value)} /><Textarea rows={10} value={body} onChange={(e) => setBody(e.target.value)} /></div>
      ) : (
        <div><b>{n.subject}</b><div className="prose-dark mt-2 text-[14px]" dangerouslySetInnerHTML={{ __html: sanitize(n.body) }} /></div>
      )}
      {n.added?.length > 0 && (
        <div className="mt-3 border-t border-hairline pt-2 text-[13px]">
          <span className="text-ivory-35">Added under the note when it's sent, as links:</span>
          {n.added.map((l, i) => <p key={i} className={i === n.added.length - 1 ? "text-[12px] text-ivory-35" : "text-gold underline underline-offset-2"}>{l}</p>)}
        </div>
      )}
      <p className="mt-2 text-[13px] text-ivory-35">{n.email}{n.sent_at ? ` · sent ${date(n.sent_at)}` : ""}{n.skip_reason ? ` · ${n.skip_reason}` : ""}{n.status === "failed" && n.error ? ` · ${n.error}` : ""}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {draft && !editing && <Button size="sm" onClick={() => { setSubject(n.subject); setBody(n.body); setEditing(true); }}>Edit</Button>}
        {draft && editing && <Button size="sm" variant="primary" onClick={() => save()}>Save</Button>}
        {draft && <Button size="sm" variant="quiet" onClick={() => save({ skip: true })}>Skip this person</Button>}
        {["sent", "opened"].includes(n.status) && <Button size="sm" variant="primary" onClick={replied}>They replied: add as a lead</Button>}
      </div>
    </Sheet>
  );
}

function Targets({ onChange }) {
  const [qs, setQs] = useState("");
  const q = useAct("targets.list", { q: qs });
  const [add, setAdd] = useState(false);
  const [f, setF] = useState({ name: "", email: "", company: "", role: "", why: "" });
  const [res, setRes] = useState(null);
  async function addOne() {
    try { await act("targets.add", f); toast("Added to your list"); setF({ name: "", email: "", company: "", role: "", why: "" }); setAdd(false); q.refetch(); onChange(); }
    catch (e) { toast(e.message, "error"); }
  }
  async function importFile(e) {
    const file = e.target.files?.[0]; if (!file) return;
    try { const r = await act("targets.import_csv", { rows: parseCsv(await file.text()) }); setRes(r); q.refetch(); onChange(); }
    catch (x) { toast(x.message, "error"); }
  }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Input className="max-w-xs" placeholder="Search your list" value={qs} onChange={(e) => setQs(e.target.value)} />
        <Button size="sm" onClick={() => setAdd(!add)}>Add a person</Button>
        <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-full border border-gold-deep px-4 text-[14px] font-bold"><Upload size={14} />Import CSV
          <input type="file" accept=".csv,text/csv" className="hidden" onChange={importFile} /></label>
      </div>
      <p className="text-[13px] text-ivory-35">CSV columns: name, email, company, role, why (why they'd value the book).</p>
      {res && <Card><b>Added {res.added}, skipped {res.skipped}.</b>{res.problems.map((p, i) => <p key={i} className="text-[13px] text-ivory-70">{p}</p>)}</Card>}
      {add && (
        <Card className="grid gap-2 md:grid-cols-2">
          <Input placeholder="Name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          <Input placeholder="Email" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
          <Input placeholder="Company" value={f.company} onChange={(e) => setF({ ...f, company: e.target.value })} />
          <Input placeholder="Role" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} />
          <Input className="md:col-span-2" placeholder="Why they'd value it (optional)" value={f.why} onChange={(e) => setF({ ...f, why: e.target.value })} />
          <Button variant="primary" size="sm" onClick={addOne}>Add</Button>
        </Card>
      )}
      <Loadable q={q} empty={<Empty title="Your list is empty" line="Add the decision-makers you'd like to read your book, or import a CSV." />}>
        {(d) => (
          <Ledger>
            {d.items.map((t) => <Row key={t.id} title={t.name} sub={[t.role, t.company, t.email].filter(Boolean).join(" · ")}
              right={<>{t.opt_out ? <Said tone="muted">Opted out</Said> : t.last ? <Said tone={STATUS_TONE[t.last.status]}>{titleCase(t.last.status)} · {t.last.month}</Said> : <Said tone="muted">Not written to yet</Said>}
                <button className="text-[13px] text-ivory-35 hover:text-ivory" onClick={async () => { await act("targets.update", { id: t.id, is_target: false }); q.refetch(); onChange(); }}>Remove</button></>} />)}
          </Ledger>
        )}
      </Loadable>
    </div>
  );
}
