// Outcome 4: you are invited to speak and write in your niche.
// The Research Analyst finds podcasts, events and exhibitions on the web (opportunities.find, watched live); the Book and
// PR Manager pitches each with the consultant's book, and every pitch waits for their OK.
import { useState } from "react";
import { useNavigate } from "react-router";
import { Search } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Card, Empty, Field, Input, Loadable, Segmented, Select, Sheet, Textarea, cx, toast } from "@/app/ui";
import { Badge, Dot, Lamp, Numerals, PageHead, Section } from "@/app/ui/lamp";
import { sanitize } from "@/shared/lib/safeHtml";
import ResearchRun from "@/app/features/research/ResearchRun";

const KIND = { event: "Event", podcast: "Podcast", exhibition: "Exhibition", publication: "Publication" };
const FOUND = "found by your Research Analyst";
const ST = { idea: ["On your list", "muted"], inbound: ["New request", "gold"], pitch_drafted: ["Pitch drafted", "teal"], pitched: ["Pitched", "gold"],
  accepted: ["Accepted", "gold"], declined: ["Declined", "muted"], done: ["Done", "muted"], sending: ["Sending", "teal"] };

export default function Speaking() {
  const [filter, setFilter] = useState("");
  const q = useAct("opportunities.list", filter ? { status: filter } : {});
  const [open, setOpen] = useState(null);
  const [add, setAdd] = useState(false);
  const [busy, setBusy] = useState(false);
  const [finding, setFinding] = useState(false);
  const [runId, setRunId] = useState(null);
  const refresh = useRefresh();
  async function pitchAll() {
    setBusy(true);
    try { const r = await act("agents.run", { agent: "book_pr", instruction: "Draft pitches for my speaking and writing list." }); toast(r.summary, "ai"); q.refetch(); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  async function find() {
    setFinding(true);
    try { setRunId((await act("opportunities.find")).run_id); }
    catch (e) { toast(e.message, "error"); setFinding(false); }
  }
  const items = q.data?.items || [];
  const n = (st) => items.filter((o) => o.status === st).length;
  return (
    <div className="rise">
      <PageHead title="Invited to speak and write"
        line="Your Research Analyst finds podcasts, events and exhibitions where your buyers are. Your Book and PR Manager pitches each with your book, and every pitch waits for your OK."
        action={<>
          <Button variant="secondary" onClick={() => setAdd(true)}>Add to the list</Button>
          <Button variant="ai" icon={Search} busy={finding} onClick={find}>Find podcasts, events and exhibitions</Button>
        </>} />
      {!filter && items.length > 0 && (
        <Numerals className="mb-8" items={[
          { value: n("inbound"), label: "New requests", tone: n("inbound") ? "text-gold" : "text-ivory", onClick: () => setFilter("inbound") },
          { value: n("pitch_drafted"), label: "Pitches to send", tone: n("pitch_drafted") ? "text-gold" : "text-ivory", onClick: () => setFilter("pitch_drafted") },
          { value: n("pitched"), label: "Pitched", onClick: () => setFilter("pitched") },
          { value: n("accepted") + n("done"), label: "Accepted", tone: n("accepted") + n("done") ? "text-teal" : "text-ivory", onClick: () => setFilter("accepted") },
        ]} />
      )}
      {runId && <div className="mb-8"><ResearchRun id={runId} onDone={() => {
        setFinding(false); q.refetch(); refresh("opportunities", "approvals");
        // The pitches are drafted just after the list is ready (by the Book and PR Manager): show them as they land.
        [8, 20, 45].forEach((s) => setTimeout(() => { q.refetch(); refresh("approvals"); }, s * 1000));
      }} /></div>}
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Segmented value={filter} onChange={setFilter} options={[{ value: "", label: "All" }, { value: "idea", label: "To pitch" }, { value: "inbound", label: "Requests" },
          { value: "pitch_drafted", label: "To send" }, { value: "pitched", label: "Pitched" }, { value: "accepted", label: "Accepted" }]} />
        {n("idea") > 0 && <Button variant="quiet" size="sm" busy={busy} onClick={pitchAll}>Draft pitches for the {n("idea")} to pitch</Button>}
      </div>
      <Loadable q={q} empty={<Empty title="Nothing here yet" line="Press Find and your Research Analyst searches the web for podcasts, events and exhibitions that fit your niche, each with where it was found. Or add one you know." />}>
        {(d) => {
          const focal = filter ? [] : d.items.filter((o) => ["inbound", "pitch_drafted"].includes(o.status));
          const rest = d.items.filter((o) => !focal.includes(o));
          const row = (o) => (
            <li key={o.id}>
              <button onClick={() => setOpen(o)} className="flex w-full items-start gap-4 px-4 py-4 text-left transition-colors hover:bg-panel-hover/50">
                <span className="w-24 shrink-0 pt-0.5 text-[13px] text-ivory-70">{KIND[o.kind]}{o.date && <span className="block text-[12.5px] text-ivory-35">{date(o.date)}</span>}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[15.5px] font-medium text-ivory">{o.name}</span>
                  <span className="mt-0.5 block truncate text-[13.5px] text-ivory-70">{[o.organiser, o.contact_name, o.audience].filter(Boolean).join(" · ") || o.source}</span>
                  {o.source === FOUND && <span className="mt-0.5 flex items-center gap-1.5 text-[12.5px] text-ivory-35"><Badge agent="research" size={16} />Found by your Research Analyst{o.website ? ` · ${host(o.website)}` : ""}{o.contact_email ? "" : " · no email yet"}</span>}
                  {o.follow_up_on && ["pitch_drafted", "pitched"].includes(o.status) && <span className="mt-0.5 block text-[13px] text-gold">Follow up {date(o.follow_up_on)}</span>}
                </span>
                <Status o={o} />
              </button>
            </li>
          );
          return (
            <>
              {focal.length > 0 && (
                <Lamp className="mb-12">
                  <div className="flex items-baseline justify-between gap-3 border-b border-hairline px-5 py-4">
                    <h2 className="display text-[21px]">Waiting on you ({focal.length})</h2>
                    <span className="flex items-center gap-2 text-[13.5px] text-ivory-70"><Badge agent="book_pr" size={22} />Book and PR Manager</span>
                  </div>
                  <ul className="divide-y divide-hairline">{focal.map(row)}</ul>
                </Lamp>
              )}
              {rest.length > 0 && <Section title={focal.length ? "Everything else" : null}><ul className="divide-y divide-hairline border-y border-hairline">{rest.map(row)}</ul></Section>}
            </>
          );
        }}
      </Loadable>
      <AddSheet key={add ? "add" : "closed"} open={add} onClose={() => { setAdd(false); q.refetch(); }} />
      <OppSheet key={open?.id || "none"} o={open} onClose={() => { setOpen(null); q.refetch(); }} />
    </div>
  );
}

function Status({ o }) {
  const [t, tone] = ST[o.status] || [o.status, "muted"];
  return <span className={cx("flex shrink-0 items-center gap-2 pt-0.5 text-[13.5px]", tone === "gold" ? "text-gold" : tone === "teal" ? "text-teal" : "text-ivory-70")}><Dot tone={tone} />{t}</span>;
}

const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return u; } };

