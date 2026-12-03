// The dashboard: the practice at a glance. Progress to your number, what needs you,
// today, active clients, the three engines, and what your employees did.
import { useState } from "react";
import { useNavigate } from "react-router";
import { AlertTriangle, ChevronRight, Sparkles, Video } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, greeting, inr, plural, time, todayLabel } from "@/shared/lib/format";
import { useMe, useRole } from "@/app/layout/AppShell";
import { ENGINES, HEALTH, STATUS } from "@/app/lib/office";
import { Button, Card, Chip, ErrorCard, Kicker, Meter, SkeletonList, cx, toast } from "@/app/ui";

export default function Home() {
  const q = useAct("dashboard.get", {}, { refetchInterval: 60_000 });
  const me = useMe();
  const role = useRole();
  const nav = useNavigate();
  // Practices made through /signup skip the setup interview; offer it here until it's done.
  const setup = useAct("onboarding.questions", {}, { enabled: role === "owner", staleTime: 300_000 });
  const needsSetup = role === "owner" && setup.data && !Object.keys(setup.data.answers || {}).length;
  if (q.isLoading) return <SkeletonList rows={8} />;
  if (q.isError) return <ErrorCard error={q.error} retry={() => q.refetch()} />;
  const d = q.data;
  const name = (me.data?.user?.name || "").split(" ")[0];
  return (
    <div className="space-y-5">
      <div className="rise">
        <Kicker>{todayLabel()}</Kicker>
        <h1 className="mt-1 text-[28px] font-extrabold tracking-[-0.02em]">{greeting()}{name ? "," : ""} <span className="text-gold">{name}</span></h1>
      </div>

      {needsSetup && (
        <Card ai className="rise">
          <Kicker ai>Set up your office</Kicker>
          <p className="mt-2 text-[15px]">Answer 10 quick questions about your practice: who you work with, what you offer and your three levels. Your employees write from these answers.</p>
          <Button className="mt-3" size="sm" variant="primary" onClick={() => nav("/onboarding")}>Start the setup</Button>
        </Card>
      )}

      {d.goal && <Progress goal={d.goal} levels={d.levels} quarter={d.quarter} nav={nav} />}

      <div className="grid gap-5 lg:grid-cols-2">
        <Attention items={d.attention} nav={nav} />
        <Today today={d.today} nav={nav} />
      </div>

      <Engines rows={d.engines} nav={nav} />
      <JourneyStrip board={d.journey} nav={nav} />
      <Clients rows={d.clients} nav={nav} />

      <div className="grid gap-5 lg:grid-cols-2">
        <Feed items={d.feed} week={d.work_week} nav={nav} />
        <div className="space-y-5">
          {role && role !== "collaborator" && <SuggestedLeads nav={nav} />}
          {d.budget && d.budget.state !== "ok" && (
            <Card ai><Kicker ai>AI budget</Kicker><p className="my-2 text-[14px] text-ivory-70">{d.budget.state === "reached" ? "This month's AI budget is used up, so your employees are paused." : `You've used ${d.budget.pct}% of this month's AI budget.`}</p>
              <Meter pct={d.budget.pct} ai /></Card>
          )}
        </div>
      </div>
    </div>
  );
}

