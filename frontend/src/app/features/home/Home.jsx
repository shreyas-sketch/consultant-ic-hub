// Home, written to be read in one look by people who don't live in software: the practice's brain first,
// then the decisions to stamp, what needs a look, today and the money. Large type, nothing sideways.
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { AlertTriangle, CalendarDays, ChevronRight, Sparkles, Video } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, greeting, inr, plural, time, todayLabel } from "@/shared/lib/format";
import { useMe, useOfficeLocked, useRole } from "@/app/layout/AppShell";
import { HEALTH } from "@/app/lib/office";
import { Button, Card, Chip, ErrorCard, Sheet, SkeletonList, cx, toast } from "@/app/ui";
import { Badge, Desk, Lamp, Ledger, MarginBlock, Numerals, PageHead, Row, Section } from "@/app/ui/lamp";
import { BRAIN_COLOURS, BrainCanvas, useBrainData, useBrainSkin, useDecide, useQuietBrainData } from "@/app/features/brain/kit";
import { sentence, useAgentActivity } from "@/app/features/brain/activity";
import { PEOPLE, PERSON } from "@/app/features/brain/people";

/** A section title: plain words, large enough to find from across the table. */
function Title({ children, right, ai }) {
  return (
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <h2 className="display text-[23px] font-medium leading-tight md:text-[24px]">{children}</h2>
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

// Home for everyone in the practice but outside collaborators: Neel. The brain printed large in indigo is
// the page; under it, the decisions wait as slips to stamp, then what needs a look, today and the money.
const COLOURS = BRAIN_COLOURS;
const LEGEND = [["authority", "Authority"], ["revenue", "Revenue"], ["success", "Client Success"], ["office", "Runs your day"]];

function Knows({ areas, uses }) {
  const by = Object.fromEntries((areas || []).map((a) => [a.key, a]));
  const bits = [
    by.services && ["services", by.services.link, `your ${by.services.count} services and fees`],
    by.packages && ["packages", by.packages.link, `your ${by.packages.count} levels`],
    by.clients && ["clients", by.clients.link, `${by.clients.count} clients and ${by.clients.extra?.contacts || 0} contacts`],
    by.tone && ["tone", by.tone.link, "your tone of voice"],
    by.calendar && ["calendar", by.calendar.link, "your calendar"],
    by.notes && ["notes", by.notes.link, "your meeting notes"],
    by.results && ["results", by.results.link, `${by.results.count} results you've delivered`],
    by.money && ["money", by.money.link, `${by.money.count} invoices`],
  ].filter(Boolean);
  if (!bits.length) return null;
  return (
    <p className="mx-auto max-w-[64ch] text-center text-[17px] leading-[1.85] text-ivory-70">
      It knows{" "}
      {bits.map(([k, to, t], i) => (
        <span key={t}>
          <Link to={to || "/"} className={cx("rounded px-0.5 font-medium underline decoration-1 underline-offset-4 transition-colors duration-300",
            uses.includes(k) ? "bg-teal/15 text-teal decoration-teal" : "text-ivory decoration-hairline hover:text-gold hover:decoration-gold")}>{t}</Link>
          {i < bits.length - 2 ? ", " : i === bits.length - 2 ? " and " : ""}
        </span>
      ))}
      , and briefs every employee from it.
    </p>
  );
}

function NeelHome({ d, setupCard, role }) {
  const nav = useNavigate();
  const me = useMe();
  const skin = useBrainSkin();
  const data = useBrainData();
  const { state, decide } = useDecide();
  const open = (k) => k && nav(`/agents/${k}`);
  const [current, setCurrent] = useState(null);
  const [latest, setLatest] = useState(null);
  const activity = useAgentActivity();
  const name = (k) => data.byKey[k]?.label || PERSON[k]?.label || "An employee";
  const first = (me.data?.display_name || me.data?.user?.name || "").split(" ")[0];
  const tray = data.appr.data || [];
  const others = (d?.attention || []).filter((a) => a.kind !== "approvals");
  const money = useAct("payments.list_due", {}, { enabled: !!role && role !== "member", staleTime: 60_000 });
  const t = money.data?.totals_paise;
  const next = tray[0];
  return (
    <div className="sk-neel text-[16px] leading-relaxed">
      <PageHead title={`${greeting()}${first ? `, ${first}` : ""}`}
        line={`${todayLabel()} · your office is running.${tray.length ? ` ${tray.length} decision${tray.length === 1 ? "" : "s"} wait for you.` : " Nothing waits for you."}`}
        action={tray.length > 0 && <Button variant="primary" size="lg" onClick={() => nav("/approvals")}>Review the next decision</Button>} />
      {setupCard && <div className="mb-8">{setupCard}</div>}

      <section aria-label="Your office's brain" className="relative -mx-4 mb-4 md:-mx-8">
        <BrainCanvas key={skin.tint} data={data} skin={skin} className="mx-auto h-[380px] max-w-[1180px] md:h-[520px] xl:h-[560px]" onPick={open}
          activity={activity} onCurrent={setCurrent} onLand={(w) => { setLatest(w); setCurrent(null); }}
          onLive={(e) => { if (e.kind !== "started") { setCurrent(null); setLatest({ who: name(e.agent), summary: e.kind === "handoff" ? `handed on to the ${name(e.to)}. ${e.summary}` : e.summary }); } }}
          onYou={() => document.getElementById("next")?.scrollIntoView({ behavior: "smooth", block: "center" })} youLabel={(n) => (n ? `${n} for you` : "All clear")} />
        <p className="min-h-[1.7em] truncate px-4 text-center text-[15px] text-ivory-70" aria-live="polite">
          {current !== null ? <>Briefing the <b className="font-medium text-teal">{data.byKey[PEOPLE[current].key]?.label}</b></>
            : latest ? <><b className="font-medium text-ivory">{latest.who}</b>: {latest.summary}</> : null}
        </p>
        <ul className="mt-2 flex flex-wrap justify-center gap-x-5 gap-y-1 text-[13px] text-ivory-70">
          {LEGEND.map(([k, l]) => <li key={k} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: COLOURS[k] }} />{l}</li>)}
        </ul>
      </section>
      <div className="mb-12"><Knows areas={data.brain.data?.areas} uses={current !== null ? PEOPLE[current].uses : []} /></div>

      <Desk margin={<>
        <MarginBlock title="Your office right now" right={<Link to="/agents" className="text-[13px] text-gold hover:underline">Your team</Link>}>
          <div className="grid grid-cols-4 gap-x-2 gap-y-4">
            {PEOPLE.map((p) => (
              <button key={p.key} onClick={() => open(p.key)} className="flex flex-col items-center gap-1.5 text-center" title={name(p.key)}>
                <Badge agent={p.key} size={34} pulse={activity.working.includes(p.key)} />
                <span className="w-full truncate text-[11.5px] text-ivory-70">{SHORT[p.key]}</span>
              </button>
            ))}
          </div>
          <ol className="mt-5 divide-y divide-hairline border-t border-hairline">
            {activity.events.slice(0, 4).map((e) => (
              <li key={e.id} className="flex gap-2.5 py-3">
                <span className={cx("mt-2 h-1.5 w-1.5 shrink-0 rounded-full", e.kind === "started" ? "bg-teal pulse-dot" : "bg-teal/60")} aria-hidden />
                <p className="min-w-0 text-[14px] leading-snug text-ivory-70"><b className="font-medium text-ivory">{sentence(e, name)}</b>
                  {e.summary ? ` · ${e.summary}` : ""} <span className="text-ivory-35">· {ago(e.at)}</span></p>
              </li>
            ))}
            {!activity.events.length && <li className="py-3 text-[14px] text-ivory-70">Quiet right now. New work shows up here as it happens.</li>}
          </ol>
        </MarginBlock>
        {d && <MarginBlock title="Today's calendar" right={<Link to="/calendar" className="text-[13px] text-gold hover:underline">Calendar</Link>}>
          {!d.today.sessions.length && <p className="text-[14px] text-ivory-70">No meetings today.</p>}
          <ul className="divide-y divide-hairline">
            {d.today.sessions.map((s) => (
              <li key={s.id} className="flex items-center gap-3 py-3">
                <span className="tnum w-[68px] shrink-0 text-[14px] font-medium">{time(s.start)}</span>
                <button onClick={() => nav(`/projects/${s.project_id}`)} className="min-w-0 flex-1 truncate text-left text-[14px] text-ivory-70 hover:text-ivory">{s.title}</button>
                {s.meet_link && <a href={s.meet_link} target="_blank" rel="noreferrer" className="shrink-0 text-[13.5px] font-medium text-gold hover:underline">Join</a>}
              </li>
            ))}
          </ul>
          {d.today.priorities.length > 0 && (
            <div className="mt-4 rounded-[14px] border border-hairline bg-panel p-4">
              <p className="mb-2 flex items-center gap-2 text-[13px] text-ivory-70"><Badge agent="daily_brief" size={22} />Your Chief of Staff suggests</p>
              <ol className="space-y-2 text-[14px]">{d.today.priorities.map((it, i) => (
                <li key={i}><button onClick={() => nav(it.link)} className="text-left hover:text-gold"><span className="tnum mr-2 text-ivory-35">{i + 1}</span>{it.text}</button></li>))}</ol>
            </div>
          )}
        </MarginBlock>}
      </>}>
        <Section title={next ? "Your next decision" : "Nothing waits for you"}>
          {next ? <NextDecision a={next} n={tray.length} st={state[next.id]} decide={decide} open={open} nav={nav} />
            : <p className="text-[16px] text-ivory-70">New drafts arrive here as your employees finish them.</p>}
        </Section>
        {tray.length > 1 && (
          <Section title="Waiting after this" right={<Link to="/approvals" className="text-[14px] text-gold hover:underline">See all {tray.length}</Link>}>
            <Ledger>
              {tray.slice(1, 7).map((a) => {
                const st = state[a.id];
                return (
                  <Row key={a.id} lead={<Badge agent={a.agent} />} title={a.preview?.subject || a.why}
                    sub={[a.project_name, a.employee || "Your office", ago(a.created_at)].filter(Boolean).join(" · ")}
                    right={st === "done" ? <span className="text-gold">Approved</span> : st === "skipped" ? <span>Skipped</span>
                      : <button onClick={() => decide(a.id)} disabled={st === "busy"} className="font-medium text-gold hover:underline disabled:opacity-50">{st === "busy" ? "Approving" : "Approve"}</button>} />
                );
              })}
            </Ledger>
          </Section>
        )}
        {t && (
          <Section title="Money">
            <Numerals items={[
              { value: inr(t.overdue, { short: true }), label: "overdue", tone: t.overdue ? "text-alert" : "text-ivory", onClick: () => nav("/payments?tab=overdue") },
              { value: inr(t.processing, { short: true }), label: "processing", onClick: () => nav("/payments?tab=processing") },
              { value: inr(t.upcoming, { short: true }), label: "upcoming", onClick: () => nav("/payments?tab=upcoming") },
              { value: inr(t.paid, { short: true }), label: "paid since 1 April", tone: "text-gold", onClick: () => nav("/payments?tab=paid") },
            ]} />
          </Section>
        )}
        {others.length > 0 && <Section title="Also needs a look"><Attention items={others} nav={nav} limit={6} plain /></Section>}
        {d?.goal && <Progress goal={d.goal} levels={d.levels} quarter={d.quarter} nav={nav} />}
        {role && role !== "member" && <SuggestedLeads nav={nav} />}
      </Desk>
    </div>
  );
}