function AddSheet({ open, onClose, o }) {
  const [f, setF] = useState(o || { kind: "event", name: "", organiser: "", contact_name: "", contact_email: "", url: "", website: "", audience: "", date: "", notes: "" });
  const s = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <Sheet open={open} onClose={onClose} title={o ? "Edit" : "Add to your list"}>
      <div className="space-y-2">
        <Field label="Kind"><Select value={f.kind} onChange={s("kind")} options={Object.entries(KIND).map(([value, label]) => ({ value, label }))} /></Field>
        <Field label="Name"><Input placeholder="e.g. TiE Pune Founders Day" value={f.name} onChange={s("name")} /></Field>
        <Field label="Organiser"><Input value={f.organiser} onChange={s("organiser")} /></Field>
        <div className="grid grid-cols-2 gap-2"><Input placeholder="Contact name" value={f.contact_name} onChange={s("contact_name")} /><Input placeholder="Contact email" type="email" value={f.contact_email} onChange={s("contact_email")} /></div>
        <div className="grid grid-cols-2 gap-2"><Input placeholder="Audience" value={f.audience} onChange={s("audience")} /><Input type="date" value={f.date || ""} onChange={s("date")} /></div>
        <Input placeholder="Website (the event's, podcast's or publication's own site)" value={f.website || ""} onChange={s("website")} />
        <Input placeholder="Link (the article, episode or post about it)" value={f.url} onChange={s("url")} />
        <Textarea rows={3} placeholder="Notes" value={f.notes} onChange={s("notes")} />
        <Button variant="primary" className="w-full" onClick={async () => { try { await act("opportunities.save", f); toast("Saved"); onClose(); } catch (e) { toast(e.message, "error"); } }}>Save</Button>
      </div>
    </Sheet>
  );
}

