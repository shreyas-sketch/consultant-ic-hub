// Outcome 1: your book reaches new decision-makers every month.
import { useState } from "react";
import { useNavigate } from "react-router";
import { Upload } from "lucide-react";
import { act, fileToDataUrl, parseCsv, post, useAct, useRefresh } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Card, Chip, Empty, Field, Input, Kicker, Loadable, PageHeader, Sheet, Tabs, Textarea, cx, toast } from "@/app/ui";
import { sanitize } from "@/shared/lib/safeHtml";
import Prospects from "@/app/features/authority/Prospects";
import ResearchRun from "@/app/features/research/ResearchRun";

const STATUS_TONE = { draft: "teal", sent: "gold", opened: "gold", replied: "gold", skipped: "muted", failed: "muted" };

export default function Book() {
  const q = useAct("book.get");
  const [tab, setTab] = useState("batch");
  return (
    <div>
      <PageHeader kicker="Authority · Outcome 1" title="Your book reaches" accent="new decision-makers every month"
        sub="Your Research Analyst finds the decision-makers in your niche and adds them to your list. Your Book and PR Manager drafts a short personal note with your book for each of them by itself. Nothing goes until you approve the batch." />
      <Loadable q={q}>
        {(d) => (
          <div className="space-y-5">
            <BookCard d={d} onSaved={() => q.refetch()} />
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {[["On your list", d.targets], ["Sent this month", d.this_month.sent + d.this_month.opened + d.this_month.replied], ["Opened", d.this_month.opened + d.this_month.replied],
                ["Replied", d.this_month.replied]].map(([l, v]) => (
                <div key={l} className="rounded-card border border-hairline bg-panel p-3"><div className="text-[12px] tracking-[0.14em] text-ivory-70">{l}</div>
                  <div className="tnum text-[24px] font-extrabold text-gold">{v}</div></div>
              ))}
            </div>
            {!d.inbox.connected && d.inbox.sends_from && <Card><span className="text-ivory-70">No inbox is connected, so book notes go from </span><b>{d.inbox.sends_from}</b><span className="text-ivory-70">. Replies come back here.</span></Card>}
            {!d.inbox.connected && !d.inbox.sends_from && <Card className="border-gold-deep"><b>Connect your inbox to send.</b> <span className="text-ivory-70">Book notes go only from your own Gmail or Outlook, because WhatsApp doesn't allow cold messages.</span>
              <div className="mt-2"><Button size="sm" onClick={() => (location.href = "/settings/connections")}>Connect Gmail or Outlook</Button></div></Card>}
            <p className="text-[13px] text-ivory-35">Up to {d.cap} notes a month. Nobody gets a second note within {d.gap_days} days. Anyone who opts out is never written to again ({d.opted_out} so far).</p>
            <Tabs value={tab} onChange={setTab} tabs={[{ value: "batch", label: "This month's notes" }, { value: "targets", label: "Your list", count: d.targets }, { value: "find", label: "Find targets" }]} />
            {tab === "batch" && <Batch month={d.month} ready={!!(d.book?.title && d.each_note_links_to)} onChange={() => q.refetch()} />}
            {tab === "targets" && <Targets onChange={() => q.refetch()} />}
            {tab === "find" && <Prospects onAdded={() => q.refetch()} />}
          </div>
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
    <Card>
      <Kicker>Your book</Kicker>
      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <Field label="Title"><Input value={b.title} onChange={(e) => setB({ ...b, title: e.target.value })} placeholder="The Founder's Exit" /></Field>
        <Field label="Link to the book" hint="A page or a PDF link. Or upload the file below."><Input value={b.link} onChange={(e) => setB({ ...b, link: e.target.value })} placeholder="https://" /></Field>
      </div>
      <Field className="mt-3" label="One line about it" hint="Used in each note."><Textarea rows={2} value={b.blurb} onChange={(e) => setB({ ...b, blurb: e.target.value })} placeholder="How founders of family businesses step out of daily sales" /></Field>
      <div className="mt-5 border-t border-hairline pt-4">
        <h3 className="text-[17px] font-bold">Your note</h3>
        <p className="mt-1 text-[14px] text-ivory-70">The words each person receives with your book. Write <b>{"{first_name}"}</b>, <b>{"{book_title}"}</b> and <b>{"{my_name}"}</b> and each note fills them in. A link to your book and a way to say "don't write again" are added at the end. Leave it empty to use the standard note.</p>
        <Field className="mt-3" label="Subject"><Input value={b.note_subject} onChange={(e) => setB({ ...b, note_subject: e.target.value })} placeholder="A book for you, {first_name}" /></Field>
        <Field className="mt-3" label="Message"><Textarea rows={12} value={b.note_body} onChange={(e) => setB({ ...b, note_body: e.target.value })} placeholder={"Hi {first_name},\n\nI wrote {book_title}…\n\nWarmly,\n{my_name}"} /></Field>
        <p className="mt-2 text-[13px] text-ivory-70">Notes already prepared keep their words. New notes use this one.</p>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button variant="primary" size="sm" busy={busy} onClick={() => save()}>Save</Button>
        <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-full border border-gold-deep px-4 text-[14px] font-bold">
          <Upload size={14} />{d.book.upload_id ? "Replace the file" : "Upload the book (PDF)"}
          <input type="file" accept="application/pdf" className="hidden" onChange={async (e) => {
            const f = e.target.files?.[0]; if (!f) return;
            try { const r = await post("/api/upload", { data: await fileToDataUrl(f), name: f.name, kind: "book", client_visible: true }); await save({ upload_id: r.id }); }
            catch (x) { toast(x.message, "error"); }
          }} /></label>
        {d.book.upload_id && <Chip tone="gold">File uploaded</Chip>}
      </div>
    </Card>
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
          <Card className="p-0">
            {rows.map((n) => (
              <button key={n.id} onClick={() => setOpen(n)} className="flex w-full items-center gap-3 border-t border-hairline px-4 py-3 text-left first:border-0 hover:bg-panel-raised">
                <span className="min-w-0 flex-1"><b className="block truncate">{n.name}</b><span className="block truncate text-[13px] text-ivory-70">{n.company || n.email}</span></span>
                <Chip tone={STATUS_TONE[n.status] || "muted"}>{n.status === "draft" ? "Waiting for your OK" : n.status === "failed" ? "Didn't send" : n.status}</Chip>
              </button>
            ))}
          </Card>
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
          <Card className="p-0">
            {d.items.map((t) => (
              <div key={t.id} className="flex items-center gap-3 border-t border-hairline px-4 py-3 first:border-0">
                <span className="min-w-0 flex-1"><b className="block truncate">{t.name}</b><span className="block truncate text-[13px] text-ivory-70">{[t.role, t.company, t.email].filter(Boolean).join(" · ")}</span></span>
                {t.opt_out ? <Chip>Opted out</Chip> : t.last ? <Chip tone={STATUS_TONE[t.last.status] || "muted"}>{t.last.status} · {t.last.month}</Chip> : <Chip>Not written to yet</Chip>}
                <button className={cx("text-[13px] font-bold text-ivory-35 hover:text-ivory")} onClick={async () => { await act("targets.update", { id: t.id, is_target: false }); q.refetch(); onChange(); }}>Remove</button>
              </div>
            ))}
          </Card>
        )}
      </Loadable>
    </div>
  );
}
