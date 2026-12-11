// The presenter screen, for the big screen in the hall: any participant's finished document, full screen, no menus.
// Arrow keys move page by page through the document; N and P (or the buttons) move along the host's shortlist.
// F goes full screen. Data: /api/event-room/search, /api/event-room/me (shortlist), the room's document preview.
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ChevronLeft, ChevronRight, Maximize, Search, X } from "lucide-react";
import { get } from "@/shared/api";
import { cx } from "@/app/ui";

export default function Presenter() {
  const me = useQuery({ queryKey: ["event-room", "me"], queryFn: () => get("/api/event-room/me"), retry: false });
  const [q, setQ] = useState("");
  const found = useQuery({ queryKey: ["event-room", "search", q], queryFn: () => get(`/api/event-room/search?q=${encodeURIComponent(q)}`) });
  const [pick, setPick] = useState(null);       // {ws_id, key, name}
  const [i, setI] = useState(-1);               // place in the shortlist
  const list = me.data?.settings?.shortlist || [];
  const names = Object.fromEntries((found.data || []).map((p) => [p.ws_id, p.name]));
  const feats = Object.fromEntries((me.data?.features || []).map((f) => [f.key, f.name]));
  const go = useCallback((k) => {
    if (!list.length) return;
    const n = (i + k + list.length) % list.length;
    setI(n);
    setPick({ ...list[n], name: names[list[n].ws_id] || "" });
  }, [i, list, names]);
  if (me.error) return <div className="grid min-h-screen place-items-center bg-[#0E1118] text-white">{me.error.message}</div>;
  return (
    <div className="min-h-screen bg-[#0E1118] text-[#EDEAE3]">
      {pick ? <Stage pick={pick} featureName={feats[pick.key]} onClose={() => setPick(null)} onNext={list.length ? () => go(1) : null} onPrev={list.length ? () => go(-1) : null}
        place={i >= 0 && list.length ? `${i + 1} of ${list.length}` : ""} /> : (
        <div className="mx-auto max-w-[1100px] px-6 py-10">
          <div className="flex items-center justify-between">
            <h1 className="display text-[40px]">Presenter</h1>
            <Link to="/event-room" className="text-[15px] font-bold text-white/70 hover:text-white">Back to the Event room</Link>
          </div>
          {list.length > 0 && (
            <button onClick={() => go(1)} className="mt-6 flex w-full items-center justify-between rounded-[12px] bg-white px-6 py-5 text-left text-[#151B42]">
              <span><span className="block text-[14px] font-semibold text-[#454B66]">The shortlist</span><span className="block text-[22px] font-bold">Start with {list.length} chosen documents</span></span>
              <ChevronRight size={26} aria-hidden />
            </button>
          )}
          <label className="mt-8 flex items-center gap-3 rounded-full border border-white/15 bg-white/5 px-5">
            <Search size={18} className="text-white/50" aria-hidden />
            <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search a participant by name" aria-label="Search a participant"
              className="h-14 flex-1 bg-transparent text-[18px] text-white placeholder:text-white/40 focus:outline-none" />
          </label>
          <ul className="mt-6 grid gap-3 sm:grid-cols-2">
            {(found.data || []).map((p) => (
              <li key={p.ws_id} className="rounded-[12px] border border-white/10 bg-white/[0.04] p-4">
                <p className="text-[18px] font-bold">{p.name}</p>
                <p className="text-[14px] text-white/55">{p.practice}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {p.ready.length === 0 && <span className="text-[14px] text-white/45">Nothing ready yet</span>}
                  {p.ready.map((k) => (
                    <button key={k} onClick={() => { setI(-1); setPick({ ws_id: p.ws_id, key: k, name: p.name }); }}
                      className="min-h-[40px] rounded-full bg-white/10 px-3.5 text-[14px] font-semibold hover:bg-white/20">{feats[k] || k}</button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function Stage({ pick, featureName, onClose, onNext, onPrev, place }) {
  const frame = useRef(null);
  const box = useRef(null);
  const reduce = useReducedMotion();
  const [page, setPage] = useState(0);
  const [pages, setPages] = useState([]);
  const [scale, setScale] = useState(1);
  const [chrome, setChrome] = useState(true);
  const src = `/api/event-room/doc/${pick.ws_id}/${pick.key}/preview`;
  // Each page of the document (a cover, a sheet, a slide) is shown alone, scaled to fill the screen.
  function onLoad() {
    const doc = frame.current?.contentDocument;
    if (!doc) return;
    doc.body.style.background = "#0E1118";
    doc.body.style.padding = "0";
    const ps = [...doc.body.children].filter((el) => el.offsetHeight > 40);
    ps.forEach((el) => { el.style.margin = "0 auto"; el.style.boxShadow = "none"; });
    setPages(ps);
    setPage(0);
  }
  useEffect(() => {
    const el = pages[page];
    if (!el || !box.current) return;
    const W = box.current.clientWidth, H = box.current.clientHeight;
    const s = Math.min(W / el.offsetWidth, H / el.offsetHeight);
    setScale(s);
    frame.current.contentWindow.scrollTo(0, el.offsetTop);
  }, [page, pages]);
  useEffect(() => {
    const k = (e) => {
      if (e.key === "ArrowRight" || e.key === "PageDown" || e.key === " ") { e.preventDefault(); setPage((p) => Math.min(p + 1, pages.length - 1)); }
      else if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); setPage((p) => Math.max(p - 1, 0)); }
      else if (e.key.toLowerCase() === "n" && onNext) onNext();
      else if (e.key.toLowerCase() === "p" && onPrev) onPrev();
      else if (e.key.toLowerCase() === "f") document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.();
      else if (e.key === "Escape" && !document.fullscreenElement) onClose();
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [pages.length, onNext, onPrev, onClose]);
  useEffect(() => {          // the controls fade away while nobody moves the mouse
    let t = setTimeout(() => setChrome(false), 2500);
    const on = () => { setChrome(true); clearTimeout(t); t = setTimeout(() => setChrome(false), 2500); };
    window.addEventListener("mousemove", on);
    return () => { clearTimeout(t); window.removeEventListener("mousemove", on); };
  }, []);
  const el = pages[page];
  const w = el ? el.offsetWidth : 1280, h = el ? el.offsetHeight : 720;
  return (
    <div className="fixed inset-0 bg-[#0E1118]">
      <div ref={box} className="absolute inset-x-6 bottom-14 top-6 grid place-items-center overflow-hidden">
        <AnimatePresence mode="wait">
          <motion.div key={`${pick.ws_id}.${pick.key}`} initial={reduce ? false : { opacity: 0, scale: 0.985 }} animate={{ opacity: 1, scale: 1 }} exit={reduce ? undefined : { opacity: 0 }}
            transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
            style={{ width: w * scale, height: h * scale, overflow: "hidden", position: "relative", background: "#fff", borderRadius: 4 }}>
            <iframe ref={frame} src={src} title={`${pick.name} ${featureName}`} onLoad={onLoad} scrolling="no"
              style={{ width: 1340, height: h, border: 0, position: "absolute", left: 0, top: 0, transformOrigin: "0 0",
                transform: `translateX(${-(el ? el.offsetLeft : 0) * scale}px) scale(${scale})` }} />
          </motion.div>
        </AnimatePresence>
      </div>
      <div className={cx("absolute inset-x-0 bottom-0 flex h-14 items-center gap-3 px-6 text-[14px] transition-opacity duration-300", chrome ? "opacity-100" : "opacity-0")}>
        <button onClick={onClose} className="grid h-10 w-10 place-items-center rounded-full hover:bg-white/10" aria-label="Close"><X size={18} /></button>
        <span className="font-bold">{pick.name}</span><span className="text-white/50">{featureName}</span>
        <span className="tnum text-white/50">page {page + 1} of {pages.length || 1}</span>
        <div className="flex-1" />
        {onPrev && <button onClick={onPrev} className="inline-flex h-10 items-center gap-1 rounded-full px-3 hover:bg-white/10"><ChevronLeft size={17} aria-hidden />Previous</button>}
        {place && <span className="tnum text-white/50">{place}</span>}
        {onNext && <button onClick={onNext} className="inline-flex h-10 items-center gap-1 rounded-full px-3 hover:bg-white/10">Next<ChevronRight size={17} aria-hidden /></button>}
        <button onClick={() => document.documentElement.requestFullscreen?.()} className="grid h-10 w-10 place-items-center rounded-full hover:bg-white/10" aria-label="Full screen"><Maximize size={17} /></button>
      </div>
    </div>
  );
}
