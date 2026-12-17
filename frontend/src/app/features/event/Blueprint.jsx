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

const READ = [
  [Linkedin, "Your LinkedIn profile and posts"],
  [BookOpen, "Your Niche Recommendation"],
  [FileText, "Your Credibility Code"],
  [UserRound, "Your onboarding answers and client profile"],
  [Search, "Research on your buyers and on LinkedIn Ads"],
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
  return <Shell><Workspace b={q.data.blueprint} who={me.data?.user?.name} /></Shell>;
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
  return <Workspace key={id} b={q.data} who={row?.name || q.data.name} back={back} />;
}

/** The agent's work for one participant: what it read, each step it took, and what it made. */
function Workspace({ b, who, back }) {
  const steps = useMemo(() => stepsOf(b), [b]);
  const reduce = useReducedMotion();
  const [done, setDone] = useState(steps.length);              // the run as finished; "Replay" walks through it again
  const [view, setView] = useState({ tab: b.pdf ? "pdf" : "page", page: 1 });
  const running = done < steps.length;
  useEffect(() => {
    if (!running) return undefined;
    const t = setTimeout(() => setDone((n) => n + 1), reduce ? 0 : 650);
    return () => clearTimeout(t);
  }, [done, running, reduce]);
  const open = (s) => setView(s.landing ? { tab: "page", page: 1 } : s.ads ? { tab: "ads", page: view.page, anchor: s.ads, at: Date.now() } : { tab: "pdf", page: s.page || 1 });
  const adsBox = useRef(null);
  const adsReady = b.ads?.status === "ready" && !!b.ads.view;
  useEffect(() => {
    if (view.tab !== "ads" || !adsBox.current) return;
    const el = view.anchor && adsBox.current.querySelector(`#${view.anchor}`);
    adsBox.current.scrollTo({ top: el ? el.offsetTop - 8 : 0, behavior: reduce ? "auto" : "smooth" });
  }, [view, reduce]);
  const v = encodeURIComponent(b.updated_at || "");
  const pdf = `/api/blueprint/${b.id}/pdf?v=${v}`;
  const page = `/api/blueprint/${b.id}/page`;
  const name = who || b.name;
  return (
    <div>
      <div className="flex flex-wrap items-start gap-4">
        <Orb working={running} />
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-2 text-[13.5px] text-ivory-70">
            {back ? <button onClick={back} className="hover:text-ivory">LinkedIn Agent</button> : "LinkedIn Agent"}<span aria-hidden>›</span><span className="text-ivory">{name}</span>
            {b.coach && <span className="rounded-full border border-hairline px-2 py-0.5 text-[12px]">Coach · {b.coach}</span>}
          </p>
          <h1 className="display mt-1 text-[30px] leading-tight md:text-[34px]">{b.read?.headline || "LinkedIn Client Blueprint"}</h1>
          {b.read?.subtitle && <p className="mt-1.5 max-w-[80ch] text-[15px] text-ivory-70">{b.read.subtitle}</p>}
        </div>
        <button onClick={() => setDone(0)} disabled={running} className="inline-flex h-11 items-center gap-2 rounded-[12px] border border-gold/50 px-4 text-[14.5px] font-semibold text-gold transition hover:bg-gold/10 disabled:opacity-50">
          {running ? <Loader2 size={16} className="animate-spin" aria-hidden /> : <Play size={16} aria-hidden />}{running ? "Working" : "Replay the run"}</button>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[380px_minmax(0,1fr)]">
        <aside className="space-y-5">
          <section className="rounded-frame border border-hairline bg-panel p-4">
            <p className="text-[12.5px] font-medium uppercase tracking-wide text-ivory-35">What it read</p>
            <ul className="mt-2 space-y-1.5">
              {READ.map(([Icon, t]) => (
                <li key={t} className="flex items-center gap-2.5 text-[14px]"><Icon size={15} className="text-teal" aria-hidden />{t}</li>))}
            </ul>
          </section>
          <section className="rounded-frame border border-hairline bg-panel p-2">
            <p className="px-2 pb-1 pt-2 text-[12.5px] font-medium uppercase tracking-wide text-ivory-35">What it did · {Math.min(done, steps.length)} of {steps.length}</p>
            <ol className="space-y-0.5" aria-live="polite">
              {steps.map((s, i) => {
                const state = i < done ? "done" : i === done ? "working" : "waiting";
                const on = (s.landing && view.tab === "page") || (s.ads && view.tab === "ads" && view.anchor === s.ads) || (!s.landing && !s.ads && view.tab === "pdf" && view.page === s.page);
                return (
                  <li key={s.key}>
                    <button onClick={() => state === "done" && open(s)} disabled={state !== "done"}
                      className={cx("flex w-full items-start gap-3 rounded-[10px] px-2.5 py-2 text-left transition", on ? "bg-gold/[0.08]" : "hover:bg-panel-raised", state === "waiting" && "opacity-35")}>
                      <span className="mt-0.5 shrink-0">
                        {state === "done" ? <CheckCircle2 size={17} className="text-teal" aria-hidden /> : state === "working" ? <Loader2 size={17} className="animate-spin text-gold" aria-hidden /> : <span className="block h-[17px] w-[17px] rounded-full border border-hairline" aria-hidden />}
                      </span>
                      <span className="min-w-0">
                        <span className={cx("block text-[14.5px] font-medium", on && "text-gold")}>{s.did}</span>
                        {state === "done" && <span className="block text-[13px] text-ivory-70">{s.title}</span>}
                      </span>
                    </button>
                  </li>);
              })}
              {!steps.length && <li className="px-2.5 py-2 text-[14px] text-ivory-70">The Blueprint's sections couldn't be read; it is shown on the right.</li>}
            </ol>
          </section>
        </aside>

        <section className="min-w-0 rounded-frame border border-hairline bg-panel">
          <div className="flex flex-wrap items-center gap-1 border-b border-hairline p-2">
            {b.pdf && <Tab on={view.tab === "pdf"} onClick={() => setView({ tab: "pdf", page: view.page || 1 })} Icon={FileText}>Blueprint</Tab>}
            {adsReady && <Tab on={view.tab === "ads"} onClick={() => setView({ tab: "ads", page: view.page, anchor: null, at: Date.now() })} Icon={MousePointerClick}>LinkedIn Ads</Tab>}
            {!adsReady && ["queued", "building"].includes(b.ads?.status) && <span className="inline-flex h-9 items-center gap-1.5 px-3 text-[13.5px] text-ivory-35"><Loader2 size={14} className="animate-spin" aria-hidden />Drawing the ads</span>}
            {b.page && <Tab on={view.tab === "page"} onClick={() => setView({ tab: "page", page: view.page })} Icon={Globe}>Landing page</Tab>}
            <span className="ml-auto flex items-center gap-1">
              {view.tab === "pdf" && b.pdf && <a href={`${pdf}&download=1`} className="inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] font-medium text-gold hover:bg-gold/10"><Download size={15} aria-hidden />Download</a>}
              {view.tab !== "ads" && <a href={view.tab === "pdf" ? `${pdf}#page=${view.page}` : page} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] font-medium text-gold hover:bg-gold/10"><ExternalLink size={15} aria-hidden />Full size</a>}
            </span>
          </div>
          {(() => {
            if (view.tab === "ads") return null;
            const s = steps.find((x) => (view.tab === "page" ? x.landing : x.page === view.page));
            return s && !s.landing && s.line ? <p className="border-b border-hairline px-5 py-3 text-[14px] text-ivory-70"><b className="text-ivory">{s.title}.</b> {s.line}</p> : null;
          })()}
          {view.tab === "ads" && adsReady
            ? <div ref={adsBox} className="relative h-[78vh] overflow-y-auto rounded-b-frame"><BlueprintAds v={b.ads.view} name={name} /></div>
            : view.tab === "pdf"
            ? <iframe key={`pdf-${view.page}`} src={`${pdf}#page=${view.page}&view=FitH`} title={`${name}: LinkedIn Client Blueprint`} className="h-[78vh] w-full rounded-b-frame bg-white" />
            : <iframe key="page" src={page} title={`${name}: LinkedIn Ads landing page`} sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" className="h-[78vh] w-full rounded-b-frame bg-white" />}
        </section>
      </div>
      <p className="mt-4 flex items-center gap-2 text-[13px] text-ivory-35"><Megaphone size={14} aria-hidden />Nothing here is sent or published: the landing page is shown as a preview, and the ads run only when the participant sets them up.</p>
    </div>
  );
}

function Tab({ on, onClick, Icon, children }) {
  return (
    <button onClick={onClick} aria-pressed={on}
      className={cx("inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[14px] font-medium transition", on ? "bg-gold/[0.1] text-gold" : "text-ivory-70 hover:bg-panel-raised hover:text-ivory")}>
      <Icon size={15} aria-hidden />{children}</button>
  );
}
