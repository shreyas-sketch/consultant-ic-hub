// Outcome 2: decision-makers in your niche see your thinking every week.
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { keepPreviousData } from "@tanstack/react-query";
import { Copy, ExternalLink } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Card, Chip, Empty, Field, Input, Kicker, Loadable, PageHeader, Sheet, Tabs, Textarea, toast } from "@/app/ui";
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
  async function draftNow() {
    setBusy(true);
    try { setRunId((await act("content.studio_start")).run_id); } catch (e) { toast(e.message, "error"); setBusy(false); }
  }
  return (
    <div>
      <PageHeader kicker="Authority · Outcome 2" title="Your thinking," accent="every week"
        sub="Each week your Content Strategist looks at what's working in your niche, then writes three posts in your voice, each with a picture. You approve them; then they're posted, or ready for you to copy and post." />
      <Loadable q={q}>
        {(d) => (
          <div className="space-y-4">
            <Card className="flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1 basis-full md:basis-0">
                <Kicker>LinkedIn</Kicker>
                <p className="mt-1 text-[14px] text-ivory-70">{d.linkedin.direct ? "Connected: approved pieces are posted for you." :
                  d.linkedin.connected ? "Connected, but direct posting is off right now: approved pieces are ready for you to copy and post." :
                    d.posted_30d > 0 ? "You post from your own LinkedIn; what you post is recorded here with its date and link." :
                    "Not connected: approved pieces are ready for you to copy and post, with a reminder on the day."}</p>
              </div>
              <span className="tnum text-[14px]"><b className="text-gold">{d.posted_30d}</b> posted in 30 days</span>
              {!d.linkedin.connected && <Button size="sm" variant={d.posted_30d > 0 ? "quiet" : undefined} onClick={() => nav("/settings/connections")}>Connect LinkedIn</Button>}
              <Button size="sm" variant="ai" busy={busy} onClick={draftNow}>Research and write this week's posts</Button>
            </Card>
            {runId && <ResearchRun id={runId} onDone={() => { setBusy(false); q.refetch(); }} />}
            <div>
              <Tabs value={tab} onChange={setTab}
                tabs={TABS.filter(([v]) => v !== "skipped" || d.counts?.skipped || tab === "skipped")
                  .map(([value, l]) => ({ value, label: l, count: value === "all" ? null : d.counts?.[value] }))} />
              {NOTE[tab] && d.items.length > 0 && (
                <div className="-mt-1 mb-3 flex flex-wrap items-center gap-2">
                  <p className="flex-1 text-[14px] text-ivory-70">{NOTE[tab]}</p>
                  {tab === "needs_ok" && <Button size="sm" variant="primary" onClick={() => nav("/approvals")}>Open Approvals</Button>}
                </div>
              )}
            </div>
            {!d.items.length ? (tab === "all" ? <Empty title="No pieces yet" line="Your Content Strategist drafts a piece every Monday morning." />
              : <Empty title={EMPTY[tab][0]} line={EMPTY[tab][1]} />) : (
              <div className={q.isPlaceholderData ? "space-y-2 opacity-60" : "space-y-2"}>
                {d.items.map((c) => (
                  <button key={c.id} onClick={() => setOpen(c)} className="flex w-full items-start gap-3 rounded-card border border-hairline bg-panel p-4 text-left hover:border-gold-deep">
                    <span className="w-24 shrink-0"><span className="block text-[12px] tracking-[0.12em] text-ivory-35">{c.week === d.this_week ? "This week" : c.week_label || `Week ${Number(c.week.slice(6))}`}</span>
                      <span className="block text-[13px] text-ivory-70">{c.status === "posted" && c.posted_at ? `Posted ${date(c.posted_at)}` : date(c.planned_for)}</span></span>
                    {c.image_upload_id && <img src={`/api/uploads/${c.image_upload_id}`} alt="" loading="lazy" className="h-20 w-20 shrink-0 rounded-input border border-hairline object-cover" />}
                    <span className="min-w-0 flex-1">
                      <span className="mb-1 block md:hidden"><Chip tone={label(c)[1]}>{label(c)[0]}</Chip></span>
                      <b className="block">{c.title}</b><span className="line-clamp-2 text-[14px] text-ivory-70">{c.body}</span>
                      {c.status === "posted" && c.post_url && (
                        // The proof it went out: the post itself, on LinkedIn.
                        <span role="link" tabIndex={0} className="mt-1 inline-flex items-center gap-1 text-[13px] font-bold text-gold hover:underline"
                          onClick={(e) => { e.stopPropagation(); window.open(c.post_url, "_blank", "noopener"); }}
                          onKeyDown={(e) => { if (e.key === "Enter") { e.stopPropagation(); window.open(c.post_url, "_blank", "noopener"); } }}>
                          See it on LinkedIn<ExternalLink size={13} aria-hidden /></span>
                      )}</span>
                    <span className="hidden shrink-0 md:block"><Chip tone={label(c)[1]}>{label(c)[0]}</Chip></span>
                  </button>
                ))}
                {tab === "all" && d.earlier > 0 && (
                  <div className="pt-2 text-center"><Button size="sm" onClick={() => setWeeks((w) => w + 12)}>Show earlier weeks ({d.earlier} more)</Button></div>
                )}
                {tab !== "all" && d.more > 0 && (
                  <div className="pt-2 text-center"><Button size="sm" onClick={() => setLimit((n) => n + 50)}>Show more ({d.more} more)</Button></div>
                )}
              </div>
            )}
          </div>
        )}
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
