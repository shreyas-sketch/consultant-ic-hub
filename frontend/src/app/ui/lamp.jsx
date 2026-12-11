// Lamplight building blocks, shared by every screen (the Stitch design system "Night Studio — Lamplight").
// - Badge: an employee's monogram in their engine's colour, wherever their work appears.
// - PageHead: a large title in sentence case, one plain line, at most one action.
// - Ledger / Row: the desk, a list on hairlines instead of a grid of cards.
// - Numerals: big figures in one row with hairline dividers.
// - Margin / MarginBlock: the narrow right column of context.
// - Lamp: the one focal element of a screen, in a warm pool of saffron light.
import { Link } from "react-router";
import { INK_COLOUR as BRAIN_COLOURS, PERSON } from "@/app/features/brain/people";
import { cx } from "@/app/ui";

export const MONOGRAM = { lead: "LM", followup: "FE", proposal: "PS", client_growth: "CG", collections: "AM", content_strategist: "CS", book_pr: "BP",
  case_study: "CW", engagement: "EM", research: "RA", meeting: "PC", reporting: "RP", daily_brief: "CoS" };

export function Badge({ agent, size = 28, pulse = false, className = "" }) {
  const key = String(agent || "").replace(/^agent:/, "");
  const engine = PERSON[key]?.engine || "office";
  const c = BRAIN_COLOURS[engine];
  const label = MONOGRAM[key] || "YO";
  return (
    <span className={cx("mono-badge relative inline-grid shrink-0 place-items-center rounded-[9px] font-display font-semibold leading-none", className)}
      style={{ width: size, height: size, fontSize: Math.round(size * (label.length > 2 ? 0.32 : 0.4)), color: c, background: `${c}2E` }} aria-hidden>
      {label}
      {pulse && <span className="pulse-dot absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-teal ring-2 ring-bg" />}
    </span>
  );
}

export function PageHead({ title, line, action, back, className = "" }) {
  return (
    <header className={cx("mb-9 flex flex-wrap items-end justify-between gap-x-6 gap-y-4", className)}>
      <div className="min-w-0">
        {back && <Link to={back.to} className="mb-3 inline-flex items-center gap-1.5 text-[14px] text-ivory-70 hover:text-ivory">← {back.label}</Link>}
        <h1 className="display text-[38px] leading-[1.06] md:text-[48px]">{title}</h1>
        {line && <p className="mt-2.5 max-w-[66ch] text-[17px] leading-relaxed text-ivory-70">{line}</p>}
      </div>
      {action && <div className="flex max-w-full flex-wrap items-center gap-2">{action}</div>}
    </header>
  );
}

export function Section({ title, right, children, className = "" }) {
  return (
    <section className={cx("mb-10", className)}>
      {(title || right) && (
        <div className="mb-3 flex items-baseline justify-between gap-3">
          {title && <h2 className="display text-[21px] leading-tight">{title}</h2>}
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

export const Ledger = ({ children, className = "" }) => <ul className={cx("divide-y divide-hairline border-y border-hairline", className)}>{children}</ul>;

/** One ledger row: optional lead (badge/icon), a strong first line, a quiet second line, and something on the right. */
export function Row({ lead, title, sub, right, onClick, to, active, className = "" }) {
  const inner = (
    <>
      {lead}
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[15.5px] font-medium text-ivory">{title}</span>
        {sub && <span className="mt-0.5 block truncate text-[13.5px] text-ivory-70">{sub}</span>}
      </span>
      {right && <span className="flex shrink-0 items-center gap-3 text-[13.5px] text-ivory-70">{right}</span>}
    </>
  );
  const cls = cx("relative flex w-full items-center gap-4 px-2 py-4 text-left transition-colors", (onClick || to) && "hover:bg-panel-hover/60",
    active && "bg-panel-raised", className);
  return (
    <li>
      {active && <span className="absolute left-0 top-0 h-full w-[3px] bg-gold" aria-hidden />}
      {to ? <Link to={to} className={cls}>{inner}</Link> : onClick ? <button onClick={onClick} className={cls}>{inner}</button> : <div className={cls}>{inner}</div>}
    </li>
  );
}

/** Big figures in one row, divided by hairlines (never a row of cards). items: [{value, label, tone, onClick}] */
export function Numerals({ items, className = "" }) {
  return (
    <div className={cx("grid border-y border-hairline py-6", className)} style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}>
      {items.map((it, i) => {
        const Tag = it.onClick ? "button" : "div";
        return (
          <Tag key={it.label} onClick={it.onClick} className={cx("min-w-0 px-5 text-left first:pl-0", i > 0 && "border-l border-hairline", it.onClick && "hover:opacity-80")}>
            <div className={cx("numeral truncate text-[clamp(28px,3vw,42px)]", it.tone || "text-ivory")}>{it.value}</div>
            <div className="mt-2 truncate text-[13.5px] text-ivory-70">{it.label}</div>
          </Tag>
        );
      })}
    </div>
  );
}

/** The desk and the margin: a wide column and a narrow column of context. */
export const Desk = ({ children, margin, className = "" }) => (
  <div className={cx("grid gap-x-10 gap-y-8 xl:grid-cols-[minmax(0,1fr)_320px]", className)}>
    <div className="min-w-0">{children}</div>
    {margin && <aside className="min-w-0 space-y-8 xl:border-l xl:border-hairline xl:pl-8">{margin}</aside>}
  </div>
);

export function MarginBlock({ title, children, right }) {
  return (
    <section>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="display text-[19px] leading-tight">{title}</h2>
        {right}
      </div>
      {children}
    </section>
  );
}

/** The one focal element of a screen, in lamplight. */
export const Lamp = ({ children, className = "" }) => <div className={cx("lamp", className)}><div className="lamp-card">{children}</div></div>;

export function Dot({ tone = "gold", pulse }) {
  return <span className={cx("inline-block h-2 w-2 shrink-0 rounded-full", tone === "teal" ? "bg-teal" : tone === "alert" ? "bg-alert" : tone === "muted" ? "bg-ivory-35" : "bg-gold", pulse && "pulse-dot")} aria-hidden />;
}
