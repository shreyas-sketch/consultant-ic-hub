// Outcome 4: you are invited to speak and write in your niche.
import { useState } from "react";
import { useNavigate } from "react-router";
import { act, useAct, useRefresh } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Card, Chip, Empty, Input, Loadable, PageHeader, Segmented, Select, Sheet, Textarea, toast } from "@/app/ui";
import { sanitize } from "@/shared/lib/safeHtml";

const KIND = { event: "Event", podcast: "Podcast", publication: "Publication" };
const ST = { idea: ["On your list", "muted"], inbound: ["New request", "gold"], pitch_drafted: ["Pitch drafted", "teal"], pitched: ["Pitched", "gold"],
  accepted: ["Accepted", "gold"], declined: ["Declined", "muted"], done: ["Done", "muted"], sending: ["Sending", "teal"] };

export default function Speaking() {
  const [filter, setFilter] = useState("");
  const q = useAct("opportunities.list", filter ? { status: filter } : {});
  const [open, setOpen] = useState(null);
  const [add, setAdd] = useState(false);
  const [busy, setBusy] = useState(false);
  async function pitchAll() {
    setBusy(true);
    try { const r = await act("agents.run", { agent: "book_pr", instruction: "Draft pitches for my speaking and writing list." }); toast(r.summary, "ai"); q.refetch(); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <div>
      <PageHeader kicker="Authority · Outcome 4" title="Invited to" accent="speak and write"
        sub="Keep a list of the events, podcasts and publications you'd like to be on. Your Book and PR Manager drafts a pitch for each and waits for your OK. Requests from your speaking form land here too." />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Button variant="primary" size="sm" onClick={() => setAdd(true)}>Add to the list</Button>
        <Button variant="ai" size="sm" busy={busy} onClick={pitchAll}>Draft pitches</Button>
      </div>
      <Segmented value={filter} onChange={setFilter} options={[{ value: "", label: "All" }, { value: "inbound", label: "Requests" }, { value: "pitch_drafted", label: "To send" },
        { value: "pitched", label: "Pitched" }, { value: "accepted", label: "Accepted" }]} />
      <div className="mt-3">
        <Loadable q={q} empty={<Empty title="Nothing here yet" line="Add an event, podcast or publication you'd like to be on. The Office never makes them up." />}>
          {(d) => (
            <div className="space-y-2">
              {d.items.map((o) => (
                <button key={o.id} onClick={() => setOpen(o)} className="flex w-full items-start gap-3 rounded-card border border-hairline bg-panel p-4 text-left hover:border-gold-deep">
                  <span className="min-w-0 flex-1"><span className="text-[12px] uppercase tracking-[0.12em] text-ivory-35">{KIND[o.kind]}{o.date ? ` · ${date(o.date)}` : ""}</span>
                    <b className="block">{o.name}</b><span className="block truncate text-[13px] text-ivory-70">{[o.organiser, o.contact_name, o.audience].filter(Boolean).join(" · ") || o.source}</span>
                    {o.follow_up_on && ["pitch_drafted", "pitched"].includes(o.status) && <span className="block text-[13px] text-gold">Follow up {date(o.follow_up_on)}</span>}</span>
                  <Chip tone={(ST[o.status] || ["", "muted"])[1]}>{(ST[o.status] || [o.status])[0]}</Chip>
                </button>
              ))}
            </div>
          )}
        </Loadable>
      </div>
      <AddSheet key={add ? "add" : "closed"} open={add} onClose={() => { setAdd(false); q.refetch(); }} />
      <OppSheet key={open?.id || "none"} o={open} onClose={() => { setOpen(null); q.refetch(); }} />
    </div>
  );
}

const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return u; } };

function AddSheet({ open, onClose, o }) {
  const [f, setF] = useState(o || { kind: "event", name: "", organiser: "", contact_name: "", contact_email: "", url: "", website: "", audience: "", date: "", notes: "" });
  const s = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <Sheet open={open} onClose={onClose} title={o ? "Edit" : "Add to your list"}>
      <div className="space-y-2">
        <Select value={f.kind} onChange={s("kind")} options={Object.entries(KIND).map(([value, label]) => ({ value, label }))} />
        <Input placeholder="Name (e.g. TiE Pune Founders Day)" value={f.name} onChange={s("name")} />
        <Input placeholder="Organiser" value={f.organiser} onChange={s("organiser")} />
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
          {o.url && <a className="font-bold text-gold hover:underline" href={o.url} target="_blank" rel="noreferrer">{o.status === "accepted" ? "See it" : "Link"}: {host(o.url)}</a>}
        </p>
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
