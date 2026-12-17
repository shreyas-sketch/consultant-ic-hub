// My Event Work: the one page a participant needs during the event. A hero with the programme's progress, the dream
// client and what's up next, then the four days as tabs and each day's documents as tiles.
// Data: event.list (backend/app/domain/event/actions.py).
import { useState } from "react";
import { Link } from "react-router";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowRight, Check, Download, Lock, ShieldCheck, Sparkles } from "lucide-react";
import { useAct } from "@/shared/api";
import { ErrorCard, Skeleton, cx } from "@/app/ui";
import BrainPanel from "./EventBrain";
import { DocThumb, EASE, ProgressRing, StatusChip } from "./shared";
import { Desk, Dot, Lamp, MarginBlock, PageHead } from "@/app/ui/lamp";
import { useMe } from "@/app/layout/AppShell";

export default function EventWork() {
  const q = useAct("event.list", {}, { refetchInterval: (query) => (query.state.data?.features || []).some((f) => f.status === "writing") ? 3000 : 20000 });
  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  return <Work d={q.data} />;
}

function Loading() {
  return (
    <div className="mx-auto max-w-[1180px] space-y-5">
      <Skeleton className="h-[230px] rounded-frame" />
      <div className="grid gap-5 md:grid-cols-3"><Skeleton className="h-[150px] rounded-frame" /><Skeleton className="h-[150px] rounded-frame md:col-span-2" /></div>
      <Skeleton className="h-[72px] rounded-frame" />
    </div>
  );
}

const SHORT = (s) => s.replace("Wednesday", "Wed").replace("Thursday", "Thu").replace("Friday", "Fri").replace("Saturday", "Sat").replace(" December", " Dec");

