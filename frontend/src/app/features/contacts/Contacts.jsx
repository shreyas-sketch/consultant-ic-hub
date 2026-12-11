import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { act, useAct } from "@/shared/api";
import { date, inr } from "@/shared/lib/format";
import { Search } from "lucide-react";
import { Button, Empty, Field, Input, Loadable, Sheet, toast, useDebounced } from "@/app/ui";
import { Dot, Ledger, Numerals, PageHead, Row, Section } from "@/app/ui/lamp";
import { usePageTitle } from "@/app/layout/places";

export default function Contacts() {
  const { id } = useParams();
  return id ? <Contact id={id} /> : <List />;
}

const initials = (n = "") => n.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
const Face = ({ name }) => <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-panel-hover text-[12.5px] font-semibold text-ivory-70" aria-hidden>{initials(name)}</span>;

function List() {
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const r = useAct("contacts.search", { q: dq, limit: 200 });
  const nav = useNavigate();
  return (
    <div className="rise">
      <PageHead title="Contacts" line="Leads and clients. Search by name, phone, email or company." />
      <label className="relative mb-6 block max-w-[560px]">
        <Search size={17} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ivory-35" aria-hidden />
        <span className="sr-only">Search contacts</span>
        <Input placeholder="Search by name, phone, email or company" value={q} onChange={(e) => setQ(e.target.value)} className="pl-10" />
      </label>
      <Loadable q={r} empty={<Empty title={dq ? "No one matches that" : "No contacts yet"} line={dq ? "Try part of a name, a phone number or a company." : "Contacts are added when leads come in, or by import."} />}>
        {(d) => (
          <>
            <p className="mb-2 text-[13.5px] text-ivory-70">{d.items.length === 200 ? "First 200" : d.items.length} {d.items.length === 1 ? "person" : "people"}</p>
            <Ledger>{d.items.map((c) => <Row key={c.id} lead={<Face name={c.name} />} title={c.name} sub={[c.company, c.phone, c.email].filter(Boolean).join(" · ")} onClick={() => nav(`/contacts/${c.id}`)} />)}</Ledger>
          </>
        )}
      </Loadable>
    </div>
  );
}

function Contact({ id }) {
  const q = useAct("contacts.get", { id });
  usePageTitle(q.data?.name);
  const nav = useNavigate();
  const [edit, setEdit] = useState(false);
  const [busy, setBusy] = useState(false);
  return (
    <Loadable q={q}>
      {(c) => (
        <div className="rise">
          <PageHead back={{ to: "/contacts", label: "Contacts" }} title={c.name}
            line={[c.role && c.company ? `${c.role}, ${c.company}` : c.company || c.role, c.phone, c.email].filter(Boolean).join(" · ")}
            action={<>
              <Button variant="secondary" onClick={() => setEdit(true)}>Edit</Button>
              <Button variant="primary" busy={busy} onClick={async () => { setBusy(true); try { const p = await act("projects.create", { name: `${c.name} — new project`, contact_ids: [c.id] }); nav(`/projects/${p.id}`); } catch (e) { toast(e.message, "error"); setBusy(false); } }}>New project</Button>
            </>} />
          <Numerals className="mb-10" items={[
            { value: inr(c.total_value_paise, { short: true }), label: "Total value" },
            { value: inr(c.received_paise, { short: true }), label: "Received", tone: c.received_paise ? "text-teal" : "text-ivory" },
            { value: c.messages, label: c.messages === 1 ? "Message" : "Messages" },
          ]} />
          <Section title="Work with them">
            {!c.projects.length ? <p className="border-y border-hairline py-5 text-[15px] text-ivory-70">No projects yet. Start one with New project.</p> : (
              <Ledger>{c.projects.map((p) => <Row key={p.id} title={p.name} sub={`Started ${date(p.created_at)}`}
                right={p.booked ? <span className="flex items-center gap-2 text-teal"><Dot tone="teal" />Booked</span> : null} onClick={() => nav(`/projects/${p.id}`)} />)}</Ledger>
            )}
          </Section>
          {c.enrichment?.website && <p className="text-[14px] text-teal">The Lead Manager found their website: {c.enrichment.website}</p>}
          <EditSheet open={edit} onClose={() => { setEdit(false); q.refetch(); }} c={c} />
        </div>
      )}
    </Loadable>
  );
}

function EditSheet({ open, onClose, c }) {
  const [f, setF] = useState({ name: c.name, phone: c.phone, email: c.email, company: c.company, role: c.role });
  return (
    <Sheet open={open} onClose={onClose} title="Edit contact">
      <div className="space-y-2">
        {[["name", "Name"], ["phone", "Phone"], ["email", "Email"], ["company", "Company"], ["role", "Role"]].map(([k, l]) => <Field key={k} label={l}><Input value={f[k] || ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></Field>)}
        <Button variant="primary" className="w-full" onClick={async () => { try { await act("contacts.update", { id: c.id, ...f }); toast("Saved"); onClose(); } catch (e) { toast(e.message, "error"); } }}>Save</Button>
      </div>
    </Sheet>
  );
}