function OppSheet({ o, onClose }) {
  const [edit, setEdit] = useState(false);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [email, setEmail] = useState("");
  const nav = useNavigate();
  const refresh = useRefresh();
  if (!o) return null;
  async function run(name, extra = {}, msg = "Done") {
    try { await act(name, { id: o.id, ...extra }); toast(msg); refresh("opportunities", "approvals"); onClose(); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <Sheet open={!!o} onClose={onClose} title={o.name} wide>
      <p className="text-[14px] text-ivory-70">{KIND[o.kind]} · {[o.organiser, o.contact_name, o.contact_email].filter(Boolean).join(" · ")}</p>
      {(o.website || o.url) && (
        <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[14px]">
          {o.website && <a className="font-bold text-gold hover:underline" href={o.website} target="_blank" rel="noreferrer">Website: {host(o.website)}</a>}
          {o.url && o.url !== o.website && <a className="font-bold text-gold hover:underline" href={o.url} target="_blank" rel="noreferrer">{o.status === "accepted" ? "See it" : o.source === FOUND ? "Where it was found" : "Link"}: {host(o.url)}</a>}
          {o.contact_page && <a className="font-bold text-gold hover:underline" href={o.contact_page} target="_blank" rel="noreferrer">How to reach them</a>}
        </p>
      )}
      {!o.contact_email && !["pitched", "accepted", "done", "declined"].includes(o.status) && (
        <div className="mt-2 space-y-1">
          <p className="text-[13px] text-ivory-70">No organiser's email yet. Add it to send the pitch from here, or use the pitch on their {o.contact_page ? "contact page" : "website"}.</p>
          <div className="flex flex-wrap gap-2"><Input className="w-64" type="email" placeholder="Organiser's email" value={email} onChange={(e) => setEmail(e.target.value)} />
            <Button size="sm" disabled={!email.trim()} onClick={() => run("opportunities.save", { kind: o.kind, name: o.name, organiser: o.organiser || "", contact_name: o.contact_name || "",
              contact_email: email.trim(), url: o.url || "", audience: o.audience || "", date: o.date || null, notes: o.notes || "" }, "Email saved")}>Save email</Button></div>
        </div>
      )}
      {o.notes && <p className="mt-2 whitespace-pre-wrap text-[14px]">{o.notes}</p>}
      {o.pitch ? (
        <Card className="mt-3">
          {edit ? <div className="space-y-2"><Input value={subject} onChange={(e) => setSubject(e.target.value)} /><Textarea rows={8} value={body} onChange={(e) => setBody(e.target.value)} />
            <Button size="sm" variant="primary" onClick={() => run("opportunities.edit_pitch", { subject, body }, "Saved")}>Save</Button></div> :
            <><b>{o.pitch.subject}</b><div className="prose-dark mt-2 text-[14px]" dangerouslySetInnerHTML={{ __html: sanitize(o.pitch.body) }} /></>}
        </Card>
      ) : <p className="mt-3 text-[14px] text-ivory-70">No pitch yet.</p>}
      {(o.history || []).length > 0 && <div className="mt-3 space-y-1 text-[13px] text-ivory-35">{o.history.map((h, i) => <div key={i}>{date(h.at)}: {h.what}</div>)}</div>}
      {["pitch_drafted", "pitched"].includes(o.status) && <div className="mt-3 flex flex-wrap items-center gap-2 text-[14px]"><span className="text-ivory-70">Follow up on</span>
        <Input className="w-44" type="date" aria-label="Follow-up date" defaultValue={o.follow_up_on || ""} onChange={(e) => e.target.value && act("opportunities.set_follow_up", { id: o.id, date: e.target.value }).then(() => { toast("Follow-up date saved"); refresh("opportunities"); }, (x) => toast(x.message, "error"))} /></div>}
      <div className="mt-3 flex flex-wrap gap-2">
        {!o.pitch && <Button size="sm" variant="ai" onClick={() => run("opportunities.draft_pitch", {}, "Pitch drafted")}>Draft a pitch</Button>}
        {o.status === "pitch_drafted" && !edit && <Button size="sm" onClick={() => { setSubject(o.pitch.subject); setBody(o.pitch.body); setEdit(true); }}>Edit pitch</Button>}
        {o.status === "pitch_drafted" && <Button size="sm" variant="primary" onClick={() => act("opportunities.queue_send", { id: o.id }).then(() => nav("/approvals"), (x) => toast(x.message, "error"))}>Approve in Approvals</Button>}
        {["pitched", "inbound"].includes(o.status) && <Button size="sm" onClick={() => run("opportunities.set_status", { status: "accepted" }, "Marked accepted")}>Accepted</Button>}
        {["pitched", "inbound", "idea", "pitch_drafted"].includes(o.status) && <Button size="sm" variant="quiet" onClick={() => run("opportunities.set_status", { status: "declined" }, "Marked declined")}>Declined</Button>}
        {o.status === "accepted" && <Button size="sm" onClick={() => run("opportunities.set_status", { status: "done" }, "Marked done")}>Done</Button>}
      </div>
      <p className="mt-3 text-[13px] text-ivory-35">Pitches go by email from your own inbox, after your OK.</p>
    </Sheet>
  );
}
