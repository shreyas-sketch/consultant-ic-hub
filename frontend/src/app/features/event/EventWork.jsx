// My Event Work: the one page a participant needs during the event. A hero with the programme's progress, the dream
// client and what's up next, then the four days as tabs and each day's documents as tiles.
// Data: event.list (backend/app/domain/event/actions.py).
import { useState } from "react";
import { Link } from "react-router";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowRight, Building2, Check, Download, Lock, ShieldCheck } from "lucide-react";
import { useAct } from "@/shared/api";
import { ErrorCard, Skeleton, cx } from "@/app/ui";
import { DocThumb, EASE, ProgressRing, StatusChip } from "./shared";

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
  const rise = (i) => (reduce ? {} : { initial: { opacity: 0, y: 10 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.45, ease: EASE, delay: 0.05 * i } });
  return (
    <div className="mx-auto max-w-[1180px]">
      <motion.section {...rise(0)} className="relative overflow-hidden rounded-frame border border-hairline bg-panel p-6 md:p-9">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-gold/[0.07] blur-3xl" aria-hidden />
        <div className="relative grid gap-8 md:grid-cols-[1fr_auto] md:items-center">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full border border-hairline bg-bg px-3 py-1 text-[12.5px] text-ivory-70">
              <span className="h-1.5 w-1.5 rounded-full bg-gold" aria-hidden />Gandhinagar · 16 to 19 December</span>
            <h1 className="display mt-4 text-[40px] leading-[1.02] md:text-[56px]">My event work</h1>
            <p className="mt-3 max-w-[56ch] text-[16px] leading-relaxed text-ivory-70">
              Write it in your workbook, type it here, press one button. Every document is yours, in your name. Nothing here is sent to anyone.
            </p>
            {d.ready > 0 && (
              <a href="/api/event/book" className="mt-6 inline-flex h-12 items-center gap-2.5 rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink transition hover:shadow-[0_0_28px_rgb(var(--c-gold)/0.3)] hover:brightness-105">
                <Download size={17} aria-hidden />Download my practice book</a>
            )}
          </div>
          <div className="flex items-center gap-5 rounded-[16px] border border-hairline bg-bg/60 p-5 md:gap-6 md:p-6">
            <ProgressRing value={d.ready} total={fs.length} size={typeof window !== "undefined" && window.innerWidth < 480 ? 96 : 120} />
            <div className="min-w-0 md:min-w-[150px]">
              <p className="display text-[22px] leading-tight">{d.ready} of {fs.length} ready</p>
              <p className="mt-1.5 text-[14px] text-ivory-70">
                {[writing && `${writing} writing`, more && `${more} need${more === 1 ? "s" : ""} more`].filter(Boolean).join(" · ") || "Nothing waiting on you"}</p>
              <p className="mt-2 text-[13px] font-medium text-gold">{Math.round((100 * d.ready) / fs.length)}% of the programme</p>
            </div>
          </div>
        </div>
      </motion.section>

      <div className="mt-5 grid gap-5 md:grid-cols-[1fr_2fr]">
        <motion.div {...rise(1)}>
          <Link to="/event/client_brief" className="group flex h-full flex-col rounded-frame border border-hairline bg-panel p-6 transition-colors hover:border-ivory/20">
            <div className="flex items-center justify-between text-[13px] text-ivory-70"><span>Your dream client</span><Building2 size={17} aria-hidden /></div>
            {d.dream_client?.company ? (
              <>
                <p className="display mt-3 text-[22px] leading-tight">{d.dream_client.company}</p>
                <p className="mt-1 text-[14.5px] text-ivory-70">{d.dream_client.role}</p>
              </>
            ) : <p className="display mt-3 text-[20px] leading-tight text-ivory-70">Name them in the Client Brief</p>}
            <p className="mt-auto flex items-center gap-2 border-t border-hairline pt-4 text-[13px] text-ivory-35"><ShieldCheck size={15} aria-hidden />For practice only, never contacted</p>
          </Link>
        </motion.div>
        <motion.div {...rise(2)}>
          {next ? (
            <Link to={`/event/${next.key}`} className="group relative flex h-full flex-col justify-center overflow-hidden rounded-frame border border-gold/35 bg-gold/[0.05] p-6 glow-gold md:flex-row md:items-center md:justify-between md:gap-6">
              <div className="min-w-0">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-gold/15 px-2.5 py-0.5 text-[12.5px] font-medium text-gold"><span className="h-1.5 w-1.5 rounded-full bg-gold" />Up next</span>
                <p className="display mt-3 text-[26px] leading-tight">Day {next.day}, by {next.by}: {next.name}</p>
                <p className="mt-1.5 text-[15px] text-ivory-70">{next.purpose}</p>
              </div>
              <span className="mt-5 inline-flex h-12 shrink-0 items-center gap-2 self-start rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink transition group-hover:shadow-[0_0_28px_rgb(var(--c-gold)/0.3)] md:mt-0 md:self-center">
                {next.status === "not_started" ? "Start" : "Continue"}<ArrowRight size={17} className="transition-transform group-hover:translate-x-0.5" aria-hidden /></span>
            </Link>
          ) : (
            <div className="flex h-full items-center gap-4 rounded-frame border border-hairline bg-panel p-6">
              <span className="grid h-11 w-11 place-items-center rounded-full bg-gold/15 text-gold"><Check size={20} /></span>
              <div><p className="display text-[22px]">All caught up</p><p className="text-[14.5px] text-ivory-70">Every open document is ready. The next ones open on their day.</p></div>
            </div>
          )}
        </motion.div>
      </div>

      <motion.div {...rise(3)} role="tablist" aria-label="Days" className="scroll-x mt-8 grid auto-cols-[minmax(168px,1fr)] grid-flow-col gap-2 rounded-frame border border-hairline bg-panel p-2">
        {d.days.map((dd) => {
          const rows = fs.filter((f) => f.day === dd.n);
          const ready = rows.filter((f) => f.status === "ready").length;
          const open = rows.some((f) => f.open);
          const [dl, date] = dd.label.split(" · ");
          const on = day === dd.n;
          return (
            <button key={dd.n} role="tab" aria-selected={on} onClick={() => setDay(dd.n)}
              className={cx("relative rounded-[12px] px-4 py-3 text-left transition-colors", on ? "text-ivory" : "text-ivory-70 hover:bg-panel-raised hover:text-ivory")}>
              {on && <motion.span layoutId="day-tab" className="absolute inset-0 rounded-[12px] border border-gold/40 bg-gold/[0.07]" transition={{ duration: 0.3, ease: EASE }} />}
              <span className="relative flex items-center justify-between gap-3">
                <span className={cx("text-[15.5px] font-medium", on && "text-gold")}>{dl} · {SHORT(date)}</span>
                {!open ? <Lock size={14} className="text-ivory-35" aria-hidden /> : ready === rows.length ? <Check size={15} className="text-gold" aria-hidden /> : null}
              </span>
              <span className="relative mt-0.5 block text-[12.5px] text-ivory-35">{ready} of {rows.length} ready{!open ? " · opens on the day" : ""}</span>
            </button>
          );
        })}
      </motion.div>

      <AnimatePresence mode="wait">
        <motion.div key={day} initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? undefined : { opacity: 0, y: -4 }}
          transition={{ duration: 0.28, ease: EASE }} className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {fs.filter((f) => f.day === day).map((f, i) => <Tile key={f.key} f={f} i={i} next={next?.key === f.key} />)}
        </motion.div>
      </AnimatePresence>
      <p className="mt-10 text-center text-[13px] text-ivory-35">Your office's other screens are under My office. During the event, nothing is sent from it.</p>
    </div>
  );
}

