// Outcome 3: every result you produce becomes published proof.
import { useState } from "react";
import { useNavigate } from "react-router";
import { Copy, ExternalLink } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Empty, Field, Input, Loadable, Select, Sheet, Textarea, Toggle, cx, toast } from "@/app/ui";
import { Badge, Desk, Dot, Lamp, MarginBlock, PageHead, Section } from "@/app/ui/lamp";

const PERM = { not_asked: "Anonymised", requested: "Permission asked", granted: "Client said yes to being named", refused: "Stays anonymised" };

export default function Proof() {
  const ov = useAct("proof.overview");
  const cs = useAct("case_studies.list");
  const ts = useAct("testimonials.list");
  const [open, setOpen] = useState(null);
  const link = ov.data?.link;
  const row = (c) => (
    <li key={c.id}>
      <button onClick={() => setOpen(c)} className="flex w-full items-start gap-4 px-4 py-4 text-left transition-colors hover:bg-panel-hover/50">
        <Badge agent="case_study" size={30} />
        <span className="min-w-0 flex-1">
          <span className="block text-[15.5px] font-medium text-ivory">{c.title}</span>
          <span className="mt-0.5 block text-[13.5px] text-ivory-70">{c.client_label}{c.anonymised === false && c.project_name ? ` · ${c.project_name}` : ""} · {PERM[c.named_permission] || "Anonymised"}</span>
          {c.gaps?.length > 0 && c.status === "draft" && <span className="mt-1 block text-[13px] text-gold">{c.gaps.length} thing{c.gaps.length !== 1 ? "s" : ""} to check before publishing</span>}
        </span>
        <span className={cx("flex shrink-0 items-center gap-2 pt-0.5 text-[13.5px]", c.status === "published" ? "text-teal" : "text-gold")}><Dot tone={c.status === "published" ? "teal" : "gold"} />{c.status === "published" ? "Published" : "Draft"}</span>
      </button>
    </li>
  );
  return (
    <div className="rise">
      <PageHead title="Every result becomes proof"
        line="When a project is completed your Case Study Writer drafts a case study in the client's own numbers, anonymised by default. You publish it to your proof page."
        action={link && <>
          <Button variant="secondary" icon={Copy} onClick={() => { navigator.clipboard?.writeText(link); toast("Link copied"); }}>Copy link</Button>
          <a href={link} target="_blank" rel="noreferrer" className="inline-flex h-11 items-center gap-2 rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink hover:brightness-[1.06]"><ExternalLink size={16} />Open your proof page</a>
        </>} />
      <Desk margin={<Loadable q={ov}>{(d) => <ProofPage d={d} onChange={() => ov.refetch()} />}</Loadable>}>
        <Loadable q={cs} empty={<Section title="Case studies"><Empty title="No case studies yet" line="The first one is drafted the day a project is completed." /></Section>}>
          {(rows) => {
            const drafts = rows.filter((c) => c.status === "draft");
            const done = rows.filter((c) => c.status !== "draft");
            return (
              <>
                {drafts.length > 0 && (
                  <Lamp className="mb-12">
                    <div className="flex items-baseline justify-between gap-3 border-b border-hairline px-5 py-4">
                      <h2 className="display text-[21px]">Drafts to publish ({drafts.length})</h2>
                      <span className="text-[13.5px] text-ivory-70">Case Study Writer</span>
                    </div>
                    <ul className="divide-y divide-hairline">{drafts.map(row)}</ul>
                  </Lamp>
                )}
                {done.length > 0 && <Section title="Published"><ul className="divide-y divide-hairline border-y border-hairline">{done.map(row)}</ul></Section>}
              </>
            );
          }}
        </Loadable>
        <Testimonials q={ts} />
      </Desk>
      <CaseSheet key={open?.id || "none"} c={open} onClose={() => { setOpen(null); cs.refetch(); ov.refetch(); }} />
    </div>
  );
}

function ProofPage({ d, onChange }) {
  const [headline, setHeadline] = useState(d.settings.headline || "");
  return (
    <MarginBlock title="Your proof page">
      <p className="text-[14px] text-ivory-70">{d.published} case stud{d.published !== 1 ? "ies" : "y"} and {d.testimonials} testimonial{d.testimonials !== 1 ? "s" : ""} on it, in your branding, with your enquiry form.</p>
      <div className="mt-4 grid gap-3">
        <Field label="Headline"><Input value={headline} onChange={(e) => setHeadline(e.target.value)} placeholder="Results from my clients" /></Field>
        <Field label="Enquiry form on the page">
          <Select value={d.settings.form_id || ""} onChange={async (e) => { await act("proof.settings", { form_id: e.target.value }); onChange(); }}
            options={[{ value: "", label: "Your first enquiry form" }, ...d.forms.map((f) => ({ value: f.id, label: f.name }))]} />
        </Field>
        <Button size="sm" variant="secondary" onClick={async () => { try { await act("proof.settings", { headline }); toast("Saved"); onChange(); } catch (e) { toast(e.message, "error"); } }}>Save</Button>
      </div>
    </MarginBlock>
  );
}