const SHORT = { lead: "Leads", followup: "Follow-up", proposal: "Proposals", client_growth: "Growth", collections: "Accounts", content_strategist: "Content",
  book_pr: "Book & PR", case_study: "Case studies", engagement: "Engagement", research: "Research", meeting: "Projects", reporting: "Reporting", daily_brief: "Chief" };

/** The next decision, in lamplight: who drafted it, what it is, and the three choices. */
function NextDecision({ a, n, st, decide, open, nav }) {
  const raw = a.preview?.body ? String(a.preview.body).replace(/<[^>]+>/g, " ") : a.preview?.summary || "";
  const body = new DOMParser().parseFromString(raw, "text/html").documentElement.textContent.replace(/\s+/g, " ").trim();
  const done = st === "done" || st === "skipped";
  return (
    <div id="next" className="scroll-mt-32">
      <Lamp>
        <div className={cx("p-6 md:p-7", done && "opacity-60")}>
          <p className="flex flex-wrap items-center gap-2.5 text-[14px] text-ivory-70">
            <Badge agent={a.agent} />
            <span><button onClick={() => open(a.agent)} className="font-medium text-ivory hover:underline">{a.employee || "Your office"}</button> drafted this · {ago(a.created_at)}</span>
          </p>
          <h3 className="display mt-4 text-[28px] leading-tight">{a.preview?.subject || a.why}</h3>
          {body && <p className="mt-2.5 line-clamp-3 max-w-[70ch] text-[16.5px] leading-relaxed text-ivory-70">{body}</p>}
          {a.project_name && <button onClick={() => nav(`/projects/${a.project_id}`)} className="mt-4 inline-flex rounded-[8px] border border-hairline px-3 py-1.5 text-[13.5px] text-ivory-70 hover:text-ivory">{a.project_name}</button>}
          {st?.startsWith("error:") && <p className="mt-3 text-[14px] text-alert">{st.slice(6)}</p>}
          <div className="mt-6 flex flex-wrap items-center gap-2 border-t border-hairline pt-5">
            {done ? <span className="text-[15px] font-medium text-gold">{st === "done" ? "Approved" : "Skipped"}</span> : <>
              <Button variant="primary" busy={st === "busy"} onClick={() => decide(a.id)}>Approve and send</Button>
              <Button onClick={() => nav("/approvals")}>Edit</Button>
              <Button variant="quiet" onClick={() => decide(a.id, "skip")}>Skip</Button>
            </>}
            <span className="ml-auto text-[13px] text-ivory-35">1 of {n}</span>
          </div>
        </div>
      </Lamp>
    </div>
  );
}

