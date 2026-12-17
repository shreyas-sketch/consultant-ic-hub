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

// A participant sees the run play the first time they open theirs in a session; after that, the result.
function FirstLook({ b, who }) {
  const k = `bp-run-${b.id}`;
  const [play] = useState(() => { try { return !sessionStorage.getItem(k); } catch { return true; } });
  useEffect(() => { try { sessionStorage.setItem(k, "1"); } catch { /* storage blocked */ } }, [k]);
  return <Workspace b={b} who={who} play={play} />;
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

/** The agent's work for one participant, told as a run: what it read, each part it wrote, what it built, and then the handover
 * of what it made. The run plays when the Blueprint is opened (it can be skipped, and replayed); with reduced motion it is shown
 * finished. */
function Workspace({ b, who, back, play = true }) {
  const steps = useMemo(() => stepsOf(b), [b]);
  const reduce = useReducedMotion();
  const adsReady = b.ads?.status === "ready" && !!b.ads.view;
  const adsBusy = !adsReady && ["queued", "building"].includes(b.ads?.status);
  const sections = steps.filter((s) => !s.landing);
  const built = [
    ...(adsReady ? [{ key: "ads", did: "Drew your LinkedIn Ads", title: "Audiences, budget, setup and every ad", ads: "", out: "LinkedIn Ads" }] : []),
    ...steps.filter((s) => s.landing).map((s) => ({ ...s, out: "Landing page" })),
  ];
  // The run, tick by tick: each source read, each section written, each thing built, then the handover.
  const ticks = READ.length + sections.length + built.length;
  const [done, setDone] = useState(play && !reduce ? 0 : ticks);
  const running = done < ticks;
  useEffect(() => {
    if (!running) return undefined;
    const t = setTimeout(() => setDone((n) => n + 1), done < READ.length ? 260 : done < READ.length + sections.length ? 430 : 650);
    return () => clearTimeout(t);
  }, [done, running, sections.length]);
  const replay = () => setDone(reduce ? ticks : 0);

  const [view, setView] = useState({ tab: b.pdf ? "pdf" : adsReady ? "ads" : "page", page: 1 });
  const open = (s) => setView(s.landing ? { tab: "page", page: 1 } : s.ads != null && adsReady ? { tab: "ads", page: view.page, anchor: s.ads || null, at: Date.now() } : { tab: "pdf", page: s.page || 1 });
  const adsBox = useRef(null);
  useEffect(() => {
    if (view.tab !== "ads" || !adsBox.current) return;
    const el = view.anchor && adsBox.current.querySelector(`#${view.anchor}`);
    adsBox.current.scrollTo({ top: el ? el.offsetTop - 8 : 0, behavior: reduce ? "auto" : "smooth" });
  }, [view, reduce]);

  const v = encodeURIComponent(b.updated_at || "");
  const pdf = `/api/blueprint/${b.id}/pdf?v=${v}`;
  const page = `/api/blueprint/${b.id}/page`;
  const name = who || b.name;
  const first = (name || "").split(" ")[0] || "them";
  const when = b.updated_at ? new Date(b.updated_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "";
  const read = Math.min(done, READ.length);
  const latest = [...sections, ...built].slice(0, Math.max(0, done - READ.length)).slice(-3).reverse();
  const wrote = Math.max(0, Math.min(done - READ.length, sections.length));
  const made = Math.max(0, done - READ.length - sections.length);
  const now = done < READ.length ? READ[done][2]
    : wrote < sections.length ? sections[wrote].did.replace(/^(\w+)/, (w) => ({ Read: "Reading", Found: "Finding", Mapped: "Mapping", Wrote: "Writing", Planned: "Planning",
      Designed: "Designing", Set: "Setting", Built: "Building" }[w] || w)) : built[made] ? built[made].did.replace(/^Drew/, "Drawing").replace(/^Built/, "Building") : "Handing it over";

  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <span className="hidden sm:block"><Orb working={running} /></span>
        <div className="min-w-0 flex-1 basis-[260px]">
          <p className="flex flex-wrap items-center gap-2 text-[13.5px] text-ivory-70">
            {back ? <button onClick={back} className="hover:text-ivory">LinkedIn Agent</button> : "LinkedIn Agent"}<span aria-hidden>›</span><span className="text-ivory">{name}</span>
            {b.coach && <span className="rounded-full border border-hairline px-2 py-0.5 text-[12px]">Coach · {b.coach}</span>}
          </p>
          <h1 className="display mt-0.5 text-[26px] leading-tight md:text-[30px]">{running ? `Working on ${first}'s Blueprint` : `${first}'s LinkedIn Client Blueprint`}</h1>
        </div>
        {running
          ? <button onClick={() => setDone(ticks)} className="inline-flex h-11 items-center justify-center gap-2 max-sm:w-full rounded-[12px] border border-hairline px-4 text-[14.5px] font-medium text-ivory-70 transition hover:text-ivory">Skip to the result</button>
          : <button onClick={replay} className="inline-flex h-11 items-center justify-center gap-2 max-sm:w-full rounded-[12px] border border-teal/45 px-4 text-[14.5px] font-semibold text-teal transition hover:bg-teal/10"><Play size={16} aria-hidden />Replay the run</button>}
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
        <aside className="ai order-2 self-start rounded-frame xl:order-none border border-hairline bg-panel" aria-label="What the agent did">
          <div className="flex items-baseline justify-between gap-3 border-b border-hairline px-5 py-4">
            <p className="text-[15px] font-semibold">The run</p>
            <p className="text-[13px] text-ivory-70" aria-live="polite">{running ? `${done} of ${ticks}` : `Finished${when ? ` ${when}` : ""}`}</p>
          </div>
          <ol className="relative px-5 py-4">
            <span className="absolute bottom-6 left-[29px] top-6 w-px bg-hairline" aria-hidden />
            <span className="absolute left-[29px] top-6 w-px bg-teal transition-[height] duration-500 ease-state" style={{ height: `calc((100% - 48px) * ${Math.min(1, done / ticks)})` }} aria-hidden />

            <Phase state={read === READ.length ? "done" : "working"} title={read === READ.length ? `Read ${READ.length} sources` : "Reading what it was given"}>
              <ul className="mt-2 flex flex-wrap gap-1.5">
                {READ.map(([Icon, t], i) => (
                  <li key={t} className={cx("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12.5px] transition", i < read ? "border-teal/35 text-ivory" : "border-hairline text-ivory-35")}>
                    <Icon size={12} className={i < read ? "text-teal" : ""} aria-hidden />{t}</li>))}
              </ul>
            </Phase>

            <Phase state={wrote === sections.length && read === READ.length ? "done" : read < READ.length ? "waiting" : "working"}
              title={sections.length ? `Wrote the Blueprint, ${sections.length} parts` : "Wrote the Blueprint"}>
              <ol className="mt-1.5 space-y-0.5">
                {sections.map((s, i) => (
                  <Step key={s.key} s={s} state={i < wrote ? "done" : i === wrote && read === READ.length ? "working" : "waiting"} out={s.ads != null && adsReady ? "Ads" : `p. ${s.page}`}
                    on={(s.ads != null && adsReady) ? view.tab === "ads" && view.anchor === s.ads : view.tab === "pdf" && view.page === s.page} open={() => open(s)} />))}
                {!sections.length && <li className="py-1 text-[13.5px] text-ivory-70">Its parts couldn't be read from the PDF. The whole Blueprint is on the right.</li>}
              </ol>
            </Phase>

            {(built.length > 0 || adsBusy) && (
              <Phase state={made >= built.length && wrote === sections.length ? "done" : wrote < sections.length ? "waiting" : "working"} title="Built what goes with it">
                <ol className="mt-1.5 space-y-0.5">
                  {built.map((s, i) => (
                    <Step key={s.key} s={s} state={i < made ? "done" : i === made && wrote === sections.length ? "working" : "waiting"} out={s.out}
                      on={s.landing ? view.tab === "page" : view.tab === "ads" && !view.anchor} open={() => open(s)} />))}
                  {adsBusy && <li className="flex items-center gap-2.5 py-1.5 pl-0.5 text-[13.5px] text-ivory-70"><Loader2 size={15} className="animate-spin text-teal" aria-hidden />Still drawing the LinkedIn Ads</li>}
                </ol>
              </Phase>
            )}

            <Phase state={running ? "waiting" : "handed"} title={running ? "Hand it over" : `Handed over to ${first}`} last />
          </ol>
        </aside>

        <section className="order-1 min-w-0 overflow-hidden rounded-frame border border-hairline bg-panel xl:order-none" aria-live="polite">
          {running ? (
            <div className="ai grid min-h-[70vh] place-items-center px-6 py-12">
              <div className="w-full max-w-[520px]">
                <p className="kicker kicker-ai">The LinkedIn Agent is working</p>
                <p className="display mt-2 text-[26px] leading-snug md:text-[30px]">{now}<span className="pulse-dot">…</span></p>
                <div className="mt-6 h-1.5 overflow-hidden rounded-full bg-hairline" role="progressbar" aria-valuemin={0} aria-valuemax={ticks} aria-valuenow={done} aria-label="The run so far">
                  <div className="h-full rounded-full bg-teal transition-[width] duration-500 ease-state" style={{ width: `${(done / ticks) * 100}%` }} />
                </div>
                <ul className="mt-6 divide-y divide-hairline rounded-card border border-hairline">
                  {[[FileText, "LinkedIn Client Blueprint", wrote === sections.length && read === READ.length ? "done" : read === READ.length ? "working" : "waiting",
                    read < READ.length ? "Waiting for the reading" : `Part ${Math.min(wrote + 1, sections.length || 1)} of ${sections.length || 1}`],
                    ...(adsReady ? [[MousePointerClick, "LinkedIn Ads", made > 0 ? "done" : wrote === sections.length && made === 0 ? "working" : "waiting", "Audiences, budget and ads"]] : []),
                    ...(b.page ? [[Globe, "Landing page", made >= built.length ? "done" : made === built.length - 1 && wrote === sections.length ? "working" : "waiting", "Where the ads send people"]] : []),
                  ].map(([Icon, t, st, line]) => (
                    <li key={t} className="flex items-center gap-3 px-4 py-3">
                      <Icon size={17} className={st === "waiting" ? "text-ivory-35" : "text-teal"} aria-hidden />
                      <span className="min-w-0 flex-1"><span className={cx("block text-[14.5px] font-medium", st === "waiting" && "text-ivory-35")}>{t}</span>
                        <span className="block text-[12.5px] text-ivory-70">{st === "done" ? "Made" : line}</span></span>
                      <State state={st} />
                    </li>))}
                </ul>
                {latest.length > 0 && (
                  <div className="mt-6">
                    <p className="text-[13px] text-ivory-70">Just made</p>
                    <ul className="mt-2 space-y-1.5">
                      {latest.map((x) => (
                        <li key={x.key} className="rise flex items-start gap-2.5 text-[14px]"><CheckCircle2 size={15} className="mt-0.5 shrink-0 text-teal" aria-hidden />
                          <span className="min-w-0"><span className="text-ivory">{x.title || x.did}</span>{x.page ? <span className="text-ivory-35">, page {x.page}</span> : null}</span></li>))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="rise">
              <div className="border-b border-hairline px-5 pb-5 pt-5 md:px-6">
                <p className="flex items-center gap-2 text-[13.5px] text-ivory-70"><CheckCircle2 size={15} className="text-gold" aria-hidden />
                  Made for {first} from {READ.length} sources{when ? `, ${when}` : ""}</p>
                <h2 className="display mt-2 max-w-[34ch] text-[24px] leading-[1.15] md:text-[28px]">{b.read?.headline || `${first}'s plan for winning clients on LinkedIn`}</h2>
                {b.read?.subtitle && <p className="mt-2 max-w-[70ch] text-[15px] text-ivory-70">{b.read.subtitle}</p>}
                <div className="mt-5 grid gap-2 sm:grid-cols-3" role="group" aria-label="What it made">
                  {b.pdf && <Made on={view.tab === "pdf"} onClick={() => setView({ tab: "pdf", page: view.page || 1 })} Icon={FileText} title="Blueprint" line={b.read?.pages ? `${b.read.pages} pages` : "The full plan"} />}
                  {adsReady && <Made on={view.tab === "ads"} onClick={() => setView({ tab: "ads", page: view.page, anchor: null, at: Date.now() })} Icon={MousePointerClick} title="LinkedIn Ads" line="Audiences and ads" />}
                  {!adsReady && adsBusy && <span className="flex items-center gap-3 rounded-card border border-dashed border-hairline px-3.5 py-3 text-[13.5px] text-ivory-70"><Loader2 size={16} className="animate-spin text-teal" aria-hidden />Drawing the ads</span>}
                  {b.page && <Made on={view.tab === "page"} onClick={() => setView({ tab: "page", page: view.page })} Icon={Globe} title="Landing page" line="Where ads lead" />}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 border-b border-hairline px-5 py-2.5 md:px-6">
                {(() => {
                  const s = view.tab === "pdf" ? sections.find((x) => x.page === view.page) : null;
                  return <p className="min-w-0 flex-1 truncate text-[13.5px] text-ivory-70">{s ? <><b className="font-medium text-ivory">{s.title}.</b> {s.line}</> : view.tab === "ads" ? "The LinkedIn Ads, as the agent drew them." : view.tab === "page" ? "A preview of the landing page. Nothing is published." : "The whole Blueprint."}</p>;
                })()}
                {view.tab === "pdf" && b.pdf && <a href={`${pdf}&download=1`} className="inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] font-medium text-gold hover:bg-gold/10"><Download size={15} aria-hidden />Download</a>}
                {view.tab !== "ads" && <a href={view.tab === "pdf" ? `${pdf}#page=${view.page}` : page} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[13.5px] font-medium text-gold hover:bg-gold/10"><ExternalLink size={15} aria-hidden />Full size</a>}
              </div>
              {view.tab === "ads" && adsReady
                ? <div ref={adsBox} className="relative h-[76vh] overflow-y-auto"><BlueprintAds v={b.ads.view} name={name} /></div>
                : view.tab === "pdf"
                ? <iframe key={`pdf-${view.page}`} src={`${pdf}#page=${view.page}&view=FitH`} title={`${name}: LinkedIn Client Blueprint`} className="h-[76vh] w-full bg-white" />
                : <iframe key="page" src={page} title={`${name}: LinkedIn Ads landing page`} sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" className="h-[76vh] w-full bg-white" />}
            </div>
          )}
        </section>
      </div>
      <p className="mt-4 flex items-center gap-2 text-[13px] text-ivory-35"><Megaphone size={14} aria-hidden />Nothing here is sent or published: the landing page is shown as a preview, and the ads run only when the participant sets them up.</p>
    </div>
  );
}

/** One stage of the run on the timeline. */
function Phase({ state, title, last, children }) {
  return (
    <li className={cx("relative pl-9", !last && "pb-5")}>
      <span className="absolute left-0 top-0 grid h-[18px] w-[18px] place-items-center rounded-full bg-panel"><State state={state} /></span>
      <p className={cx("text-[14.5px] font-semibold leading-[18px]", state === "waiting" && "text-ivory-35", state === "handed" && "text-gold")}>{title}</p>
      {children}
    </li>
  );
}

/** One thing the agent did, with what it made; once done it opens that on the right. */
function Step({ s, state, out, on, open }) {
  return (
    <li>
      <button onClick={open} disabled={state !== "done"}
        className={cx("group -mx-2 flex w-[calc(100%+16px)] items-start gap-2.5 rounded-[10px] px-2 py-1.5 text-left transition", on ? "bg-gold/[0.08]" : "enabled:hover:bg-panel-raised", state === "waiting" && "opacity-40")}>
        <span className="mt-[3px] shrink-0">{state === "working" ? <Loader2 size={13} className="animate-spin text-teal" aria-hidden /> : <span className={cx("block h-[13px] w-[13px] rounded-full border", state === "done" ? "border-teal bg-teal/20" : "border-hairline")} aria-hidden />}</span>
        <span className="min-w-0 flex-1">
          <span className={cx("block text-[14px] leading-snug", on ? "text-gold" : state === "waiting" ? "text-ivory-70" : "text-ivory")}>{s.did}</span>
          {state === "done" && s.title && <span className="block truncate text-[12.5px] text-ivory-70">{s.title}</span>}
        </span>
        {state === "done" && <span className={cx("mt-px shrink-0 rounded-full border px-2 py-px text-[11.5px]", on ? "border-gold/50 text-gold" : "border-hairline text-ivory-70 group-hover:text-ivory")}>{out}</span>}
      </button>
    </li>
  );
}

function State({ state }) {
  if (state === "done") return <CheckCircle2 size={18} className="text-teal" aria-label="Done" />;
  if (state === "handed") return <CheckCircle2 size={18} className="text-gold" aria-label="Handed over" />;
  if (state === "working") return <Loader2 size={18} className="animate-spin text-teal" aria-label="Working" />;
  return <span className="block h-[18px] w-[18px] rounded-full border border-hairline" aria-label="Waiting" />;
}

/** One thing the agent made: choosing it shows it below. */
function Made({ on, onClick, Icon, title, line }) {
  return (
    <button onClick={onClick} aria-pressed={on}
      className={cx("flex items-center gap-3 rounded-card border px-3.5 py-3 text-left transition", on ? "border-gold/60 bg-gold/[0.07]" : "border-hairline hover:border-ivory-35 hover:bg-panel-raised")}>
      <span className={cx("grid h-9 w-9 shrink-0 place-items-center rounded-[10px]", on ? "bg-gold text-ink" : "bg-panel-raised text-ivory-70")}><Icon size={17} aria-hidden /></span>
      <span className="min-w-0"><span className={cx("block text-[14.5px] font-semibold", on && "text-gold")}>{title}</span><span className="block truncate text-[12.5px] text-ivory-70">{line}</span></span>
    </button>
  );
}
