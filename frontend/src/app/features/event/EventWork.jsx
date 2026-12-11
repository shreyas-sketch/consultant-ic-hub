// My Event Work: the one page a participant needs during the event. The thirteen features in the order they're used,
// grouped by day, each with its state. A click opens the form, or the document once it's ready.
// Data: event.list (backend/app/domain/event/actions.py).
import { Link } from "react-router";
import { ArrowRight, BookOpen, Building2, Lock } from "lucide-react";
import { useAct } from "@/shared/api";
import { ErrorCard, SkeletonList, cx } from "@/app/ui";
import { ProgressStrip, StatusChip } from "./shared";

export default function EventWork() {
  const q = useAct("event.list", {}, { refetchInterval: (query) => (query.state.data?.features || []).some((f) => f.status === "writing") ? 3000 : 20000 });
  if (q.isLoading) return <SkeletonList rows={8} />;
  if (q.error) return <ErrorCard error={q.error} retry={q.refetch} />;
  const d = q.data;
  const fs = d.features;
  const next = fs.find((f) => f.open && f.status !== "ready");
  return (
    <div className="mx-auto max-w-[980px]">
      <header className="grid gap-6 border-b border-hairline pb-7 md:grid-cols-[1fr_300px] md:items-end">
        <div>
          <p className="text-[14px] font-semibold text-ivory-70">Gandhinagar, 16 to 19 December</p>
          <h1 className="display mt-1 text-[38px] leading-[1.05] md:text-[52px]">My event work</h1>
          <p className="mt-3 max-w-[58ch] text-[16px] leading-relaxed text-ivory-70">
            Write it in your workbook, type it here, and press one button. Each document is yours, in your name. Nothing here is ever sent to anyone.
          </p>
        </div>
        <div>
          <div className="mb-2 flex items-baseline justify-between">
            <span className="text-[14px] font-bold">{d.ready} of {fs.length} ready</span>
            {d.ready > 0 && <a href="/api/event/book" className="inline-flex items-center gap-1.5 text-[14px] font-bold text-gold hover:underline"><BookOpen size={15} aria-hidden />My practice book</a>}
          </div>
          <ProgressStrip features={fs} />
        </div>
      </header>

      {d.dream_client?.company ? (
        <Link to="/event/client_brief" className="mt-6 flex items-center gap-3 rounded-card border border-hairline bg-panel px-4 py-3 hover:border-gold/40">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-panel-raised text-gold"><Building2 size={18} aria-hidden /></span>
          <span className="min-w-0 flex-1">
            <span className="block text-[13px] font-semibold text-ivory-70">Your dream client</span>
            <span className="block truncate text-[16px] font-bold">{d.dream_client.company}{d.dream_client.role ? <span className="font-semibold text-ivory-70"> · {d.dream_client.role}</span> : null}</span>
          </span>
          <span className="hidden text-[13px] text-ivory-35 sm:block">For practice only, never contacted</span>
        </Link>
      ) : null}

      {next && (
        <Link to={`/event/${next.key}`} className="group mt-6 flex items-center gap-4 rounded-card bg-[#151B42] px-5 py-4 text-white">
          <span className="min-w-0 flex-1">
            <span className="block text-[13px] font-semibold text-white/65">Up next · Day {next.day}, by {next.by}</span>
            <span className="mt-0.5 block text-[19px] font-bold leading-tight">{next.name}</span>
          </span>
          <ArrowRight size={20} className="shrink-0 transition-transform duration-150 group-hover:translate-x-0.5" aria-hidden />
        </Link>
      )}

      <div className="mt-8 space-y-10">
        {d.days.map((day) => {
          const rows = fs.filter((f) => f.day === day.n);
          const [dLabel, date] = day.label.split(" · ");
          const open = rows.some((r) => r.open);
          return (
            <section key={day.n} aria-labelledby={`day-${day.n}`} className="grid gap-3 md:grid-cols-[170px_1fr] md:gap-8">
              <div className="md:pt-3">
                <h2 id={`day-${day.n}`} className="display text-[30px] leading-none">{dLabel}</h2>
                <p className="mt-1.5 text-[14px] text-ivory-70">{date}</p>
                {!open && <p className="mt-2 inline-flex items-center gap-1.5 text-[13px] font-semibold text-ivory-35"><Lock size={13} aria-hidden />Opens on the day</p>}
              </div>
              <ol className="divide-y divide-hairline overflow-hidden rounded-card border border-hairline bg-panel">
                {rows.map((f) => <Row key={f.key} f={f} next={next?.key === f.key} />)}
              </ol>
            </section>
          );
        })}
      </div>
      <p className="mt-10 text-center text-[13px] text-ivory-35">Your office's other screens are under My office. During the event, nothing is sent from it.</p>
    </div>
  );
}

function Row({ f, next }) {
  const body = (
    <>
      <span className="tnum w-[64px] shrink-0 whitespace-nowrap pt-0.5 text-[13px] font-semibold text-ivory-70 sm:w-[84px]">by {f.by.replace(" ", "\u00a0")}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-[16.5px] font-bold leading-snug">{f.name}{f.private && <span className="ml-2 align-middle text-[12px] font-semibold text-ivory-35">Private</span>}</span>
        <span className="mt-0.5 block text-[14px] leading-snug text-ivory-70">{f.purpose}</span>
        {f.status === "ready" && f.placeholders > 0 && <span className="mt-1 block text-[13px] font-semibold text-[#7A5200]">{f.placeholders} gap{f.placeholders > 1 ? "s" : ""} to fill in</span>}
      </span>
      <StatusChip status={f.open ? f.status : "locked"} />
    </>
  );
  const cls = cx("flex items-start gap-3 px-4 py-4 sm:gap-4 sm:px-5", next && "bg-gold/[0.035]");
  return (
    <li>
      {f.open
        ? <Link to={`/event/${f.key}`} className={cx(cls, "transition-colors hover:bg-panel-raised/60")} aria-label={`${f.name}: ${f.status.replace("_", " ")}`}>{body}</Link>
        : <div className={cx(cls, "opacity-60")} aria-disabled>{body}</div>}
    </li>
  );
}
