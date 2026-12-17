// The LinkedIn Client Blueprint: what the LinkedIn Agent made for one participant (their plan for winning clients through their own
// network, with LinkedIn Ads, and the landing page those ads send people to). The admin and the speaker open anyone's; a participant
// sees theirs locked until an admin opens it. Data: /api/blueprint (backend/app/domain/event/blueprint.py).
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { useReducedMotion } from "motion/react";
import { ArrowLeft, ArrowRight, BookOpen, CheckCircle2, Download, ExternalLink, FileText, Globe, Linkedin, Loader2, Lock, Megaphone, MousePointerClick, Play, Search, UserRound } from "lucide-react";
import BlueprintAds from "./BlueprintAds";
import { get } from "@/shared/api";
import { ErrorCard, Skeleton, cx } from "@/app/ui";
import { useMe } from "@/app/layout/AppShell";
import { Orb } from "./Expert";

// What the agent read: its short name, and what it is doing while it reads it.
const READ = [
  [Linkedin, "LinkedIn profile and posts", "Reading their LinkedIn profile and posts"],
  [BookOpen, "Niche Recommendation", "Reading their Niche Recommendation"],
  [FileText, "Credibility Code", "Reading their Credibility Code"],
  [UserRound, "Onboarding answers", "Reading their onboarding answers and client profile"],
  [Search, "Buyer and ads research", "Researching their buyers and LinkedIn Ads"],
];

// What the agent did in each section of the Blueprint, by the section's label (two sections are both "STEP BY STEP").
const DID = {
  "WHERE YOU STAND": "Read your LinkedIn the way your buyer would",
  "THIS WEEK": "Found the profile fixes to make first",
  "YOUR NETWORK": "Mapped your network into warm pools",
  "STEP BY STEP": ["Wrote the searches that find them, click by click", "Set up your first campaign, step by step"],
  "OUTREACH": "Wrote your first messages",
  "THE CONVERSATION": "Planned the call that ends in a signed first step",
  "LINKEDIN ADS": "Designed how your LinkedIn Ads will work",
  "BUDGET": "Set your ad budget, month by month",
  "THE ADS": "Wrote your ads from your own best material",
  "MEASURE AND GROW": "Built your Friday scorecard",
};
const GENERIC = ["Read your LinkedIn the way your buyer would", "Mapped your network into warm pools", "Wrote your first messages",
  "Designed how your LinkedIn Ads will work", "Set your ad budget, month by month", "Built your LinkedIn Ads landing page"];

// With the ads view ready, the ads sections open it (where they are) instead of the PDF page.
const ADS_ANCHOR = { "LINKEDIN ADS": "ads-how", "BUDGET": "ads-budget", "STEP BY STEP": [null, "ads-setup"], "THE ADS": "ads-ads" };

function stepsOf(b) {
  const adsReady = b.ads?.status === "ready" && !!b.ads.view;
  const seen = {};
  const out = (b.read?.sections || []).map((s) => {
    const d = DID[s.label.toUpperCase()];
    const i = (seen[s.label] = (seen[s.label] || 0) + 1) - 1;
    const did = Array.isArray(d) ? d[Math.min(i, d.length - 1)] : d || s.label.charAt(0) + s.label.slice(1).toLowerCase();
    const anchor = adsReady ? ADS_ANCHOR[s.label.toUpperCase()] : null;
    const ads = Array.isArray(anchor) ? anchor[Math.min(i, anchor.length - 1)] : anchor;
    return { key: `s${s.n}-${s.page}`, did, title: s.title, line: s.line, page: s.page, n: s.n, ads: ads || null };
  });
  if (b.page) out.push({ key: "page", did: "Built your LinkedIn Ads landing page", title: "The page your ads send people to", line: "One page that turns a click into a booked conversation.", landing: true });
  return out;
}

export default function Blueprint() {
  const me = useMe();
  if (me.isLoading) return <Skeleton className="h-[300px] rounded-frame" />;
  return me.data?.user?.niche_expert ? <Team /> : <Mine />;
}

