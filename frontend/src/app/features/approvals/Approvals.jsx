import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { Sparkles } from "lucide-react";
import { ChannelIcon } from "@/app/ui/brands";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { ENGINES, employeeName } from "@/app/lib/office";
import { AgentChip, Button, Card, Chip, Empty, Input, Loadable, Textarea, cx, toast } from "@/app/ui";
import { Badge, PageHead } from "@/app/ui/lamp";
import { sanitize } from "@/shared/lib/safeHtml";
import { useKeys } from "@/app/layout/places";
import { ProjectPeek } from "@/app/features/projects/Peek";

/** One screen: everything an employee or automation prepared. The queue on the left, the selected draft on the right
 *  as a document, in lamplight, with Approve / Edit / Skip. J and K move, A approves, E edits, S skips. */
export default function Approvals() {
  const [status, setStatus] = useState("pending");
  const q = useAct("approvals.list", { status });
  const rows = q.data || [];
  const [at, setAt] = useState(0);
  const [peek, setPeek] = useState(null);
  const handles = useRef({});
  useEffect(() => { if (at >= rows.length && rows.length) setAt(rows.length - 1); }, [rows.length, at]);
  useEffect(() => { setAt(0); }, [status]);
  const sel = rows[at];
  const cur = sel && handles.current[sel.id];
  const move = (d) => setAt((i) => {
    const n = Math.max(0, Math.min(rows.length - 1, i + d));
    requestAnimationFrame(() => document.querySelector(`[data-row-id="${rows[n]?.id}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
    return n;
  });
  useKeys({ j: () => move(1), k: () => move(-1), a: () => cur?.approve(), e: () => cur?.edit(), s: () => cur?.skip() }, rows.length > 0);
  const tabs = [["pending", "Waiting"], ["approved", "Approved"], ["failed", "Failed"], ["skipped", "Skipped"], ["expired", "Expired"]];
  return (
    <div>
      <PageHead title="Needs your OK" line="Nothing leaves your office until you approve it here."
        action={(
          <div role="tablist" className="flex rounded-[12px] border border-hairline bg-panel p-1">
            {tabs.map(([k, l]) => (
              <button key={k} role="tab" aria-selected={status === k} onClick={() => setStatus(k)}
                className={cx("h-9 rounded-[9px] px-3.5 text-[14px] font-medium transition-colors", status === k ? "bg-panel-raised text-ivory ring-1 ring-hairline" : "text-ivory-70 hover:text-ivory")}>
                {l}{status === k && k === "pending" && rows.length > 0 && <span className="tnum ml-1.5 text-gold">{rows.length}</span>}</button>
            ))}
          </div>
        )} />
      <Loadable q={q} empty={<Empty title={status === "pending" ? "All caught up" : "Nothing here"} line={status === "pending" ? "When one of your employees drafts a reply, a nudge, a proposal or an update, it waits here for you." : ""} />}>
        {(list) => (
          <div className="grid gap-6 lg:grid-cols-[400px_minmax(0,1fr)]">
            <ul className="divide-y divide-hairline self-start overflow-hidden rounded-[16px] border border-hairline bg-panel lg:sticky lg:top-24 lg:max-h-[calc(100vh-140px)] lg:overflow-y-auto">
              {list.map((a, i) => (
                <li key={a.id} data-row-id={a.id} className="relative">
                  {i === at && <span className="absolute inset-y-0 left-0 w-[3px] bg-gold" aria-hidden />}
                  <button onClick={() => setAt(i)} aria-current={i === at ? "true" : undefined}
                    className={cx("flex w-full gap-3.5 px-4 py-4 text-left transition-colors", i === at ? "bg-panel-raised" : "hover:bg-panel-hover/60")}>
                    <Badge agent={a.agent} />
                    <span className="min-w-0 flex-1">
                      <span className="flex items-baseline justify-between gap-3">
                        <span className={cx("line-clamp-2 text-[15px] leading-snug", i === at ? "font-medium text-ivory" : "text-ivory")}>{a.preview?.subject || a.why}</span>
                        <span className="shrink-0 text-[12.5px] text-ivory-35">{ago(a.created_at)}</span>
                      </span>
                      <span className="mt-1.5 flex items-center justify-between gap-3">
                        <span className="truncate text-[13px] text-ivory-70">{[a.project_name, a.employee || (a.source === "mcp" ? "Outside assistant" : "Automation")].filter(Boolean).join(" · ")}</span>
                        <span className="shrink-0 rounded-[6px] border border-hairline px-2 py-0.5 text-[12px] text-ivory-70">{ACTION_LABEL[a.action] || "Action"}</span>
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <div className="min-w-0">
              {list.map((a, i) => (
                <div key={a.id} hidden={i !== at}>
                  <Item a={a} focused onPeek={setPeek} onFocus={() => {}} doc
                    handle={(h) => { if (h) handles.current[a.id] = h; else delete handles.current[a.id]; }} onDone={() => q.refetch()} />
                </div>
              ))}
            </div>
          </div>
        )}
      </Loadable>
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

export function Item({ a, onDone, focused, onFocus, onPeek, handle, doc }) {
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
  if (doc) {
    const isHtml = a.preview.body && /<(p|br|div|ul|ol|li|table|h[1-6]|blockquote)\b/i.test(a.preview.body);
    return (
      <div className={cx(pending && "lamp")} data-approval-id={a.id}>
        <article className={cx("overflow-hidden", pending ? "lamp-card" : "rounded-[18px] border border-hairline bg-panel")}>
          <div className="px-6 pt-6 md:px-9 md:pt-8">
            <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13.5px] text-ivory-70">
              <Badge agent={a.agent} size={24} />
              <span>Drafted by <b className="font-medium text-ivory">{who}</b></span>
              {engine && a.engine !== "office" && <span>· {engine.short}</span>}
              {a.why && <span className="text-gold">· {a.why}</span>}
              {a.project_name && <>· <button onClick={(e) => (e.metaKey || e.ctrlKey || !onPeek ? nav(`/projects/${a.project_id}`) : onPeek(a.project_id))} className="text-ivory hover:underline">{a.project_name}</button></>}
              <span className="text-ivory-35">· {ago(a.created_at)}</span>
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <span className={cx("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[13px]", a.preview.channel === "whatsapp" ? "border-teal/40 bg-teal/10 text-teal" : "border-hairline text-ivory-70")}>
                <ChannelIcon channel={a.preview.channel} size={13} />{ACTION_LABEL[a.action] || a.action.replace(".", " · ").replace(/_/g, " ")}</span>
              {a.level === "money" && <span className="rounded-full border border-gold/40 px-2.5 py-1 text-[13px] text-gold">Money</span>}
              {a.auto && <span className="rounded-full border border-gold/40 px-2.5 py-1 text-[13px] text-gold">Sent on its own</span>}
            </div>
            {edit ? (
              <div className="mt-5 space-y-3 pb-2">
                {a.preview.channel !== "whatsapp" && <Input value={subject} onChange={(e) => setSubject(e.target.value)} aria-label="Subject" />}
                <Textarea rows={12} value={body} onChange={(e) => setBody(e.target.value)} aria-label="Message" className="text-[16px] leading-relaxed" />
              </div>
            ) : (
              <>
                <h2 className="display mt-5 text-[30px] leading-tight">{a.preview.subject || a.why}</h2>
                {a.preview.amount_paise ? <p className="numeral mt-2 text-[28px] text-gold">{inr(a.preview.amount_paise)}</p> : null}
                {a.preview.body && <div className={cx("prose-dark mt-5 max-w-[68ch] text-[16.5px] leading-[1.75] text-ivory", !isHtml && "whitespace-pre-wrap")} dangerouslySetInnerHTML={{ __html: sanitize(a.preview.body) }} />}
                {a.preview.summary && <p className={cx("max-w-[68ch] whitespace-pre-wrap break-words text-[15.5px] leading-relaxed text-ivory-70", a.preview.body ? "mt-5 rounded-[12px] border border-hairline bg-bg/60 p-4" : "mt-5")}>{a.preview.summary}</p>}
                {a.preview.file_id && <button onClick={() => nav(`/files/${a.preview.file_id}`)} className="mt-4 text-[15px] font-medium text-gold hover:underline">Open the client file</button>}
              </>
            )}
          </div>
          {failed && <p className="mx-6 mt-4 text-[14px] text-alert md:mx-9">{a.error}</p>}
          {a.status === "approved" && a.delivered === false && <p className="mx-6 mt-4 text-[14px] text-alert md:mx-9">Approved, but the message didn't send. Retry it from the Inbox.</p>}
          {(pending || failed) ? (
            <div className="mt-7 border-t border-hairline bg-bg/40 px-6 py-5 md:px-9">
              <div className="flex flex-wrap items-center gap-2">
                <Button variant="primary" busy={busy === "ok"} onClick={() => decide("ok")}>{edit ? "Save and send" : failed ? "Try again" : "Approve and send"}</Button>
                {!edit && canEdit && <Button onClick={() => live.current.edit()}>Edit</Button>}
                {edit && <Button onClick={() => setEdit(false)}>Cancel</Button>}
                <Button variant="quiet" busy={busy === "skip"} onClick={() => decide("skip")}>Skip</Button>
              </div>
              {masked ? <p className="mt-3 text-[13px] text-ivory-35">Amounts are hidden for your role, so this can be approved or skipped as it is.</p>
                : <p className="mt-3 hidden text-[13px] text-ivory-35 md:block">A approve · E edit · S skip · J / K move</p>}
            </div>
          ) : <div className="pb-7" />}
        </article>
      </div>
    );
  }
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
