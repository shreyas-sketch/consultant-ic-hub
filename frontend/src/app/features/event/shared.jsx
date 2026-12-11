// Shared pieces of My Event Work: what each state is called and looks like, and the scaled page preview.
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { AlertCircle, Check, Lock, PenLine, Sparkles } from "lucide-react";
import { cx } from "@/app/ui";

export const EASE = [0.2, 0.8, 0.2, 1];

export const STATUS = {
  not_started: { label: "Not started", tone: "text-ivory-70 bg-panel-raised", Icon: null },
  draft: { label: "Draft saved", tone: "text-ivory-70 bg-panel-raised", Icon: PenLine },
  writing: { label: "Writing", tone: "text-teal bg-teal/10", Icon: Sparkles },
  ready: { label: "Ready", tone: "text-gold bg-gold/10", Icon: Check },
  needs_more: { label: "Needs more", tone: "text-[#7A5200] bg-gold-light/20", Icon: AlertCircle },
  failed: { label: "Didn't finish", tone: "text-alert bg-alert/10", Icon: AlertCircle },
  locked: { label: "Opens later", tone: "text-ivory-35 bg-panel-raised", Icon: Lock },
};

/** A state, as a small label. It cross-fades when the state changes, so a change is seen without anything jumping. */
export function StatusChip({ status, className = "" }) {
  const s = STATUS[status] || STATUS.not_started;
  const reduce = useReducedMotion();
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.span key={status} initial={reduce ? false : { opacity: 0, y: 3 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? undefined : { opacity: 0, y: -3 }}
        transition={{ duration: 0.18, ease: EASE }}
        className={cx("inline-flex h-7 shrink-0 items-center gap-1.5 rounded-full px-2.5 pt-px text-[13px] font-bold", s.tone, className)}>
        {status === "writing" ? <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-teal" aria-hidden /> : s.Icon ? <s.Icon size={13} aria-hidden /> : null}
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

export const speakSeconds = (text) => Math.round(String(text || "").split(/\s+/).filter(Boolean).length / 2.4);
