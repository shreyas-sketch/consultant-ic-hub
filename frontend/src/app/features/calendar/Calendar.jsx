import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { ChevronLeft, ChevronRight, Copy, ExternalLink, Plus, Trash2, Video } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { dayLabel, inr, istNow, time } from "@/shared/lib/format";
import { Button, Card, Field, Input, Kicker, Loadable, MoneyInput, Segmented, Select, Sheet, Tabs, Toggle, cx, toast } from "@/app/ui";
import { Desk, MarginBlock, PageHead } from "@/app/ui/lamp";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function startOfWeek(d) {
  const x = new Date(d);
  const day = (x.getDay() + 6) % 7;
  x.setDate(x.getDate() - day);
  x.setHours(0, 0, 0, 0);
  return x;
}

const LEGEND = [["sessions", "Sessions", "bg-gold"], ["projects", "Project dates", "bg-[#E8806F]"], ["payments", "Payments", "bg-[#6C9CFF]"], ["tasks", "Tasks", "bg-ivory-35"]];
const EDGE = { session: "border-l-gold", project_date: "border-l-[#E8806F]", payment_due: "border-l-[#6C9CFF]", task: "border-l-ivory-35" };
const DOT = { session: "bg-gold", project_date: "bg-[#E8806F]", payment_due: "bg-[#6C9CFF]", task: "bg-ivory-35" };
const istKey = (iso) => (iso.length === 10 ? iso : new Date(iso).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }));
const range = (a, b) => {
  const o = { day: "numeric", timeZone: "Asia/Kolkata" };
  const m = { month: "long", year: "numeric", timeZone: "Asia/Kolkata" };
  return `${a.toLocaleDateString("en-IN", o)} – ${b.toLocaleDateString("en-IN", o)} ${b.toLocaleDateString("en-IN", m)}`;
};

