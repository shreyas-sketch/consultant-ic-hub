// Outcome 12: every client sees progress every week. One screen for all of them: who received which
// update, on what date, and what was said after it.
import { useState } from "react";
import { useNavigate } from "react-router";
import { ArrowRight, Mail } from "lucide-react";
import { BrandMark } from "@/app/ui/brands";
import { useAct } from "@/shared/api";
import { date, dayLabel, dt, plural } from "@/shared/lib/format";
import { who } from "@/app/lib/office";
import { Button, Chip, Empty, Input, Loadable, Segmented, Select, cx } from "@/app/ui";
import { Badge, Dot, Numerals, PageHead } from "@/app/ui/lamp";

const PAGE = 30;
const WhatsAppMark = ({ size }) => <BrandMark brand="whatsapp" size={size} />;
const CH = { email: ["Email", Mail], whatsapp: ["WhatsApp", WhatsAppMark] };

export default function Updates() {
  const [client, setClient] = useState("");
  const [status, setStatus] = useState("");
  const [since, setSince] = useState("");
  const [until, setUntil] = useState("");
  const [skip, setSkip] = useState(0);
  const body = { skip, limit: PAGE, ...(client && { project_id: client }), ...(status && { status }), ...(since && { since }), ...(until && { until }) };
  const q = useAct("updates.feed", body, { placeholderData: (prev) => prev });
  const nav = useNavigate();
  const reset = (fn) => (v) => { fn(v); setSkip(0); };
  const d = q.data;
  const picked = d?.clients?.find((c) => c.project_id === client);

  return (
    <div className="rise">
      <PageHead title="Weekly updates, who got what" line="Every update your clients received, the date it went, and the conversation after it." />
      {d && (
        <Numerals className="mb-8" items={[
          { value: d.counts.sent, label: "Updates sent" },
          { value: d.counts.clients, label: "Clients receiving them" },
          { value: d.counts.waiting, label: "Waiting for your OK", tone: d.counts.waiting ? "text-gold" : "text-ivory", onClick: d.counts.waiting ? () => reset(setStatus)("draft") : undefined },
        ]} />
      )}
      <div className="mb-8 flex flex-wrap items-end gap-3">
        <Select className="h-11 w-full py-2 md:w-72" aria-label="Client" value={client} onChange={(e) => reset(setClient)(e.target.value)}
          options={[{ value: "", label: "All clients" }, ...(d?.clients || []).map((c) => ({ value: c.project_id, label: `${c.name} · ${c.sent} sent` }))]} />
        <Segmented value={status} onChange={reset(setStatus)} options={[{ value: "", label: "All" }, { value: "sent", label: "Sent" }, { value: "draft", label: "Waiting" }]} />
        <label className="flex items-center gap-2 text-[13px] text-ivory-70">From
          <Input type="date" className="h-11 w-40 py-2" value={since} onChange={(e) => reset(setSince)(e.target.value)} /></label>
        <label className="flex items-center gap-2 text-[13px] text-ivory-70">To
          <Input type="date" className="h-11 w-40 py-2" value={until} onChange={(e) => reset(setUntil)(e.target.value)} /></label>
        {(client || status || since || until) && <Button size="sm" variant="quiet" onClick={() => { setClient(""); setStatus(""); setSince(""); setUntil(""); setSkip(0); }}>Clear</Button>}
      </div>
      {picked && (
        <div className="mb-8 flex flex-wrap items-center gap-3 border-y border-hairline py-4">
          <div className="min-w-0 flex-1">
            <span className="display block text-[19px]">{picked.name}</span>
            <span className="text-[13px] text-ivory-70">{plural(picked.sent, "update")} sent{picked.last_sent_at ? `, the last on ${date(picked.last_sent_at)}` : ""}{picked.waiting ? ` · ${picked.waiting} waiting for your OK` : ""}</span>
          </div>
          <Button size="sm" onClick={() => nav(`/projects/${picked.project_id}?tab=updates`)}>Open client</Button>
          <Button size="sm" variant="quiet" onClick={() => nav(`/inbox/${picked.project_id}`)}>Whole conversation</Button>
        </div>
      )}
      <Loadable q={q} empty={<Empty title="No weekly updates here" line="Your Reporting Analyst drafts one every Friday for each client in delivery. Change the filters to see more." />}>
        {(r) => (
          <>
            {groups(r.items).map(([day, rows]) => (
              <section key={day} className="mb-10">
                <div className="mb-3 flex items-baseline gap-3"><h2 className="display text-[19px]">{day}</h2><span className="text-[13px] text-ivory-35">{plural(rows.length, "update")}</span></div>
                <div className="divide-y divide-hairline border-y border-hairline">{rows.map((u) => <UpdateRow key={u.id} u={u} nav={nav} />)}</div>
              </section>
            ))}
            <div className="flex flex-wrap items-center gap-3 text-[13px] text-ivory-70">
              <span>Showing {r.skip + 1}–{r.skip + r.items.length} of {r.total}</span>
              <span className="flex-1" />
              <Button size="sm" variant="quiet" disabled={!r.skip} onClick={() => { setSkip(Math.max(0, r.skip - PAGE)); window.scrollTo(0, 0); }}>Newer</Button>
              <Button size="sm" variant="quiet" disabled={r.skip + r.items.length >= r.total} onClick={() => { setSkip(r.skip + PAGE); window.scrollTo(0, 0); }}>Older</Button>
            </div>
          </>
        )}
      </Loadable>
    </div>
  );
}

