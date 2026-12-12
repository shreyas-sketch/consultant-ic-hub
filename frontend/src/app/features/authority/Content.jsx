// Outcome 2: decision-makers in your niche see your thinking every week.
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { keepPreviousData } from "@tanstack/react-query";
import { Copy, ExternalLink } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Empty, Field, Input, Loadable, Sheet, Tabs, Textarea, cx, toast } from "@/app/ui";
import { Badge, Dot, Lamp, Numerals, PageHead, Section } from "@/app/ui/lamp";
import ResearchRun from "@/app/features/research/ResearchRun";

const LABEL = { draft: ["Waiting for your OK", "teal"], ready_to_post: ["Ready to post", "gold"], posted: ["Posted", "gold"], skipped: ["Skipped", "muted"],
  posting: ["Posting", "teal"], approved: ["Approved", "gold"] };
// A draft asks for your OK when its approval is waiting in Approvals, or its week has come (the server says which, as needs_ok).
// A draft for a later week with nothing waiting is just a draft.
const label = (c) => (c.status === "draft" && !c.needs_ok ? ["Draft", "muted"] : LABEL[c.status] || [c.status, "muted"]);

// The tabs: every piece is in exactly one of them (All is the calendar, week by week).
const TABS = [
  ["all", "All"],
  ["needs_ok", "Needs your OK"],
  ["drafts", "Drafts"],
  ["ready", "Ready to post"],
  ["posted", "Posted"],
  ["skipped", "Skipped"],
];
const EMPTY = {
  needs_ok: ["Nothing needs your OK", "When your Content Strategist drafts a piece, it waits here and in Approvals until you approve it."],
  drafts: ["No drafts for later weeks", "Pieces drafted ahead of their week show here until their week comes."],
  ready: ["Nothing ready to post", "An approved piece waits here for you to copy and post, then mark it posted."],
  posted: ["Nothing posted yet", "Every piece that goes out is recorded here, with its date and a link to the post."],
  skipped: ["Nothing skipped", "Weeks you skip show here."],
};
const NOTE = {
  needs_ok: "Open one to read it, edit it or approve it. Each also waits in Approvals.",
  drafts: "Drafted ahead of their week. Each asks for your OK when its week comes.",
  ready: "Approved. Copy each, post it on LinkedIn, then mark it posted with its link.",
  posted: "Everything that went out, newest first.",
};

const TONE = { teal: "teal", gold: "gold", muted: "muted" };
const Status = ({ c }) => { const [t, tone] = label(c); return <span className={cx("flex items-center gap-2 whitespace-nowrap", tone === "teal" ? "text-teal" : tone === "gold" ? "text-gold" : "text-ivory-70")}><Dot tone={TONE[tone]} />{t}</span>; };
const PostLink = ({ c }) => c.status === "posted" && c.post_url ? (
  // The proof it went out: the post itself, on LinkedIn.
  <span role="link" tabIndex={0} className="mt-1 inline-flex items-center gap-1 text-[13px] text-gold hover:underline"
    onClick={(e) => { e.stopPropagation(); window.open(c.post_url, "_blank", "noopener"); }}
    onKeyDown={(e) => { if (e.key === "Enter") { e.stopPropagation(); window.open(c.post_url, "_blank", "noopener"); } }}>
    See it on LinkedIn<ExternalLink size={13} aria-hidden /></span>) : null;