export default function Calendar() {
  const [sp] = useSearchParams();
  const [tab, setTab] = useState("calendar");
  const [week, setWeek] = useState(startOfWeek(istNow()));
  const [show, setShow] = useState(["sessions", "projects", "payments", "tasks"]);
  const [book, setBook] = useState(sp.get("book") === "1");
  const [instant, setInstant] = useState(false);
  const end = new Date(week); end.setDate(end.getDate() + 7);
  const q = useAct("calendar.list", { date_from: week.toISOString(), date_to: end.toISOString(), show });
  const types = useAct("session_types.list");
  const nav = useNavigate();
  const days = Array.from({ length: 7 }, (_, i) => { const d = new Date(week); d.setDate(d.getDate() + i); return d; });
  const todayKey = istNow().toLocaleDateString("en-CA");
  const move = (n) => { const d = new Date(week); d.setDate(d.getDate() + n); setWeek(d); };
  const now = Date.now();
  const items = q.data || [];
  const upcoming = items.filter((i) => (i.start.length === 10 ? new Date(`${i.start}T23:59:00+05:30`) : new Date(i.start)).getTime() >= now).slice(0, 6);
  const nextSession = upcoming.find((i) => i.kind === "session");
  const link = (types.data || []).find((t) => t.active !== false && t.link)?.link;
  return (
    <div className="rise">
      <PageHead title="Calendar" line="Sessions, dates and dues, in IST. Clients see their own time zone when they book."
        action={<>
          <Button variant="secondary" icon={Video} onClick={() => setInstant(true)}>Meet now</Button>
          <Button variant="primary" icon={Plus} onClick={() => setBook(true)}>Book a session</Button>
        </>} />
      <Tabs value={tab} onChange={setTab} tabs={[{ value: "calendar", label: "Week" }, { value: "types", label: "Session types" }, { value: "availability", label: "Availability" }]} />
      {tab === "calendar" && (
        <Desk className="mt-6" margin={<>
          <MarginBlock title="Coming up">
            {!upcoming.length ? <p className="text-[14px] text-ivory-70">Nothing more this week.</p> : (
              <ul className="divide-y divide-hairline border-t border-hairline">
                {upcoming.map((i) => (
                  <li key={i.kind + i.id + i.start}>
                    <button onClick={() => i.project_id && nav(`/projects/${i.project_id}`)} className="block w-full py-3 text-left hover:opacity-90">
                      <span className={cx("flex items-center gap-2 text-[12.5px]", i === nextSession ? "text-gold" : "text-ivory-70")}>
                        {dayLabel(new Date(i.start.length === 10 ? `${i.start}T10:00:00+05:30` : i.start))}{i.start.length > 10 ? ` · ${time(i.start)}` : ""}
                        <span className={cx("ml-auto h-1.5 w-1.5 rounded-full", DOT[i.kind])} aria-hidden />
                      </span>
                      <span className="mt-0.5 block text-[14.5px] text-ivory">{i.title}</span>
                      {i.kind === "session" && i.project && <span className="block text-[12.5px] text-ivory-35">{i.project}{i.meet_link ? " · Google Meet" : ""}</span>}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </MarginBlock>
          {link && (
            <MarginBlock title="Your booking page">
              <div className="truncate rounded-input border border-hairline bg-panel px-3 py-2.5 text-[13.5px] text-ivory-70">{link.replace(/^https?:\/\//, "")}</div>
              <Button className="mt-2 w-full" size="sm" variant="secondary" icon={Copy} onClick={() => { navigator.clipboard?.writeText(link); toast("Booking link copied"); }}>Copy link</Button>
            </MarginBlock>
          )}
        </>}>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <button className="grid h-9 w-9 place-items-center rounded-[10px] border border-hairline hover:bg-panel-raised" onClick={() => move(-7)} aria-label="Previous week"><ChevronLeft size={17} /></button>
            <button className="grid h-9 w-9 place-items-center rounded-[10px] border border-hairline hover:bg-panel-raised" onClick={() => move(7)} aria-label="Next week"><ChevronRight size={17} /></button>
            <h2 className="display ml-2 text-[21px]">{range(days[0], days[6])}</h2>
            {startOfWeek(istNow()).getTime() !== week.getTime() && <Button size="sm" variant="secondary" onClick={() => setWeek(startOfWeek(istNow()))}>Today</Button>}
          </div>
          <div className="mb-5 flex flex-wrap gap-x-5 gap-y-2" role="group" aria-label="Show on the calendar">
            {LEGEND.map(([k, l, c]) => (
              <button key={k} aria-pressed={show.includes(k)} onClick={() => setShow(show.includes(k) ? show.filter((x) => x !== k) : [...show, k])}
                className={cx("flex items-center gap-2 text-[13.5px] transition-opacity", show.includes(k) ? "text-ivory" : "text-ivory-35 opacity-60")}>
                <span className={cx("h-2 w-2 rounded-full", c)} aria-hidden />{l}
              </button>))}
          </div>
          <Loadable q={q}>
            {(list) => (
              <div className="border-y border-hairline md:grid md:grid-cols-7">
                {days.map((d, di) => {
                  const key = d.toLocaleDateString("en-CA");
                  const its = list.filter((i) => istKey(i.start) === key);
                  const today = key === todayKey;
                  return (
                    <section key={key} aria-label={dayLabel(d)} className={cx("min-w-0 border-hairline md:min-h-[420px]", di > 0 && "border-t md:border-l md:border-t-0", today && "bg-gold/[0.035]")}>
                      <header className={cx("flex items-baseline justify-between border-b border-hairline px-3 py-2.5", today && "border-b-gold/40 bg-gold/[0.12]")}>
                        <span className={cx("text-[13px]", today ? "text-gold" : "text-ivory-70")}>{DAYS[di]}</span>
                        <span className={cx("numeral text-[20px]", today ? "text-gold" : "text-ivory")}>{d.getDate()}</span>
                      </header>
                      <div className="space-y-2 p-2">
                        {its.map((i) => {
                          const focal = i === nextSession && today;
                          return (
                            <div key={i.kind + i.id + i.start} className={cx(focal && "lamp")}>
                              <button onClick={() => i.project_id && nav(`/projects/${i.project_id}`)}
                                className={cx("block w-full rounded-[10px] border border-hairline border-l-2 bg-panel-raised px-2.5 py-2 text-left text-[13px] leading-snug hover:bg-panel-hover", EDGE[i.kind], focal && "lamp-card border-l-gold")}>
                                {i.kind === "session" && <span className="numeral block text-[12.5px] text-gold">{time(i.start)}</span>}
                                <span className="block hyphens-auto break-words text-ivory" lang="en">{i.title}</span>
                                {i.amount_paise ? <span className="numeral mt-0.5 block text-ivory-70">{inr(i.amount_paise)}</span> : null}
                                {i.kind === "session" && i.project && focal && <span className="mt-1 block text-[12px] text-ivory-70">{i.project}</span>}
                                {i.status === "held" && <span className="mt-1 inline-block rounded-full border border-hairline px-2 text-[11.5px] text-ivory-70">Held</span>}
                              </button>
                              {focal && i.meet_link && <a href={i.meet_link} target="_blank" rel="noreferrer" className="mt-2 flex h-8 items-center justify-center gap-1.5 rounded-[10px] bg-gold text-[13px] font-semibold text-ink"><Video size={14} />Join</a>}
                            </div>
                          );
                        })}
                        {!its.length && <span className="block px-1 py-1 text-[12.5px] text-ivory-35 md:hidden">Nothing</span>}
                      </div>
                    </section>
                  );
                })}
              </div>
            )}
          </Loadable>
        </Desk>
      )}
      {tab === "types" && <SessionTypes />}
      {tab === "availability" && <Overview />}
      <BookSheet open={book} onClose={() => setBook(false)} contactId={sp.get("contact") || undefined} />
      <InstantSheet open={instant} onClose={() => setInstant(false)} />
    </div>
  );
}

function SessionTypes() {
  const q = useAct("session_types.list");
  const [edit, setEdit] = useState(null);
  return (
    <div className="space-y-3">
      <Button size="sm" icon={Plus} onClick={() => setEdit({ name: "", duration: 30, increment: 30, availability: {}, reminders: [1440, 60], max_attendees: 1, format: "video", video: "meet", min_notice_hours: 4, max_days_ahead: 30, hold_hours: 24, buffer_before: 0, buffer_after: 0, cancel_cutoff_hours: 12, notetaker: false, price_paise: 0, questions: [], active: true })}>New session type</Button>
      <Loadable q={q}>
        {(rows) => rows.map((t) => (
          <Card key={t.id} className="flex flex-wrap items-center gap-3">
            <span className="h-3 w-3 rounded-full" style={{ background: t.color }} />
            <div className="min-w-0 flex-1"><b>{t.name}</b><div className="text-[13px] text-ivory-70">{t.duration} min · {t.format === "video" ? "Google Meet" : t.format.replace("_", " ")}{t.max_attendees > 1 ? ` · up to ${t.max_attendees}` : ""}{t.notetaker ? " · notetaker on" : ""}{t.price_paise ? ` · ${inr(t.price_paise)}` : ""}</div></div>
            <button onClick={() => { navigator.clipboard?.writeText(t.link); toast("Booking link copied"); }} className="flex items-center gap-1 text-[13px] font-bold text-gold"><Copy size={14} /> Link</button>
            <Button size="sm" variant="quiet" onClick={() => setEdit(t)}>Edit</Button>
          </Card>
        ))}
      </Loadable>
      {edit && <TypeSheet t={edit} onClose={() => { setEdit(null); q.refetch(); }} />}
    </div>
  );
}

function TypeSheet({ t, onClose }) {
  const [f, setF] = useState(t);
  const [busy, setBusy] = useState(false);
  const s = (k, num) => (e) => setF({ ...f, [k]: num ? Number(e.target.value.replace(/\D/g, "")) || 0 : e.target.value });
  function setWin(d, i, k, v) {
    const av = { ...f.availability };
    av[d] = (av[d] || []).map((w, j) => (j === i ? { ...w, [k]: v } : w));
    setF({ ...f, availability: av });
  }
  return (
    <Sheet open onClose={onClose} title={t.id ? "Edit session type" : "New session type"} wide>
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Name"><Input value={f.name} onChange={s("name")} /></Field>
        <Field label="Format"><Select value={f.format} onChange={s("format")} options={[{ value: "video", label: "Video" }, { value: "phone", label: "Phone" }, { value: "in_person", label: "In person" }]} /></Field>
        {f.format === "video" && <p className="text-[13px] text-ivory-70">Video calls get a Google Meet link from your connected Google Calendar.</p>}
        <Field label="Duration (minutes)"><Input inputMode="numeric" value={f.duration} onChange={s("duration", 1)} /></Field>
        <Field label="Start times every (minutes)"><Input inputMode="numeric" value={f.increment} onChange={s("increment", 1)} /></Field>
        <Field label="Buffer before / after (minutes)"><div className="flex gap-2"><Input inputMode="numeric" value={f.buffer_before} onChange={s("buffer_before", 1)} /><Input inputMode="numeric" value={f.buffer_after} onChange={s("buffer_after", 1)} /></div></Field>
        <Field label="Minimum notice (hours)"><Input inputMode="numeric" value={f.min_notice_hours} onChange={s("min_notice_hours", 1)} /></Field>
        <Field label="Book up to (days ahead)"><Input inputMode="numeric" value={f.max_days_ahead} onChange={s("max_days_ahead", 1)} /></Field>
        <Field label="Cancel / reschedule cut-off (hours)"><Input inputMode="numeric" value={f.cancel_cutoff_hours} onChange={s("cancel_cutoff_hours", 1)} /></Field>
        <Field label="Max attendees" hint="More than 1 makes it a group session."><Input inputMode="numeric" value={f.max_attendees} onChange={s("max_attendees", 1)} /></Field>
        <Field label="Price (optional)"><MoneyInput paise={f.price_paise} onChange={(v) => setF({ ...f, price_paise: v || 0 })} /></Field>
        <Field label="Hold after 'I've paid' (hours)"><Input inputMode="numeric" value={f.hold_hours} onChange={s("hold_hours", 1)} /></Field>
      </div>
      <div className="mt-3"><Toggle ai on={f.notetaker} onChange={(v) => setF({ ...f, notetaker: v })} label="Notetaker joins video calls (clients are told the call may be recorded)" /></div>
      <Kicker className="mb-2 mt-5">Availability (IST) · several windows per day are fine</Kicker>
      <div className="space-y-2">
        {DAYS.map((d, di) => (
          <div key={d} className="flex flex-wrap items-center gap-2">
            <span className="w-10 font-bold">{d}</span>
            {(f.availability[String(di)] || []).map((w, i) => (
              <span key={i} className="flex items-center gap-1 rounded-full border border-hairline px-2 py-1">
                <input type="time" value={w.start} onChange={(e) => setWin(String(di), i, "start", e.target.value)} className="bg-transparent" />–
                <input type="time" value={w.end} onChange={(e) => setWin(String(di), i, "end", e.target.value)} className="bg-transparent" />
                <button onClick={() => setF({ ...f, availability: { ...f.availability, [di]: f.availability[String(di)].filter((_, j) => j !== i) } })} aria-label="Remove"><Trash2 size={13} /></button>
              </span>
            ))}
            <button className="text-[13px] font-bold text-gold" onClick={() => setF({ ...f, availability: { ...f.availability, [di]: [...(f.availability[String(di)] || []), { start: "10:00", end: "13:00" }] } })}>+ window</button>
          </div>
        ))}
      </div>
      <Button className="mt-5 w-full" variant="primary" busy={busy} onClick={async () => { setBusy(true); try { await act("session_types.save", f); toast("Saved"); onClose(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); } }}>Save</Button>
    </Sheet>
  );
}

function Overview() {
  const q = useAct("session_types.overview");
  return (
    <Loadable q={q}>
      {(rows) => (
        <div className="overflow-x-auto rounded-card border border-hairline">
          <table className="w-full min-w-[640px] text-[13px]"><thead><tr className="bg-panel"><th className="p-2 text-left">Session type</th>{DAYS.map((d) => <th key={d} className="p-2 text-left">{d}</th>)}</tr></thead>
            <tbody>{rows.map((t) => (
              <tr key={t.id} className="border-t border-hairline"><td className="p-2 font-bold">{t.name}</td>
                {DAYS.map((_, i) => <td key={i} className="p-2 text-ivory-70">{(t.availability[String(i)] || []).map((w) => `${w.start}–${w.end}`).join(", ") || "—"}</td>)}</tr>))}</tbody></table>
        </div>
      )}
    </Loadable>
  );
}

/** Meet now: start a Google Meet this minute, or send the notetaker into a call already going. Either way the notetaker
 * joins at once, and the call is written up afterwards (notes, tasks, what the client asked for, then the proposal). */
function InstantSheet({ open, onClose }) {
  const contacts = useAct("contacts.search", { limit: 200 }, { enabled: open });
  const nav = useNavigate();
  const [mode, setMode] = useState("start");
  const [url, setUrl] = useState("");
  const [cid, setCid] = useState("");
  const [minutes, setMinutes] = useState("45");
  const [tell, setTell] = useState(["email", "whatsapp"]);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);
  const close = () => { setDone(null); setUrl(""); setCid(""); onClose(); };
  async function go() {
    // Opened now, inside the click, so the browser doesn't block it; pointed at the Meet once it exists.
    const tab = mode === "start" ? window.open("", "_blank") : null;
    setBusy(true);
    try {
      const r = await act("sessions.instant", { mode, url: mode === "link" ? url : undefined, contact_id: cid || undefined,
        minutes: Number(minutes), notify: cid ? tell : [] });
      if (tab) tab.location.href = r.meet_link;
      setDone(r);
    } catch (e) { tab?.close(); toast(e.message, "error"); } finally { setBusy(false); }
  }
  const bot = { scheduled: "The notetaker is joining now. When it asks to join in Google Meet, click Admit, or it can't record.", limit: "No notetaker this time: this month's notetaker hours are used up.",
    refused: "The notetaker couldn't join. Add your notes on the client's page after the call." };
  return (
    <Sheet open={open} onClose={close} title="Meet now">
      {done ? (
        <div className="space-y-3">
          <p className="text-[15px] font-bold">{done.internal ? "Your meeting has started." : "Your call has started."} {bot[done.notetaker] || ""}</p>
          {done.sent?.length > 0 && <p className="text-[14px] text-ivory-70">The client got the link by {done.sent.join(" and ")}.</p>}
          <p className="text-[14px] text-ivory-70">When the call ends, your Project Coordinator writes it up: the notes, your next steps as tasks{done.internal ? "" : ", what the client promised, and then the proposal"}.</p>
          <a href={done.meet_link} target="_blank" rel="noreferrer" className="flex h-12 w-full items-center justify-center gap-2 rounded-full bg-gold font-bold text-ink"><ExternalLink size={16} /> Join the call</a>
          <Button variant="quiet" className="w-full" onClick={() => { close(); nav(`/projects/${done.project_id}`); }}>{done.internal ? "Open internal meetings" : "Open the client's page"}</Button>
        </div>
      ) : (
        <div className="space-y-3">
          <Segmented value={mode} onChange={setMode} options={[{ value: "start", label: "Start a Meet now" }, { value: "link", label: "Notetaker to a link" }]} />
          {mode === "link" && <Field label="Meeting link"><Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://meet.google.com/…" inputMode="url" /></Field>}
          <Field label="Who it's with (optional)">
            <Select value={cid} onChange={(e) => setCid(e.target.value)} options={[{ value: "", label: "No client: an internal meeting" }, ...((contacts.data?.items) || []).map((c) => ({ value: c.id, label: c.name }))]} />
          </Field>
          {mode === "start" && <Field label="How long"><Select value={minutes} onChange={(e) => setMinutes(e.target.value)} options={[["30", "30 minutes"], ["45", "45 minutes"], ["60", "1 hour"], ["90", "1½ hours"]].map(([value, label]) => ({ value, label }))} /></Field>}
          {cid && mode === "start" && (
            <div className="flex flex-wrap gap-4 text-[14px]">
              {[["email", "Email them the link"], ["whatsapp", "WhatsApp them the link"]].map(([k, l]) => (
                <label key={k} className="flex min-h-[44px] items-center gap-2"><input type="checkbox" checked={tell.includes(k)} onChange={() => setTell(tell.includes(k) ? tell.filter((x) => x !== k) : [...tell, k])} />{l}</label>))}
            </div>
          )}
          <p className="text-[13px] text-ivory-70">{cid ? "The call goes on the client's page." : "With no client, notes and tasks go to Internal meetings. Nothing is sent to anyone."} The notetaker joins Google Meet and Microsoft Teams.</p>
          <Button variant="primary" size="lg" className="w-full" disabled={busy || (mode === "link" && !url.trim())} onClick={go}>
            <Video size={16} /> {busy ? "Starting…" : mode === "start" ? "Start the Meet" : "Send the notetaker"}
          </Button>
        </div>
      )}
    </Sheet>
  );
}

/** Book a session. contactId fills in who it's with (from a client's page or ⌘K). */
export function BookSheet({ open, onClose, contactId }) {
  const types = useAct("session_types.list", {}, { enabled: open });
  const contacts = useAct("contacts.search", { limit: 200 }, { enabled: open });
  const [tid, setTid] = useState("");
  const [cid, setCid] = useState("");
  const [slot, setSlot] = useState("");
  useEffect(() => { if (open && contactId) setCid(contactId); }, [open, contactId]);
  const from = useMemo(() => new Date().toISOString(), [open]);
  const slots = useAct("availability.find_slots", { session_type_id: tid, date_from: from }, { enabled: !!tid });
  return (
    <Sheet open={open} onClose={onClose} title="Book a session">
      <div className="space-y-3">
        <Select value={tid} onChange={(e) => { setTid(e.target.value); setSlot(""); }} options={[{ value: "", label: "Session type" }, ...(types.data || []).map((t) => ({ value: t.id, label: t.name }))]} />
        <Select value={cid} onChange={(e) => setCid(e.target.value)} options={[{ value: "", label: "Who with" }, ...((contacts.data?.items) || []).map((c) => ({ value: c.id, label: c.name }))]} />
        {tid && <div className="flex max-h-56 flex-wrap gap-2 overflow-y-auto">{(slots.data || []).slice(0, 40).map((s) => (
          <button key={s.start} onClick={() => setSlot(s.start)} className={cx("h-10 rounded-full border px-3 text-[13px]", slot === s.start ? "border-gold text-gold" : "border-hairline")}>{s.label}</button>))}</div>}
        <Button variant="primary" size="lg" className="w-full" disabled={!tid || !cid || !slot} onClick={async () => {
          try { await act("sessions.book", { session_type_id: tid, contact_id: cid, start: slot }); toast("Booked. The client gets a confirmation."); onClose(); } catch (e) { toast(e.message, "error"); }
        }}><Video size={16} /> Book</Button>
      </div>
    </Sheet>
  );
}

export { Segmented };