// Sent updates by the day they went; drafts by the day they were written.
function groups(items) {
  const out = [];
  for (const u of items) {
    const day = u.status === "sent" ? dayLabel(u.sent_at) : `${dayLabel(u.created_at)} · not sent yet`;
    const last = out[out.length - 1];
    if (last && last[0] === day) last[1].push(u);
    else out.push([day, [u]]);
  }
  return out;
}

function UpdateRow({ u, nav }) {
  const [open, setOpen] = useState(false);
  const [label, Icon] = CH[u.channel] || CH.email;
  const long = (u.text || "").length > 260;
  return (
    <article className="py-5">
      <div className="flex flex-wrap items-center gap-3">
        <Badge agent="reporting" size={32} />
        <button className="min-w-0 flex-1 text-left" onClick={() => nav(`/projects/${u.project_id}?tab=updates`)}>
          <span className="block text-[15.5px] font-medium hover:text-gold md:truncate">{u.project}</span>
          <span className="flex items-center gap-1.5 text-[13px] text-ivory-70">
            {u.contact || "No contact"} · <Icon size={13} /> {label} · {u.status === "sent" ? dt(u.sent_at) : `drafted ${dt(u.created_at)}`}
          </span>
        </button>
        {u.status === "sent" ? <Said tone="teal">Sent</Said> : u.status === "failed" ? <Said tone="alert">Didn't send</Said> : <Said tone="gold">Waiting for your OK</Said>}
      </div>
      <div className="mt-3 pl-11">
        <p className={cx("max-w-[72ch] whitespace-pre-wrap text-[15px] leading-relaxed", !open && long && "line-clamp-3")}>{u.text}</p>
        {long && <button className="mt-1 text-[13px] font-bold text-gold" onClick={() => setOpen(!open)}>{open ? "Show less" : "Show the whole update"}</button>}
        {!!u.measures?.length && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {u.measures.map((m) => <Chip key={m.name}>{m.name}: {m.latest}{m.target ? ` (target ${m.target})` : ""}</Chip>)}
          </div>
        )}
      </div>
      <div className="ml-11 mt-4 border-l border-hairline pl-4">
        <div className="mb-2 flex items-center gap-2">
          <span className="text-[13px] font-medium text-ivory-70">After this update</span>
          {u.replies > 0 && <Chip tone="teal">{plural(u.replies, "reply", "replies")}</Chip>}
        </div>
        {u.status !== "sent" ? (
          <p className="text-[13px] text-ivory-35">Not sent yet. Approve it in Approvals and it goes to {u.contact_first || "the client"}.</p>
        ) : u.conversation?.length ? (
          <ol className="space-y-2">
            {u.conversation.map((m) => (
              <li key={m.id} className={cx("rounded-input border-l-2 py-1 pl-3", m.direction === "in" ? "border-teal" : "border-gold-deep")}>
                <div className="text-[12px] text-ivory-70">
                  <b className={m.direction === "in" ? "text-teal" : "text-ivory"}>{m.direction === "in" ? (u.contact_first || u.contact || "Client") : who(m.actor) || "You"}</b>
                  {" · "}{(CH[m.channel] || [m.channel])[0]} · {dt(m.at)}
                </div>
                {m.subject && <div className="text-[13px] font-bold">{m.subject}</div>}
                <p className="text-[13px] text-ivory-70">{m.preview}</p>
              </li>
            ))}
            {u.more_messages > 0 && <li className="text-[12px] text-ivory-35">and {plural(u.more_messages, "more message")}</li>}
          </ol>
        ) : (
          <p className="text-[13px] text-ivory-35">No reply from {u.contact_first || "the client"} after this one.</p>
        )}
        <button className="mt-2 flex h-9 items-center gap-1 text-[13px] font-bold text-gold" onClick={() => nav(`/inbox/${u.project_id}`)}>
          Open the conversation <ArrowRight size={14} />
        </button>
      </div>
    </article>
  );
}

function Said({ tone, children }) {
  return <span className={cx("flex items-center gap-2 text-[13.5px]", tone === "teal" ? "text-teal" : tone === "alert" ? "text-alert" : "text-gold")}><Dot tone={tone} />{children}</span>;
}