/** A participant: theirs, once it is opened for them; locked until then. */
function Mine() {
  const q = useQuery({ queryKey: ["blueprint", "mine"], queryFn: () => get("/api/blueprint/mine") });
  const me = useMe();
  if (q.isLoading) return <Skeleton className="h-[300px] rounded-frame" />;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  if (!q.data.open) return <Locked ready={q.data.exists} />;
  return <Shell><FirstLook b={q.data.blueprint} who={me.data?.user?.name} /></Shell>;
}

// The run plays the first time a Blueprint is opened in a session (it takes about a minute); after that, the result, and
// "Replay the run" shows it again.
function FirstLook({ b, who, back }) {
  const k = `bp-run-${b.id}`;
  const [play] = useState(() => { try { return !sessionStorage.getItem(k); } catch { return true; } });
  useEffect(() => { try { sessionStorage.setItem(k, "1"); } catch { /* storage blocked */ } }, [k]);
  return <Workspace b={b} who={who} back={back} play={play} />;
}

function Shell({ children }) {
  return (
    <div className="rise mx-auto max-w-[1320px]">
      <Link to="/event" className="mb-3 inline-flex items-center gap-1.5 text-[13.5px] text-ivory-70 hover:text-ivory"><ArrowLeft size={14} aria-hidden />1.5Cr Consultant Blueprint</Link>
      {children}
    </div>
  );
}

function Locked({ ready }) {
  return (
    <div className="rise mx-auto max-w-[920px]">
      <Link to="/event" className="mb-2 inline-flex items-center gap-1.5 text-[13.5px] text-ivory-70 hover:text-ivory"><ArrowLeft size={14} aria-hidden />1.5Cr Consultant Blueprint</Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="display flex items-center gap-2 text-[32px] leading-tight"><Linkedin size={24} className="text-gold" aria-hidden />LinkedIn Client Blueprint</h1>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-hairline px-3 py-1 text-[13px] text-ivory-70"><Lock size={13} aria-hidden />Locked</span>
      </div>
      <p className="mt-2 max-w-[70ch] text-[15.5px] text-ivory-70">Your next clients are already in your network. The LinkedIn Agent has worked out who they are, how to reach them, the ads that bring the rest to you, and the page those ads open.</p>
      <div className="mt-8 overflow-hidden rounded-frame border border-hairline bg-panel">
        <ul className="divide-y divide-hairline">
          {GENERIC.map((t) => (
            <li key={t} className="flex items-center gap-3 px-5 py-3.5 text-[15px] text-ivory-35"><Lock size={14} aria-hidden />{t}</li>))}
        </ul>
        <div className="grid place-items-center border-t border-hairline p-6 text-center">
          <span className="grid h-12 w-12 place-items-center rounded-full border border-gold/40 text-gold"><Lock size={20} aria-hidden /></span>
          <p className="mt-3 text-[15px] font-medium">{ready ? "Ready, and locked until your session" : "Locked until your session"}</p>
          <p className="mt-1 text-[13.5px] text-ivory-70">Your speaker will open it with you on Day 3.</p>
        </div>
      </div>
    </div>
  );
}

/** The admin and the speaker: every participant with a Blueprint, then one of them. */
function Team() {
  const q = useQuery({ queryKey: ["blueprint", "list"], queryFn: () => get("/api/blueprint/list") });
  const [params, setParams] = useSearchParams();
  const pick = params.get("for") || "";
  const setPick = (id) => setParams(id ? { for: id } : {});
  if (q.isLoading) return <Skeleton className="h-[300px] rounded-frame" />;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  const rows = q.data.rows || [];
  return <Shell>{pick ? <One id={pick} rows={rows} back={() => setPick("")} /> : <Choose rows={rows} setPick={setPick} />}</Shell>;
}

