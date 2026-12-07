// The dashboard, written to be read in one look by people who don't live in software:
// one plain sentence on top, what needs you, your clients, money this year, the three engines,
// and what your employees did. Large type, sentence-case titles, nothing that scrolls sideways.
import { useState } from "react";
import { useNavigate } from "react-router";
import { AlertTriangle, CalendarDays, ChevronRight, Sparkles, Video } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, greeting, inr, plural, time, todayLabel } from "@/shared/lib/format";
import { useMe, useRole } from "@/app/layout/AppShell";
import { ENGINES, HEALTH, STATUS } from "@/app/lib/office";
import { Button, Card, Chip, ErrorCard, Meter, Sheet, SkeletonList, cx, toast } from "@/app/ui";

/** A section title: plain words, large enough to find from across the table. */
function Title({ children, right, ai }) {
  return (
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <h2 className={cx("text-[21px] font-extrabold tracking-[-0.01em] md:text-[22px]", ai && "text-teal")}>{children}</h2>
      {right}
    </div>
  );
}

const More = ({ onClick, children, ai }) => (
  <button onClick={onClick} className={cx("inline-flex min-h-[44px] items-center gap-1 text-[16px] font-bold", ai ? "text-teal" : "text-gold")}>
    {children}<ChevronRight size={18} aria-hidden />
  </button>
);

const day = (iso) => new Date(iso).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" });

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
  const needs = d.attention.length;
  return (
    <div className="mx-auto max-w-[1180px] space-y-6 text-[17px] leading-relaxed">
      <header className="rise">
        <p className="text-[16px] text-ivory-70">{todayLabel()}</p>
        <h1 className="mt-1 text-[30px] font-extrabold leading-tight tracking-[-0.02em] md:text-[34px]">{greeting()}{name ? `, ${name}` : ""}</h1>
        <p className="mt-2 max-w-[62ch] text-[18px] text-ivory/90">
          {needs ? <>{needs === 1 ? "One thing needs" : `${needs} things need`} you today. Everything else is in hand.</> : "Nothing needs you right now. Your employees are working."}
        </p>
      </header>

      {needsSetup && (
        <Card ai className="rise p-5">
          <Title ai>Set up your office</Title>
          <p className="max-w-[62ch]">Answer 10 short questions about your practice: who you work with, what you offer and your three levels. Your employees write from these answers.</p>
          <Button className="mt-4" variant="primary" onClick={() => nav("/onboarding")}>Start the setup</Button>
        </Card>
      )}

      {/* The year's money first: received, confirmed, expected, and where it came from. */}
      {d.goal && <Progress goal={d.goal} levels={d.levels} quarter={d.quarter} nav={nav} />}

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Attention items={d.attention} nav={nav} />
        <Today today={d.today} nav={nav} />
      </div>

      <Clients rows={d.clients} board={d.journey} due={(d.attention.find((a) => a.kind === "next_level") || {}).count || 0} nav={nav} />
      <Engines rows={d.engines} nav={nav} />

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Feed items={d.feed} week={d.work_week} nav={nav} />
        <div className="space-y-6">
          {role && role !== "collaborator" && <SuggestedLeads nav={nav} />}
          {d.budget && d.budget.state !== "ok" && (
            <Card ai className="p-5"><Title ai>AI budget</Title>
              <p className="mb-3">{d.budget.state === "reached" ? "This month's AI budget is used up, so your employees are paused." : `You've used ${d.budget.pct}% of this month's AI budget.`}</p>
              <Meter pct={d.budget.pct} ai /></Card>
          )}
        </div>
      </div>
    </div>
  );
}

