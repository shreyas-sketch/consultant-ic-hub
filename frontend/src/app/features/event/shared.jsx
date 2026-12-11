// Shared pieces of My Event Work: what each state is called and looks like, and the scaled page preview.
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { AlertCircle, Check, ChevronLeft, ChevronRight, Lock, PenLine, Sparkles } from "lucide-react";
import { cx } from "@/app/ui";

export const EASE = [0.2, 0.8, 0.2, 1];

export const STATUS = {
  not_started: { label: "Not started", tone: "text-ivory-70 bg-panel-raised ring-1 ring-inset ring-hairline", Icon: null },
  draft: { label: "Draft saved", tone: "text-ivory-70 bg-panel-raised ring-1 ring-inset ring-hairline", Icon: PenLine },
  writing: { label: "Writing", tone: "text-teal bg-teal/10 ring-1 ring-inset ring-teal/30", Icon: Sparkles },
  ready: { label: "Ready", tone: "text-ivory bg-panel-raised ring-1 ring-inset ring-hairline", Icon: Check },
  needs_more: { label: "Needs more", tone: "text-gold bg-gold/10 ring-1 ring-inset ring-gold/30", Icon: AlertCircle },
  failed: { label: "Didn't finish", tone: "text-alert bg-alert/10 ring-1 ring-inset ring-alert/30", Icon: AlertCircle },
  locked: { label: "Opens later", tone: "text-ivory-35 bg-panel-raised ring-1 ring-inset ring-hairline", Icon: Lock },
};

