import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { Sparkles } from "lucide-react";
import { ChannelIcon } from "@/app/ui/brands";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { ENGINES, employeeName } from "@/app/lib/office";
import { AgentChip, Button, Card, Chip, Empty, Input, Loadable, PageHeader, Segmented, Textarea, toast } from "@/app/ui";
import { sanitize } from "@/shared/lib/safeHtml";
import { useKeys } from "@/app/layout/places";
import { ProjectPeek } from "@/app/features/projects/Peek";

/** One screen: everything an employee or automation prepared, with Approve / Edit / Skip. */
export default function Approvals() {
  const [status, setStatus] = useState("pending");
  const q = useAct("approvals.list", { status });
  // The keyboard: J and K move between decisions, A approves, E edits, S skips. Every one is a button too.
  const rows = q.data || [];
  const [at, setAt] = useState(0);
  const [peek, setPeek] = useState(null);
  const handles = useRef({});
  useEffect(() => { if (at >= rows.length && rows.length) setAt(rows.length - 1); }, [rows.length, at]);
  useEffect(() => { setAt(0); }, [status]);
  const cur = rows[at] && handles.current[rows[at].id];
  const move = (d) => setAt((i) => {
    const n = Math.max(0, Math.min(rows.length - 1, i + d));
    requestAnimationFrame(() => document.querySelector(`[data-approval-id="${rows[n]?.id}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
    return n;
  });
  useKeys({ j: () => move(1), k: () => move(-1), a: () => cur?.approve(), e: () => cur?.edit(), s: () => cur?.skip() }, rows.length > 0);
  return (
    <div>
      <PageHeader ai kicker="Approvals" title="Needs" accent="your OK" sub="In Draft mode nothing leaves your account until you approve it here." />
      {rows.length > 0 && <p className="mb-3 hidden text-[13.5px] text-ivory-70 md:block">Keys: <b>J</b> and <b>K</b> move, <b>A</b> approves, <b>E</b> edits, <b>S</b> skips. Press <b>?</b> for all of them.</p>}
      <Segmented ai value={status} onChange={setStatus} options={[{ value: "pending", label: "Waiting" }, { value: "approved", label: "Approved" }, { value: "failed", label: "Failed" }, { value: "skipped", label: "Skipped" }, { value: "expired", label: "Expired" }]} />
      <div className="mt-4 space-y-3">
        <Loadable q={q} empty={<Empty title={status === "pending" ? "All caught up" : "Nothing here"} line={status === "pending" ? "When one of your employees drafts a reply, a nudge, a proposal or an update, it waits here for you." : ""} />}>
          {(list) => list.map((a, i) => <Item key={a.id} a={a} focused={i === at} onFocus={() => setAt(i)} onPeek={setPeek}
            handle={(h) => { if (h) handles.current[a.id] = h; else delete handles.current[a.id]; }} onDone={() => q.refetch()} />)}
        </Loadable>
      </div>
      <ProjectPeek id={peek} onClose={() => setPeek(null)} />
    </div>
  );
}

const EDITABLE = ["messages.send", "updates.send", "leads.revive"];
const ACTION_LABEL = {
  "messages.send": "Message", "files.send": "Client file", "invoices.send": "Invoice", "invoices.remind": "Payment reminder", "payments.request": "Payment request",
  "client_tasks.assign": "Ask the client", "content.publish": "Post", "outreach.send_batch": "Book notes", "opportunities.send_pitch": "Pitch",
  "case_studies.publish": "Case study", "case_studies.request_permission": "Ask permission", "plans.publish": "Engagement plan", "updates.send": "Weekly update",
  "leads.revive": "Bring back a lead", "sessions.book": "Session",
};

export function Item({ a, onDone, focused, onFocus, onPeek, handle }) {
  const [edit, setEdit] = useState(false);
  // The server masks amounts ("₹ —") for roles with money hidden; an edit would send the mask, so it can only be approved as it is.
  const masked = JSON.stringify(a.preview || {}).includes("₹ —");
  const [subject, setSubject] = useState(a.args.subject || "");
  const [body, setBody] = useState(a.args.body || a.preview.body || "");
  const [busy, setBusy] = useState("");
  const nav = useNavigate();
  const refresh = useRefresh();
  const who = a.agent ? (a.employee || employeeName(a.agent)) : a.source === "mcp" ? "Outside assistant" : "Automation";
  const engine = ENGINES[a.engine];
  async function decide(kind) {
    setBusy(kind);
    try {
      const r = await act(kind === "skip" ? "approvals.skip" : "approvals.approve", { id: a.id, edits: edit ? { subject, body } : null });
      // When the send itself failed, the warning toast (from the response) says why; don't also claim it went.
      if (kind === "skip") toast("Skipped. Nothing was sent.");
      else if (r?.delivered !== false) toast("Approved and sent", "ai");
      onDone(); refresh("approvals", "home", "projects");
    } catch (e) { toast(e.message, "error"); onDone(); } finally { setBusy(""); }
  }
  const pending = a.status === "pending";
  const failed = a.status === "failed";
  const canEdit = EDITABLE.includes(a.action) && !masked;
  const live = useRef(null);
  live.current = { approve: () => (pending || failed) && !busy && decide("ok"), skip: () => (pending || failed) && !busy && decide("skip"),
    edit: () => { if (canEdit && pending) { setEdit(true); requestAnimationFrame(() => document.querySelector(`[data-approval-id="${a.id}"] textarea`)?.focus()); } } };
  useEffect(() => {
    handle({ approve: () => live.current.approve(), skip: () => live.current.skip(), edit: () => live.current.edit() });
    return () => handle(null);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Card ai={pending} data-approval-id={a.id} onMouseDown={onFocus}
      className={focused ? "ring-2 ring-gold/50 ring-offset-2 ring-offset-bg" : ""} aria-current={focused ? "true" : undefined}>
      <div className="flex flex-wrap items-center gap-2">
        <Chip tone="teal"><Sparkles size={11} /> {who}</Chip>
        {engine && a.engine !== "office" && <Chip>{engine.short}</Chip>}
        <span className="text-[13px] text-ivory-70">{a.why}</span>
        {a.project_name && <button onClick={(e) => (e.metaKey || e.ctrlKey || !onPeek ? nav(`/projects/${a.project_id}`) : onPeek(a.project_id))} className="text-[13px] font-bold text-gold">{a.project_name}</button>}
        {a.auto && <Chip tone="gold">Sent on its own</Chip>}
        <span className="ml-auto text-[12px] text-ivory-35">{ago(a.created_at)}</span>
      </div>
      <div className="mt-3 rounded-input border border-hairline bg-bg/60 p-3">
        <div className="mb-1 flex items-center gap-2 text-[12px] tracking-[0.14em] text-ivory-35">
          <ChannelIcon channel={a.preview.channel} size={13} />{ACTION_LABEL[a.action] || a.action.replace(".", " · ").replace(/_/g, " ")}
          {a.level === "money" && <Chip tone="gold">Money</Chip>}{!edit && pending && a.agent && <AgentChip who={who} agent={a.agent} />}
        </div>
        {edit ? (
          <div className="space-y-2">
            {a.preview.channel !== "whatsapp" && <Input value={subject} onChange={(e) => setSubject(e.target.value)} />}
            <Textarea rows={8} value={body} onChange={(e) => setBody(e.target.value)} />
          </div>
        ) : (
          <>
            <b className="block">{a.preview.subject}</b>
            {a.preview.amount_paise ? <p className="text-gold">{inr(a.preview.amount_paise)}</p> : null}
            {a.preview.summary && a.preview.body && <p className="mt-1 break-words text-[13px] text-ivory-70">{a.preview.summary}</p>}
            {a.preview.body && <div className={`prose-dark mt-1 text-[14px] ${/<(p|br|div|ul|ol|li|table|h[1-6]|blockquote)\b/i.test(a.preview.body) ? "" : "whitespace-pre-wrap"}`} dangerouslySetInnerHTML={{ __html: sanitize(a.preview.body) }} />}
            {!a.preview.body && a.preview.summary && <p className="mt-1 whitespace-pre-wrap break-words text-[13px] text-ivory-70">{a.preview.summary}</p>}
            {a.preview.file_id && <button onClick={() => nav(`/files/${a.preview.file_id}`)} className="mt-1 text-[14px] font-bold text-gold">Open the client file</button>}
          </>
        )}
      </div>
      {(pending || failed) && (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="primary" size="sm" busy={busy === "ok"} onClick={() => decide("ok")}>{edit ? "Save and approve" : failed ? "Try again" : "Approve"}</Button>
          {!edit && canEdit && <Button size="sm" onClick={() => live.current.edit()}>Edit</Button>}
          {masked && <span className="self-center text-[13px] text-ivory-35">Amounts are hidden for your role, so this can be approved or skipped as it is.</span>}
          <Button size="sm" variant="quiet" busy={busy === "skip"} onClick={() => decide("skip")}>Skip</Button>
        </div>
      )}
      {failed && <p className="mt-2 text-[14px] text-alert">{a.error}</p>}
      {a.status === "approved" && a.delivered === false && <p className="mt-2 text-[14px] text-alert">Approved, but the message didn't send. Retry it from the Inbox.</p>}
    </Card>
  );
}