function Attention({ items, nav }) {
  const [all, setAll] = useState(false);
  return (
    <Card className="p-5">
      <Title>Needs you</Title>
      {!items.length && <p className="text-ivory/85">Nothing is waiting on you.</p>}
      <ul>
        {(all ? items : items.slice(0, 5)).map((it, i) => (
          <li key={i}>
            <button onClick={() => nav(it.link)} className="flex min-h-[60px] w-full items-center gap-4 border-t border-hairline py-3 text-left first:border-0 hover:text-gold">
              {it.kind === "approvals" ? <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-teal/15 text-teal"><Sparkles size={18} aria-hidden /></span>
                : it.alert ? <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-alert/15 text-alert"><AlertTriangle size={18} aria-hidden /></span>
                  : <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-gold/15 text-gold"><ChevronRight size={18} aria-hidden /></span>}
              <span className="min-w-0 flex-1 break-words text-[17px] font-semibold">{it.text}{it.at && <span className="block text-[15px] font-normal text-ivory-70">{ago(it.at)}</span>}</span>
              <span className="hidden shrink-0 text-[15px] font-bold text-gold sm:inline">Open</span>
            </button>
          </li>
        ))}
      </ul>
      {items.length > 5 && <button onClick={() => setAll(!all)} className="mt-2 min-h-[44px] text-[16px] font-bold text-gold">{all ? "Show fewer" : `Show all ${items.length}`}</button>}
    </Card>
  );
}

function Today({ today, nav }) {
  return (
    <Card ai className="p-5">
      <Title ai right={<More ai onClick={() => nav("/calendar")}>Calendar</More>}>Today</Title>
      {!today.sessions.length && <p className="flex items-center gap-2 text-ivory/85"><CalendarDays size={18} className="shrink-0 text-ivory-70" aria-hidden />No meetings today.</p>}
      {today.sessions.map((s) => (
        <div key={s.id} className="flex min-h-[56px] items-center gap-3 border-t border-hairline py-2 first:border-0">
          <span className="tnum w-24 shrink-0 text-[17px] font-bold text-gold">{time(s.start)}</span>
          <button onClick={() => nav(`/projects/${s.project_id}`)} className="min-w-0 flex-1 truncate text-left font-bold">{s.title}</button>
          {s.meet_link && <a href={s.meet_link} target="_blank" rel="noreferrer" aria-label="Join the call" className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-hairline"><Video size={18} /></a>}
        </div>
      ))}
      <div className="mt-4 border-t border-hairline pt-4">
        <p className="mb-2 font-bold text-teal">{today.brief ? "Your Chief of Staff suggests" : "Your top three"}</p>
        {!today.priorities.length && <p className="text-ivory/85">All clear. Nothing urgent today.</p>}
        <ol className="space-y-3">
          {today.priorities.map((it, i) => (
            <li key={i}><button onClick={() => nav(it.link)} className="flex w-full items-start gap-3 text-left">
              <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-teal/60 text-[15px] font-bold text-teal">{i + 1}</span>
              <span className="min-w-0 pt-0.5 break-words">{it.text}</span></button></li>
          ))}
        </ol>
        {today.brief?.money_due_week_paise > 0 && <p className="mt-4">Money due this week: <b className="tnum text-gold">{inr(today.brief.money_due_week_paise)}</b></p>}
      </div>
    </Card>
  );
}

function Clients({ rows, board, due, nav }) {
  const steps = (board?.steps || []).filter((s) => s.count);
  const atStep = (steps.find((s) => s.key === "next_level") || {}).count || 0;
  return (
    <Card className="p-5">
      <Title right={<More onClick={() => nav("/projects")}>All clients and leads</More>}>Your clients</Title>
      {steps.length > 0 && (
        <div className="mb-4">
          <p className="mb-2 text-[16px] text-ivory-70">Where everyone is in the journey</p>
          <div className="flex flex-wrap gap-2">
            {steps.map((s) => (
              <button key={s.key} onClick={() => nav(`/projects?journey=${s.key}`)}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-full border border-gold-deep px-4 text-[16px] font-bold hover:bg-gold/10">
                {s.label}<span className="tnum grid h-7 min-w-[28px] place-items-center rounded-full bg-gold/20 px-1.5 text-[15px] text-gold">{s.count}</span>
              </button>
            ))}
          </div>
          {due > atStep && (
            // "Due for the next level" is a moment in the work, not a step: say where the others are, so the numbers agree.
            <p className="mt-2 text-[14px] text-ivory-70">
              {due} client{due !== 1 ? "s are" : " is"} due for the next level: {atStep ? `${atStep} at the Next level step, ` : ""}{due - atStep} still in Results or Retained.{" "}
              <button className="underline hover:text-gold" onClick={() => nav("/growth")}>See them</button>
            </p>
          )}
        </div>
      )}
      {!rows.length && <p className="text-ivory/85">Clients show here once a contract is signed.</p>}
      <ul className="space-y-3">
        {rows.map((r) => {
          const h = HEALTH[r.health] || HEALTH.on_track;
          return (
            <li key={r.id}>
              <button onClick={() => nav(`/projects/${r.id}`)}
                className="grid w-full grid-cols-2 gap-x-6 gap-y-3 rounded-input border border-hairline bg-bg/40 p-4 text-left transition hover:border-gold-deep md:grid-cols-[minmax(0,1.6fr)_repeat(3,minmax(0,1fr))_auto] md:items-center">
                <span className="col-span-2 min-w-0 md:col-span-1">
                  <b className="block break-words text-[18px]">{r.name}</b>
                  <span className="mt-1 flex flex-wrap gap-2"><Chip tone={h.tone} className="text-[14px]">{h.label}</Chip>{r.next_level_due && <Chip tone="gold" className="text-[14px]">Ready for the next level</Chip>}</span>
                  {(r.open_tasks > 0 || r.money_due_paise > 0 || r.used) && (
                    <span className="mt-1 block text-[15px] text-ivory-70">
                      {[r.open_tasks > 0 && plural(r.open_tasks, "open task"), r.money_due_paise > 0 && `${inr(r.money_due_paise)} due`,
                        r.used && `${r.used.pct}% of the ${r.used.kind === "retainer" ? "retainer" : "budget"} used`].filter(Boolean).join(". ")}
                    </span>
                  )}
                </span>
                <Fact label="Level">{r.level ? `Level ${r.level}` : "Not chosen"}</Fact>
                <Fact label="Where they are">{r.step_label || "Not started"}</Fact>
                <Fact label="Next meeting">{r.next_session ? `${day(r.next_session)}, ${time(r.next_session)}` : "None booked"}</Fact>
                <span className="hidden text-[16px] font-bold text-gold md:inline">Open</span>
              </button>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

// The year's received figure, said plainly as the work of a few clients, and how they got there.
function EarnedBanner({ data, onOpen }) {
  const n = data.clients.length;
  const paths = {};
  for (const c of data.clients) {
    const k = (c.steps || []).map((x) => x.label).join(" → ");
    paths[k] = (paths[k] || 0) + 1;
  }
  const rows = Object.entries(paths).sort((a, b) => b[1] - a[1] || b[0].length - a[0].length);
  return (
    <button onClick={onOpen} className="mt-5 block w-full rounded-card border-2 border-gold bg-gold/10 p-5 text-left hover:bg-gold/15">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="tnum text-[26px] font-extrabold leading-tight text-gold md:text-[30px]">{inr(data.total_paise)}</span>
        <span className="text-[20px] font-bold md:text-[22px]">earned from just {plural(n, "client")}</span>
      </div>
      <p className="mt-1 text-[16px] text-ivory/85">Since 1 April, every rupee received came from these {n}. Each moved up a level, or stayed on a retainer:</p>
      <div className="mt-3 grid gap-2 md:grid-cols-2">
        {rows.map(([path, count]) => (
          <div key={path} className="flex items-start gap-2 text-[15px]">
            <b className="tnum shrink-0 text-gold">{count} ×</b><span className="min-w-0">{path}</span>
          </div>
        ))}
      </div>
      <span className="mt-4 inline-flex min-h-[40px] items-center gap-1 rounded-full bg-gold px-4 text-[15px] font-extrabold text-ink">
        See the {n} clients<ChevronRight size={17} aria-hidden /></span>
    </button>
  );
}

// The clients this year's money came from, each with the levels they took and what each brought in.
function EarnedFrom({ open, onClose, data }) {
  const total = (c) => (c.steps || []).reduce((a, x) => a + (x.paise || 0), 0);
  const clients = [...data.clients].sort((a, b) => total(b) - total(a));
  return (
    <Sheet open={open} onClose={onClose} title={`${inr(data.total_paise)} from ${plural(clients.length, "client")}`} wide>
      <p className="text-[15px] text-ivory-70">Received since 1 April, client by client, with each level they took on the way.</p>
      <div className="mt-3 space-y-2">
        {clients.map((c) => (
          <div key={c.name} className="rounded-input border border-hairline p-3">
            <div className="flex items-baseline gap-2"><b className="min-w-0 flex-1 break-words">{c.name}</b><b className="tnum text-gold">{inr(total(c))}</b></div>
            {c.contact && <div className="text-[13px] text-ivory-70">{c.contact}</div>}
            <div className="mt-2 flex flex-wrap items-center gap-1 text-[13px]">
              {(c.steps || []).map((x, i) => (
                <span key={i} className="inline-flex items-center gap-1">{i > 0 && <ChevronRight size={13} className="text-ivory-35" aria-hidden />}
                  <Chip tone={x.level === 3 ? "gold" : x.level ? "teal" : "muted"}>{x.label}</Chip></span>
              ))}
            </div>
            <div className="mt-2 space-y-0.5 text-[13px] text-ivory-70">
              {(c.steps || []).map((x, i) => (
                <div key={i} className="flex gap-2"><span className="min-w-0 flex-1">{x.label}{x.when ? ` · ${x.when}` : ""}</span><span className="tnum">{inr(x.paise)}</span></div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <p className="mt-3 text-right text-[15px]">Total: <b className="tnum text-gold">{inr(data.total_paise)}</b></p>
    </Sheet>
  );
}

const Fact = ({ label, children }) => (
  <span className="min-w-0">
    <span className="block text-[15px] text-ivory-70">{label}</span>
    <span className="block break-words text-[17px] font-semibold">{children}</span>
  </span>
);

function Progress({ goal, levels, quarter, nav }) {
  const [from, setFrom] = useState(false);
  const g = goal.goal_paise || 0;
  const seg = (v) => (g ? Math.max(0, Math.min(100, (100 * v) / g)) : 0);
  const rec = seg(goal.received_paise);
  const conf = Math.min(100 - rec, seg(goal.confirmed_paise));
  const fc = Math.min(100 - rec - conf, seg(goal.forecast_paise));
  const figures = [
    ["Received", goal.received_paise, "bg-gold", "In your account"],
    ["Confirmed", goal.confirmed_paise, "bg-gold/55", "Agreed, not yet due"],
    ["Expected", goal.forecast_paise, "bg-gold/25", "Likely from open proposals"],
  ];
  return (
    <Card className="p-5">
      <Title right={g ? <span className="text-[17px] text-ivory/85">Your target for the year: <b className="tnum text-gold">{inr(g)}</b></span>
        : <More onClick={() => nav("/settings/profile")}>Set your target for the year</More>}>Money this financial year</Title>
      <p className="-mt-2 mb-3 text-[15px] text-ivory-70">Figures are for 1 April to 31 March unless marked otherwise.</p>
      <div className="flex h-5 w-full overflow-hidden rounded-full bg-hairline" role="img" aria-label="Received, confirmed and expected against your target for the year">
        <div className="h-full bg-gold" style={{ width: `${rec}%` }} />
        <div className="h-full bg-gold/55" style={{ width: `${conf}%` }} />
        <div className="h-full bg-gold/25" style={{ width: `${fc}%` }} />
      </div>
      <div className="mt-4 grid gap-4 sm:grid-cols-3">
        {figures.map(([l, v, c, what]) => (
          <div key={l} className="min-w-0">
            <div className="flex items-center gap-2 text-[16px] font-bold"><span className={cx("h-3 w-3 shrink-0 rounded-full", c)} aria-hidden />{l}</div>
            <div className="tnum mt-1 break-words text-[26px] font-extrabold leading-tight md:text-[28px]">{inr(v)}</div>
            <div className="text-[15px] text-ivory-70">{what}</div>
          </div>
        ))}
      </div>
      {goal.earned_from && <EarnedBanner data={goal.earned_from} onOpen={() => setFrom(true)} />}
      {goal.earned_from && <EarnedFrom open={from} onClose={() => setFrom(false)} data={goal.earned_from} />}
      {goal.received_12m_paise > 0 && (
        <p className="mt-4 text-[17px]">Received in the last 12 months: <b className="tnum text-gold">{inr(goal.received_12m_paise)}</b></p>
      )}
      {quarter?.next && (
        <button onClick={() => nav("/reports?tab=forecast")} className="mt-5 flex min-h-[52px] w-full items-center gap-3 rounded-input bg-panel-raised px-4 py-3 text-left">
          <span className="min-w-0 flex-1">Next quarter ({quarter.next.months}): <b className="tnum text-gold">{inr(quarter.next.confirmed_paise)}</b> confirmed
            {quarter.next.pipeline_paise > 0 && <>, and <b className="tnum">{inr(quarter.next.pipeline_paise)}</b> expected</>}</span>
          <ChevronRight size={20} className="shrink-0 text-gold" aria-hidden />
        </button>
      )}
      {levels?.levels?.length === 3 && (
        <div className="mt-5 grid gap-3 md:grid-cols-3">
          {levels.levels.map((lv) => {
            const have = levels.seats[String(lv.n)] || 0;
            const want = levels.targets[String(lv.n)] || 0;
            return (
              <button key={lv.n} onClick={() => nav("/growth")} className="min-w-0 rounded-input border border-hairline p-4 text-left hover:border-gold-deep">
                <div className="text-[15px] text-ivory-70">Level {lv.n}</div>
                <div className="break-words font-bold">{lv.name}</div>
                <div className="mt-2 flex items-center gap-1" aria-hidden>
                  {Array.from({ length: Math.max(want, have, 1) }).slice(0, 12).map((_, i) => <span key={i} className={cx("h-3 flex-1 rounded-full", i < have ? "bg-gold" : "bg-hairline")} />)}
                </div>
                <div className="tnum mt-2 text-[16px]">{plural(have, "client")} this year{want ? `, target ${want}` : ""}</div>
              </button>
            );
          })}
        </div>
      )}
      {levels?.levels?.length === 3 && (
        <p className="mt-2 text-[14px] text-ivory-70">{levels.paying
          ? `Of the ${levels.paying.count} clients who paid since 1 April, how many took each level. A client who moved up counts at each level it took${levels.paying.retainer ? `; ${levels.paying.retainer} also went on to a monthly retainer` : ""}.`
          : "A level's clients this year: those who took it since 1 April, and those still at it who started earlier."}</p>
      )}
    </Card>
  );
}

function Engines({ rows, nav }) {
  return (
    <section>
      <Title>Your three engines</Title>
      <div className="grid gap-4 md:grid-cols-3">
        {rows.map((e) => {
          const E = ENGINES[e.key];
          const st = STATUS[e.status] || STATUS.running;
          const h = e.headline || {};
          return (
            <button key={e.key} onClick={() => nav(`/engines/${e.key}`)} className="group flex min-w-0 flex-col items-stretch justify-start rounded-card border border-hairline bg-panel p-5 text-left transition hover:border-gold-deep">
              <div className="flex items-center gap-3">
                {E && <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-gold/10 text-gold"><E.icon size={20} aria-hidden /></span>}
                <div className="min-w-0 flex-1"><div className="break-words text-[19px] font-extrabold">{e.name}</div><div className="text-[15px] text-ivory-70">{e.tagline}</div></div>
              </div>
              <div className="mt-4 text-[16px] text-ivory/85">{h.label}</div>
              <div className="tnum break-words text-[28px] font-extrabold leading-tight text-gold">{h.money ? (h.value === null || h.value === undefined ? "None yet" : inr(h.value)) : (h.text ?? "None yet")}</div>
              {h.money && h.of ? <div className="mt-2"><Meter pct={(100 * (h.value || 0)) / h.of} /></div> : null}
              <div className="mt-3 flex flex-wrap gap-2"><Chip tone={st.tone} className="text-[14px]">{st.label}</Chip>
                {e.attention > 0 && e.status !== "needs_attention" && <Chip tone="gold" className="text-[14px]">{e.attention} to look at</Chip>}
                {e.not_set_up > 0 && <Chip className="text-[14px]">{e.not_set_up} not set up</Chip>}</div>
              {e.reason && e.status !== "running" && <p className="mt-2 text-[14px] text-ivory-70">{e.reason}</p>}
            </button>
          );
        })}
      </div>
    </section>
  );
}

function Feed({ items, week, nav }) {
  const [all, setAll] = useState(false);
  const shown = all ? items : items.slice(0, 6);
  return (
    <Card ai className="p-5">
      <Title ai right={<More ai onClick={() => nav("/employees")}>Your employees</More>}>What your employees did</Title>
      {week?.done > 0 && <p className="mb-2">In the last 7 days: <b className="text-gold">{plural(week.done, "piece")} of work</b>, and <b className="text-gold">{week.needed_you}</b> needed you.</p>}
      {!items.length && <p className="text-ivory/85">Your employees' work shows here as they do it.</p>}
      <ul>
        {shown.map((f) => (
          <li key={f.id}>
            <button onClick={() => f.project_id && nav(`/projects/${f.project_id}`)} className="flex w-full items-start gap-3 border-t border-hairline py-3 text-left first:border-0">
              <span className="mt-2.5 h-2 w-2 shrink-0 rounded-full bg-teal" aria-hidden />
              <span className="min-w-0 flex-1">
                <b className="text-teal">{f.employee}</b>{f.project ? <span className="text-ivory/85">, for {f.project}</span> : null}
                <span className="line-clamp-3 block break-words text-[16px]">{f.text}</span>
                <span className="text-[15px] text-ivory-70">{ago(f.at)}{f.waiting ? `. ${f.waiting} waiting for your OK` : ""}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      {items.length > 6 && <button onClick={() => setAll(!all)} className="mt-2 min-h-[44px] text-[16px] font-bold text-teal">{all ? "Show fewer" : `Show all ${items.length}`}</button>}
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
    <Card ai className="p-5">
      <Title ai>Found in your inbox</Title>
      {s.data.map((x) => (
        <div key={x.id} className="mt-3 border-t border-hairline pt-3 first:mt-0 first:border-0 first:pt-0">
          <div className="break-words font-bold">{x.lead.name}</div>
          <div className="break-all text-[15px] text-ivory-70">{x.lead.email}</div>
          <p className="mt-1 line-clamp-4 break-words text-[16px] text-ivory/85">{x.lead.message}</p>
          <div className="mt-3 flex flex-wrap gap-2"><Button variant="ai" onClick={() => decide(x.id, true)}>Add as lead</Button><Button variant="quiet" onClick={() => decide(x.id, false)}>Dismiss</Button></div>
        </div>
      ))}
    </Card>
  );
}