/** A state, as a small label. It cross-fades when the state changes, so a change is seen without anything jumping. */
export function StatusChip({ status, className = "" }) {
  const s = STATUS[status] || STATUS.not_started;
  const reduce = useReducedMotion();
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.span key={status} initial={reduce ? false : { opacity: 0, y: 3 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? undefined : { opacity: 0, y: -3 }}
        transition={{ duration: 0.18, ease: EASE }}
        className={cx("inline-flex h-7 shrink-0 items-center gap-1.5 rounded-full px-2.5 text-[12.5px] font-medium", s.tone, className)}>
        {status === "writing" ? <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-teal" aria-hidden /> : status === "ready" ? <span className="h-1.5 w-1.5 rounded-full bg-gold" aria-hidden /> : s.Icon ? <s.Icon size={13} aria-hidden /> : null}
        {s.label}
      </motion.span>
    </AnimatePresence>
  );
}

/** The thirteen, as a strip of cells that fill as documents become ready. */
export function ProgressStrip({ features, size = "md" }) {
  const reduce = useReducedMotion();
  const h = size === "sm" ? "h-2" : "h-2.5";
  return (
    <div className="flex gap-1" role="img" aria-label={`${features.filter((f) => f.status === "ready").length} of ${features.length} ready`}>
      {features.map((f) => (
        <span key={f.key} className={cx("relative flex-1 overflow-hidden rounded-full bg-hairline", h)} title={`${f.name}: ${(STATUS[f.status] || STATUS.not_started).label}`}>
          <motion.span className={cx("absolute inset-0 origin-left rounded-full",
            f.status === "ready" ? "bg-gold" : f.status === "writing" ? "bg-teal" : f.status === "needs_more" ? "bg-gold-light" : f.status === "failed" ? "bg-alert" : "bg-transparent")}
            initial={false} animate={{ scaleX: ["ready", "writing", "needs_more", "failed"].includes(f.status) ? 1 : 0 }}
            transition={reduce ? { duration: 0 } : { duration: 0.5, ease: EASE }} />
        </span>
      ))}
    </div>
  );
}

/** A document page (A4 at 794 px, decks at 1280 px) shown at the width it has, scrolling as one long sheet. */
export function DocFrame({ src, title, onLoad, className = "", minHeight = 480 }) {
  const box = useRef(null);
  const frame = useRef(null);
  const [w, setW] = useState(800);
  const [h, setH] = useState(minHeight);
  const [BASE, setBase] = useState(1340);     // the widest page (A4 is 794 px, a 16:9 slide 1280) plus the grey around it
  useEffect(() => {
    if (!box.current) return undefined;
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);
  const scale = Math.min(1, w / BASE);
  function measure() {
    try {
      const doc = frame.current?.contentDocument;
      if (doc) {
        const widest = Math.max(794, ...[...doc.body.children].map((el) => el.offsetWidth || 0).filter((x) => x < 2000));
        setBase(widest + 48);
        requestAnimationFrame(() => setH(doc.documentElement.scrollHeight));
      }
      onLoad && onLoad(frame.current);
    } catch { /* another origin: keep the default height */ }
  }
  return (
    <div ref={box} className={cx("relative w-full overflow-hidden rounded-frame bg-[#E9EBF3]", className)} style={{ height: Math.max(minHeight, h * scale) }}>
      <iframe ref={frame} src={src} title={title} onLoad={measure} tabIndex={-1}
        style={{ width: BASE, height: h, transform: `scale(${scale})`, transformOrigin: "0 0", border: 0, position: "absolute", left: Math.max(0, (w - BASE * scale) / 2), top: 0 }} />
    </div>
  );
}

/** The programme's progress as a ring: a saffron arc that draws itself to its value. */
export function ProgressRing({ value, total, size = 120 }) {
  const reduce = useReducedMotion();
  const r = (size - 14) / 2;
  const c = 2 * Math.PI * r;
  const pct = total ? value / total : 0;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={`${value} of ${total} ready`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(var(--c-hairline))" strokeWidth="7" />
        <motion.circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(var(--c-gold))" strokeWidth="7" strokeLinecap="round"
          strokeDasharray={c} initial={{ strokeDashoffset: reduce ? c * (1 - pct) : c }} animate={{ strokeDashoffset: c * (1 - pct) }}
          transition={{ duration: reduce ? 0 : 1.1, ease: EASE }} style={{ filter: "drop-shadow(0 0 6px rgb(var(--c-gold) / 0.35))" }} />
      </svg>
      <div className="absolute inset-0 grid place-content-center text-center">
        <span className="display tnum text-[38px] leading-none">{value}</span>
        <span className="mt-1 text-[12px] text-ivory-35">of {total}</span>
      </div>
    </div>
  );
}

/** A document as a small page: its cover picture when it has one, otherwise drawn lines. Decks are wide. */
export function DocThumb({ cover, deck, className = "" }) {
  return (
    <span className={cx("relative block shrink-0 overflow-hidden rounded-[6px] border border-hairline bg-[#F4F2EE] shadow-[0_6px_18px_-8px_rgb(0_0_0/0.6)]",
      deck ? "h-[44px] w-[72px]" : "h-[64px] w-[48px]", className)} aria-hidden>
      {cover ? <img src={`/api/uploads/${cover}`} alt="" className="h-[62%] w-full object-cover" loading="lazy" /> : <span className="block h-[38%] bg-gold/25" />}
      <span className="absolute inset-x-1.5 bottom-1.5 space-y-[3px]">
        <span className="block h-[3px] w-3/4 rounded bg-[#151B2A]/70" /><span className="block h-[2px] w-full rounded bg-[#151B2A]/25" /><span className="block h-[2px] w-2/3 rounded bg-[#151B2A]/25" />
      </span>
    </span>
  );
}

/** A document shown one page at a time, scaled to fit: a cover, an A4 sheet or a 16:9 slide each fill the stage.
 *  Arrows (on screen and on the keyboard) move through the pages; the strip below names each page. */
export function PageStage({ src, title, className = "" }) {
  const box = useRef(null);
  const frame = useRef(null);
  const reduce = useReducedMotion();
  const [w, setW] = useState(900);
  const [pages, setPages] = useState([]);
  const [i, setI] = useState(0);
  const [docH, setDocH] = useState(1200);
  useEffect(() => {
    if (!box.current) return undefined;
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);
  function onLoad() {
    try {
      const doc = frame.current.contentDocument;
      doc.body.style.background = "transparent";
      doc.body.style.padding = "0";
      const els = [...doc.body.children].filter((el) => el.offsetHeight > 40 && getComputedStyle(el).display !== "none");
      els.forEach((el) => { el.style.margin = "0 0 40px 0"; el.style.boxShadow = "none"; });
      setDocH(doc.documentElement.scrollHeight);
      setPages(els.map((el) => {
        const r = el.getBoundingClientRect();
        const h = el.querySelector("h1, h2");
        const label = el.classList.contains("cover") || el.classList.contains("title") ? "Cover" : (h?.textContent || "").trim().slice(0, 36) || "Page";
        return { top: r.top + doc.documentElement.scrollTop, left: r.left, w: r.width, h: r.height, label };
      }));
      setI(0);
    } catch { /* another origin */ }
  }
  useEffect(() => {
    const k = (e) => {
      if (["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName) || document.querySelector('[role="dialog"]')) return;
      if (e.key === "ArrowRight") setI((x) => Math.min(x + 1, pages.length - 1));
      if (e.key === "ArrowLeft") setI((x) => Math.max(x - 1, 0));
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [pages.length]);
  const pg = pages[i] || { top: 0, left: 0, w: 794, h: 1123 };
  const maxH = typeof window !== "undefined" ? Math.max(420, window.innerHeight * 0.74) : 800;
  const scale = Math.min((w - 48) / pg.w, maxH / pg.h, 1.25);
  const btn = "grid h-11 w-11 place-items-center rounded-full border border-hairline bg-panel text-ivory transition hover:border-ivory/25 disabled:opacity-30";
  return (
    <div className={cx("rounded-frame border border-hairline bg-bg", className)}>
      <div ref={box} className="relative grid place-items-center overflow-hidden rounded-t-frame bg-[radial-gradient(ellipse_at_top,rgb(var(--c-panel-raised)),rgb(var(--c-bg))_70%)] px-6 py-8"
        style={{ minHeight: pg.h * scale + 64 }}>
        <motion.div animate={{ width: pg.w * scale, height: pg.h * scale }} transition={{ duration: reduce ? 0 : 0.35, ease: EASE }}
          className="relative overflow-hidden rounded-[6px] bg-white shadow-[0_30px_60px_-20px_rgb(0_0_0/0.6),0_0_0_1px_rgb(255_255_255/0.06)]">
          <iframe ref={frame} src={src} title={title} onLoad={onLoad} scrolling="no" tabIndex={-1}
            style={{ width: 1340, height: docH, border: 0, position: "absolute", left: 0, top: 0, transformOrigin: "0 0",
              transition: reduce ? "none" : "transform 0.45s cubic-bezier(0.2,0.8,0.2,1)",
              transform: `scale(${scale}) translate(${-pg.left}px, ${-pg.top}px)` }} />
        </motion.div>
      </div>
      {pages.length > 1 && (
        <div className="flex items-center gap-3 border-t border-hairline px-4 py-3">
          <button className={btn} disabled={i === 0} onClick={() => setI(i - 1)} aria-label="Previous page"><ChevronLeft size={18} /></button>
          <div className="scroll-x flex flex-1 gap-1.5">
            {pages.map((p, k) => (
              <button key={k} onClick={() => setI(k)} aria-current={k === i ? "page" : undefined}
                className={cx("h-9 shrink-0 rounded-[10px] px-3 text-[13px] transition-colors", k === i ? "bg-gold/15 font-medium text-gold ring-1 ring-gold/40" : "text-ivory-70 hover:bg-panel-raised hover:text-ivory")}>
                <span className="tnum mr-1.5 text-ivory-35">{k + 1}</span>{p.label}</button>
            ))}
          </div>
          <span className="tnum hidden shrink-0 text-[13px] text-ivory-35 sm:block">{i + 1} of {pages.length}</span>
          <button className={btn} disabled={i === pages.length - 1} onClick={() => setI(i + 1)} aria-label="Next page"><ChevronRight size={18} /></button>
        </div>
      )}
    </div>
  );
}

export const speakSeconds = (text) => Math.round(String(text || "").split(/\s+/).filter(Boolean).length / 2.4);