function Work({ d }) {
  const fs = d.features;
  const next = fs.find((f) => f.open && f.status !== "ready");
  const [day, setDay] = useState((next || fs.find((f) => f.open) || fs[0]).day);
  const reduce = useReducedMotion();
  const writing = fs.filter((f) => f.status === "writing").length;
  const more = fs.filter((f) => f.status === "needs_more").length;
  const expert = !!useMe().data?.user?.niche_expert;
  return (
    <div className="rise">
      <PageHead title="1.5Cr Consultant Blueprint"
        line="Gandhinagar, 16 to 19 December. Write it in your workbook, type it here, press one button. Every document is yours, in your name. Nothing here is sent to anyone."
        action={d.ready > 0 && d.ready < fs.length && <a href="/api/event/book" className="inline-flex h-11 items-center gap-2 rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink transition hover:brightness-[1.06] hover:shadow-[0_0_24px_rgb(var(--c-gold)/0.25)]"><Download size={17} aria-hidden />Download my practice book</a>} />
      <Desk margin={<>
        <MarginBlock title="The programme">
          <div className="flex items-center gap-5">
            <ProgressRing value={d.ready} total={fs.length} size={104} />
            <div className="min-w-0">
              <p className="display text-[20px] leading-tight">{d.ready} of {fs.length} ready</p>
              <p className="mt-1 text-[13.5px] text-ivory-70">{[writing && `${writing} writing`, more && `${more} need${more === 1 ? "s" : ""} more`].filter(Boolean).join(" · ") || "Nothing waiting on you"}</p>
            </div>
          </div>
        </MarginBlock>
        <MarginBlock title="Niche Expert" right={!expert && <span className="inline-flex items-center gap-1 text-[12.5px] text-ivory-35"><Lock size={13} aria-hidden />Locked</span>}>
          {expert ? <>
            <p className="text-[14.5px] text-ivory-70">Pick a participant: the expert in their niche, with every fact sourced.</p>
            <Link to="/event/expert" className="mt-3 inline-flex h-11 items-center gap-2 rounded-[12px] bg-gold px-4 text-[14.5px] font-semibold text-ink transition hover:brightness-[1.06]">
              <Sparkles size={16} aria-hidden />Open the Niche Expert</Link>
          </> : <>
            <p className="text-[14.5px] text-ivory-70">An expert in your niche: leads, proposals, pricing and the market, with every fact sourced.</p>
            <Link to="/event/expert" className="mt-3 inline-flex h-11 items-center gap-2 rounded-[12px] border border-hairline px-4 text-[14.5px] font-semibold text-ivory-70 transition hover:border-gold/40 hover:text-ivory">
              <Lock size={15} aria-hidden />See what it does</Link>
          </>}
        </MarginBlock>
        <MarginBlock title="My client journey">
          <p className="text-[14.5px] text-ivory-70">See what each document makes possible, from first contact to a monthly retainer.</p>
          <Link to="/event/journey" className="mt-3 inline-flex h-11 items-center gap-2 rounded-[12px] border border-gold/50 px-4 text-[14.5px] font-semibold text-gold transition hover:bg-gold/10">
            See my journey<ArrowRight size={16} aria-hidden /></Link>
        </MarginBlock>
        <MarginBlock title="Your dream client" right={<Link to="/event/client_brief" className="text-[13.5px] text-gold hover:text-gold-light">Edit</Link>}>
          {d.dream_client?.company ? <>
            <p className="display text-[20px] leading-tight">{d.dream_client.company}</p>
            <p className="mt-1 text-[14px] text-ivory-70">{d.dream_client.role}</p>
          </> : <p className="text-[14.5px] text-ivory-70">Name them in the Client Brief.</p>}
          <p className="mt-3 flex items-center gap-2 text-[13px] text-ivory-35"><ShieldCheck size={15} aria-hidden />For practice only, never contacted</p>
        </MarginBlock>
      </>}>
        {d.event && <BrainPanel />}
        {(d.levels_ready === false || d.levels_suggested) && (
          <Link to="/settings/levels" className="group mb-6 flex flex-col gap-3 rounded-frame border border-gold/40 bg-gold/[0.06] p-5 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <p className="text-[16px] font-medium">{d.levels_suggested ? "Your levels and fees are suggestions from the AI" : "Your three levels and fees"}</p>
              <p className="mt-1 text-[14px] text-ivory-70">{d.levels_suggested
                ? `${(d.needs_levels || ["The Proposal"]).join(", ")} use them. Check them before you send anything, and change any fee in two minutes.`
                : "Not set yet. When you write your Proposal, the AI suggests three, with fees, from your documents. To use your own, set them now."}</p>
            </div>
            <span className="inline-flex h-11 shrink-0 items-center gap-2 self-start rounded-[12px] border border-gold/50 px-4 text-[14.5px] font-semibold text-gold transition group-hover:bg-gold/10 sm:self-center">
              {d.levels_suggested ? "Check my levels" : "Set my levels"}<ArrowRight size={16} aria-hidden /></span>
          </Link>
        )}
        {next ? (
          <Lamp className="mb-12">
            <Link to={`/event/${next.key}`} className="group flex flex-col gap-5 p-6 md:flex-row md:items-center md:justify-between">
              <div className="min-w-0">
                <span className="flex items-center gap-2 text-[13.5px] text-gold"><Dot />Up next · Day {next.day}, by {next.by}</span>
                <p className="display mt-2 text-[28px] leading-tight">{next.name}</p>
                <p className="mt-1.5 max-w-[60ch] text-[15px] text-ivory-70">{next.purpose}</p>
              </div>
              <span className="inline-flex h-12 shrink-0 items-center gap-2 self-start rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink transition group-hover:shadow-[0_0_28px_rgb(var(--c-gold)/0.3)] md:self-center">
                {next.status === "not_started" ? "Start" : "Continue"}<ArrowRight size={17} className="transition-transform group-hover:translate-x-0.5" aria-hidden /></span>
            </Link>
          </Lamp>
        ) : d.ready === fs.length ? (
          <Lamp className="mb-12">
            <a href="/api/event/book" className="group flex flex-col gap-5 p-6 md:flex-row md:items-center md:justify-between">
              <div className="min-w-0">
                <span className="flex items-center gap-2 text-[13.5px] text-teal"><Check size={15} aria-hidden />All {fs.length} documents ready</span>
                <p className="display mt-2 text-[28px] leading-tight">Your practice book is ready</p>
                <p className="mt-1.5 max-w-[60ch] text-[15px] text-ivory-70">Every document bound into one book, with a cover, contents and a page for each day.</p>
              </div>
              <span className="inline-flex h-12 shrink-0 items-center gap-2 self-start rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink transition group-hover:shadow-[0_0_28px_rgb(var(--c-gold)/0.3)] md:self-center"><Download size={17} aria-hidden />Download</span>
            </a>
          </Lamp>
        ) : (
          <div className="mb-12 flex items-center gap-4 border-y border-hairline py-6">
            <span className="grid h-11 w-11 place-items-center rounded-full bg-teal/15 text-teal"><Check size={20} /></span>
            <div><p className="display text-[22px]">All caught up</p><p className="text-[14.5px] text-ivory-70">Every open document is ready. The next ones open on their day.</p></div>
          </div>
        )}

        <div role="tablist" aria-label="Days" className="scroll-x mb-2 flex gap-1 border-b border-hairline">
          {d.days.map((dd) => {
            const rows = fs.filter((f) => f.day === dd.n);
            const ready = rows.filter((f) => f.status === "ready").length;
            const open = rows.some((f) => f.open);
            const [dl, date] = dd.label.split(" · ");
            const on = day === dd.n;
            return (
              <button key={dd.n} role="tab" aria-selected={on} onClick={() => setDay(dd.n)}
                className={cx("relative shrink-0 px-3 pb-3 pt-1 text-left transition-colors", on ? "text-ivory" : "text-ivory-70 hover:text-ivory")}>
                <span className="flex items-center gap-2 text-[15px] font-medium">{dl} · {SHORT(date)}
                  {!open ? <Lock size={13} className="text-ivory-35" aria-hidden /> : ready === rows.length ? <Check size={14} className="text-teal" aria-hidden /> : null}</span>
                <span className="mt-0.5 block text-[12.5px] text-ivory-35">{ready} of {rows.length} ready{!open ? " · opens on the day" : ""}</span>
                {on && <motion.span layoutId="day-tab" className="absolute inset-x-2 -bottom-px h-[2px] rounded-full bg-gold" transition={{ duration: 0.3, ease: EASE }} />}
              </button>
            );
          })}
        </div>

        <AnimatePresence mode="wait">
          <motion.ul key={day} initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? undefined : { opacity: 0, y: -4 }}
            transition={{ duration: 0.28, ease: EASE }} className="divide-y divide-hairline border-b border-hairline">
            {fs.filter((f) => f.day === day).map((f) => <Tile key={f.key} f={f} next={next?.key === f.key} />)}
          </motion.ul>
        </AnimatePresence>
        <p className="mt-10 text-[13px] text-ivory-35">{d.office_locked ? "Your office's brain is under My office. The rest of the office is closed during the event." : "Your office's other screens are under My office."}</p>
      </Desk>
    </div>
  );
}