export default function Content() {
  const [weeks, setWeeks] = useState(12);
  const [limit, setLimit] = useState(50);
  const [sp, setSp] = useSearchParams();
  const tab = TABS.some(([v]) => v === sp.get("tab")) ? sp.get("tab") : "all";
  const setTab = (v) => { setLimit(50); setSp(v === "all" ? {} : { tab: v }, { replace: true }); };
  // The page stays put while another tab loads (the list dims), so the tabs never jump.
  const q = useAct("content.list", tab === "all" ? { weeks } : { tab, limit }, { placeholderData: keepPreviousData });
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(false);
  const [runId, setRunId] = useState(null);
  const nav = useNavigate();
  const d0 = q.data;
  async function draftNow() {
    setBusy(true);
    try { setRunId((await act("content.studio_start")).run_id); } catch (e) { toast(e.message, "error"); setBusy(false); }
  }
  return (
    <div className="rise">
      <PageHead title="Your thinking, every week"
        line="Each week your Content Strategist reads what's working in your niche, then writes three posts in your voice, each with a picture. You approve them; then they're posted, or ready for you to copy."
        action={<>
          {d0 && !d0.linkedin.connected && <Button variant="secondary" onClick={() => nav("/settings/connections")}>Connect LinkedIn</Button>}
          <Button variant="ai" busy={busy} onClick={draftNow}>Research and write this week's posts</Button>
        </>} />
      <Loadable q={q}>
        {(d) => {
          const thisWeek = tab === "all" ? d.items.filter((c) => c.week === d.this_week) : [];
          const rest = tab === "all" ? d.items.filter((c) => c.week !== d.this_week) : d.items;
          return (
            <div>
              <Numerals className="mb-8" items={[
                { value: d.counts?.needs_ok || 0, label: "Waiting for your OK", tone: d.counts?.needs_ok ? "text-gold" : "text-ivory", onClick: () => setTab("needs_ok") },
                { value: d.counts?.ready || 0, label: "Ready to post", onClick: () => setTab("ready") },
                { value: d.posted_30d, label: "Posted in 30 days", tone: d.posted_30d ? "text-teal" : "text-ivory", onClick: () => setTab("posted") },
              ]} />
              <p className="-mt-4 mb-8 max-w-[70ch] text-[14px] text-ivory-70">LinkedIn: {d.linkedin.direct ? "connected. Approved pieces are posted for you." :
                d.linkedin.connected ? "connected, but direct posting is off right now. Approved pieces are ready for you to copy and post." :
                  d.posted_30d > 0 ? "you post from your own LinkedIn; what you post is recorded here with its date and link." :
                    "not connected. Approved pieces are ready for you to copy and post, with a reminder on the day."}</p>
              {runId && <div className="mb-8"><ResearchRun id={runId} onDone={() => { setBusy(false); q.refetch(); }} /></div>}
              <Tabs value={tab} onChange={setTab}
                tabs={TABS.filter(([v]) => v !== "skipped" || d.counts?.skipped || tab === "skipped")
                  .map(([value, l]) => ({ value, label: l, count: value === "all" ? null : d.counts?.[value] }))} />
              {NOTE[tab] && d.items.length > 0 && (
                <div className="mb-4 flex flex-wrap items-center gap-2">
                  <p className="flex-1 text-[14px] text-ivory-70">{NOTE[tab]}</p>
                  {tab === "needs_ok" && <Button size="sm" variant="secondary" onClick={() => nav("/approvals")}>Open Needs your OK</Button>}
                </div>
              )}
              {!d.items.length ? (tab === "all" ? <Empty title="No pieces yet" line="Your Content Strategist drafts this week's posts every Monday morning, or now with the button above." />
                : <Empty title={EMPTY[tab][0]} line={EMPTY[tab][1]} />) : (
                <div className={cx("mt-6 transition-opacity", q.isPlaceholderData && "opacity-60")}>
                  {thisWeek.length > 0 && (
                    <Lamp className="mb-12">
                      <div className="flex items-baseline justify-between gap-3 border-b border-hairline px-5 py-4">
                        <h2 className="display text-[21px]">This week</h2>
                        <span className="flex items-center gap-2 text-[13.5px] text-ivory-70"><Badge agent="content_strategist" size={22} />Content Strategist</span>
                      </div>
                      <div className={cx("grid divide-y divide-hairline md:divide-x md:divide-y-0", thisWeek.length === 2 ? "md:grid-cols-2" : thisWeek.length > 2 && "md:grid-cols-3")}>
                        {thisWeek.map((c) => {
                          const solo = thisWeek.length === 1;
                          return (
                          <button key={c.id} onClick={() => setOpen(c)} className={cx("flex gap-5 p-5 text-left transition-colors hover:bg-panel-hover/60", solo ? "flex-col sm:flex-row" : "flex-col")}>
                            {c.image_upload_id && <img src={`/api/uploads/${c.image_upload_id}`} alt="" loading="lazy" className={cx("aspect-square rounded-[12px] border border-hairline object-cover", solo ? "w-full sm:w-52" : "w-full")} />}
                            <span className="flex min-w-0 flex-1 flex-col">
                            <span className={cx("display leading-snug", solo ? "text-[22px]" : "line-clamp-3 text-[18px]")}>{c.title}</span>
                            <span className={cx("mt-2 text-[14.5px] leading-relaxed text-ivory-70", solo ? "line-clamp-5 max-w-[68ch]" : "line-clamp-3")}>{c.body}</span>
                            <span className="mt-auto flex items-center justify-between gap-2 pt-4 text-[13px]">
                              <span className="text-ivory-35">{date(c.planned_for)}</span><Status c={c} />
                            </span>
                            </span>
                          </button>
                          );
                        })}
                      </div>
                    </Lamp>
                  )}
                  {rest.length > 0 && (
                    <Section title={tab === "all" ? "Earlier and later weeks" : null}>
                      <ul className="divide-y divide-hairline border-y border-hairline">
                        {rest.map((c) => (
                          <li key={c.id}>
                            <button onClick={() => setOpen(c)} className="flex w-full items-start gap-4 px-2 py-4 text-left transition-colors hover:bg-panel-hover/50">
                              <span className="w-24 shrink-0 pt-0.5">
                                <span className="block text-[13px] text-ivory-70">{c.week === d.this_week ? "This week" : c.week_label || `Week ${Number(c.week.slice(6))}`}</span>
                                <span className="block text-[12.5px] text-ivory-35">{c.status === "posted" && c.posted_at ? date(c.posted_at) : date(c.planned_for)}</span>
                              </span>
                              {c.image_upload_id && <img src={`/api/uploads/${c.image_upload_id}`} alt="" loading="lazy" className="h-14 w-14 shrink-0 rounded-[10px] border border-hairline object-cover" />}
                              <span className="min-w-0 flex-1">
                                <span className="block text-[15.5px] font-medium text-ivory">{c.title}</span>
                                <span className="mt-0.5 line-clamp-1 text-[13.5px] text-ivory-70">{c.body}</span>
                                <span className="md:hidden"><Status c={c} /></span>
                                <PostLink c={c} />
                              </span>
                              <span className="hidden shrink-0 pt-0.5 text-[13.5px] md:block"><Status c={c} /></span>
                            </button>
                          </li>
                        ))}
                      </ul>
                    </Section>
                  )}
                  {tab === "all" && d.earlier > 0 && (
                    <div className="text-center"><Button size="sm" variant="secondary" onClick={() => setWeeks((w) => w + 12)}>Show earlier weeks ({d.earlier} more)</Button></div>
                  )}
                  {tab !== "all" && d.more > 0 && (
                    <div className="text-center"><Button size="sm" variant="secondary" onClick={() => setLimit((n) => n + 50)}>Show more ({d.more} more)</Button></div>
                  )}
                </div>
              )}
            </div>
          );
        }}
      </Loadable>
      <PieceSheet key={open?.id || "none"} c={open} direct={!!q.data?.linkedin?.direct} onClose={() => { setOpen(null); q.refetch(); }} />
    </div>
  );
}

