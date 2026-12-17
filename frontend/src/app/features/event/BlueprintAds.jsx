// The LinkedIn Ads view of a Blueprint: how the ads run (stages, audiences), the month-by-month budget, the set-up steps and the
// six ads drawn as feed posts. Every word and figure is the Blueprint's own (backend/app/domain/event/blueprint_ads.py checks them).
import { useMemo, useState } from "react";
import { ArrowRight, CalendarDays, CheckCircle2, FileText, Globe, MessageSquare, MousePointerClick, Play, Repeat2, Send, ShieldAlert, Target, ThumbsUp, Users, Wallet } from "lucide-react";
import { cx } from "@/app/ui";

const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
const short = (n) => (n >= 100000 ? `₹${(n / 100000).toFixed(n % 100000 ? 1 : 0)}L` : n >= 1000 ? `₹${Math.round(n / 1000)}k` : `₹${n}`);

export default function BlueprintAds({ v, name }) {
  const b = v.budget || {};
  const months = useMemo(() => {
    const out = [];
    for (const r of b.rows || []) for (let m = r.from; m <= r.to; m += 1) out.push({ m, amount: r.amount, row: r });
    return out.sort((x, y) => x.m - y.m);
  }, [b.rows]);
  const stageOf = (n) => (v.stages || []).findIndex((s) => new RegExp(`\\b${n}\\b`).test(s.ads.replace(/\(.*?\)/g, "")));
  return (
    <div className="space-y-10 p-5 md:p-7">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Tile Icon={Wallet} label={months.length ? `${months.length}-month ad budget` : "Ad budget"} value={b.total || "—"} note={b.total ? "before GST" : ""} />
        <Tile Icon={MousePointerClick} label="Ads written" value={String(v.ads?.length || 0)} note="from their own material" />
        <Tile Icon={Target} label="Audiences" value={String(v.audiences?.length || 0)} note="set in Campaign Manager" />
        <Tile Icon={Repeat2} label="Stages" value={String(v.stages?.length || 0)} note="known, capture, invite" />
      </div>

      {(v.stages?.length > 0 || v.rules?.length > 0) && (
        <Section id="ads-how" kicker="How the ads run" title="From stranger to a booked conversation" lead={v.intro}>
          {v.stages?.length > 0 && (
            <ol className="grid gap-3 lg:grid-flow-col lg:auto-cols-fr">
              {v.stages.map((s, i) => (
                <li key={s.name} className="relative rounded-[14px] border border-hairline bg-panel-raised p-4">
                  <span className="text-[12px] font-semibold uppercase tracking-wide text-gold">Stage {i + 1}</span>
                  <b className="mt-0.5 block text-[17px]">{s.name.replace(/^\d+\s*·\s*/, "")}</b>
                  <dl className="mt-3 space-y-2 text-[13.5px]">
                    <div><dt className="text-ivory-35">Ads</dt><dd>{s.ads}</dd></div>
                    <div><dt className="text-ivory-35">Audiences</dt><dd className="flex flex-wrap gap-1">{s.audiences.split(/,\s*|\s+/).filter((x) => /^[A-Z]$/.test(x)).map((x) => <span key={x} className="grid h-6 w-6 place-items-center rounded-full border border-teal/50 text-[12px] font-semibold text-teal">{x}</span>)}{!/^[A-Z](,\s*[A-Z])*(\s+only)?$/.test(s.audiences.trim()) && <span className="text-ivory-70">{s.audiences}</span>}</dd></div>
                    <div><dt className="text-ivory-35">Success looks like</dt><dd className="font-medium">{s.success}</dd></div>
                  </dl>
                  {i < v.stages.length - 1 && <ArrowRight size={18} className="absolute -right-[14px] top-1/2 z-10 hidden -translate-y-1/2 rounded-full bg-panel text-gold lg:block" aria-hidden />}
                </li>))}
            </ol>)}
          {v.rules?.length > 0 && (
            <div className="mt-4 grid gap-3 md:grid-cols-3">
              {v.rules.map((r, i) => (
                <div key={r.title} className="rounded-[14px] border border-hairline p-4">
                  <span className="text-[12px] font-semibold uppercase tracking-wide text-ivory-35">Rule {i + 1}</span>
                  <b className="mt-0.5 block text-[15px]">{r.title}</b>
                  <p className="mt-1 text-[13.5px] text-ivory-70">{r.text}</p>
                </div>))}
            </div>)}
        </Section>)}

      {v.audiences?.length > 0 && (
        <Section id="ads-audiences" kicker="Who sees them" title="The audiences">
          <div className="grid gap-3 md:grid-cols-2">
            {v.audiences.map((a) => (
              <div key={a.key + a.name} className="flex gap-3 rounded-[14px] border border-hairline bg-panel-raised p-4">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-teal/50 text-[15px] font-semibold text-teal">{a.key || <Users size={15} />}</span>
                <div className="min-w-0">
                  <b className="block text-[15px]">{a.name}</b>
                  <p className="mt-1 text-[13.5px] text-ivory-70">{a.targeting}</p>
                  {a.used_for && <span className="mt-2 inline-block rounded-full border border-hairline px-2 py-0.5 text-[12px] text-ivory-70">Used for {a.used_for}</span>}
                </div>
              </div>))}
          </div>
          {v.exclusions && <p className="mt-3 flex gap-2 text-[13.5px] text-ivory-70"><ShieldAlert size={15} className="mt-0.5 shrink-0 text-gold" aria-hidden />{v.exclusions}</p>}
        </Section>)}

      {(months.length > 0 || b.summary) && (
        <Section id="ads-budget" kicker="What it costs" title={b.total ? `${b.total} over ${months.length || 18} months` : "The ad budget"} lead={b.summary}>
          {months.length > 0 && <Budget months={months} rows={b.rows} />}
          {b.total_line && <p className="mt-4 rounded-[12px] border border-gold/30 bg-gold/[0.06] px-4 py-3 text-[14.5px]"><b className="text-gold">{b.total}</b> · {b.total_line}</p>}
          {b.stop_rule && <p className="mt-3 flex gap-2 rounded-[12px] border border-hairline px-4 py-3 text-[13.5px] text-ivory-70"><ShieldAlert size={15} className="mt-0.5 shrink-0 text-alert" aria-hidden /><span><b className="text-ivory">Stop rule.</b> {b.stop_rule.replace(/^Stop rule:\s*/i, "")}</span></p>}
          {b.how_estimated && <details className="mt-3 text-[13px] text-ivory-70"><summary className="cursor-pointer text-ivory-35 hover:text-ivory">How the budget was estimated</summary><p className="mt-2">{b.how_estimated.replace(/^How we estimated it:\s*/i, "")}</p></details>}
        </Section>)}

      {v.setup?.length > 0 && (
        <Section id="ads-setup" kicker="Step by step" title="Setting up the first campaign">
          <div className="grid gap-3 lg:grid-cols-3">
            {v.setup.map((g) => (
              <div key={g.title} className="rounded-[14px] border border-hairline bg-panel-raised p-4">
                <b className="flex items-center gap-2 text-[15px]"><CalendarDays size={15} className="text-gold" aria-hidden />{g.title}</b>
                <ol className="mt-3 space-y-2.5">
                  {g.steps.map((s, i) => (
                    <li key={i} className="flex gap-2.5 text-[13.5px]">
                      <span className="mt-[1px] grid h-5 w-5 shrink-0 place-items-center rounded-full bg-gold/15 text-[11.5px] font-semibold text-gold">{i + 1}</span>
                      <span className="min-w-0 text-ivory-70 [overflow-wrap:anywhere]">{s}</span>
                    </li>))}
                </ol>
              </div>))}
          </div>
        </Section>)}

      {v.ads?.length > 0 && (
        <Section id="ads-ads" kicker="The ads" title={`${v.ads.length} ads, as they will appear in the feed`}>
          <div className="grid gap-5 md:grid-cols-2 2xl:grid-cols-3">
            {v.ads.map((a) => <Ad key={a.n} a={a} fallbackName={name} stage={stageOf(a.n)} stages={v.stages || []} />)}
          </div>
        </Section>)}
    </div>
  );
}