function Tile({ f, next }) {
  const status = f.open ? f.status : "locked";
  const inner = (
    <>
      <span className="w-14 shrink-0">{f.status === "ready" ? <DocThumb cover={f.cover} deck={f.deck} /> : <span className={cx("grid h-[60px] w-12 place-items-center rounded-[6px] border border-dashed", f.status === "writing" ? "border-teal/50 text-teal" : "border-hairline text-ivory-35")}>{f.open ? <ArrowRight size={15} aria-hidden /> : <Lock size={14} aria-hidden />}</span>}</span>
      <span className="min-w-0 flex-1">
        <span className="display block text-[19px] leading-tight">{f.name}{f.private && <span className="ml-2 align-middle font-sans text-[12px] font-normal text-ivory-35">Private</span>}</span>
        <span className="mt-1 line-clamp-2 block text-[14px] leading-snug text-ivory-70">{f.purpose}</span>
        {f.status === "ready" && f.placeholders > 0 && <span className="mt-1 block text-[13px] text-gold">{f.placeholders} gap{f.placeholders > 1 ? "s" : ""} to fill in</span>}
      </span>
      <span className="flex shrink-0 flex-col items-end gap-1.5 text-[13.5px]">
        <StatusChip status={status} />
        <span className="numeral text-ivory-35">{f.open ? `by ${f.by}` : `Day ${f.day}`}</span>
      </span>
    </>
  );
  const cls = cx("group relative flex items-center gap-4 px-2 py-5 transition-colors", f.open ? "hover:bg-panel-hover/50" : "opacity-60");
  return (
    <li className="relative">
      {next && <span className="absolute left-0 top-3 bottom-3 w-[3px] rounded-full bg-gold" aria-hidden />}
      {f.open ? <Link to={`/event/${f.key}`} className={cls} aria-label={`${f.name}: ${status.replace("_", " ")}`}>{inner}</Link> : <div className={cls}>{inner}</div>}
    </li>
  );
}