/** My office while it's closed for the event: the brain to look at, and nothing to press. */
function LockedOffice() {
  const skin = useBrainSkin();
  const data = useQuietBrainData();
  return (
    <div className="sk-neel text-[16px] leading-relaxed">
      <PageHead title="Your office's brain" line="The brain at the centre, and the 13 AI employees who work from it. This is only to look at: your office is closed during the event." />
      {/* inert: nothing in the picture can be clicked, tapped or reached with the keyboard */}
      <section aria-label="Your office's brain" inert className="relative -mx-4 mb-4 select-none md:-mx-8">
        <BrainCanvas key={skin.tint} data={data} skin={skin} youLabel={() => null} className="mx-auto h-[380px] max-w-[1180px] md:h-[520px] xl:h-[560px]" />
        <ul className="mt-10 flex flex-wrap justify-center gap-x-5 gap-y-1 text-[13px] text-ivory-70">
          {LEGEND.map(([k, l]) => <li key={k} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: COLOURS[k] }} />{l}</li>)}
        </ul>
      </section>
      <p className="sr-only">The employees: {PEOPLE.map((p) => data.byKey[p.key].label).join(", ")}.</p>
      <div className="mt-8 flex justify-center"><Link to="/event" className="inline-flex h-11 items-center rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink transition hover:brightness-105">Back to the 1.5Cr Consultant Blueprint</Link></div>
    </div>
  );
}