function Choose({ rows, setPick }) {
  const [find, setFind] = useState("");
  const f = find.trim().toLowerCase();
  const shown = f ? rows.filter((r) => `${r.name} ${r.practice} ${r.headline} ${r.coach}`.toLowerCase().includes(f)) : rows;
  return (
    <div>
      <div className="flex items-center gap-4">
        <Orb />
        <div><h1 className="display text-[32px] leading-tight">LinkedIn Agent</h1>
          <p className="text-[15px] text-ivory-70">Each participant's LinkedIn Client Blueprint and landing page. Choose whose to show.</p></div>
      </div>
      {!rows.length ? (
        <p className="mt-8 rounded-frame border border-hairline bg-panel p-6 text-ivory-70">No Blueprints yet. An admin adds them under Admin › LinkedIn.</p>
      ) : (<>
        <label className="mt-6 flex max-w-md items-center gap-2 rounded-input border border-hairline bg-panel px-3">
          <Search size={15} className="text-ivory-35" aria-hidden />
          <input value={find} onChange={(e) => setFind(e.target.value)} placeholder={`Find among ${rows.length} participants`} aria-label="Find a participant" className="h-11 w-full bg-transparent text-[15px] focus:outline-none" />
        </label>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((r) => (
            <button key={r.id} onClick={() => setPick(r.id)} className="group rounded-[14px] border border-hairline bg-panel p-4 text-left transition hover:border-gold/50">
              <span className="block text-[16px] font-medium">{r.name || "Unnamed"}</span>
              <span className="mt-0.5 line-clamp-2 block text-[13.5px] text-ivory-70">{r.headline || r.practice}</span>
              <span className="mt-2 flex flex-wrap gap-1.5 text-[12px]">
                {r.pdf && <span className="inline-flex items-center gap-1 rounded-full border border-teal/40 px-2 py-0.5"><CheckCircle2 size={11} className="text-teal" aria-hidden />Blueprint{r.sections ? ` · ${r.sections} steps` : ""}</span>}
                {r.page && <span className="inline-flex items-center gap-1 rounded-full border border-teal/40 px-2 py-0.5"><CheckCircle2 size={11} className="text-teal" aria-hidden />Landing page</span>}
                {r.open && <span className="inline-flex items-center gap-1 rounded-full border border-gold/40 px-2 py-0.5 text-gold">Open to them</span>}
              </span>
              <span className="mt-2 flex justify-end text-[12.5px]"><span className="inline-flex items-center gap-1 text-gold opacity-0 transition group-hover:opacity-100">Show the work<ArrowRight size={13} aria-hidden /></span></span>
            </button>))}
          {!shown.length && <p className="text-ivory-70">No one matches.</p>}
        </div>
      </>)}
    </div>
  );
}

function One({ id, rows, back }) {
  const q = useQuery({ queryKey: ["blueprint", id], queryFn: () => get(`/api/blueprint/${id}`),
    refetchInterval: (qq) => (["queued", "building"].includes(qq.state.data?.ads?.status) ? 15000 : false) });
  const row = rows.find((r) => r.id === id);
  if (q.isLoading) return <Skeleton className="h-[300px] rounded-frame" />;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  return <FirstLook key={id} b={q.data} who={row?.name || q.data.name} back={back} />;
}

// What the agent is doing inside one step of the run, a line at a time.
const DOING = {
  read: ["Opening it", "Reading it through", "Noting what matters for the plan"],
  write: ["Working it out from what it read", "Checking it against their documents", "Writing it up"],
  ads: ["Choosing who should see the ads", "Setting the budget, month by month", "Writing each ad"],
  page: ["Laying out the page", "Writing what it says", "Adding the step to book a call"],
};
const VERB = { Read: "Reading", Found: "Finding", Mapped: "Mapping", Wrote: "Writing", Planned: "Planning", Designed: "Designing", Set: "Setting", Built: "Building", Drew: "Drawing" };
const doing = (did) => did.replace(/^(\w+)/, (w) => VERB[w] || w);

/** The run as a list of steps, each with how long a real run would spend on it (milliseconds). */
function runOf(b, sections, adsReady) {
  return [
    ...READ.map(([, t, now], i) => ({ phase: 0, label: t, now, kind: "read", ms: [3400, 4600, 3900, 3200, 5600][i] })),
    ...sections.map((s, i) => ({ phase: 1, label: s.did, now: doing(s.did), kind: "write", ms: 4200 + ((i * 1300) % 2200) })),
    ...(adsReady ? [{ phase: 2, label: "Drew the LinkedIn Ads", now: "Drawing the LinkedIn Ads", kind: "ads", ms: 7500 }] : []),
    ...(b.page ? [{ phase: 2, label: "Built the landing page", now: "Building the landing page", kind: "page", ms: 6500 }] : []),
  ];
}

