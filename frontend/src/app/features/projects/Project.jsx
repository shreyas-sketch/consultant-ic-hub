import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { Archive, Bot, CalendarDays, ChevronDown, Copy, ExternalLink, FileText, Mail, Plus, Receipt, Sparkles, Video } from "lucide-react";
import { BrandMark } from "@/app/ui/brands";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, date, dt, fromDateInput, hm, inr, istDateInput, titleCase } from "@/shared/lib/format";
import { BudgetBar, ClientTaskSheet, LogTimeSheet, TimeInvoiceSheet } from "@/app/widgets/billing";
import { useRole, useWs } from "@/app/layout/AppShell";
import { usePageActions, usePageTitle } from "@/app/layout/places";
import { BookSheet } from "@/app/features/calendar/Calendar";
import { employeeName, who as whoOf } from "@/app/lib/office";
import ClientStory from "@/app/features/projects/Story";
import { Badge, Desk, Dot, Lamp, MarginBlock, PageHead, Section } from "@/app/ui/lamp";
import { DeliveryTab, JourneyPanel, LevelPicker, PlanTab, ResearchTab, ResultsTab, UpdatesTab } from "@/app/features/projects/Journey";
import {
  AgentChip, Button, Card, Chip, Empty, ErrorCard, Field, Input, Kicker, MoneyInput, Segmented, Select, Sheet, SkeletonList, Tabs, Textarea, Toggle, cx, toast,
} from "@/app/ui";

const TAB_ALIAS = { activity: "conversation" };