function Tile({ Icon, label, value, note }) {
  return (
    <div className="rounded-[14px] border border-hairline bg-panel-raised p-4">
      <span className="flex items-center gap-1.5 text-[12.5px] text-ivory-70"><Icon size={14} className="text-gold" aria-hidden />{label}</span>
      <b className="tnum mt-1 block text-[24px] leading-tight">{value}</b>
      {note && <span className="text-[12px] text-ivory-35">{note}</span>}
    </div>
  );
}

function Section({ id, kicker, title, lead, children }) {
  return (
    <section id={id} className="scroll-mt-4">
      <p className="text-[12.5px] font-semibold uppercase tracking-wide text-gold">{kicker}</p>
      <h2 className="display mt-0.5 text-[24px] leading-tight">{title}</h2>
      {lead && <p className="mt-1.5 max-w-[85ch] text-[14.5px] text-ivory-70">{lead}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

/** One bar per month, grouped by the Blueprint's phases; hover (or tap) a month for what runs then. */
function Budget({ months, rows }) {
  const [at, setAt] = useState(null);
  const max = Math.max(...months.map((x) => x.amount), 1);
  const H = 180;
  const cur = at === null ? null : months.find((x) => x.m === at);
  return (
    <div className="rounded-[14px] border border-hairline bg-panel-raised p-4">
      <div className="relative">
        <div className="flex h-[200px] items-end gap-[2px] border-b border-hairline pt-5" role="img" aria-label="Ad spend by month">
          {months.map((x) => {
            const h = x.amount ? Math.max(6, (x.amount / max) * H) : 2;
            const on = at === x.m;
            return (
              <button key={x.m} onMouseEnter={() => setAt(x.m)} onFocus={() => setAt(x.m)} onMouseLeave={() => setAt(null)} onClick={() => setAt(on ? null : x.m)}
                className="group relative flex h-full flex-1 items-end justify-center" aria-label={`Month ${x.m}: ${inr(x.amount)}`}>
                <span className={cx("w-full max-w-[34px] rounded-t-[4px] transition-colors", x.amount ? (on ? "bg-gold-light" : "bg-gold") : "bg-ivory-35")} style={{ height: h }} />
              </button>);
          })}
        </div>
        <div className="mt-1 flex gap-[2px]">{months.map((x) => <span key={x.m} className={cx("tnum flex-1 text-center text-[11px]", at === x.m ? "text-ivory" : "text-ivory-35")}>M{x.m}</span>)}</div>
        <div className="mt-2 flex gap-[2px]">
          {rows.map((r) => (
            <span key={r.months} style={{ flex: r.to - r.from + 1 }} className="border-t-2 border-gold/40 pt-1 text-center text-[11.5px] text-ivory-70">
              <span className="tnum">{r.amount ? `${short(r.amount)}/mo` : "₹0"}</span></span>))}
        </div>
        {cur && (
          <div className="pointer-events-none absolute left-1/2 top-0 z-10 w-[min(360px,90%)] -translate-x-1/2 rounded-[12px] border border-hairline bg-panel p-3 text-[13px] shadow-lg">
            <b className="tnum block">Month {cur.m} · {inr(cur.amount)}</b>
            <span className="mt-1 block text-ivory-70">{cur.row.campaigns}</span>
          </div>)}
      </div>
      <div className="mt-5 overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-[13px]">
          <thead className="text-ivory-35"><tr><th className="py-2 pr-3 font-medium">Months</th><th className="py-2 pr-3 font-medium">Per month</th><th className="py-2 pr-3 font-medium">Campaigns running</th><th className="py-2 pr-3 font-medium">Expected per month</th><th className="py-2 font-medium">Gate to move on</th></tr></thead>
          <tbody className="divide-y divide-hairline border-t border-hairline">
            {rows.map((r) => (
              <tr key={r.months} className="align-top">
                <td className="tnum py-2.5 pr-3 font-medium">{r.months}</td>
                <td className="tnum py-2.5 pr-3 font-semibold text-gold">{r.per_month}</td>
                <td className="py-2.5 pr-3 text-ivory-70">{r.campaigns}</td>
                <td className="py-2.5 pr-3 text-ivory-70">{r.expected}</td>
                <td className="py-2.5 text-ivory-70">{r.gate}</td>
              </tr>))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** One ad drawn as a feed post. */
function Ad({ a, fallbackName, stage, stages }) {
  const [more, setMore] = useState(false);
  const who = a.name || fallbackName || "";
  const initials = who.split(/\s+/).filter((w) => /^[A-Za-z]/.test(w) && !/^(CA|Dr|Mr|Ms|Mrs)\.?$/i.test(w)).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
  const kind = (a.kind || "").toLowerCase();
  const media = /video/.test(kind) ? "video" : /document/.test(kind) ? "doc" : /event/.test(kind) ? "event" : (a.card_title || a.visual) ? "link" : "";
  const long = (a.text || "").length > 220;
  // The words drawn on the image: a small capitals line first (OWNERS ONLY · BY INVITATION) becomes its kicker, and the
  // document's own "Unlock the full document" stays in its footer only.
  const drawn = (a.visual || "").replace(/\s*Unlock the full document\.?\s*$/i, "").trim();
  const split = drawn.match(/^((?:[A-Z0-9&'’,-]+\s*(?:·\s*)?)+?)\s+([A-Z][a-z].*)$/);
  const kicker = split && /[A-Z]{3}/.test(split[1]) && split[1] === split[1].toUpperCase() ? split[1].trim() : "";
  const full = kicker ? split[2] : drawn;
  const when = full.match(/^(.*?\S)\s+(\d+\s*(?:minutes|mins?|hours?|hrs?)\b.*)$/i);      // "… what to get right 60 minutes · Online"
  const title = when ? when[1] : full;
  return (
    <article className="flex flex-col">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-[12.5px]">
        <span className="rounded-full bg-gold/15 px-2 py-0.5 font-semibold text-gold">Ad {a.n}</span>
        <span className="text-ivory-70">{a.kind}{a.label ? ` · ${a.label}` : ""}</span>
        {stage >= 0 && <span className="ml-auto rounded-full border border-hairline px-2 py-0.5 text-ivory-70">Stage {stage + 1} · {stages[stage].name.replace(/^\d+\s*·\s*/, "")}</span>}
      </div>
      <div className="overflow-hidden rounded-[12px] border border-black/10 bg-white text-[#1d2226] shadow-sm" style={{ fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif" }}>
        <div className="flex gap-2.5 px-3.5 pt-3">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-[#2b4a6f] text-[15px] font-semibold text-white">{initials}</span>
          <div className="min-w-0 text-[13px] leading-tight">
            <b className="block text-[14px] text-black">{who}</b>
            {a.headline && <span className="line-clamp-1 block text-[#666]">{a.headline}</span>}
            <span className="block text-[#666]">Promoted</span>
          </div>
        </div>
        {a.text && (
          <div className="px-3.5 pt-2.5 text-[13.5px] leading-[1.45]">
            <p className={cx("whitespace-pre-line", !more && long && "line-clamp-4")}>{a.text}</p>
            {long && <button onClick={() => setMore(!more)} className="text-[13px] font-semibold text-[#666] hover:underline">{more ? "show less" : "…see more"}</button>}
          </div>)}
        {media === "video" && (
          <div className="relative mt-3 grid aspect-video place-items-center bg-[#1b1f24] px-6 text-center text-white">
            <span className="absolute grid h-14 w-14 place-items-center rounded-full bg-white/90 text-[#1b1f24]"><Play size={24} className="ml-1" aria-hidden /></span>
            {a.visual && <p className="absolute bottom-3 left-4 right-4 text-[13px] italic text-white/85">{a.visual}</p>}
          </div>)}
        {media === "doc" && (
          <div className="mt-3 border-y border-black/10 bg-[#f3f2ef] p-4">
            <div className="mx-auto flex aspect-[3/4] max-w-[200px] flex-col justify-between rounded-[6px] bg-white p-4 shadow">
              <FileText size={18} className="text-[#2b4a6f]" aria-hidden />
              <p className="text-[14px] font-semibold leading-snug text-[#1d2226]">{title || a.card_title}</p>
              <span className="text-[11px] text-[#666]">Unlock the full document</span>
            </div>
          </div>)}
        {media === "event" && (
          <div className="mt-3 bg-gradient-to-br from-[#13213b] to-[#2b4a6f] px-5 py-6 text-white">
            <CalendarDays size={18} className="text-white/80" aria-hidden />
            {kicker && <p className="mt-2 text-[11px] font-semibold tracking-wider text-white/70">{kicker}</p>}
            <p className="mt-1 text-[16px] font-semibold leading-snug">{title || a.card_title}</p>
            {when && <p className="mt-1.5 text-[12.5px] text-white/75">{when[2]}</p>}
          </div>)}
        {media === "link" && drawn && (
          <div className="mt-3 grid aspect-[1.91/1] place-items-center bg-gradient-to-br from-[#f3efe6] to-[#e4dccb] px-6 text-center">
            <p className="text-[18px] font-semibold leading-snug text-[#13213b]">{title}</p>
          </div>)}
        {(a.card_title || a.cta) && media !== "video" && (
          <div className="flex items-center gap-3 border-b border-black/10 bg-[#f3f6f8] px-3.5 py-2.5">
            <span className="min-w-0 flex-1 text-[13.5px] font-semibold leading-snug">{a.card_title}</span>
            {a.cta && <span className="shrink-0 rounded-full border border-[#0a66c2] px-3.5 py-1 text-[13px] font-semibold text-[#0a66c2]">{a.cta}</span>}
          </div>)}
        <div className="flex justify-around border-t border-black/10 px-2 py-1.5 text-[12.5px] font-semibold text-[#666]" aria-hidden>
          <span className="flex items-center gap-1.5 py-1"><ThumbsUp size={15} />Like</span>
          <span className="flex items-center gap-1.5 py-1"><MessageSquare size={15} />Comment</span>
          <span className="flex items-center gap-1.5 py-1"><Repeat2 size={15} />Repost</span>
          <span className="flex items-center gap-1.5 py-1"><Send size={15} />Send</span>
        </div>
      </div>
      {a.why && <p className="mt-2.5 flex gap-2 text-[13px] text-ivory-70"><CheckCircle2 size={14} className="mt-0.5 shrink-0 text-teal" aria-hidden /><span><b className="text-ivory">Why it works.</b> {a.why}</span></p>}
      {media === "link" && /landing/i.test(`${a.kind} ${a.label}`) && <p className="mt-1 flex items-center gap-1.5 text-[12.5px] text-ivory-35"><Globe size={13} aria-hidden />Sends people to the landing page</p>}
    </article>
  );
}