function Progress({ goal, levels, quarter, nav }) {
  const g = goal.goal_paise || 0;
  const seg = (v) => (g ? Math.max(0, Math.min(100, (100 * v) / g)) : 0);
  const rec = seg(goal.received_paise);
  const conf = Math.min(100 - rec, seg(goal.confirmed_paise));
  const fc = Math.min(100 - rec - conf, seg(goal.forecast_paise));
  return (
    <Card className="rise">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Kicker>Progress to your number · FY {goal.fy}</Kicker>
        {g ? <span className="tnum text-[14px] text-ivory-70">Your number <b className="text-gold">{inr(g)}</b></span>
          : <button onClick={() => nav("/settings/profile")} className="text-[14px] font-bold text-gold">Set your yearly number</button>}
      </div>
      <div className="mt-3 flex h-4 w-full overflow-hidden rounded-full bg-hairline" role="img" aria-label="Received, confirmed and forecast against your yearly number">
        <div className="h-full bg-gold" style={{ width: `${rec}%` }} />
        <div className="h-full bg-gold/55" style={{ width: `${conf}%` }} />
        <div className="h-full bg-[repeating-linear-gradient(45deg,rgba(201,168,76,0.35)_0_6px,rgba(201,168,76,0.12)_6px_12px)]" style={{ width: `${fc}%` }} />
      </div>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {[["Received", goal.received_paise, "bg-gold"], ["Confirmed", goal.confirmed_paise, "bg-gold/55"], ["Forecast", goal.forecast_paise, "bg-gold/25"]].map(([l, v, c]) => (
          <div key={l} className="min-w-0">
            <div className="flex items-center gap-1.5 text-[12px] font-medium uppercase tracking-[0.12em] text-ivory-70"><span className={cx("h-2 w-2 rounded-full", c)} />{l}</div>
            <div className="tnum truncate text-[20px] font-extrabold text-ivory md:text-[24px]"><span className="md:hidden">{inr(v, { short: true })}</span><span className="hidden md:inline">{inr(v)}</span></div>
          </div>
        ))}
      </div>
      <p className="mt-1 text-[12px] text-ivory-35">Received is money confirmed in your account. Confirmed is agreed but not yet due. Forecast is your pipeline weighted by each stage's win chance (an estimate).</p>
      {quarter?.next && (
        <button onClick={() => nav("/reports?tab=forecast")} className="mt-3 flex w-full items-center gap-2 rounded-input bg-panel-raised px-3 py-2.5 text-left text-[14px]">
          <span className="min-w-0 flex-1">Next quarter ({quarter.next.label}, {quarter.next.months}): <b className="tnum text-gold">{inr(quarter.next.confirmed_paise, { short: true })}</b> confirmed
            {quarter.next.pipeline_paise > 0 && <> + <span className="tnum">{inr(quarter.next.pipeline_paise, { short: true })}</span> estimated</>}</span>
          <ChevronRight size={16} className="shrink-0 text-gold" />
        </button>
      )}
      {levels?.levels?.length === 3 && (
        <div className="mt-4 grid gap-2 sm:grid-cols-3">
          {levels.levels.map((lv) => {
            const have = levels.seats[String(lv.n)] || 0;
            const want = levels.targets[String(lv.n)] || 0;
            return (
              <button key={lv.n} onClick={() => nav("/growth")} className="rounded-input border border-hairline p-3 text-left hover:border-gold-deep">
                <div className="text-[12px] font-medium uppercase tracking-[0.12em] text-ivory-70">Level {lv.n}</div>
                <div className="truncate font-bold">{lv.name}</div>
                <div className="mt-2 flex items-center gap-1" aria-label={`${have} of ${want || "no target"} seats`}>
                  {Array.from({ length: Math.max(want, have, 1) }).slice(0, 12).map((_, i) => <span key={i} className={cx("h-2.5 flex-1 rounded-full", i < have ? "bg-gold" : "bg-hairline")} />)}
                </div>
                <div className="mt-1 tnum text-[13px] text-ivory-70">{have}{want ? ` of ${want}` : ""} {have === 1 ? "client" : "clients"}{want ? " (target)" : ""} this year</div>
              </button>
            );
          })}
        </div>
      )}
    </Card>
  );
}