export default function Project() {
  const { id } = useParams();
  const [sp, setSp] = useSearchParams();
  const tab = TAB_ALIAS[sp.get("tab")] || sp.get("tab") || "overview";
  const q = useAct("projects.get", { id });
  const ws = useWs();
  const refresh = useRefresh();
  const nav = useNavigate();
  const [archiveOpen, setArchiveOpen] = useState(false);
  const [booking, setBooking] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const pd = q.data;
  const first = pd?.contacts?.[0]?.first_name || pd?.contacts?.[0]?.name?.split(" ")[0] || "the client";
  usePageTitle(pd?.name);
  const message = () => setSp({ tab: "conversation", compose: "1" });
  // ⌘K on this page offers these first ("Send invoice to Rajesh"), and they have their own keys.
  usePageActions(pd ? [
    { label: `Send invoice to ${first}`, Icon: Receipt, keys: "i", run: () => setSp({ tab: "payments", request: "1" }) },
    { label: `Book a session with ${first}`, Icon: CalendarDays, keys: "b", run: () => setBooking(true) },
    { label: `Message ${first}`, Icon: Mail, keys: "m", run: message },
    { label: "Draft the proposal", Icon: Bot, run: async () => { try { const r = await act("agents.run", { agent: "proposal", project_id: id }); toast(r.summary, "ai"); } catch (e) { toast(e.message, "error"); } } },
  ] : []);
  if (q.isLoading) return <SkeletonList rows={6} />;
  if (q.isError) return <ErrorCard error={q.error} retry={() => q.refetch()} />;
  const p = q.data;
  const stages = ws.data?.stages || [];
  const c = p.contacts[0];
  const reload = () => refresh("projects", "threads", "invoices", "files", "payments", "tasks", "journey");
  async function moveStage(sid) {
    try { await act("projects.move_stage", { id, stage_id: sid }); reload(); } catch (e) { toast(e.message, "error"); }
  }
  async function draftProposal() {
    if (drafting) return;
    setDrafting(true);
    try { const r = await act("agents.run", { agent: "proposal", project_id: id }); toast(r.summary, "ai"); reload(); }
    catch (e) { toast(e.message, "error"); } finally { setDrafting(false); }
  }
  const openTasks = p.tasks.filter((t) => !t.done && t.audience !== "client");
  const running = p.runs.filter((r) => ["running", "waiting", "waiting_approval"].includes(r.status));
  const go = (t) => setSp({ tab: t });
  const line = [c && `${c.name}${c.company ? ` · ${c.company}` : ""}`, p.type, p.source && `came from ${p.source.toLowerCase()}`].filter(Boolean).join(" · ");

  return (
    <div className="rise">
      <PageHead className="mb-5" back={{ to: "/projects", label: "Clients" }} title={p.name} line={line}
        action={<>
          <Button variant="secondary" icon={Bot} busy={drafting} disabled={drafting} onClick={draftProposal}>{drafting ? "Drafting…" : "Draft proposal"}</Button>
          <Button variant="primary" icon={Mail} onClick={message}>Message {first}</Button>
        </>} />
      <div className="mb-8 flex flex-wrap items-center gap-2 text-[13.5px]">
        <label className="relative inline-flex h-8 items-center gap-2 rounded-full border border-hairline bg-panel pl-3 pr-1 text-ivory">
          <Dot tone="teal" /><span className="sr-only">Stage</span>
          <select value={p.stage_id} onChange={(e) => moveStage(e.target.value)} className="h-full cursor-pointer appearance-none bg-transparent pr-6 font-medium outline-none">
            {stages.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
          <ChevronDown size={13} className="pointer-events-none absolute right-2.5 text-ivory-70" aria-hidden />
        </label>
        {p.waiting_on_client && <button onClick={() => go("tasks")} className="inline-flex h-8 items-center gap-2 rounded-full border border-gold/30 bg-gold/[0.08] px-3 text-gold"><Dot />Waiting on client</button>}
        {p.booked && <span className="inline-flex h-8 items-center rounded-full border border-hairline px-3 text-ivory-70">Booked</span>}
        {p.archived && <span className="inline-flex h-8 items-center rounded-full border border-hairline px-3 text-ivory-70">Archived{p.archived_reason ? `: ${p.archived_reason}` : ""}</span>}
        {p.value_paise > 0 && <span className="numeral px-1 text-[15px] text-ivory">{inr(p.value_paise)}</span>}
        <span className="ml-auto flex flex-wrap items-center gap-1">
          <LevelPicker p={p} onChange={reload} />
          {c && <Button size="sm" variant="quiet" onClick={() => nav(`/contacts/${c.id}`)}>Contact</Button>}
          {!p.archived ? <Button size="sm" variant="quiet" icon={Archive} onClick={() => setArchiveOpen(true)}>Archive</Button> :
            <Button size="sm" variant="quiet" onClick={async () => { await act("projects.unarchive", { id }); reload(); }}>Unarchive</Button>}
        </span>
      </div>

      <BookSheet open={booking} onClose={() => setBooking(false)} contactId={c?.id} />
      <JourneyPanel p={p} />
      <div className="scroll-mt-20" id="project-tabs">
        <Tabs value={tab} onChange={go} tabs={[
          { value: "overview", label: "Overview" }, { value: "conversation", label: "Conversation" },
          { value: "plan", label: "Plan" }, { value: "delivery", label: "Delivery" }, { value: "updates", label: "Updates" },
          { value: "research", label: "Next problems" }, { value: "results", label: "Results" },
          { value: "files", label: "Files", count: p.files.length }, { value: "payments", label: "Money", count: p.invoices.length },
          { value: "notes", label: "Notes", count: p.notes.length }, { value: "tasks", label: "Tasks", count: openTasks.length },
          { value: "time", label: "Time" }, { value: "budget", label: "Budget" }, { value: "details", label: "Details" }]} />
      </div>
      <Desk className="mt-8" margin={<>
        <TeamOnClient id={id} />
        <SessionsCard p={p} onChange={reload} onBook={() => setBooking(true)} />
        <MoneyBlock p={p} onOpen={() => go("payments")} />
        {tab !== "overview" && tab !== "tasks" && openTasks.length > 0 && <MarginBlock title="Open tasks"><TaskList tasks={openTasks} onChange={reload} /></MarginBlock>}
        {p.budget && <MarginBlock title="Budget" right={<button className="text-[13.5px] text-gold" onClick={() => go("budget")}>Details</button>}><BudgetBar b={p.budget} /></MarginBlock>}
        {p.portal_url && <MarginBlock title="Client portal"><PortalBox p={p} onChange={reload} /></MarginBlock>}
        <MarginBlock title="Automations running">
          {running.length ? running.map((r) => <div key={r.id} className="mt-2 text-[14px]"><span className="font-medium">{r.name}</span> <span className="text-ivory-35">{r.status.replace("_", " ")}</span></div>) : <p className="text-[14px] text-ivory-70">None right now.</p>}
          <WhyButton p={p} />
        </MarginBlock>
      </>}>
        {tab === "overview" && (
          <>
            <WaitingOnYou p={p} tasks={openTasks} onTasks={() => go("tasks")} />
            <ClientStory p={p} onTab={(t) => { go(t); requestAnimationFrame(() => document.getElementById("project-tabs")?.scrollIntoView({ behavior: "smooth", block: "start" })); }} />
            <Section title="Latest" right={<button onClick={() => go("conversation")} className="text-[13.5px] text-gold hover:text-gold-light">Everything, and reply</button>}>
              <Activity items={p.activity.slice(0, 6)} />
            </Section>
          </>
        )}
        {tab === "conversation" && (
          <>
            {(() => { const last = calls(p)[0]; return last ? <div className="mb-3"><CallRecord s={last} /></div> : null; })()}
            <Composer p={p} onSent={reload} />
            <Activity items={p.activity} />
          </>
        )}
        {tab === "plan" && <PlanTab p={p} />}
        {tab === "delivery" && <DeliveryTab p={p} />}
        {tab === "updates" && <UpdatesTab p={p} />}
        {tab === "research" && <ResearchTab p={p} />}
        {tab === "results" && <ResultsTab p={p} />}
        {tab === "files" && <FilesTab p={p} onChange={reload} />}
        {tab === "tasks" && <TasksTab p={p} onChange={reload} />}
        {tab === "time" && <TimeTab p={p} onChange={reload} />}
        {tab === "budget" && <BudgetTab p={p} onChange={reload} />}
        {tab === "payments" && <PaymentsTab p={p} onChange={reload} />}
        {tab === "notes" && <NotesTab p={p} onChange={reload} />}
        {tab === "details" && <DetailsTab p={p} onChange={reload} />}
      </Desk>
      <ArchiveSheet open={archiveOpen} onClose={() => setArchiveOpen(false)} p={p} reasons={ws.data?.settings?.lost_reasons || []} onDone={reload} />
    </div>
  );
}

/** The focal point of a client: everything waiting on the principal, in lamplight. */
function WaitingOnYou({ p, tasks, onTasks }) {
  const j = useAct("journey.get", { project_id: p.id }).data;
  const nav = useNavigate();
  const items = j?.waiting || [];
  const seen = new Set(items.filter((w) => w.kind === "task").map((w) => w.id));
  const later = tasks.filter((t) => !seen.has(t.id)).slice(0, 4);
  if (!items.length && !later.length) {
    return <Section title="Waiting on you"><p className="border-y border-hairline py-5 text-[15px] text-ivory-70">Nothing. Your team has this client in hand.</p></Section>;
  }
  const lead = (w) => (w.agent || w.kind === "findings") ? <Badge agent={w.agent || "research"} size={32} /> : <span className="grid h-8 w-8 shrink-0 place-items-center rounded-[9px] bg-panel-hover text-[11px] font-semibold text-ivory-70" aria-hidden>{w.kind === "task" ? "YOU" : "✓"}</span>;
  const sub = (w) => w.kind === "approval" ? w.who : w.kind === "task" ? `Your task${w.due ? ` · due ${date(w.due)}` : ""}` : w.kind === "countersign" ? "Needs your signature" : "From the Research Analyst";
  return (
    <Lamp className="mb-12">
      <div className="flex items-baseline justify-between gap-3 border-b border-hairline px-5 py-4">
        <h2 className="display text-[21px] leading-tight">Waiting on you ({items.length + later.length})</h2>
        {items.some((w) => w.overdue) ? <span className="flex items-center gap-2 text-[13.5px] text-alert"><Dot tone="alert" />Overdue</span>
          : items.length > 0 && <span className="flex items-center gap-2 text-[13.5px] text-gold"><Dot />Needs attention</span>}
      </div>
      <ul className="divide-y divide-hairline">
        {items.map((w) => (
          <li key={`${w.kind}:${w.id}`} className="flex items-center gap-4 px-5 py-3.5">
            {lead(w)}
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[15.5px] text-ivory">{w.text}</span>
              <span className="mt-0.5 block truncate text-[13.5px] text-ivory-70">{sub(w)}</span>
            </span>
            {w.kind === "task" ? <span className={cx("shrink-0 text-[13.5px]", w.overdue ? "text-alert" : "text-gold")}>{w.overdue ? "Overdue" : w.due ? `Due ${date(w.due)}` : ""}</span>
              : <Button size="sm" variant="secondary" onClick={() => w.link ? nav(w.link) : onTasks()}>Review</Button>}
          </li>
        ))}
        {later.map((t) => (
          <li key={t.id}>
            <button onClick={onTasks} className="flex w-full items-center gap-4 px-5 py-3.5 text-left hover:bg-panel-hover/50">
              {lead({ kind: "task" })}
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[15.5px] text-ivory">{t.title}</span>
                <span className="mt-0.5 block truncate text-[13.5px] text-ivory-70">Your task{t.due_at ? ` · due ${date(t.due_at)}` : ""}</span>
              </span>
              {t.due_at && <span className="shrink-0 text-[13.5px] text-ivory-70">{date(t.due_at)}</span>}
            </button>
          </li>
        ))}
      </ul>
    </Lamp>
  );
}

/** Which employees have worked for this client, latest first, and what each last did. */
function TeamOnClient({ id }) {
  const q = useAct("agents.runs", { project_id: id, limit: 30 });
  const seen = new Map();
  for (const r of q.data || []) if (!["chat", "setup"].includes(r.agent) && !seen.has(r.agent)) seen.set(r.agent, r);
  const rows = [...seen.values()].slice(0, 5);
  if (!rows.length) return null;
  const tone = (st) => (["failed", "stopped", "partial"].includes(st) ? "text-alert" : st === "waiting_approval" || st === "running" ? "text-gold" : "text-ivory-70");
  return (
    <MarginBlock title="Your team on this client">
      <ul className="divide-y divide-hairline">
        {rows.map((r) => (
          <li key={r.agent}>
            <Link to={`/agents/${r.agent}`} className="flex items-center gap-3 py-3 hover:opacity-90">
              <Badge agent={r.agent} size={30} pulse={r.status === "running"} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[14.5px] text-ivory">{employeeName(r.agent)}</span>
                <span className={cx("block truncate text-[13px]", tone(r.status))} title={r.summary}>{r.summary || r.status.replace("_", " ")} · {ago(r.created_at)}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </MarginBlock>
  );
}

function MoneyBlock({ p, onOpen }) {
  const live = p.invoices.filter((i) => !["draft", "void", "cancelled"].includes(i.status));
  const invoiced = live.reduce((a, i) => a + (i.totals?.total || 0), 0);
  const due = live.filter((i) => ["sent", "partially_paid", "overdue"].includes(i.status)).reduce((a, i) => a + (i.totals?.due || 0), 0);
  return (
    <MarginBlock title="Money" right={<button onClick={onOpen} className="text-[13.5px] text-gold hover:text-gold-light">Invoices</button>}>
      {!live.length ? <p className="text-[14px] text-ivory-70">Nothing invoiced yet.</p> : (
        <dl className="space-y-2.5 text-[14.5px]">
          <div className="flex justify-between"><dt className="text-ivory-70">Invoiced</dt><dd className="numeral">{inr(invoiced)}</dd></div>
          <div className="flex justify-between"><dt className="text-ivory-70">Paid</dt><dd className="numeral text-teal">{inr(invoiced - due)}</dd></div>
          <div className="flex justify-between border-t border-hairline pt-2.5"><dt className={due ? "text-gold" : "text-ivory-70"}>Still to come</dt><dd className={cx("numeral", due ? "text-gold" : "")}>{inr(due)}</dd></div>
        </dl>
      )}
    </MarginBlock>
  );
}

function PortalBox({ p, onChange }) {
  return (
    <div className="mt-2 space-y-2 text-[14px]">
      <div className="flex items-center gap-2"><span className="truncate text-ivory-70">{p.portal_url}</span>
        <button onClick={() => { navigator.clipboard?.writeText(p.portal_url); toast("Link copied"); }} aria-label="Copy"><Copy size={14} /></button></div>
      <Toggle on={p.portal_link_on} onChange={async (v) => { await act("projects.update", { id: p.id, portal_link_on: v }); onChange(); }} label="Include the portal link in files and emails" />
    </div>
  );
}

function WhyButton({ p }) {
  const autos = useAct("automations.list");
  const [res, setRes] = useState(null);
  const [aid, setAid] = useState("");
  return (
    <div className="mt-3 border-t border-hairline pt-3">
      <div className="text-[13px] font-bold text-ivory-70">Why didn't this run?</div>
      <div className="mt-1 flex gap-2">
        <select className="min-w-0 flex-1 rounded-input border border-hairline bg-panel px-2 py-2 text-[13px]" value={aid} onChange={(e) => setAid(e.target.value)}>
          <option value="">Pick an automation</option>{(autos.data || []).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select>
        <Button size="sm" disabled={!aid} onClick={async () => setRes(await act("automations.why", { automation_id: aid, project_id: p.id }))}>Check</Button>
      </div>
      {res && <p className="mt-2 text-[14px]">{res.text}</p>}
    </div>
  );
}

function actorLabel(a) {
  if (!a || a === "system") return "";
  return whoOf(a);
}

function Activity({ items }) {
  if (!items.length) return <p className="mt-4 text-ivory-70">Nothing yet.</p>;
  return (
    <div className="mt-4 space-y-0">
      {items.map((a) => {
        const who = actorLabel(a.actor);
        const ai = a.actor?.startsWith("agent:");
        return (
          <div key={a.id} className="flex gap-3 border-l border-hairline py-2.5 pl-4">
            <span className={cx("-ml-[21px] mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full border-2 border-bg", ai ? "bg-teal" : a.client_visible ? "bg-gold" : "bg-hairline")} />
            <div className="min-w-0 flex-1">
              <div className="text-[14px]">{who && <b className={ai ? "text-teal" : "text-ivory-70"}>{who}: </b>}{a.text}</div>
              {a.meta?.changes?.length > 0 && <ul className="mt-1 list-disc pl-5 text-[13px] text-ivory-70">{a.meta.changes.map((x, i) => <li key={i}>{x}</li>)}</ul>}
              <div className="text-[12px] text-ivory-35">{dt(a.at)}{a.client_visible ? " · client can see this" : ""}</div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Composer({ p, onSent }) {
  const thread = useAct("threads.get", { project_id: p.id });
  const [ch, setCh] = useState(p.contacts[0]?.email ? "email" : "whatsapp");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [tpl, setTpl] = useState("");
  const [drafted, setDrafted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);
  const [dir, setDir] = useState("");
  const [open, setOpen] = useState(false);
  const [sp, setSp] = useSearchParams();
  const box = useMemo(() => ({ current: null }), []);
  useEffect(() => {
    if (sp.get("compose") !== "1") return;
    setOpen(true);
    setSp((x) => { x.delete("compose"); return x; }, { replace: true });
    requestAnimationFrame(() => box.current?.scrollIntoView({ behavior: "smooth", block: "center" }));
  }, [sp]); // eslint-disable-line react-hooks/exhaustive-deps
  const windowOpen = thread.data?.whatsapp_window_open;
  async function draft() {
    setAiBusy(true);
    try { const r = await act("messages.draft", { project_id: p.id, direction: dir, channel: ch }); setSubject(r.subject); setBody(r.body); setDrafted(true); }
    catch (e) { toast(e.message, "error"); } finally { setAiBusy(false); }
  }
  async function send() {
    setBusy(true);
    try {
      const html = ch === "email" ? (body.includes("<") ? body : body.split("\n\n").map((x) => `<p>${x.replace(/\n/g, "<br>")}</p>`).join("")) : body;
      await act("messages.send", ch === "whatsapp" && !windowOpen ? { project_id: p.id, channel: "whatsapp", wa_template: tpl || "general_update", wa_params: [p.contacts[0]?.first_name || "", body] }
        : { project_id: p.id, channel: ch, subject, body: html });
      setSubject(""); setBody(""); setDrafted(false); setOpen(false); toast("Sent"); onSent(); thread.refetch();
    } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  if (!p.contacts.length) return <Card className="text-ivory-70">Add a client in Details to start messaging.</Card>;
  return (
    <Card ref={(el) => { box.current = el; }}>
      {!open ? (
        <button onClick={() => setOpen(true)} className="flex w-full items-center gap-3 text-left text-ivory-70"><Mail size={18} /> Write to {p.contacts[0].name}…</button>
      ) : (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Segmented value={ch} onChange={setCh} options={[{ value: "email", label: <span className="flex items-center gap-1"><Mail size={14} />Email</span> }, { value: "whatsapp", label: <span className="flex items-center gap-1"><BrandMark brand="whatsapp" size={14} />WhatsApp</span> }]} />
            {drafted && <AgentChip />}
          </div>
          {ch === "whatsapp" && !windowOpen && <p className="text-[13px] text-ivory-70">WhatsApp only allows free text within 24 hours of the client's last message. This goes as the approved "update" template.</p>}
          {ch === "email" && <Input placeholder="Subject" value={subject} onChange={(e) => { setSubject(e.target.value); setDrafted(false); }} />}
          <Textarea placeholder="Message" value={body.replace(/<\/p><p>/g, "\n\n").replace(/<\/?p>/g, "").replace(/<br>/g, "\n")} onChange={(e) => { setBody(e.target.value); setDrafted(false); }} rows={6} />
          <div className="ai flex flex-wrap items-center gap-2 rounded-input border border-teal/30 p-2">
            <input className="min-w-0 flex-1 bg-transparent px-1 font-mono text-[14px] placeholder:text-ivory-35 focus:outline-none" placeholder="One line of direction for the AI draft (optional)" value={dir} onChange={(e) => setDir(e.target.value)} />
            <Button size="sm" variant="ai" busy={aiBusy} onClick={draft}>AI draft</Button>
          </div>
          <div className="flex justify-end gap-2"><Button variant="quiet" size="sm" onClick={() => setOpen(false)}>Cancel</Button><Button variant="primary" size="sm" busy={busy} disabled={!body.trim()} onClick={send}>Send</Button></div>
          <input type="hidden" value={tpl} onChange={(e) => setTpl(e.target.value)} />
        </div>
      )}
    </Card>
  );
}

function FilesTab({ p, onChange }) {
  const nav = useNavigate();
  const tpls = useAct("templates.list", { kind: "file" });
  const ups = useAct("uploads.list", { project_id: p.id });
  const [open, setOpen] = useState(false);
  async function create(template_id) {
    try { const f = await act("files.create_from_template", { project_id: p.id, template_id }); nav(`/files/${f.id}`); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <div className="space-y-3">
      <div className="flex gap-2"><Button variant="primary" size="sm" icon={Plus} onClick={() => setOpen(true)}>New client file</Button></div>
      {!p.files.length && <Empty title="No client files yet" line="Proposals, contracts, invoices and questionnaires go here." />}
      {p.files.map((f) => (
        <Card key={f.id} className="flex items-center gap-3">
          <FileText size={18} className="text-gold" />
          <button className="min-w-0 flex-1 text-left" onClick={() => nav(`/files/${f.id}`)}><b className="block truncate">{f.title}</b>
            <span className="text-[13px] text-ivory-70">{titleCase(f.status)}{f.version ? ` · version ${f.version}` : ""}{f.sent_at ? ` · sent ${date(f.sent_at)}` : ""}</span>
            {Object.values(f.awaiting_countersign || {}).some(Boolean) && <span className="block text-[13px] font-bold text-gold">Client signed: waiting for your countersignature</span>}</button>
          <StatusChip s={f.status} />
          {f.status === "completed"
            ? <Button size="sm" onClick={async () => { try { await act("files.reopen", { id: f.id }); toast("Reopened. The client can change their answers."); onChange(); } catch (e) { toast(e.message, "error"); } }}>Reopen</Button>
            : f.sent_at && <Button size="sm" variant="ghost" onClick={async () => { try { await act("files.mark_complete", { id: f.id }); toast("Marked complete."); onChange(); } catch (e) { toast(e.message, "error"); } }}>Mark complete</Button>}
        </Card>
      ))}
      {(ups.data || []).length > 0 && <Kicker className="pt-3">Documents</Kicker>}
      {(ups.data || []).map((u) => (
        <a key={u.id} href={`/api/uploads/${u.id}`} target="_blank" rel="noreferrer" className="flex items-center gap-3 rounded-input border border-hairline bg-panel px-4 py-3">
          <FileText size={16} /><span className="min-w-0 flex-1 truncate">{u.name}</span>{u.by_client && <Chip>From client</Chip>}<ExternalLink size={14} />
        </a>
      ))}
      <Sheet open={open} onClose={() => setOpen(false)} title="New client file">
        <div className="space-y-1">
          <button onClick={() => create(null)} className="w-full rounded-input px-3 py-3 text-left font-bold hover:bg-panel-raised">Blank file</button>
          {(tpls.data || []).map((t) => <button key={t.id} onClick={() => create(t.id)} className="w-full rounded-input px-3 py-3 text-left hover:bg-panel-raised">{t.name}</button>)}
        </div>
      </Sheet>
    </div>
  );
}

export function StatusChip({ s }) {
  const tone = { draft: "muted", scheduled: "muted", sent: "ivory", viewed: "ivory", completed: "gold" }[s] || "muted";
  return <Chip tone={tone}>{titleCase(s)}</Chip>;
}

function TaskList({ tasks, onChange }) {
  return (
    <div className="mt-1">
      {tasks.map((t) => (
        <label key={t.id} className="flex min-h-[44px] items-center gap-3 border-t border-hairline py-2 first:border-0">
          <input type="checkbox" checked={t.done} onChange={async () => { await act("tasks.complete", { id: t.id }); onChange(); }} />
          <span className={cx("min-w-0 flex-1 text-[14px]", t.done && "text-ivory-35 line-through")}>{t.title}
            {t.due_at && <span className={cx("block text-[12px]", new Date(t.due_at) < new Date() && !t.done ? "text-alert" : "text-ivory-35")}>{dt(t.due_at)}</span>}</span>
          {t.created_by?.startsWith("agent:") && <Sparkles size={13} className="text-teal" />}
        </label>
      ))}
    </div>
  );
}

function TasksTab({ p, onChange }) {
  const [title, setTitle] = useState("");
  const [due, setDue] = useState(istDateInput());
  const [est, setEst] = useState("");
  const [ask, setAsk] = useState(false);
  const tl = useAct("tasks.list", { scope: "all", project_id: p.id });
  const ct = useAct("client_tasks.list", { project_id: p.id, status: "all" });
  const tpls = useAct("task_templates.list");
  const reloadAll = () => { tl.refetch(); ct.refetch(); onChange(); };
  async function add() {
    if (!title.trim()) return;
    try { await act("tasks.create", { title, project_id: p.id, due_at: fromDateInput(due, 18), estimate_hours: est ? Number(est) : null }); setTitle(""); setEst(""); reloadAll(); } catch (e) { toast(e.message, "error"); }
  }
  const team = (tl.data || []).filter((t) => t.audience !== "client");
  return (
    <div className="space-y-5">
      <div>
        <div className="grid grid-cols-[1fr_auto] gap-2 md:grid-cols-[1fr_140px_90px_auto]"><Input placeholder="New task" value={title} onChange={(e) => setTitle(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} className="col-span-2 md:col-span-1" />
          <input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="rounded-input border border-hairline bg-panel px-2" aria-label="Due" />
          <Input placeholder="Hours" inputMode="decimal" value={est} onChange={(e) => setEst(e.target.value)} aria-label="Estimate in hours" />
          <Button onClick={add}>Add</Button></div>
        <div className="mt-1">
          {team.map((t) => (
            <div key={t.id} className="flex min-h-[44px] flex-wrap items-center gap-3 border-t border-hairline py-2 first:border-0">
              <input type="checkbox" aria-label="Done" checked={t.done} onChange={async () => { await act("tasks.complete", { id: t.id }); reloadAll(); }} />
              <span className={cx("min-w-0 flex-1 text-[14px]", t.done && "text-ivory-35 line-through")}>{t.title}
                <span className="block text-[12px] text-ivory-35">{t.due_at && <span className={cx(new Date(t.due_at) < new Date() && !t.done && "text-alert")}>{dt(t.due_at)}</span>}
                  {t.estimate_minutes ? <span> · est {Math.round(t.estimate_minutes / 6) / 10}h · {Math.round((t.logged_minutes || 0) / 6) / 10}h logged</span> : null}
                  {t.recurrence ? <span> · repeats {t.recurrence.every}</span> : null}</span></span>
              {t.created_by?.startsWith("agent:") && <Sparkles size={13} className="text-teal" />}
              {!t.done && t.due_at && !t.series_id && <select aria-label="Repeat" className="h-8 rounded-input border border-hairline bg-panel px-2 text-[12px]" value="" onChange={async (e) => { try { await act("tasks.set_recurrence", { id: t.id, every: e.target.value }); toast("Repeats " + e.target.value); reloadAll(); } catch (er) { toast(er.message, "error"); } }}>
                <option value="">Repeat…</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="quarterly">Quarterly</option></select>}
            </div>
          ))}
        </div>
        {(tpls.data || []).length > 0 && <div className="mt-2 flex items-center gap-2 text-[14px]"><span className="text-ivory-70">Add a checklist:</span>
          <select aria-label="Checklist" className="h-9 rounded-input border border-hairline bg-panel px-2" value="" onChange={async (e) => { if (!e.target.value) return; const r = await act("task_templates.apply", { template_id: e.target.value, project_id: p.id }); toast(r.summary); reloadAll(); }}>
            <option value="">Choose…</option>{tpls.data.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></div>}
        <p className="mt-2 text-[12px] text-ivory-35">Team tasks. Clients never see these.</p>
      </div>
      <div>
        <div className="flex items-center gap-2"><Kicker>Waiting on the client</Kicker><Button size="sm" className="ml-auto" icon={Plus} onClick={() => setAsk(true)}>Ask the client</Button></div>
        {!(ct.data || []).length ? <p className="mt-2 text-[14px] text-ivory-70">Nothing asked yet. Ask for documents, numbers or approvals; they get a link by WhatsApp or email.</p> : ct.data.map((t) => (
          <div key={t.id} className="flex flex-wrap items-center gap-3 border-t border-hairline py-2 first:border-0">
            <span className={cx("min-w-0 flex-1 text-[14px]", t.done && "text-ivory-35 line-through")}>{t.title}
              <span className={cx("block text-[12px]", t.overdue ? "text-alert" : "text-ivory-35")}>{t.done ? "Done" : t.due_at ? `Due ${date(t.due_at)}` : "No due date"}{(t.replies || []).length ? ` · ${t.replies.length} repl${t.replies.length === 1 ? "y" : "ies"}` : ""}{(t.upload_ids || []).length ? ` · ${t.upload_ids.length} file${t.upload_ids.length === 1 ? "" : "s"}` : ""}</span></span>
            {!t.done && <><Button size="sm" variant="quiet" onClick={async () => { try { await act("client_tasks.remind", { id: t.id }); toast("Reminder sent"); } catch (e) { toast(e.message, "error"); } }}>Remind</Button>
              <Button size="sm" variant="quiet" onClick={async () => { await act("client_tasks.complete", { id: t.id }); reloadAll(); }}>Mark done</Button></>}
          </div>))}
      </div>
      <ClientTaskSheet open={ask} onClose={() => setAsk(false)} projectId={p.id} onDone={reloadAll} />
    </div>
  );
}

function TimeTab({ p, onChange }) {
  const q = useAct("time.list", { project_id: p.id, limit: 300 });
  const un = useAct("time.unbilled", { project_id: p.id });
  const [log, setLog] = useState(false);
  const [inv, setInv] = useState(false);
  const [, setSp] = useSearchParams();
  const item = un.data?.items?.[0];
  const reloadAll = () => { q.refetch(); un.refetch(); onChange(); };
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" icon={Plus} onClick={() => setLog(true)}>Log time</Button>
        {item && item.amount_paise > 0 && <Button size="sm" variant="primary" onClick={() => setInv(true)}>Invoice unbilled time ({inr(item.amount_paise)})</Button>}
      </div>
      {!(q.data || []).length ? <Empty title="No time logged" line="Log time here, from the Time page, or with the timer." /> : (
        <div className="overflow-x-auto rounded-card border border-hairline"><table className="w-full min-w-[560px] text-[14px]"><tbody>{q.data.map((r) => (
          <tr key={r.id} className="border-t border-hairline first:border-0"><td className="whitespace-nowrap p-3">{date(r.date)}</td>
            <td className="max-w-[240px] truncate p-3 text-ivory-70">{r.task ? `${r.task} · ` : ""}{r.note}</td><td className="p-3 text-ivory-70">{r.person}</td>
            <td className="tnum p-3 text-right">{hm(r.minutes)}</td><td className="tnum p-3 text-right text-gold">{r.amount_paise === null ? "—" : inr(r.amount_paise)}</td>
            <td className="p-3"><TimeStatus s={r.billing_status} /></td></tr>))}</tbody></table></div>)}
      <LogTimeSheet open={log} onClose={() => setLog(false)} projectId={p.id} onDone={reloadAll} />
      {inv && <TimeInvoiceSheet open onClose={() => setInv(false)} projectId={p.id} onDone={() => { reloadAll(); setSp({ tab: "payments" }); }} />}
    </div>
  );
}

function BudgetTab({ p, onChange }) {
  const q = useAct("budgets.get", { project_id: p.id });
  const fc = useAct("budgets.forecast", { project_id: p.id }, { enabled: !!q.data && !q.data.from_retainer });
  const nav = useNavigate();
  const [f, setF] = useState({ type: "fee", amount_paise: 0, amount_hours: "", counts: "time", reset: "none" });
  const [edit, setEdit] = useState(false);
  if (q.isLoading) return <SkeletonList rows={2} />;
  const b = q.data;
  async function save(update) {
    try { await act(update ? "budgets.update" : "budgets.create", { project_id: p.id, type: f.type, amount_paise: f.type === "fee" ? f.amount_paise : null, amount_hours: f.type === "time" ? Number(f.amount_hours) : null, counts: f.counts, reset: f.reset });
      toast("Budget saved"); setEdit(false); q.refetch(); fc.refetch(); onChange(); } catch (e) { toast(e.message, "error"); }
  }
  const form = (
    <Card className="space-y-3">
      <Field label="Budget is"><Segmented value={f.type} onChange={(v) => setF({ ...f, type: v })} options={[{ value: "fee", label: "A fee" }, { value: "time", label: "Hours" }]} /></Field>
      {f.type === "fee" ? <Field label="Amount"><MoneyInput paise={f.amount_paise} onChange={(v) => setF({ ...f, amount_paise: v || 0 })} /></Field>
        : <Field label="Hours"><Input inputMode="decimal" value={f.amount_hours} onChange={(e) => setF({ ...f, amount_hours: e.target.value })} /></Field>}
      {f.type === "fee" && <Field label="Counts"><Segmented value={f.counts} onChange={(v) => setF({ ...f, counts: v })} options={[{ value: "time", label: "Billable time" }, { value: "expenses", label: "Expenses" }, { value: "both", label: "Both" }]} /></Field>}
      <Field label="Starts fresh" hint="Unused budget never carries over. Use a retainer for that."><Segmented value={f.reset} onChange={(v) => setF({ ...f, reset: v })} options={[{ value: "none", label: "Never" }, { value: "weekly", label: "Weekly" }, { value: "monthly", label: "Monthly" }, { value: "quarterly", label: "Quarterly" }]} /></Field>
      <p className="text-[13px] text-ivory-70">You're told at 80% and 100%, once each per cycle. At 80% your Follow-up Executive drafts a short scope check for the client.</p>
      <Button variant="primary" onClick={() => save(!!b)}>Save budget</Button>
    </Card>
  );
  if (!b) return <div className="space-y-3"><p className="text-[14px] text-ivory-70">No budget yet. Set a fee or hours to get an early warning before this project stops paying.</p>{form}</div>;
  if (b.from_retainer) return <Card><Kicker>From the retainer</Kicker><div className="mt-2"><BudgetBar b={b} /></div><p className="mt-2 text-[14px] text-ivory-70">This project's budget is its retainer period ({date(b.cycle_start)} – {date(b.cycle_end)}).</p>
    <Button size="sm" className="mt-2" onClick={() => nav(`/retainers/${b.retainer_id}`)}>Open the retainer</Button></Card>;
  const f0 = fc.data;
  const max = Math.max(b.amount, f0?.forecast_total || 0, 1);
  return (
    <div className="space-y-3">
      <Card>
        <div className="flex items-center gap-2"><Kicker>{b.type === "fee" ? "Fee budget" : "Time budget"}{b.reset !== "none" ? ` · resets ${b.reset}` : ""}</Kicker>
          <Button size="sm" variant="quiet" className="ml-auto" onClick={() => { setF({ type: b.type, amount_paise: b.amount_paise || 0, amount_hours: b.amount_minutes ? b.amount_minutes / 60 : "", counts: b.counts, reset: b.reset }); setEdit(!edit); }}>Edit</Button>
          <Button size="sm" variant="quiet" onClick={async () => { await act("budgets.remove", { project_id: p.id }); q.refetch(); onChange(); }}>Remove</Button></div>
        <div className="mt-3"><BudgetBar b={b} /></div>
        <p className="mt-2 text-[13px] text-ivory-70">{b.used_label} used, {b.type === "fee" ? inr(b.left) : hm(b.left)} left · since {date(b.cycle_start)}{b.next_reset ? ` · resets ${date(b.next_reset)}` : ""}</p>
      </Card>
      {edit && form}
      {f0 && <Card>
        <Kicker>Used so far and forecast</Kicker>
        <p className="mt-1 text-[14px]">{f0.summary}</p>
        <svg viewBox="0 0 600 180" className="mt-3 w-full" role="img" aria-label="Budget used and forecast">
          <line x1="0" x2="600" y1={170 - (b.amount / max) * 150} y2={170 - (b.amount / max) * 150} stroke="currentColor" className="text-alert" strokeDasharray="4 4" strokeWidth="1" />
          {(() => {
            const pts = [...f0.series, ...f0.forecast];
            const ds = pts.map((x) => new Date(x.date).getTime());
            const d0 = Math.min(...ds, Date.now()), d1 = Math.max(...ds, Date.now() + 86400e3);
            const X = (d) => ((new Date(d).getTime() - d0) / (d1 - d0)) * 580 + 10, Y = (v) => 170 - (v / max) * 150;
            const used = [...f0.series, ...(f0.forecast[0] ? [f0.forecast[0]] : [])];
            const solid = used.map((s) => `${X(s.date)},${Y(s.value)}`).join(" ");
            const dotted = f0.forecast.map((s) => `${X(s.date)},${Y(s.value)}`).join(" ");
            return <>{solid && <polyline points={solid} fill="none" stroke="#C9A84C" strokeWidth="3" />}
              {f0.forecast.length > 1 && <polyline points={dotted} fill="none" stroke="#C9A84C" strokeWidth="2" strokeDasharray="6 5" opacity="0.8" />}</>;
          })()}
        </svg>
        <div className="mt-1 flex flex-wrap gap-4 text-[12px] text-ivory-70"><span>— Used</span><span>- - Forecast from open task estimates</span><span className="text-alert">- - Budget</span></div>
        {f0.tasks.length > 0 && <div className="mt-3">{f0.tasks.map((t) => <div key={t.task_id} className="flex justify-between border-t border-hairline py-2 text-[13px]"><span>{t.title}{t.overdue && <span className="text-alert"> · overdue</span>}</span><span className="tnum text-ivory-70">{hm(t.remaining_minutes)} left</span></div>)}</div>}
      </Card>}
      {b.history.length > 0 && <Card><Kicker>Past cycles</Kicker>{b.history.map((h) => <div key={h.start} className="flex justify-between border-t border-hairline py-2 text-[14px] first:border-0"><span>{date(h.start)} – {date(h.end)}</span><span className={cx("tnum", h.pct >= 100 ? "text-alert" : "")}>{Math.round(h.pct)}%</span></div>)}</Card>}
    </div>
  );
}

function TimeStatus({ s }) {
  return <Chip tone={s === "billed" ? "gold" : "muted"}>{s === "non_billable" ? "Non-billable" : s === "billed" ? "Billed" : "Unbilled"}</Chip>;
}

function PaymentsTab({ p, onChange }) {
  const [reqOpen, setReqOpen] = useState(false);
  const [sp, setSp] = useSearchParams();
  useEffect(() => {
    if (sp.get("request") !== "1") return;
    setReqOpen(true);
    setSp((x) => { x.delete("request"); return x; }, { replace: true });
  }, [sp]); // eslint-disable-line react-hooks/exhaustive-deps
  const [recOpen, setRecOpen] = useState(false);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2"><Button size="sm" variant="primary" onClick={() => setReqOpen(true)}>Request a payment</Button><Button size="sm" variant="quiet" onClick={() => setRecOpen(true)}>Monthly invoice</Button></div>
      {!p.invoices.length && <Empty title="No invoices yet" line="Invoices come from the client file the client signs, or from a payment request." />}
      {p.invoices.map((inv) => <InvoiceCard key={inv.id} id={inv.id} onChange={onChange} />)}
      <RequestSheet open={reqOpen} onClose={() => setReqOpen(false)} p={p} onDone={onChange} />
      <RecurringSheet open={recOpen} onClose={() => setRecOpen(false)} p={p} onDone={onChange} />
    </div>
  );
}

export function InvoiceCard({ id, onChange }) {
  const q = useAct("invoices.get", { id });
  const [confirm, setConfirm] = useState(null);
  const [sheet, setSheet] = useState(null);
  const [ai, setAi] = useState("");
  const [aiBusy, setAiBusy] = useState(false);
  if (!q.data) return <SkeletonList rows={1} />;
  const inv = q.data;
  const run = async (name, body, msg) => { try { await act(name, body); msg && toast(msg); q.refetch(); onChange && onChange(); } catch (e) { toast(e.message, "error"); } };
  const claimFor = (s) => inv.claims.find((c) => c.id === s.claim_id);
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2">
        <b>{inv.doc_title} {inv.number || "(draft)"}</b><Chip tone={inv.status === "paid" ? "gold" : "muted"}>{titleCase(inv.status)}</Chip>
        <span className="ml-auto tnum text-[18px] font-extrabold text-gold">{inr(inv.totals.total)}</span>
      </div>
      <div className="mt-1 text-[13px] text-ivory-70">{inv.lines.map((l) => l.name).join(", ") || "Lines come from the client's choice"}</div>
      <div className="mt-3 space-y-2">
        {inv.schedule.map((s) => {
          const cl = claimFor(s);
          return (
            <div key={s.id} className="rounded-input bg-panel-raised p-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-bold">{s.label}</span>
                <span className={cx("text-[13px]", s.state === "overdue" ? "text-alert" : "text-ivory-70")}>{s.state === "paid" ? `Paid ${date(s.paid_at)}` : `${titleCase(s.state)} · due ${s.due_label}`}</span>
                <span className="ml-auto tnum font-bold text-gold">{inr(s.amount_paise + (s.late_fee_paise || 0))}</span>
              </div>
              {s.late_fee_paise > 0 && s.state !== "paid" && <div className="mt-1 text-[13px] text-ivory-70">Includes a late fee of {inr(s.late_fee_paise)} · <button className="font-bold text-gold" onClick={() => run("payments.cancel_late_fee", { invoice_id: inv.id, item_id: s.id }, "Late fee cancelled")}>Cancel it</button></div>}
              {cl && cl.status === "pending" && <div className="mt-2 text-[14px]">Client says they paid by {cl.method.toUpperCase()}{cl.reference ? ` (ref ${cl.reference})` : ""}. Check your account, then confirm.</div>}
              {s.state !== "paid" && inv.status !== "draft" && (
                <div className="mt-2 flex flex-wrap gap-2">
                  <Button size="sm" variant={s.state === "processing" ? "primary" : "secondary"} onClick={() => setConfirm(s)}>Mark as paid</Button>
                  {cl && cl.status === "pending" && <Button size="sm" variant="quiet" onClick={() => setSheet({ kind: "reject", claim: cl })}>Not received</Button>}
                  <Button size="sm" variant="quiet" onClick={() => run("invoices.remind", { id: inv.id, item_id: s.id }, "Reminder sent")}>Remind</Button>
                  {s.due?.type === "milestone" && !s.milestone_reached_at && <Button size="sm" variant="quiet" onClick={() => run("invoices.milestone_reached", { id: inv.id, item_id: s.id })}>Milestone reached</Button>}
                </div>
              )}
            </div>
          );
        })}
      </div>
      {inv.status === "draft" && (
        <div className="ai mt-3 flex gap-2 rounded-input border border-teal/30 p-2">
          <input className="min-w-0 flex-1 bg-transparent px-1 font-mono text-[14px] focus:outline-none" placeholder='e.g. "add a 10% discount" or "split into three payments"' value={ai} onChange={(e) => setAi(e.target.value)} />
          <Button size="sm" variant="ai" busy={aiBusy} onClick={async () => { setAiBusy(true); try { const r = await act("invoices.ai_edit", { id: inv.id, instruction: ai }); toast(`Done: ${r.ai_summary}`, "ai"); setAi(""); q.refetch(); } catch (e) { toast(e.message, "error"); } finally { setAiBusy(false); } }}>Edit</Button>
          {inv.ai_previous && <Button size="sm" variant="quiet" onClick={() => run("invoices.undo_ai_edit", { id: inv.id }, "Undone")}>Undo</Button>}
        </div>
      )}
      {inv.status === "draft" && inv.lines.length > 0 && !inv.file_id && <Button className="mt-3" size="sm" variant="primary" onClick={() => run("invoices.send", { id: inv.id, channel: "both" }, "Invoice sent")}>Send invoice</Button>}
      <InvoiceMore inv={inv} open={setSheet} />
      <ConfirmSheet s={confirm} inv={inv} onClose={() => setConfirm(null)} onDone={() => { q.refetch(); onChange && onChange(); }} />
      <InvoiceActionSheet sheet={sheet} inv={inv} onClose={() => setSheet(null)} onDone={() => { setSheet(null); q.refetch(); onChange && onChange(); }} />
    </Card>
  );
}

/** PDF, credit notes, refunds and void for a sent invoice. */
function InvoiceMore({ inv, open }) {
  const admin = ["owner", "admin"].includes(useRole());   // the server allows only them to credit, refund or void
  if (inv.status === "draft") return null;
  const paid = (inv.ledger || []).filter((l) => l.type === "payment").reduce((a, l) => a + l.amount_paise, 0);
  const refunded = (inv.ledger || []).filter((l) => l.type === "refund").reduce((a, l) => a + l.amount_paise, 0);
  const credited = (inv.credit_notes || []).reduce((a, c) => a + c.amount_paise, 0);
  return (
    <div className="mt-3 border-t border-hairline pt-3">
      {(inv.credit_notes || []).map((c) => <div key={c.id} className="text-[13px] text-ivory-70">Credit note {c.number}: {inr(c.amount_paise)} · {c.reason}</div>)}
      {refunded > 0 && <div className="text-[13px] text-ivory-70">Refunded: {inr(refunded)}</div>}
      <div className="mt-2 flex flex-wrap gap-2">
        {inv.token && inv.number && <a className="inline-flex h-9 items-center rounded-full border border-hairline px-3 text-[13px] font-bold hover:border-gold" href={`/api/public/i/${inv.token}/invoice.pdf`} target="_blank" rel="noreferrer">Download PDF</a>}
        {admin && inv.status !== "void" && credited < inv.totals.total && <Button size="sm" variant="quiet" onClick={() => open({ kind: "credit", left: inv.totals.total - credited })}>Credit note</Button>}
        {admin && paid - refunded > 0 && <Button size="sm" variant="quiet" onClick={() => open({ kind: "refund", left: paid - refunded, key: Math.random().toString(36).slice(2) })}>Record a refund</Button>}
        {admin && inv.status !== "void" && paid === 0 && <Button size="sm" variant="quiet" onClick={() => open({ kind: "void" })}>Void</Button>}
      </div>
    </div>
  );
}

function InvoiceActionSheet({ sheet, inv, onClose, onDone }) {
  const [amt, setAmt] = useState(null);
  const [text, setText] = useState("");
  const [timeTo, setTimeTo] = useState("unbilled");
  const [busy, setBusy] = useState(false);
  if (!sheet) return null;
  const k = sheet.kind;
  const titles = { credit: "Issue a credit note", refund: "Record a refund", void: "Void this invoice", reject: "Payment not received" };
  async function go() {
    setBusy(true);
    try {
      if (k === "credit") await act("invoices.credit_note", { id: inv.id, amount_paise: amt, reason: text, time_to: timeTo });
      if (k === "refund") await act("payments.refund", { invoice_id: inv.id, amount_paise: amt, note: text, request_key: sheet.key });
      if (k === "void") await act("invoices.void", { id: inv.id, time_to: timeTo });
      if (k === "reject") await act("payments.reject_claim", { claim_id: sheet.claim.id, reason: text || "We couldn't find this payment yet." });
      toast({ credit: "Credit note issued", refund: "Refund recorded", void: "Invoice voided", reject: "Client told" }[k]);
      setAmt(null); setText(""); onDone();
    } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  const needsAmount = k === "credit" || k === "refund";
  return (
    <Sheet open onClose={onClose} title={titles[k]}>
      <div className="space-y-3">
        {k === "void" && <p className="text-[14px] text-ivory-70">{inv.number} will be cancelled and the client's pay link stops working. This can't be undone; issue a new invoice if you need one.</p>}
        {k === "refund" && <p className="text-[14px] text-ivory-70">Only record money you have already sent back. Up to {inr(sheet.left)}.</p>}
        {k === "credit" && <p className="text-[14px] text-ivory-70">Reduces what the client owes on {inv.number}. Up to {inr(sheet.left)}.</p>}
        {needsAmount && <Field label="Amount"><MoneyInput paise={amt} onChange={setAmt} /></Field>}
        {k !== "void" && <Field label={k === "reject" ? "Tell the client why" : k === "refund" ? "Note (optional)" : "Reason"}>
          <Input value={text} onChange={(e) => setText(e.target.value)} placeholder={k === "reject" ? "We couldn't find this payment yet." : ""} /></Field>}
        {(k === "void" || (k === "credit" && amt === sheet.left)) && inv.lines.some((l) => l.kind === "time") && (
          <Field label="Its logged time"><Segmented value={timeTo} onChange={setTimeTo} options={[{ value: "unbilled", label: "Back to unbilled" }, { value: "non_billable", label: "Non-billable" }]} /></Field>)}
        <Button variant={k === "void" ? "danger" : "primary"} className="w-full" busy={busy}
          disabled={(needsAmount && !(amt > 0 && amt <= sheet.left)) || (k === "credit" && !text.trim())} onClick={go}>
          {{ credit: "Issue credit note", refund: "Record refund", void: "Void invoice", reject: "Tell the client" }[k]}</Button>
      </div>
    </Sheet>
  );
}

function ConfirmSheet({ s, inv, onClose, onDone }) {
  const due = s ? s.amount_paise + (s.late_fee_paise || 0) - (s.paid_paise || 0) : 0;
  const [tds, setTds] = useState(0);
  const [method, setMethod] = useState("upi");
  const [ref, setRef] = useState("");
  const [busy, setBusy] = useState(false);
  if (!s) return null;
  async function go() {
    setBusy(true);
    try { await act("payments.confirm", { invoice_id: inv.id, item_id: s.id, amount_received_paise: due - (tds || 0), tds_paise: tds || 0, method, reference: ref }); toast("Payment confirmed"); onDone(); onClose(); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Sheet open onClose={onClose} title="Mark as paid">
      <p className="text-ivory-70">Only mark it paid once the money is in your account. Amount due: <b className="text-gold">{inr(due)}</b></p>
      <div className="mt-3 space-y-3">
        <Segmented value={method} onChange={setMethod} options={[{ value: "upi", label: "UPI" }, { value: "bank", label: "Bank transfer" }, { value: "cash", label: "Other" }]} />
        <Field label="TDS deducted by the client (if any)" hint={tds ? `You received ${inr(due - tds)} + TDS ${inr(tds)} = ${inr(due)}` : "Business clients often deduct TDS before paying."}><MoneyInput paise={tds} onChange={(v) => setTds(v || 0)} /></Field>
        <Field label="Reference (optional)"><Input value={ref} onChange={(e) => setRef(e.target.value)} placeholder="UTR or UPI reference" /></Field>
        <Button variant="primary" size="lg" className="w-full" busy={busy} onClick={go}>Confirm {inr(due - (tds || 0))} received</Button>
      </div>
    </Sheet>
  );
}

function RequestSheet({ open, onClose, p, onDone }) {
  const [amt, setAmt] = useState(null);
  const [label, setLabel] = useState("Payment");
  const [due, setDue] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Sheet open={open} onClose={onClose} title="Request a payment">
      <div className="space-y-3">
        <Field label="Amount"><MoneyInput paise={amt} onChange={setAmt} /></Field>
        <Field label="What it's for"><Input value={label} onChange={(e) => setLabel(e.target.value)} /></Field>
        <Field label="Due date (optional)"><input type="date" className="w-full rounded-input border border-hairline bg-panel px-3 py-3" value={due} onChange={(e) => setDue(e.target.value)} /></Field>
        <Button variant="primary" size="lg" className="w-full" busy={busy} onClick={async () => {
          setBusy(true);
          try { await act("payments.request", { project_id: p.id, amount_paise: amt || 0, label, due_date: fromDateInput(due) }); toast("Payment link sent"); onDone(); onClose(); }
          catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
        }}>Send pay link</Button>
        <p className="text-[13px] text-ivory-35">The client pays you directly by UPI or bank transfer, then taps "I've paid". You confirm it here.</p>
      </div>
    </Sheet>
  );
}

function RecurringSheet({ open, onClose, p, onDone }) {
  const [amt, setAmt] = useState(null);
  const [name, setName] = useState("Advisory retainer — monthly");
  const [day, setDay] = useState(1);
  return (
    <Sheet open={open} onClose={onClose} title="Monthly invoice">
      <div className="space-y-3">
        <Field label="Line"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Amount each month"><MoneyInput paise={amt} onChange={setAmt} /></Field>
        <Field label="Day of the month (1–28)"><Input inputMode="numeric" value={day} onChange={(e) => setDay(Number(e.target.value.replace(/\D/g, "")) || 1)} /></Field>
        <Button variant="primary" className="w-full" onClick={async () => {
          try { await act("recurring.create", { project_id: p.id, lines: [{ name, qty: 1, price_paise: amt || 0 }], day_of_month: day }); toast("Monthly invoice set up"); onDone(); onClose(); }
          catch (e) { toast(e.message, "error"); }
        }}>Set up</Button>
        <p className="text-[13px] text-ivory-35">Only you can pause or stop it. The client can't.</p>
      </div>
    </Sheet>
  );
}

function NotesTab({ p, onChange }) {
  const [text, setText] = useState("");
  const [shared, setShared] = useState(false);
  const [tr, setTr] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <div className="space-y-4">
      <Card>
        <Textarea placeholder="Add a note" value={text} onChange={(e) => setText(e.target.value)} />
        <div className="mt-2 flex items-center justify-between"><Toggle on={shared} onChange={setShared} label="Share with the client" />
          <Button size="sm" variant="primary" disabled={!text.trim()} onClick={async () => { await act("notes.add", { project_id: p.id, text, shared }); setText(""); onChange(); }}>Add note</Button></div>
      </Card>
      <Card ai>
        <Kicker ai>Call notes for your Project Coordinator</Kicker>
        <Textarea ai className="mt-2" placeholder="Paste a transcript or your notes from the call" value={tr} onChange={(e) => setTr(e.target.value)} />
        <Button className="mt-2" size="sm" variant="ai" busy={busy} onClick={async () => { setBusy(true); try { const r = await act("meetings.add_transcript", { project_id: p.id, text: tr }); toast(r.summary, "ai"); setTr(""); onChange(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); } }}>Write it up</Button>
      </Card>
      {calls(p).map((s) => <CallRecord key={s.id} s={s} />)}
      {p.notes.map((n) => (
        <Card key={n.id}>
          <div className="mb-1 flex items-center gap-2">{n.actor?.startsWith("agent:") && <AgentChip who={whoOf(n.actor)} agent={n.actor.slice(6)} />}{n.shared && <Chip tone="gold">Shared</Chip>}{n.kind === "enquiry" && <Chip>Enquiry</Chip>}{n.kind === "call" && <Chip>Call notes</Chip>}<span className="ml-auto text-[12px] text-ivory-35">{ago(n.created_at)}</span></div>
          <p className={cx("whitespace-pre-wrap text-[14px]", n.kind === "enquiry" && "font-mono")}>{n.text}</p>
        </Card>
      ))}
    </div>
  );
}

/** Calls the notetaker was sent to, newest first. */
const calls = (p) => p.sessions.filter((s) => s.notetaker?.bot_id && new Date(s.start).getTime() <= Date.now() && s.status !== "cancelled")
  .sort((a, b) => new Date(b.start) - new Date(a.start));

/** A call the notetaker sat in on: its recording (a fresh link each time) and the full transcript. */
function CallRecord({ s }) {
  const [rec, setRec] = useState(null);
  const [busy, setBusy] = useState(false);
  const nt = s.notetaker || {};
  const state = nt.written ? (nt.gave_up ? (nt.why || "The notetaker didn't get a recording of this call.") : "Written up by your Project Coordinator: the notes are below, and your team has taken the next steps.")
    : "The notetaker is on it. The write-up follows on its own a minute or two after the call ends.";
  const open = async () => {
    setBusy(true);
    try { setRec(await act("sessions.recording", { id: s.id })); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  };
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2"><Video size={16} className="text-teal" /><b>{s.title}</b>
        <span className="text-[13px] text-ivory-70">{dt(s.start)}</span></div>
      <p className="mt-1 text-[14px] text-ivory-70">{state}</p>
      {!rec && !nt.gave_up && <Button className="mt-2" size="sm" busy={busy} onClick={open}>Watch the recording and read the transcript</Button>}
      {rec && (
        <div className="mt-2 space-y-2">
          {rec.video_url ? <a className="inline-flex items-center gap-1 text-[14px] font-bold text-gold" href={rec.video_url} target="_blank" rel="noreferrer"><ExternalLink size={14} /> Watch the recording</a>
            : <p className="text-[14px] text-ivory-70">No recording is available for this call yet.</p>}
          {rec.transcript ? <details><summary className="cursor-pointer text-[14px] font-bold">Read the transcript</summary>
            <p className="mt-2 max-h-96 overflow-y-auto whitespace-pre-wrap font-mono text-[13px]">{rec.transcript}</p></details>
            : <p className="text-[14px] text-ivory-70">No transcript yet.</p>}
        </div>)}
    </Card>
  );
}

function DetailsTab({ p, onChange }) {
  const ws = useWs();
  const st = ws.data?.settings || {};
  const [d, setD] = useState({ name: p.name, type: p.type, source: p.source, value_paise: p.value_paise, start_date: p.start_date || "", end_date: p.end_date || "",
    shared_details: p.shared_details || {}, custom: p.custom || {} });
  const team = useAct("team.list");
  const [contact, setContact] = useState({ name: "", phone: "", email: "" });
  async function save() {
    try { await act("projects.update", { id: p.id, ...d }); toast("Saved"); onChange(); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <div className="space-y-4">
      <Card>
        <Kicker>Client</Kicker>
        {p.contacts.map((c) => <div key={c.id} className="mt-2"><b>{c.name}</b> <span className="text-ivory-70">{[c.phone, c.email, c.company].filter(Boolean).join(" · ")}</span>
          {c.enrichment?.website && <div className="text-[13px] text-teal">Found: {c.enrichment.website}</div>}</div>)}
        {!p.contacts.length && (
          <div className="mt-2 grid gap-2 md:grid-cols-4">
            <Input placeholder="Name" value={contact.name} onChange={(e) => setContact({ ...contact, name: e.target.value })} />
            <Input placeholder="Mobile" value={contact.phone} onChange={(e) => setContact({ ...contact, phone: e.target.value })} />
            <Input placeholder="Email" value={contact.email} onChange={(e) => setContact({ ...contact, email: e.target.value })} />
            <Button onClick={async () => { const c = await act("contacts.create", contact); await act("projects.update", { id: p.id, contact_ids: [c.id] }); onChange(); }}>Add client</Button>
          </div>
        )}
      </Card>
      <Card>
        <Kicker>Shared with the client</Kicker>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <Field label="Project name"><Input value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} /></Field>
          <Field label="Start date"><input type="date" className="w-full rounded-input border border-hairline bg-panel px-3 py-3" value={(d.start_date || "").slice(0, 10)} onChange={(e) => setD({ ...d, start_date: e.target.value })} /></Field>
          <Field label="End date"><input type="date" className="w-full rounded-input border border-hairline bg-panel px-3 py-3" value={(d.end_date || "").slice(0, 10)} onChange={(e) => setD({ ...d, end_date: e.target.value })} /></Field>
          <Field label="Location or format"><Input value={d.shared_details.location || ""} onChange={(e) => setD({ ...d, shared_details: { ...d.shared_details, location: e.target.value } })} placeholder="Online / client office" /></Field>
        </div>
        <div className="my-5 flex items-center gap-3 text-[12px] font-bold tracking-[0.16em] text-ivory-35"><span className="h-px flex-1 bg-gold-deep" /> Private below this line <span className="h-px flex-1 bg-gold-deep" /></div>
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Value"><MoneyInput paise={d.value_paise} onChange={(v) => setD({ ...d, value_paise: v || 0 })} /></Field>
          <Field label="Type"><Select value={d.type} onChange={(e) => setD({ ...d, type: e.target.value })} options={[{ value: "", label: "Not set" }, ...(st.project_types || [])]} /></Field>
          <Field label="Lead source"><Select value={d.source} onChange={(e) => setD({ ...d, source: e.target.value })} options={[{ value: "", label: "Not set" }, ...(st.lead_sources || [])]} /></Field>
          <Field label="Owner"><Select value={p.owner_id} onChange={async (e) => { await act("projects.update", { id: p.id, owner_id: e.target.value }); onChange(); }}
            options={(team.data || []).filter((m) => m.joined).map((m) => ({ value: m.user_id, label: m.name || m.phone }))} /></Field>
          {(p.custom_fields || []).map((cf) => (
            <Field key={cf.key} label={cf.label}><Input value={d.custom[cf.key] || ""} onChange={(e) => setD({ ...d, custom: { ...d.custom, [cf.key]: e.target.value } })} /></Field>
          ))}
        </div>
        <Button className="mt-4" variant="primary" onClick={save}>Save details</Button>
        {!p.booked && p.contacts.length > 0 && <Button className="ml-2 mt-4" variant="quiet" onClick={async () => { await act("projects.mark_booked", { id: p.id, booked: true }); onChange(); }}>Mark booked</Button>}
      </Card>
      <TimeCard p={p} />
    </div>
  );
}

function TimeCard({ p }) {
  const q = useAct("time.list", { project_id: p.id });
  const [run, setRun] = useState(null);
  const [mins, setMins] = useState("");
  const total = (q.data || []).reduce((a, t) => a + t.minutes, 0);
  async function log(minutes) { try { await act("time.log", { project_id: p.id, minutes }); q.refetch(); toast("Time logged"); } catch (e) { toast(e.message, "error"); } }
  return (
    <Card>
      <Kicker>Time</Kicker>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <span className="tnum text-[18px] font-extrabold text-gold">{Math.floor(total / 60)}h {total % 60}m</span>
        {run ? <Button size="sm" variant="primary" onClick={() => { log(Math.max(1, Math.round((Date.now() - run) / 60000))); setRun(null); }}>Stop</Button>
          : <Button size="sm" onClick={() => setRun(Date.now())}>Start timer</Button>}
        <Input className="w-28" placeholder="Minutes" inputMode="numeric" value={mins} onChange={(e) => setMins(e.target.value.replace(/\D/g, ""))} />
        <Button size="sm" variant="quiet" disabled={!mins} onClick={() => { log(Number(mins)); setMins(""); }}>Add</Button>
      </div>
    </Card>
  );
}

function ArchiveSheet({ open, onClose, p, reasons, onDone }) {
  const [reason, setReason] = useState("");
  return (
    <Sheet open={open} onClose={onClose} title="Archive this project">
      <p className="text-ivory-70">Archiving stops its automations, clears anything waiting for your OK and cancels upcoming sessions (the client is told).{!p.booked ? " Why was this lead lost?" : ""}</p>
      {!p.booked && <div className="mt-3 grid grid-cols-2 gap-2">{reasons.map((r) => <button key={r} onClick={() => setReason(r)} className={cx("h-12 rounded-input border px-3 font-bold", reason === r ? "border-gold text-gold" : "border-hairline")}>{r}</button>)}</div>}
      <Button className="mt-4 w-full" variant="danger" onClick={async () => { try { await act("projects.archive", { id: p.id, reason: reason || null }); onDone(); onClose(); } catch (e) { toast(e.message, "error"); } }}>Archive</Button>
    </Sheet>
  );
}

/** Upcoming sessions (reschedule, cancel) and past ones still to mark (done, no-show). */
function SessionsCard({ p, onChange, onBook }) {
  const t = Date.now();
  const upcoming = p.sessions.filter((s) => s.status === "booked" && new Date(s.start).getTime() > t);
  const toMark = p.sessions.filter((s) => s.status === "booked" && new Date(s.start).getTime() <= t).slice(-3);
  const [asking, setAsking] = useState(null);
  const [moving, setMoving] = useState(null);
  const run = async (name, body, msg) => {
    try { await act(name, body); toast(msg); setAsking(null); onChange(); } catch (e) { toast(e.message, "error"); }
  };
  return (
    <MarginBlock title={upcoming.length ? "Next meeting" : "Meetings"} right={onBook && <button onClick={onBook} className="text-[13.5px] text-gold hover:text-gold-light">Book</button>}>
      {!upcoming.length && !toMark.length && <p className="text-[14px] text-ivory-70">Nothing booked.</p>}
      {upcoming.map((s) => (
        <div key={s.id} className="border-t border-hairline py-3 first:border-0 first:pt-0">
          <div className="text-[15px] text-ivory">{s.title}</div><div className="mt-0.5 flex items-center gap-2 text-[13.5px] text-teal"><Dot tone="teal" />{dt(s.start)}</div>
          {s.meet_link && <a className="mt-1 inline-flex items-center gap-1 text-[14px] font-bold text-gold" href={s.meet_link} target="_blank" rel="noreferrer"><Video size={14} /> Join link</a>}
          {asking === s.id ? (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-[13px]"><span>Cancel it and tell the client?</span>
              <Button size="sm" variant="danger" onClick={() => run("sessions.cancel", { id: s.id }, "Session cancelled")}>Yes, cancel</Button>
              <Button size="sm" variant="quiet" onClick={() => setAsking(null)}>Keep it</Button></div>
          ) : (
            <div className="mt-2 flex flex-wrap gap-2">
              <Button size="sm" onClick={() => setMoving(s)}>Reschedule</Button>
              <Button size="sm" variant="quiet" onClick={() => setAsking(s.id)}>Cancel</Button>
            </div>
          )}
        </div>
      ))}
      {toMark.map((s) => (
        <div key={s.id} className="border-t border-hairline py-3 first:border-0 first:pt-0">
          <div className="text-[15px] text-ivory">{s.title}</div><div className="text-[13.5px] text-ivory-70">{dt(s.start)} · how did it go?</div>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button size="sm" onClick={() => run("sessions.mark", { id: s.id, status: "completed" }, "Marked as done")}>Done</Button>
            <Button size="sm" variant="quiet" onClick={() => run("sessions.mark", { id: s.id, status: "no_show" }, "Marked as a no-show")}>No-show</Button>
          </div>
        </div>
      ))}
      <RescheduleSheet s={moving} onClose={() => setMoving(null)} onDone={onChange} />
    </MarginBlock>
  );
}

function RescheduleSheet({ s, onClose, onDone }) {
  const [slot, setSlot] = useState("");
  const [busy, setBusy] = useState(false);
  const from = useMemo(() => new Date().toISOString(), [s]);
  const to = useMemo(() => new Date(Date.now() + 14 * 864e5).toISOString(), [s]);
  const slots = useAct("availability.find_slots", { session_type_id: s?.type_id, date_from: from, date_to: to }, { enabled: !!s?.type_id });
  return (
    <Sheet open={!!s} onClose={onClose} title="Move this session">
      {s && <p className="text-[14px] text-ivory-70">Now: {dt(s.start)}. Pick a new time; the client gets the new confirmation.</p>}
      <div className="mt-3 flex max-h-64 flex-wrap gap-2 overflow-y-auto">
        {slots.isLoading && <span className="text-[13px] text-ivory-35">Finding open times…</span>}
        {(slots.data || []).slice(0, 60).map((x) => (
          <button key={x.start} onClick={() => setSlot(x.start)} className={cx("h-10 rounded-full border px-3 text-[13px]", slot === x.start ? "border-gold text-gold" : "border-hairline")}>{x.label}</button>))}
        {slots.data && !slots.data.length && <span className="text-[13px] text-ivory-35">No open times in the next two weeks.</span>}
      </div>
      <Button className="mt-4 w-full" variant="primary" busy={busy} disabled={!slot} onClick={async () => {
        setBusy(true);
        try { await act("sessions.reschedule", { id: s.id, start: slot }); toast("Session moved"); setSlot(""); onDone(); onClose(); }
        catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
      }}>Move it</Button>
    </Sheet>
  );
}