function CaseSheet({ c, onClose }) {
  const [f, setF] = useState(null);
  const nav = useNavigate();
  const refresh = useRefresh();
  if (!c) return null;
  const v = f || c;
  const draft = c.status === "draft";
  async function run(name, body, msg = "Saved") {
    try { await act(name, { id: c.id, ...body }); toast(msg); refresh("case_studies", "approvals"); onClose(); setF(null); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <Sheet open={!!c} onClose={() => { setF(null); onClose(); }} title={c.title} wide>
      {draft ? (
        <div className="space-y-2">
          <Field label="Title"><Input value={v.title || ""} onChange={(e) => setF({ ...v, title: e.target.value })} /></Field>
          <Field label="Who (as shown)"><Input value={v.client_label || ""} onChange={(e) => setF({ ...v, client_label: e.target.value })} /></Field>
          <Field label="The problem"><Textarea rows={3} value={v.problem || ""} onChange={(e) => setF({ ...v, problem: e.target.value })} /></Field>
          <Field label="What was done"><Textarea rows={3} value={v.what_we_did || ""} onChange={(e) => setF({ ...v, what_we_did: e.target.value })} /></Field>
          <Field label="The result, in the client's numbers (one per line)"><Textarea rows={4} value={(v.result_lines || []).join("\n")} onChange={(e) => setF({ ...v, result_lines: e.target.value.split("\n") })} /></Field>
        </div>
      ) : (
        <div className="space-y-2 text-[15px]"><p className="text-ivory-70">{c.client_label}</p><p>{c.problem}</p><p>{c.what_we_did}</p>
          <ul className="list-disc pl-5">{(c.result_lines || []).map((x, i) => <li key={i}>{x}</li>)}</ul>
          {c.published_at && <p className="text-[13px] text-ivory-35">Published {date(c.published_at)}</p>}</div>
      )}
      {c.gaps?.length > 0 && draft && <div className="mt-3 rounded-input border border-gold-deep p-3 text-[14px]">{c.gaps.map((g, i) => <p key={i}>{g}</p>)}</div>}
      <div className="mt-3 rounded-input bg-panel-raised p-3 text-[14px]">
        <b>{PERM[c.named_permission] || "Anonymised"}.</b> <span className="text-ivory-70">Naming the client needs their permission. Ask them as a client task; they say yes by marking it done.</span>
        <div className="mt-2 flex flex-wrap gap-2">
          {c.named_permission === "not_asked" && <Button size="sm" onClick={() => run("case_studies.request_permission", {}, "Asked the client")}>Ask permission to name them</Button>}
          {c.named_permission === "granted" && <Toggle on={!c.anonymised} onChange={(on) => run("case_studies.set_named", { named: on })} label="Show their name" />}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {draft && f && <Button size="sm" onClick={() => run("case_studies.update", { title: v.title, client_label: v.client_label, problem: v.problem, what_we_did: v.what_we_did, result_lines: (v.result_lines || []).filter((x) => x.trim()) })}>Save</Button>}
        {draft && <Button size="sm" variant="primary" onClick={() => run("case_studies.publish", {}, "Published")}>Publish</Button>}
        <Button size="sm" variant="quiet" onClick={() => nav(`/projects/${c.project_id}`)}>Open the project</Button>
      </div>
    </Sheet>
  );
}

function Testimonials({ q }) {
  const [f, setF] = useState({ quote: "", name: "", role: "" });
  const [add, setAdd] = useState(false);
  return (
    <Section title="In their words" right={<Button size="sm" variant="secondary" onClick={() => setAdd(!add)}>{add ? "Close" : "Add one"}</Button>}>
      {add && (
        <div className="mb-6 space-y-3 rounded-[14px] border border-hairline bg-panel-raised p-4">
          <Field label="The client's words"><Textarea rows={3} placeholder="For example, their reply to your testimonial request" value={f.quote} onChange={(e) => setF({ ...f, quote: e.target.value })} /></Field>
          <div className="grid gap-3 md:grid-cols-2"><Field label="Name as they'd like it shown"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field label="Role and company (optional)"><Input value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} /></Field></div>
          <Button size="sm" variant="primary" onClick={async () => { try { await act("testimonials.add", f); toast("Saved"); setAdd(false); setF({ quote: "", name: "", role: "" }); q.refetch(); } catch (e) { toast(e.message, "error"); } }}>Save</Button>
        </div>
      )}
      <Loadable q={q} empty={<Empty title="No testimonials yet" line="Your Case Study Writer sends the testimonial request when a project completes. Paste the reply here." />}>
        {(rows) => (
          <div className="divide-y divide-hairline border-y border-hairline">
            {rows.map((t) => (
              <figure key={t.id} className="flex flex-wrap items-start gap-x-8 gap-y-3 py-6">
                <blockquote className="display min-w-0 flex-1 basis-[420px] text-[20px] font-medium leading-snug text-ivory">“{t.quote}”
                  <figcaption className="mt-3 font-sans text-[14px] font-normal text-ivory-70">{t.name}{t.role ? `, ${t.role}` : ""}</figcaption></blockquote>
                <Toggle on={t.show} onChange={async (on) => { await act("testimonials.set_show", { id: t.id, show: on }); q.refetch(); }} label="On the proof page" />
              </figure>
            ))}
          </div>
        )}
      </Loadable>
    </Section>
  );
}