function Tile({ f, i, next }) {
  const reduce = useReducedMotion();
  const status = f.open ? f.status : "locked";
  const inner = (
    <>
      <div className="flex items-start justify-between gap-3">
        <StatusChip status={status} />
        {f.status === "ready" && <DocThumb cover={f.cover} deck={f.deck} />}
      </div>
      <p className="display mt-4 text-[21px] leading-tight">{f.name}{f.private && <span className="ml-2 align-middle font-sans text-[12px] font-normal text-ivory-35">Private</span>}</p>
      <p className="mt-1.5 line-clamp-2 text-[14.5px] leading-snug text-ivory-70">{f.purpose}</p>
      {f.status === "ready" && f.placeholders > 0 && <p className="mt-2 text-[13px] font-medium text-gold">{f.placeholders} gap{f.placeholders > 1 ? "s" : ""} to fill in</p>}
      <div className="mt-auto flex items-center justify-between border-t border-hairline pt-4 text-[13.5px]">
        <span className="tnum text-ivory-70">by {f.by}</span>
        {f.status === "writing" ? <span className="font-medium text-teal">Writing…</span>
          : f.open ? <span className="inline-flex items-center gap-1 font-medium text-ivory group-hover:text-gold">{f.status === "ready" ? "Open" : "Start"}<ArrowRight size={14} className="transition-transform group-hover:translate-x-0.5" aria-hidden /></span>
            : <span className="text-ivory-35">Opens on Day {f.day}</span>}
      </div>
    </>
  );
  const cls = cx("group flex min-h-[210px] flex-col rounded-frame border bg-panel p-5 transition duration-200",
    f.status === "writing" ? "border-teal/40 glow-teal" : next ? "border-gold/40" : "border-hairline",
    f.open ? "hover:-translate-y-0.5 hover:border-ivory/20" : "opacity-60");
  return (
    <motion.div initial={reduce ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, ease: EASE, delay: 0.04 * i }}>
      {f.open ? <Link to={`/event/${f.key}`} className={cls} aria-label={`${f.name}: ${status.replace("_", " ")}`}>{inner}</Link> : <div className={cls}>{inner}</div>}
    </motion.div>
  );
}