function PieceSheet({ c, direct, onClose }) {
  const refresh = useRefresh();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [url, setUrl] = useState("");
  const [edit, setEdit] = useState(false);
  const [approving, setApproving] = useState(false);
  if (!c) return null;
  async function run(name, extra) {
    try { await act(name, { id: c.id, ...extra }); toast("Saved"); onClose(); } catch (e) { toast(e.message, "error"); }
  }
  // Approving here is the same as approving it in Needs your OK: its waiting item is used when there is one, so it is
  // never done twice. A post with nothing waiting (an older draft) is published directly.
  async function approve() {
    setApproving(true);
    try {
      const r = c.approval_id ? await act("approvals.approve", { id: c.approval_id }) : await act("content.publish", { id: c.id });
      toast(direct ? (r?.delivered === false ? "LinkedIn didn't take it. It's ready to copy and post." : "Approved and posted.")
        : "Approved. It's ready to copy and post on the day.");
      refresh("approvals", "content"); onClose();
    } catch (e) { toast(e.message, "error"); setApproving(false); }
  }
  return (
    <Sheet open={!!c} onClose={onClose} title={c.title} wide>
      {edit ? (
        <div className="space-y-2"><Input value={title} onChange={(e) => setTitle(e.target.value)} /><Textarea rows={12} value={body} onChange={(e) => setBody(e.target.value)} />
          <Button size="sm" variant="primary" onClick={() => run("content.update", { title, body })}>Save</Button></div>
      ) : (
        <div className="space-y-3">
          {c.image_upload_id && <img src={`/api/uploads/${c.image_upload_id}`} alt="The picture for this post" className="w-full max-w-md rounded-card border border-hairline" />}
          <div className="whitespace-pre-wrap rounded-input border border-hairline bg-bg/60 p-3 text-[15px] leading-relaxed">{c.body}</div>
        </div>
      )}
      <p className="mt-2 text-[13px] text-ivory-35">Drawn from: {(c.sources || []).join(", ")}. Planned for {date(c.planned_for)}.</p>
      {c.status === "posted" && <p className="mt-2 text-[14px]">Posted {date(c.posted_at)} ({c.posted_how}).{c.post_url && <> <a className="font-bold text-gold" href={c.post_url} target="_blank" rel="noreferrer">Open the post</a></>}</p>}
      {c.error && <p className="mt-2 text-[14px] text-gold">{c.error}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {c.status === "draft" && !edit && <Button size="sm" onClick={() => { setTitle(c.title); setBody(c.body); setEdit(true); }}>Edit</Button>}
        {c.status === "draft" && !edit && <Button size="sm" variant="primary" busy={approving} onClick={approve}>{direct ? "Approve and post" : "Approve"}</Button>}
        {["ready_to_post", "draft"].includes(c.status) && <Button size="sm" icon={Copy} onClick={() => { navigator.clipboard?.writeText(c.hook ? c.body : `${c.title}\n\n${c.body}`); toast("Copied. Paste it into LinkedIn."); }}>Copy</Button>}
        {c.status !== "posted" && c.status !== "skipped" && <Button size="sm" variant="quiet" onClick={() => run("content.update", { skip: true })}>Skip this week</Button>}
      </div>
      {c.status === "posted" && !c.post_url && (
        <Field className="mt-4" label="Add the link to the post, so it shows where it went out.">
          <div className="flex gap-2"><Input placeholder="https://www.linkedin.com/…" value={url} onChange={(e) => setUrl(e.target.value)} />
            <Button size="sm" variant="primary" onClick={() => run("content.mark_posted", { url })}>Save the link</Button></div>
        </Field>
      )}
      {c.status === "ready_to_post" && (
        <Field className="mt-4" label="Posted it? Paste the link (optional) and mark it posted.">
          <div className="flex gap-2"><Input placeholder="https://www.linkedin.com/…" value={url} onChange={(e) => setUrl(e.target.value)} />
            <Button size="sm" variant="primary" onClick={() => run("content.mark_posted", { url })}>Mark as posted</Button></div>
        </Field>
      )}
    </Sheet>
  );
}