/** The agent's work for one participant: first its run, step by step at the pace a real run takes, then what it made.
 * The run can be skipped and replayed; with reduced motion it is shown finished. */
function Workspace({ b, who, back, play = true }) {
  const steps = useMemo(() => stepsOf(b), [b]);
  const reduce = useReducedMotion();
  const adsReady = b.ads?.status === "ready" && !!b.ads.view;
  const adsBusy = !adsReady && ["queued", "building"].includes(b.ads?.status);
  const sections = useMemo(() => steps.filter((s) => !s.landing), [steps]);
  const run = useMemo(() => runOf(b, sections, adsReady), [b, sections, adsReady]);
  const BEATS = 3;                                              // each step is shown as three short beats of work
  const [beat, setBeat] = useState(play && !reduce ? 0 : run.length * BEATS);
  const running = beat < run.length * BEATS;
  const at = Math.floor(beat / BEATS);
  useEffect(() => {
    if (!running) return undefined;
    const t = setTimeout(() => setBeat((n) => n + 1), run[at].ms / BEATS);
    return () => clearTimeout(t);
  }, [beat, running, at, run]);

  const [view, setView] = useState({ tab: b.pdf ? "pdf" : adsReady ? "ads" : "page", page: 1 });
  const [log, setLog] = useState(false);
  const adsBox = useRef(null);
  useEffect(() => {
    if (view.tab !== "ads" || !adsBox.current) return;
    const el = view.anchor && adsBox.current.querySelector(`#${view.anchor}`);
    adsBox.current.scrollTo({ top: el ? el.offsetTop - 8 : 0, behavior: reduce ? "auto" : "smooth" });
  }, [view, reduce]);
  const open = (s) => setView(s.landing ? { tab: "page", page: 1 } : s.ads && adsReady ? { tab: "ads", anchor: s.ads, at: Date.now() } : { tab: "pdf", page: s.page || 1 });

  const v = encodeURIComponent(b.updated_at || "");
  const pdf = `/api/blueprint/${b.id}/pdf?v=${v}`;
  const page = `/api/blueprint/${b.id}/page`;
  const name = who || b.name;
  const first = (name || "").split(" ")[0] || "them";
  const when = b.updated_at ? new Date(b.updated_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "";
  const made = [sections.length && `${[8, 11, 18].includes(sections.length) ? "an" : "a"} ${sections.length}-part Blueprint`, adsReady && "LinkedIn Ads", b.page && "a landing page"].filter(Boolean);

  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="min-w-0 flex-1 basis-[260px]">
          <p className="flex flex-wrap items-center gap-2 text-[13.5px] text-ivory-70">
            {back ? <button onClick={back} className="hover:text-ivory">LinkedIn Agent</button> : "LinkedIn Agent"}<span aria-hidden>›</span><span className="text-ivory">{name}</span>
            {b.coach && <span className="rounded-full border border-hairline px-2 py-0.5 text-[12px]">Coach · {b.coach}</span>}
          </p>
          <h1 className="display mt-0.5 text-[26px] leading-tight md:text-[30px]">{first}'s LinkedIn Client Blueprint</h1>
        </div>
        {running
          ? <button onClick={() => setBeat(run.length * BEATS)} className="inline-flex h-11 items-center justify-center gap-2 rounded-[12px] border border-hairline px-4 text-[14.5px] font-medium text-ivory-70 transition hover:text-ivory max-sm:w-full">Skip to the result</button>
          : <button onClick={() => { setLog(false); setBeat(reduce ? run.length * BEATS : 0); }} className="inline-flex h-11 items-center justify-center gap-2 rounded-[12px] border border-teal/45 px-4 text-[14.5px] font-semibold text-teal transition hover:bg-teal/10 max-sm:w-full"><Play size={16} aria-hidden />Replay the run</button>}
      </div>

      {running
        ? <Run run={run} at={at} beat={beat % BEATS} first={first} />
        : (
        <div className="rise mt-6 overflow-hidden rounded-frame border border-hairline bg-panel">
          <div className="px-5 pt-5 md:px-7 md:pt-6">
            <p className="flex items-start gap-2 text-[14px] text-ivory-70">
              <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-gold" aria-hidden />
              <span>The LinkedIn Agent read {READ.length} of {first}'s sources and made {made.join(", ").replace(/, ([^,]*)$/, " and $1")}{when ? `, ${when}` : ""}.{" "}
                <button onClick={() => setLog((x) => !x)} aria-expanded={log} className="font-medium text-teal hover:underline">{log ? "Hide how it was made" : "How it was made"}</button></span>
            </p>
            {log && <Log run={run} steps={steps} sections={sections} open={(s) => { open(s); setLog(false); }} />}
            <h2 className="display mt-4 max-w-[40ch] text-[24px] leading-[1.15] md:text-[30px]">{b.read?.headline || `${first}'s plan for winning clients on LinkedIn`}</h2>
            {b.read?.subtitle && <p className="mt-2 max-w-[70ch] text-[15.5px] text-ivory-70">{b.read.subtitle}</p>}
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-2 border-y border-hairline px-3 py-2 md:px-5">
            <div className="flex flex-wrap gap-1" role="group" aria-label="What it made">
              {b.pdf && <Tab on={view.tab === "pdf"} onClick={() => setView({ tab: "pdf", page: view.page || 1 })} Icon={FileText}>Blueprint</Tab>}
              {adsReady && <Tab on={view.tab === "ads"} onClick={() => setView({ tab: "ads", anchor: null, at: Date.now() })} Icon={MousePointerClick}>LinkedIn Ads</Tab>}
              {adsBusy && <span className="inline-flex h-9 items-center gap-1.5 px-3 text-[13.5px] text-ivory-35"><Loader2 size={14} className="animate-spin" aria-hidden />Drawing the ads</span>}
              {b.page && <Tab on={view.tab === "page"} onClick={() => setView({ tab: "page" })} Icon={Globe}>Landing page</Tab>}
            </div>
            <span className="ml-auto flex flex-wrap items-center gap-1">
              {view.tab === "pdf" && sections.length > 0 && (
                <select aria-label="Go to a part" value={view.page} onChange={(e) => setView({ tab: "pdf", page: Number(e.target.value) })}
                  className="h-9 max-w-[240px] rounded-[10px] border border-hairline bg-panel px-2 text-[13.5px] text-ivory-70">
                  <option value={1}>Go to a part</option>
                  {sections.map((s, i) => <option key={s.key} value={s.page}>{i + 1}. {s.title || s.did}</option>)}
                </select>)}
              {view.tab === "pdf" && b.pdf && <a href={`${pdf}&download=1`} className="inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] font-medium text-gold hover:bg-gold/10"><Download size={15} aria-hidden />Download</a>}
              {view.tab !== "ads" && <a href={view.tab === "pdf" ? `${pdf}#page=${view.page}` : page} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] font-medium text-gold hover:bg-gold/10"><ExternalLink size={15} aria-hidden />Full size</a>}
            </span>
          </div>
          {view.tab === "ads" && adsReady
            ? <div ref={adsBox} className="relative h-[78vh] overflow-y-auto"><BlueprintAds v={b.ads.view} name={name} /></div>
            : view.tab === "pdf"
            ? <iframe key={`pdf-${view.page}`} src={`${pdf}#page=${view.page}&view=FitH`} title={`${name}: LinkedIn Client Blueprint`} className="h-[78vh] w-full bg-white" />
            : <iframe key="page" src={page} title={`${name}: LinkedIn Ads landing page`} sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" className="h-[78vh] w-full bg-white" />}
        </div>
      )}
      <p className="mt-4 flex items-center gap-2 text-[13px] text-ivory-35"><Megaphone size={14} aria-hidden />Nothing here is sent or published: the landing page is a preview, and the ads run only when the participant sets them up.</p>
    </div>
  );
}

const PHASES = ["Read the sources", "Write the Blueprint", "Build the ads and the landing page"];

/** The run while it plays: the three stages, the step it is on and what it is doing in it, and the time left. */
function Run({ run, at, beat, first }) {
  const step = run[at];
  const left = Math.max(5, Math.round((run.slice(at).reduce((n, s) => n + s.ms, 0) - (step.ms / 3) * beat) / 1000 / 5) * 5);
  const total = run.reduce((n, s) => n + s.ms, 0);
  const gone = run.slice(0, at).reduce((n, s) => n + s.ms, 0) + (step.ms / 3) * beat;
  const phases = PHASES.map((t, p) => ({ t, all: run.filter((s) => s.phase === p), i: p })).filter((x) => x.all.length);
  return (
    <div className="ai mt-6 rounded-frame border border-hairline bg-panel px-5 py-8 md:px-10 md:py-12">
      <div className="mx-auto max-w-[640px]">
        <div className="flex items-center gap-4">
          <span className="hidden sm:block"><Orb working size={56} /></span>
          <div className="min-w-0" aria-live="polite">
            <p className="kicker kicker-ai">The LinkedIn Agent is working on {first}'s Blueprint</p>
            <p className="display mt-1 text-[24px] leading-snug md:text-[28px]">{step.now}</p>
          </div>
        </div>
        <p key={`${at}-${beat}`} className="rise mt-3 text-[15px] text-ivory-70 sm:pl-[72px]">{DOING[step.kind][beat]}<span className="pulse-dot">…</span></p>

        <div className="mt-8 h-1.5 overflow-hidden rounded-full bg-hairline" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round((gone / total) * 100)} aria-label="The run so far">
          <div className="h-full rounded-full bg-teal transition-[width] duration-1000 ease-linear" style={{ width: `${(gone / total) * 100}%` }} />
        </div>
        <p className="mt-2 text-right text-[13px] text-ivory-35">About {left} seconds left</p>

        <ol className="mt-6 divide-y divide-hairline rounded-card border border-hairline">
          {phases.map((ph) => {
            const done = ph.all.filter((s) => run.indexOf(s) < at).length;
            const state = done === ph.all.length ? "done" : step.phase === ph.i ? "working" : "waiting";
            return (
              <li key={ph.t} className="flex items-center gap-3 px-4 py-3.5">
                {state === "done" ? <CheckCircle2 size={18} className="shrink-0 text-teal" aria-hidden /> : state === "working" ? <Loader2 size={18} className="shrink-0 animate-spin text-teal" aria-hidden /> : <span className="block h-[18px] w-[18px] shrink-0 rounded-full border border-hairline" aria-hidden />}
                <span className={cx("flex-1 text-[15px]", state === "waiting" ? "text-ivory-35" : "font-medium")}>{ph.t}</span>
                <span className="tnum text-[13.5px] text-ivory-70">{done} of {ph.all.length}</span>
              </li>);
          })}
        </ol>
      </div>
    </div>
  );
}

