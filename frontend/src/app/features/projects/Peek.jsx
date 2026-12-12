// Peek: a client's project at a glance, opened from a list without leaving it. The few things people open a
// client for (where it stands, what's owed, the next meeting, the latest happenings) and the usual next steps,
// with the full page one click away.
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { ArrowUpRight, CalendarDays, Mail, Receipt } from "lucide-react";
import { useAct } from "@/shared/api";
import { ago, dt, inr } from "@/shared/lib/format";
import { useWs } from "@/app/layout/AppShell";
import { who as whoOf } from "@/app/lib/office";
import { BookSheet } from "@/app/features/calendar/Calendar";
import { Button, Chip, ErrorCard, Sheet, SkeletonList } from "@/app/ui";

export function ProjectPeek({ id, onClose }) {
  return (
    <Sheet open={!!id} onClose={onClose} title="Client" side>
      {id && <Body id={id} onClose={onClose} />}
    </Sheet>
  );
}

function Body({ id, onClose }) {
  const q = useAct("projects.get", { id });
  const ws = useWs();
  const nav = useNavigate();
  const [booking, setBooking] = useState(false);
  if (q.isLoading) return <SkeletonList rows={4} />;
  if (q.isError) return <ErrorCard error={q.error} retry={() => q.refetch()} />;
  const p = q.data;
  const c = p.contacts[0];
  const first = c?.first_name || c?.name?.split(" ")[0] || "the client";
  const stage = (ws.data?.stages || []).find((s) => s.id === p.stage_id);
  const due = p.invoices.filter((i) => ["sent", "partially_paid"].includes(i.status)).reduce((a, i) => a + (i.totals?.due || 0), 0);
  const next = p.sessions.find((s) => s.status === "booked" && new Date(s.start) > new Date());
  const go = (q2) => { onClose(); nav(`/projects/${id}${q2}`); };
  const openTasks = p.tasks.filter((t) => !t.done && t.audience !== "client").length;
  return (
    <div className="space-y-6">
      <div>
        <h3 className="display text-[28px] leading-tight">{p.name}</h3>
        {c && <p className="mt-1 text-[15px] text-ivory-70">{c.name}{c.company ? `, ${c.company}` : ""}{c.phone ? ` | ${c.phone}` : ""}</p>}
        <div className="mt-3 flex flex-wrap gap-2">
          {stage && <Chip tone="gold">{stage.name}</Chip>}
          {p.waiting_on_client && <Chip>Waiting on client</Chip>}
          {p.archived && <Chip>Archived</Chip>}
        </div>
      </div>

      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-hairline bg-hairline">
        <Fact label="Worth">{p.value_paise ? inr(p.value_paise) : "Not set"}</Fact>
        <Fact label="Owed now" alert={due > 0}>{due ? inr(due) : "Nothing"}</Fact>
        <Fact label="Next meeting">{next ? dt(next.start) : "None booked"}</Fact>
        <Fact label="Open to-dos">{openTasks || "None"}</Fact>
      </dl>

      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="primary" icon={Mail} onClick={() => go("?tab=activity&compose=1")}>Message {first}</Button>
        <Button size="sm" icon={Receipt} onClick={() => go("?tab=payments&request=1")}>Send invoice</Button>
        {c && <Button size="sm" icon={CalendarDays} onClick={() => setBooking(true)}>Book a session</Button>}
      </div>

      <section>
        <h4 className="mb-2 text-[14px] font-bold text-ivory-70">Latest</h4>
        {!p.activity.length && <p className="text-[15px] text-ivory-70">Nothing has happened yet.</p>}
        <ol className="space-y-3">
          {p.activity.slice(0, 5).map((a) => (
            <li key={a.id} className="text-[15px] leading-snug">
              <span>{a.text}</span>
              <span className="mt-0.5 block text-[13px] text-ivory-70">{whoOf(a.actor)} | {ago(a.at)}</span>
            </li>
          ))}
        </ol>
      </section>

      <Link to={`/projects/${id}`} onClick={onClose} className="inline-flex items-center gap-1.5 text-[15px] font-bold text-gold hover:underline">
        Open the full page<ArrowUpRight size={16} aria-hidden />
      </Link>
      <BookSheet open={booking} onClose={() => setBooking(false)} contactId={c?.id} />
    </div>
  );
}

function Fact({ label, children, alert }) {
  return (
    <div className="bg-panel px-4 py-3">
      <dt className="text-[13px] text-ivory-70">{label}</dt>
      <dd className={alert ? "tnum mt-0.5 text-[17px] font-extrabold text-alert" : "tnum mt-0.5 text-[17px] font-extrabold"}>{children}</dd>
    </div>
  );
}
