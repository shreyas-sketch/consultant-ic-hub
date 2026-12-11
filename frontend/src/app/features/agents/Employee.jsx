// One employee's own desk: what they're working on now (watch it live), what waits for your OK, what they've done,
// and how they work for you. Plain words only: no costs, no tool names.
import { useState } from "react";
import { Link, useParams } from "react-router";
import { ArrowLeft, ArrowRight, Sparkles } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { useWs } from "@/app/layout/AppShell";
import { MODES, employeeName } from "@/app/lib/office";
import { Button, Card, Chip, Empty, Field, Loadable, Segmented, Textarea, cx, toast } from "@/app/ui";
import { INK_COLOUR, PERSON } from "@/app/features/brain/people";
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
  const Icon = person?.icon || Sparkles;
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
        return (
          <div className="space-y-6">
            <Link to="/agents" className="inline-flex items-center gap-1 text-[14px] font-semibold text-ivory-70 hover:text-ivory"><ArrowLeft size={15} aria-hidden /> Your team</Link>
            <header className="flex flex-wrap items-start gap-4">
              <span className={cx("grid h-14 w-14 shrink-0 place-items-center rounded-full", person?.engine === "authority" ? "text-[#0D1117]" : "text-white")}
                style={{ background: INK_COLOUR[person?.engine || "office"] }}><Icon size={24} aria-hidden /></span>
              <div className="min-w-0 flex-1 basis-[220px]">
                <h1 className="display text-[30px] font-medium leading-tight">{a.label}</h1>
                <p className="mt-1 max-w-[62ch] text-[15px] text-ivory-70">{a.role}.</p>
                <p className="mt-1 text-[13.5px] text-ivory-70">Works: {a.wakes_on}.</p>
                <div className="mt-2">
                  {team.working.has(key) ? <WorkingNow e={team.now[key]} className="max-w-full" />
                    : <span className="inline-flex items-center gap-2 text-[13px] text-ivory-70"><span className={cx("h-2 w-2 rounded-full", a.enabled ? "bg-teal" : "bg-ivory-35")} aria-hidden />{a.enabled ? "Ready" : "Off"}</span>}
                </div>
              </div>
              <div className="flex w-full flex-wrap gap-2 sm:w-auto">
                {start && a.enabled && <Button variant="ai" busy={busy} onClick={go}>{start.label}</Button>}
                {person?.link && <Link to={person.link} className="inline-flex h-10 items-center gap-1 rounded-input border border-hairline px-3 text-[14px] font-semibold hover:bg-panel-raised">
                  Open {WORK[key] || "their work"} <ArrowRight size={15} aria-hidden /></Link>}
              </div>
            </header>

            {live && (
              <section>
                <h2 className="mb-2 text-[17px] font-semibold">{watch || research[0]?.status === "running" ? "Working on it now" : "Their latest research"}</h2>
                <ResearchRun id={live} onDone={() => { runs.refetch(); appr.refetch(); list.refetch(); }} />
              </section>
            )}

            <section>
              <div className="mb-2 flex items-baseline justify-between gap-3">
                <h2 className="text-[17px] font-semibold">Waiting for your OK{waiting.length ? ` (${waiting.length})` : ""}</h2>
                {waiting.length > 3 && <Link to="/approvals" className="text-[14px] font-semibold text-gold">See all</Link>}
              </div>
              {waiting.length ? (
                <div className="space-y-3">
                  {waiting.slice(0, 3).map((x) => <Item key={x.id} a={x} focused={false} onFocus={() => {}} handle={() => {}} onDone={() => { appr.refetch(); list.refetch(); }} />)}
                </div>
              ) : <Card><p className="text-[14px] text-ivory-70">Nothing from {a.label.split(" ")[0] === "Chief" ? "your Chief of Staff" : `your ${a.label}`} is waiting for you.</p></Card>}
            </section>

            <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
              <section>
                <h2 className="mb-2 text-[17px] font-semibold">What they've done</h2>
                {a.runs.length ? (
                  <ul className="divide-y divide-hairline overflow-hidden rounded-card border border-hairline bg-panel shadow-card">
                    {a.runs.map((r) => (
                      <li key={r.id} className="flex items-start gap-3 px-4 py-3 text-[14px]">
                        <span className={cx("mt-1.5 h-2 w-2 shrink-0 rounded-full", ["failed", "stopped", "partial"].includes(r.status) ? "bg-alert" : "bg-teal")} aria-hidden />
                        <span className="min-w-0 flex-1">{UNFINISHED[r.status] && <b className="mr-1 font-semibold text-alert">{UNFINISHED[r.status]}:</b>}{r.summary}
                          <StartedBy r={r} /></span>
                        <span className="shrink-0 text-[12.5px] text-ivory-70">{ago(r.at)}</span>
                      </li>
                    ))}
                  </ul>
                ) : <Card><p className="text-[14px] text-ivory-70">No work yet. {start ? `Press “${start.label}” to start.` : `They start when: ${a.wakes_on.toLowerCase()}.`}</p></Card>}
                {research.length > 1 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {research.slice(0, 6).map((r) => (
                      <button key={r.id} onClick={() => setWatch(r.id)} className={cx("rounded-full border border-hairline px-3 py-1 text-[13px] hover:bg-panel-raised", live === r.id && "bg-panel-raised font-semibold")}>
                        {r.title} · {ago(r.started_at)}</button>
                    ))}
                  </div>
                )}
              </section>

              <section>
                <h2 className="mb-2 text-[17px] font-semibold">How they work for you</h2>
                <Card className="space-y-4">
                  {FIXED[key] ? <Chip tone="teal">{FIXED[key]}</Chip> : (
                    <Field label="How much they do on their own">
                      <Segmented ai value={a.enabled ? a.autonomy : "off"} options={MODES}
                        onChange={(v) => admin ? set(v === "off" ? { enabled: false } : { enabled: true, autonomy: v }) : toast("Only an Owner or Admin can change this.", "error")} />
                    </Field>
                  )}
                  {a.autonomy === "auto" && a.enabled && !FIXED[key] && <p className="text-[13.5px] text-ivory-70">Auto sends by itself. Invoices, payment requests and refunds still wait for your OK.</p>}
                  {admin && <Instructions a={a} onSave={(v) => set({ instructions: v })} />}
                  <p className="text-[13px] text-ivory-70">Everything they write follows your Practice Brief: your positioning, your prices, and the lines you never say.</p>
                </Card>
              </section>
            </div>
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
      {v !== (a.instructions || "") && <Button className="mt-2" size="sm" variant="ai" onClick={() => onSave(v)}>Save instructions</Button>}
    </Field>
  );
}
