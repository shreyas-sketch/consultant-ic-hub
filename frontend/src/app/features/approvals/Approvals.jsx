import { useState } from "react";
import { useNavigate } from "react-router";
import { Mail, MessageCircle, Sparkles } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { ENGINES, employeeName } from "@/app/lib/office";
import { AgentChip, Button, Card, Chip, Empty, Input, Loadable, PageHeader, Segmented, Textarea, toast } from "@/app/ui";
import { sanitize } from "@/shared/lib/safeHtml";

/** One screen: everything an employee or automation prepared, with Approve / Edit / Skip. */
export default function Approvals() {
  const [status, setStatus] = useState("pending");
  const q = useAct("approvals.list", { status });
  return (
    <div>
      <PageHeader ai kicker="Approvals" title="Needs" accent="your OK" sub="In Draft mode nothing leaves your account until you approve it here." />
      <Segmented ai value={status} onChange={setStatus} options={[{ value: "pending", label: "Waiting" }, { value: "approved", label: "Approved" }, { value: "failed", label: "Failed" }, { value: "skipped", label: "Skipped" }, { value: "expired", label: "Expired" }]} />
      <div className="mt-4 space-y-3">
        <Loadable q={q} empty={<Empty title={status === "pending" ? "All caught up" : "Nothing here"} line={status === "pending" ? "When one of your employees drafts a reply, a nudge, a proposal or an update, it waits here for you." : ""} />}>
          {(rows) => rows.map((a) => <Item key={a.id} a={a} onDone={() => q.refetch()} />)}
        </Loadable>
      </div>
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

function Item({ a, onDone }) {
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
  return (
    <Card ai={pending} data-approval-id={a.id}>
      <div className="flex flex-wrap items-center gap-2">
        <Chip tone="teal"><Sparkles size={11} /> {who}</Chip>
        {engine && a.engine !== "office" && <Chip>{engine.short}</Chip>}
        <span className="text-[13px] text-ivory-70">{a.why}</span>
        {a.project_name && <button onClick={() => nav(`/projects/${a.project_id}`)} className="text-[13px] font-bold text-gold">{a.project_name}</button>}
        {a.auto && <Chip tone="gold">Sent on its own</Chip>}
        <span className="ml-auto text-[12px] text-ivory-35">{ago(a.created_at)}</span>
      </div>
      <div className="mt-3 rounded-input border border-hairline bg-bg/60 p-3">
        <div className="mb-1 flex items-center gap-2 text-[12px] uppercase tracking-[0.14em] text-ivory-35">
          {a.preview.channel === "whatsapp" ? <MessageCircle size={13} /> : <Mail size={13} />}{ACTION_LABEL[a.action] || a.action.replace(".", " · ").replace(/_/g, " ")}
          {a.level === "money" && <Chip tone="gold">Money</Chip>}{!edit && pending && a.agent && <AgentChip who={who} />}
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
          {!edit && EDITABLE.includes(a.action) && !masked && <Button size="sm" onClick={() => setEdit(true)}>Edit</Button>}
          {masked && <span className="self-center text-[13px] text-ivory-35">Amounts are hidden for your role, so this can be approved or skipped as it is.</span>}
          <Button size="sm" variant="quiet" busy={busy === "skip"} onClick={() => decide("skip")}>Skip</Button>
        </div>
      )}
      {failed && <p className="mt-2 text-[14px] text-alert">{a.error}</p>}
      {a.status === "approved" && a.delivered === false && <p className="mt-2 text-[14px] text-alert">Approved, but the message didn't send. Retry it from the Inbox.</p>}
    </Card>
  );
}
