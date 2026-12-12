// One employee's own desk: what they're working on now (watch it live), what waits for your OK, what they've done,
// and how they work for you. Plain words only: no costs, no tool names.
import { useState } from "react";
import { Link, useParams } from "react-router";
import { act, useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { useWs } from "@/app/layout/AppShell";
import { MODES, employeeName } from "@/app/lib/office";
import { Button, Empty, Field, Loadable, Segmented, Textarea, cx, toast } from "@/app/ui";
import { PERSON } from "@/app/features/brain/people";
import { Badge, Desk, Dot, Ledger, MarginBlock, Numerals, PageHead, Row, Section } from "@/app/ui/lamp";
import { Item } from "@/app/features/approvals/Approvals";
import ResearchRun from "@/app/features/research/ResearchRun";
import { useTeamLive, WorkingNow } from "@/app/features/agents/Agents";

const UNFINISHED = { failed: "Didn't finish", stopped: "Stopped", partial: "Didn't finish" };

/** "Started by the Project Coordinator after the call notes were ready": who handed this work on, and why. */
export function StartedBy({ r }) {
  if (!r.caused_by && !r.reason) return null;
  return (
    <span className="mt-0.5 block text-[12.5px] text-ivory-70">
      {r.caused_by ? <>Started by <Link to={`/agents/${r.caused_by}`} className="font-semibold text-teal hover:underline">{employeeName(r.caused_by)}</Link>{r.reason ? ` after ${r.reason}` : ""}</>
        : `Started because ${r.reason}`}
    </span>
  );
}

// What "start work now" means for each employee. Research jobs are watched live; the rest report back in a line.
const START = {
  content_strategist: { label: "Research and write this week's posts", action: "content.studio_start", live: true },
  research: { label: "Find target companies from my brief", action: "prospects.start", live: true },
  followup: { label: "Check who needs a nudge", action: "agents.run" },
  collections: { label: "Check payments due", action: "agents.run" },
  daily_brief: { label: "Prepare my morning brief", action: "agents.run" },
  book_pr: { label: "Prepare this month's notes and pitches", action: "agents.run" },
};
const FIXED = { daily_brief: "Reads only: nothing to approve", meeting: "Notes and tasks are automatic; anything sent waits for your OK" };
const WORK = { daily_brief: "Today", content_strategist: "Content", book_pr: "Book", case_study: "Proof", lead: "Enquiries", followup: "Clients",
  proposal: "Proposals", collections: "Payments", client_growth: "Growth", engagement: "Projects", reporting: "Updates", meeting: "Promises", research: "Research" };

export default function Employee() {
  const { key } = useParams();
  const list = useAct("agents.list");
  const runs = useAct("research.runs");
  const appr = useAct("approvals.list", { status: "pending" });
  const ws = useWs();
  const team = useTeamLive();
  const admin = ["owner", "admin"].includes(ws.data?.role);
  const [watch, setWatch] = useState(null);
  const [busy, setBusy] = useState(false);
  const person = PERSON[key];
  const start = START[key];
  return (
    <Loadable q={list}>
      {(d) => {
        const a = d.agents.find((x) => x.agent === key);
        if (!a) return <Empty title="No such employee" line="Go back to your team to pick one." />;
        const research = (runs.data?.runs || []).filter((r) => r.agent === key);
        const live = watch || research[0]?.id;
        const waiting = (appr.data || []).filter((x) => x.agent === key);
        async function go() {
          setBusy(true);
          try {
            const r = await act(start.action, start.action === "agents.run" ? { agent: key } : {});
            if (start.live && r.run_id) { setWatch(r.run_id); runs.refetch(); } else { toast(r.summary || "Done", "ai"); list.refetch(); appr.refetch(); }
          } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
        }
        async function set(body) {
          try { await act("agents.update", { agent: key, ...body }); list.refetch(); toast("Saved", "ai"); } catch (e) { toast(e.message, "error"); }
        }
        const done = a.runs.filter((r) => !["failed", "stopped", "partial"].includes(r.status)).length;
        const handed = team.handoffs.filter((e) => e.agent === key || e.to === key);
        return (
          <div>
            <PageHead back={{ to: "/agents", label: "Your team" }}
              title={<span className="flex flex-wrap items-center gap-4"><Badge agent={key} size={64} pulse={team.working.has(key)} />{a.label}
                <span className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-panel px-3 py-1 font-sans text-[14px] font-normal text-ivory-70">
                  <Dot tone={team.working.has(key) ? "teal" : a.enabled ? "gold" : "muted"} pulse={team.working.has(key)} />{team.working.has(key) ? "Working" : a.enabled ? "Ready" : "Off"}</span></span>}
              line={`${a.role}.`}
              action={<>
                {person?.link && <Link to={person.link} className="inline-flex h-11 items-center gap-1.5 rounded-[12px] border border-hairline bg-panel-raised px-4 text-[14.5px] font-medium hover:bg-panel-hover">Open {WORK[key] || "their work"}</Link>}
                {start && a.enabled && <Button variant="primary" busy={busy} onClick={go}>{start.label}</Button>}
              </>} />
            <p className="-mt-6 mb-8 text-[14px] text-ivory-35">Works on: {a.wakes_on.toLowerCase()}</p>
            {team.working.has(key) && <div className="mb-6"><WorkingNow e={team.now[key]} className="max-w-full" /></div>}

            <Numerals className="mb-10" items={[
              { value: waiting.length, label: "waiting for your OK", tone: waiting.length ? "text-gold" : "text-ivory" },
              { value: done, label: "pieces of work done" },
              { value: a.runs[0] ? ago(a.runs[0].at) : "—", label: "last worked" },
              { value: !a.enabled ? "Off" : ({ suggest: "Suggests", draft: "Drafts", auto: "Auto" }[a.autonomy] || "Drafts"), label: a.autonomy === "auto" ? "sends on its own" : "for your OK" },
            ]} />

            <Desk margin={<>
              <MarginBlock title="How I work">
                {FIXED[key] ? <p className="rounded-[12px] border border-teal/30 bg-teal/[0.06] px-3 py-2 text-[14px] text-teal">{FIXED[key]}</p> : (
                  <Field label="How much they do on their own">
                    <Segmented ai value={a.enabled ? a.autonomy : "off"} options={MODES}
                      onChange={(v) => admin ? set(v === "off" ? { enabled: false } : { enabled: true, autonomy: v }) : toast("Only an Owner or Admin can change this.", "error")} />
                  </Field>
                )}
                {a.autonomy === "auto" && a.enabled && !FIXED[key] && <p className="mt-3 text-[13.5px] text-ivory-70">Auto sends by itself. Invoices, payment requests and refunds still wait for your OK.</p>}
                <p className="mt-4 text-[13.5px] text-ivory-70">What I read</p>
                <ul className="mt-1.5 space-y-1 text-[14.5px]">
                  {["Your Practice Brief", "Your tone of voice", "Your prices and three levels", "The lines you never say"].map((x) => <li key={x} className="flex items-center gap-2"><Dot tone="muted" />{x}</li>)}
                </ul>
                {admin && <div className="mt-5"><Instructions a={a} onSave={(v) => set({ instructions: v })} /></div>}
              </MarginBlock>
              {handed.length > 0 && (
                <MarginBlock title="Who I work with">
                  <ul className="space-y-3">
                    {[...new Set(handed.map((e) => (e.agent === key ? e.to : e.agent)))].slice(0, 4).map((k) => (
                      <li key={k}><Link to={`/agents/${k}`} className="flex items-center gap-3 text-[15px] hover:text-gold"><Badge agent={k} />{employeeName(k)}</Link></li>))}
                  </ul>
                </MarginBlock>
              )}
            </>}>
              {live && (
                <Section title={watch || research[0]?.status === "running" ? "Working on it now" : "My latest research"}>
                  <ResearchRun id={live} onDone={() => { runs.refetch(); appr.refetch(); list.refetch(); }} />
                </Section>
              )}
              <Section title={`Waiting for your OK${waiting.length ? ` (${waiting.length})` : ""}`} right={waiting.length > 1 && <Link to="/approvals" className="text-[14px] text-gold hover:underline">Review all</Link>}>
                {waiting.length ? (
                  <>
                    <Item a={waiting[0]} doc focused onFocus={() => {}} handle={() => {}} onDone={() => { appr.refetch(); list.refetch(); }} />
                    {waiting.length > 1 && (
                      <Ledger className="mt-6">
                        {waiting.slice(1, 6).map((x) => <Row key={x.id} to="/approvals" title={x.preview?.subject || x.why} sub={[x.project_name, `Drafted by ${a.label}`].filter(Boolean).join(" · ")} right={ago(x.created_at)} />)}
                      </Ledger>
                    )}
                  </>
                ) : <p className="text-[15px] text-ivory-70">Nothing from {a.label.split(" ")[0] === "Chief" ? "your Chief of Staff" : `your ${a.label}`} is waiting for you.</p>}
              </Section>
              <Section title="What I did recently">
                {a.runs.length ? (
                  <Ledger>
                    {a.runs.map((r) => (
                      <li key={r.id} className="flex items-start gap-3 px-1 py-4 text-[15px]">
                        <span className={cx("mt-2 h-1.5 w-1.5 shrink-0 rounded-full", ["failed", "stopped", "partial"].includes(r.status) ? "bg-alert" : "bg-teal")} aria-hidden />
                        <span className="min-w-0 flex-1">{UNFINISHED[r.status] && <b className="mr-1 font-medium text-alert">{UNFINISHED[r.status]}:</b>}{r.summary}
                          <StartedBy r={r} /></span>
                        <span className="shrink-0 text-[13px] text-ivory-35">{ago(r.at)}</span>
                      </li>
                    ))}
                  </Ledger>
                ) : <p className="text-[15px] text-ivory-70">No work yet. {start ? `Press “${start.label}” to start.` : `They start when: ${a.wakes_on.toLowerCase()}.`}</p>}
                {research.length > 1 && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {research.slice(0, 6).map((r) => (
                      <button key={r.id} onClick={() => setWatch(r.id)} className={cx("rounded-full border border-hairline px-3 py-1 text-[13px] hover:bg-panel-raised", live === r.id && "bg-panel-raised text-ivory")}>
                        {r.title} · {ago(r.started_at)}</button>
                    ))}
                  </div>
                )}
              </Section>
            </Desk>
          </div>
        );
      }}
    </Loadable>
  );
}

function Instructions({ a, onSave }) {
  const [v, setV] = useState(a.instructions || "");
  return (
    <Field label="Standing instructions">
      <Textarea rows={3} placeholder="For example: always mention my book" value={v} onChange={(e) => setV(e.target.value)} />
      {v !== (a.instructions || "") && <Button className="mt-2" size="sm" onClick={() => onSave(v)}>Save instructions</Button>}
    </Field>
  );
}