function Attention({ items, nav }) {
  return (
    <Card>
      <Kicker>Needs your attention</Kicker>
      {!items.length && <p className="mt-2 text-ivory-70">Nothing is waiting on you. Your employees are working.</p>}
      <div className="mt-1">
        {items.map((it, i) => (
          <button key={i} onClick={() => nav(it.link)} className="flex w-full items-center gap-3 border-t border-hairline py-3 text-left first:border-0">
            {it.kind === "approvals" ? <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-teal/15 text-teal"><Sparkles size={15} /></span>
              : it.alert ? <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-alert/15 text-alert"><AlertTriangle size={15} /></span>
                : <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-gold/15 text-gold"><ChevronRight size={15} /></span>}
            <span className="min-w-0 flex-1 text-[15px]">{it.text}{it.at && <span className="block text-[12px] text-ivory-35">{ago(it.at)}</span>}</span>
          </button>
        ))}
      </div>
    </Card>
  );
}

function Today({ today, nav }) {
  return (
    <Card ai>
      <div className="flex items-center justify-between"><Kicker ai>Today</Kicker><button onClick={() => nav("/calendar")} className="text-[13px] font-bold text-gold">Calendar</button></div>
      {!today.sessions.length && <p className="mt-2 text-ivory-70">No sessions today.</p>}
      {today.sessions.map((s) => (
        <div key={s.id} className="flex items-center gap-3 border-t border-hairline py-2.5 first:border-0">
          <span className="tnum w-20 shrink-0 font-bold text-gold">{time(s.start)}</span>
          <button onClick={() => nav(`/projects/${s.project_id}`)} className="min-w-0 flex-1 truncate text-left font-bold">{s.title}</button>
          {s.meet_link && <a href={s.meet_link} target="_blank" rel="noreferrer" aria-label="Join" className="grid h-10 w-10 place-items-center rounded-full border border-hairline"><Video size={16} /></a>}
        </div>
      ))}
      <div className="mt-3 border-t border-hairline pt-3">
        <div className="mb-2 flex items-center gap-2 text-[13px] font-bold text-teal"><Sparkles size={13} /> {today.brief ? "From your Chief of Staff" : "Your top three"}</div>
        {!today.priorities.length && <p className="text-[14px] text-ivory-70">All clear. Nothing urgent today.</p>}
        <ol className="space-y-2">
          {today.priorities.map((it, i) => (
            <li key={i}><button onClick={() => nav(it.link)} className="flex w-full items-start gap-3 text-left">
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full border border-teal/60 text-[13px] font-bold text-teal">{i + 1}</span>
              <span className="pt-0.5 text-[15px]">{it.text}</span></button></li>
          ))}
        </ol>
        {today.brief?.money_due_week_paise > 0 && <p className="mt-3 text-[14px] text-ivory-70">Money due this week: <b className="text-gold">{inr(today.brief.money_due_week_paise)}</b></p>}
      </div>
    </Card>
  );
}

function Engines({ rows, nav }) {
  return (
    <div className="grid gap-3 md:grid-cols-3">
      {rows.map((e) => {
        const E = ENGINES[e.key];
        const st = STATUS[e.status];
        const h = e.headline || {};
        return (
          <button key={e.key} onClick={() => nav(`/engines/${e.key}`)} className="group rounded-card border border-hairline bg-panel p-4 text-left transition hover:border-gold-deep">
            <div className="flex items-center gap-2">
              <span className="grid h-9 w-9 place-items-center rounded-full bg-gold/10 text-gold"><E.icon size={17} /></span>
              <div className="min-w-0 flex-1"><div className="truncate text-[15px] font-bold">{e.name}</div><div className="text-[12px] uppercase tracking-[0.14em] text-ivory-35">{e.tagline}</div></div>
              <ChevronRight size={16} className="text-ivory-35 group-hover:text-gold" />
            </div>
            <div className="mt-3 text-[12px] font-medium uppercase tracking-[0.14em] text-ivory-70">{h.label}</div>
            <div className="tnum text-[28px] font-extrabold tracking-[-0.03em] text-gold">{h.money ? (h.value === null || h.value === undefined ? "—" : inr(h.value, { short: true })) : (h.text ?? "—")}</div>
            {h.money && h.of ? <div className="mt-1"><Meter pct={(100 * (h.value || 0)) / h.of} /></div> : null}
            <div className="mt-2 flex flex-wrap gap-1.5"><Chip tone={st.tone}>{st.label}</Chip>
              {e.attention > 0 && e.status !== "needs_attention" && <Chip tone="gold">{e.attention} to look at</Chip>}
              {e.not_set_up > 0 && <Chip>{e.not_set_up} not set up</Chip>}</div>
          </button>
        );
      })}
    </div>
  );
}

function JourneyStrip({ board, nav }) {
  const steps = board?.steps || [];
  if (!steps.some((s) => s.count)) return null;
  return (
    <Card>
      <Kicker>Clients by journey step</Kicker>
      <div className="scroll-x mt-3 flex gap-2">
        {steps.map((s, i) => (
          <button key={s.key} onClick={() => nav(`/projects?journey=${s.key}`)} className={cx("min-w-[104px] shrink-0 rounded-input border p-2.5 text-left", s.count ? "border-gold-deep" : "border-hairline")}>
            <div className="text-[11px] uppercase tracking-[0.12em] text-ivory-35">{i + 1}. {ENGINES[s.engine]?.short}</div>
            <div className="text-[14px] font-bold">{s.label}</div>
            <div className={cx("tnum text-[22px] font-extrabold", s.count ? "text-gold" : "text-ivory-35")}>{s.count}</div>
          </button>
        ))}
      </div>
    </Card>
  );
}

function Clients({ rows, nav }) {
  return (
    <Card>
      <div className="flex items-center justify-between"><Kicker>Active clients</Kicker><span className="text-[13px] text-ivory-35">{plural(rows.length, "client")}</span></div>
      {!rows.length && <p className="mt-2 text-ivory-70">Clients show here once a contract is signed.</p>}
      <div className="mt-2 hidden md:block">
        {rows.length > 0 && (
          <table className="w-full text-[14px]">
            <thead><tr className="text-left text-[12px] uppercase tracking-[0.12em] text-ivory-35">
              <th className="py-2 font-medium">Client</th><th className="font-medium">Level</th><th className="font-medium">Step</th><th className="font-medium">Health</th>
              <th className="font-medium">Next session</th><th className="text-right font-medium">Tasks</th><th className="text-right font-medium">Due</th><th className="text-right font-medium">Used</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} onClick={() => nav(`/projects/${r.id}`)} className="cursor-pointer border-t border-hairline hover:bg-panel-raised">
                  <td className="py-2.5 pr-2"><b className="block max-w-[240px] truncate">{r.name}</b>{r.next_level_due && <Chip tone="gold">Next level due</Chip>}</td>
                  <td className="whitespace-nowrap pr-2">{r.level ? `Level ${r.level}` : "—"}</td>
                  <td className="whitespace-nowrap pr-2">{r.step_label || "—"}</td>
                  <td className="pr-2"><Chip tone={HEALTH[r.health].tone}>{HEALTH[r.health].label}</Chip></td>
                  <td className="whitespace-nowrap pr-2 text-ivory-70">{r.next_session ? `${new Date(r.next_session).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" })}, ${time(r.next_session)}` : "—"}</td>
                  <td className="tnum text-right">{r.open_tasks}</td>
                  <td className="tnum whitespace-nowrap text-right font-bold text-gold">{r.money_due_paise === null ? "—" : r.money_due_paise ? inr(r.money_due_paise, { short: true }) : "—"}</td>
                  <td className="tnum whitespace-nowrap pl-2 text-right">{r.used ? <span className={r.used.pct >= 90 ? "text-alert" : ""}>{r.used.pct}% {r.used.kind === "retainer" ? "retainer" : "budget"}</span> : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <div className="mt-2 space-y-2 md:hidden">
        {rows.map((r) => (
          <button key={r.id} onClick={() => nav(`/projects/${r.id}`)} className="block w-full rounded-input border border-hairline p-3 text-left">
            <div className="flex items-center gap-2"><b className="min-w-0 flex-1 truncate">{r.name}</b><Chip tone={HEALTH[r.health].tone}>{HEALTH[r.health].label}</Chip></div>
            <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[13px] text-ivory-70">
              <span>{r.level ? `Level ${r.level}` : "No level"}</span><span>{r.step_label || "—"}</span><span>{plural(r.open_tasks, "task")}</span>
              {r.money_due_paise ? <span className="tnum text-gold">{inr(r.money_due_paise, { short: true })} due</span> : null}
              {r.used && <span>{r.used.pct}% {r.used.kind}</span>}
              {r.next_session && <span>Next: {new Date(r.next_session).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" })}</span>}
            </div>
            {r.next_level_due && <div className="mt-1"><Chip tone="gold">Next level due</Chip></div>}
          </button>
        ))}
      </div>
    </Card>
  );
}

function Feed({ items, week, nav }) {
  const [all, setAll] = useState(false);
  return (
    <Card ai>
      <div className="flex items-center justify-between"><Kicker ai>What your employees did</Kicker><button onClick={() => nav("/employees")} className="text-[13px] font-bold text-teal">Employees</button></div>
      {week?.done > 0 && <p className="mt-2 text-[15px]"><b className="text-gold">{week.done}</b> piece{week.done === 1 ? "" : "s"} of work in the last 7 days. <b className="text-gold">{week.needed_you}</b> needed you.</p>}
      {!items.length && <p className="mt-2 text-ivory-70">Your employees' work shows here as they do it.</p>}
      <div className="mt-1">
        {(all ? items : items.slice(0, 15)).map((f) => (
          <button key={f.id} onClick={() => f.project_id && nav(`/projects/${f.project_id}`)} className="flex w-full items-start gap-3 border-t border-hairline py-2.5 text-left first:border-0">
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-teal" />
            <span className="min-w-0 flex-1 text-[14px]"><b className="text-teal">{f.employee}</b>{f.project ? <span className="text-ivory-70"> · {f.project}</span> : null}
              <span className="block">{f.text}</span>
              <span className="text-[12px] text-ivory-35">{ago(f.at)}{f.waiting ? ` · ${f.waiting} waiting for your OK` : ""} · {ENGINES[f.engine]?.short}</span></span>
          </button>
        ))}
      </div>
      {!all && items.length > 15 && <button onClick={() => setAll(true)} className="mt-2 text-[13px] font-bold text-teal">Show all {items.length}</button>}
    </Card>
  );
}

function SuggestedLeads({ nav }) {
  const s = useAct("leads.suggested");
  const refresh = useRefresh();
  if (!s.data?.length) return null;
  async function decide(id, accept) {
    try { const r = await act("leads.decide_suggested", { id, accept }); toast(accept ? "Lead added" : "Dismissed"); refresh(); if (r.project_id) nav(`/projects/${r.project_id}`); }
    catch (e) { toast(e.message, "error"); }
  }
  return (
    <Card ai>
      <Kicker ai>Found in your inbox</Kicker>
      {s.data.map((x) => (
        <div key={x.id} className="mt-3 border-t border-hairline pt-3 first:border-0">
          <div className="font-bold">{x.lead.name} <span className="font-normal text-ivory-35">· {x.lead.email}</span></div>
          <p className="mt-1 font-mono text-[13px] text-ivory-70">{x.lead.message}</p>
          <div className="mt-2 flex gap-2"><Button size="sm" variant="ai" onClick={() => decide(x.id, true)}>Add as lead</Button><Button size="sm" variant="quiet" onClick={() => decide(x.id, false)}>Dismiss</Button></div>
        </div>
      ))}
    </Card>
  );
}