/** How it was made, once the run is over: every step in order, each opening what it made. */
function Log({ run, steps, sections, open }) {
  return (
    <ol className="rise mt-3 grid gap-x-8 gap-y-1 rounded-card border border-hairline bg-panel-raised p-4 text-[14px] sm:grid-cols-2">
      <li className="flex items-center gap-2"><CheckCircle2 size={15} className="shrink-0 text-teal" aria-hidden />Read {run.filter((s) => s.kind === "read").map((s) => s.label).join(", ")}</li>
      {sections.map((s) => (
        <li key={s.key}><button onClick={() => open(s)} className="flex w-full items-center gap-2 text-left hover:text-gold">
          <CheckCircle2 size={15} className="shrink-0 text-teal" aria-hidden /><span className="min-w-0 flex-1 truncate">{s.did}</span></button></li>))}
      {run.filter((s) => s.phase === 2).map((s) => (
        <li key={s.label}><button onClick={() => open(s.kind === "page" ? steps.find((x) => x.landing) : { ads: "ads-how" })} className="flex w-full items-center gap-2 text-left hover:text-gold">
          <CheckCircle2 size={15} className="shrink-0 text-teal" aria-hidden /><span className="min-w-0 flex-1 truncate">{s.label}</span></button></li>))}
    </ol>
  );
}

function Tab({ on, onClick, Icon, children }) {
  return (
    <button onClick={onClick} aria-pressed={on}
      className={cx("inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[14px] font-medium transition", on ? "bg-gold/[0.12] text-gold" : "text-ivory-70 hover:bg-panel-raised hover:text-ivory")}>
      <Icon size={15} aria-hidden />{children}</button>
  );
}