export default function Home() {
  return useOfficeLocked() ? <LockedOffice /> : <OpenHome />;
}

function OpenHome() {
  const q = useAct("dashboard.get", {}, { refetchInterval: 60_000 });
  const me = useMe();
  const role = useRole();
  const nav = useNavigate();
  // Practices made through /signup skip the setup interview; offer it here until it's done.
  const setup = useAct("onboarding.questions", {}, { enabled: role === "owner", staleTime: 300_000 });
  const needsSetup = role === "owner" && setup.data && !Object.keys(setup.data.answers || {}).length;
  const outsider = role === "collaborator";
  const name = (me.data?.display_name || me.data?.user?.name || "").split(" ")[0];
  const d = q.data;
  const needs = d?.attention.length || 0;
  const setupCard = needsSetup && (
    <Card ai className="flex flex-wrap items-center gap-4 p-5">
      <div className="min-w-0 flex-1">
        <Title ai>Set up your office</Title>
        <p className="max-w-[62ch] text-ivory-70">Answer 10 short questions about your practice: who you work with, what you offer and your three levels. The brain learns from these answers, and your employees write from them.</p>
      </div>
      <Button variant="primary" onClick={() => nav("/onboarding")}>Start the setup</Button>
    </Card>
  );
  if (!outsider) return <NeelHome d={d} setupCard={setupCard} role={role} />;

  // An outside collaborator: what they're part of, without the practice's brain.
  return (
    <div className="mx-auto max-w-[1320px] space-y-6 text-[16px] leading-relaxed">
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-1">
        <div>
          <p className="text-[14px] text-ivory-70">{todayLabel()}</p>
          <h1 className="display mt-0.5 text-[34px] leading-tight md:text-[42px]">{greeting()}{name ? `, ${name}` : ""}</h1>
        </div>
        {d && <p className="text-[16px] text-ivory-70">{needs ? <><b className="font-semibold text-ivory">{needs === 1 ? "One thing needs" : `${needs} things need`} you</b> today.</> : "Nothing needs you right now."}</p>}
      </header>
      {q.isLoading && <SkeletonList rows={3} />}
      {q.isError && <ErrorCard error={q.error} retry={() => q.refetch()} />}
      {d && (
        <>
          <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
            <Attention items={d.attention} nav={nav} />
            <Today today={d.today} nav={nav} />
          </div>
          <Clients rows={d.clients} board={d.journey} due={(d.attention.find((a) => a.kind === "next_level") || {}).count || 0} nav={nav} />
          <Feed items={d.feed} week={d.work_week} nav={nav} />
        </>
      )}
    </div>
  );
}

function Attention({ items, nav, limit = 5, plain }) {
  const [all, setAll] = useState(false);
  return (
    <Card className={cx("p-5", plain && "border-0 bg-transparent p-0 shadow-none")}>
      <Title right={plain && items.length > limit ? <More onClick={() => nav("/approvals")}>All {items.length}</More> : null}>{plain ? "What needs you" : "Needs you"}</Title>
      {!items.length && <p className="text-ivory/85">Nothing is waiting on you.</p>}
      <ul>
        {(all ? items : items.slice(0, limit)).map((it, i) => (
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
      {!plain && items.length > limit && <button onClick={() => setAll(!all)} className="mt-2 min-h-[44px] text-[16px] font-bold text-gold">{all ? "Show fewer" : `Show all ${items.length}`}</button>}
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
