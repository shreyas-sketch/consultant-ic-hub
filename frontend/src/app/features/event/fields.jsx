// The form fields of an event feature, one component per kind (backend/app/domain/event/features.py "fields").
// Every field shows the workbook's own prompt as its label, a one-line hint and an example.
import { useEffect, useRef, useState } from "react";
import { Brain, Camera, Mic, Minus, Plus, Square, X } from "lucide-react";
import { post, fileToDataUrl } from "@/shared/api";
import { Button, Input, Textarea, cx, toast } from "@/app/ui";

const MAXLIST = { weeks: 16, stages: 6, findings: 3 };

const MARK = { document: "From your Brain", added: "Added to from your Brain", suggested: "Suggested from your Brain: check it" };

export function FieldBlock({ f, value, set, all, tactics, n, mark }) {
  const id = `f-${f.key}`;
  return (
    <section className="rounded-frame border border-hairline bg-panel p-5 transition-colors focus-within:border-gold/40 sm:p-6">
      <div className="mb-4 flex items-start gap-3.5">
        <span className="tnum mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full border border-hairline text-[12.5px] font-medium text-ivory-70">{n}</span>
        <div className="min-w-0">
          <label htmlFor={id} className="block text-[17px] font-medium leading-snug">{f.label}{!f.need && <span className="ml-2 text-[13px] font-normal text-ivory-35">Optional</span>}</label>
          {f.hint && <p className="mt-1 text-[14.5px] text-ivory-70">{f.hint}</p>}
          {MARK[mark] && <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-teal/10 px-2.5 py-1 text-[12.5px] font-medium text-teal"><Brain size={13} aria-hidden />{MARK[mark]}</p>}
        </div>
      </div>
      <div className="sm:pl-[42px]">
        <Control id={id} f={f} value={value} set={set} all={all} tactics={tactics} />
        {f.example && <p className="mt-3 text-[13.5px] italic leading-relaxed text-ivory-35">For example: {f.example}</p>}
      </div>
    </section>
  );
}

function Control({ id, f, value, set, all, tactics }) {
  switch (f.type) {
    case "text": return <Speakable value={value || ""} set={set}><Textarea id={id} value={value || ""} onChange={(e) => set(e.target.value)} rows={4} className="min-h-[112px] pr-12 text-[16px] leading-relaxed" /></Speakable>;
    case "line": return <Input id={id} value={value || ""} onChange={(e) => set(e.target.value)} />;
    case "date": return <Input id={id} type="date" value={value || ""} onChange={(e) => set(e.target.value)} className="max-w-[220px]" />;
    case "number": return <Input id={id} type="number" inputMode="numeric" min={0} value={value ?? ""} onChange={(e) => set(e.target.value === "" ? "" : Number(e.target.value))} className="max-w-[140px]" />;
    case "list": return <List id={id} n={f.n} value={value} set={set} multiline={["stories", "scenarios", "examples"].includes(f.key)} labels={f.key === "stories" ? (all.fears || []) : f.key === "examples" ? [...[0, 1, 2].map((i) => (all.trends || [])[i] || `trend ${i + 1}`), all.signal || "the weak signal"] : null} />;
    case "weeks": return <Grow id={id} value={value} set={set} prefix="Week" max={MAXLIST.weeks} min={1} />;
    case "stages": return <Grow id={id} value={value} set={set} prefix="Stage" max={MAXLIST.stages} min={3} />;
    case "stagepick": return <StagePick id={id} n={f.n} value={value} set={set} stages={(all.stages || []).filter((s) => String(s || "").trim())} />;
    case "choices": return <Choices id={id} n={f.n} value={value} set={set} options={tactics || []} />;
    case "findings": return <Findings id={id} value={value} set={set} />;
    case "photo": return <Photo id={id} value={value} set={set} />;
    case "dials": return <Dials id={id} dials={f.dials || []} value={value} set={set} />;
    case "storyboard": return <Storyboard id={id} slides={f.slides || []} value={value} set={set} />;
    case "weekplan": return <WeekPlan id={id} max={f.max || 16} value={value} set={set} />;
    default: return <Input id={id} value={value || ""} onChange={(e) => set(e.target.value)} />;
  }
}

const arr = (v, n) => { const a = Array.isArray(v) ? [...v] : []; while (a.length < n) a.push(""); return a; };

function List({ id, n, value, set, multiline, labels }) {
  const a = arr(value, n);
  return (
    <ol className="space-y-2.5">
      {a.slice(0, n).map((x, i) => (
        <li key={i} className="flex items-start gap-2.5">
          <span className="tnum mt-2.5 w-5 shrink-0 text-right text-[13px] font-bold text-ivory-35">{i + 1}</span>
          <div className="min-w-0 flex-1">
            {labels && labels[i] && <p className="mb-1 text-[13px] font-semibold text-ivory-70">For “{labels[i]}”</p>}
            {multiline
              ? <Speakable value={x} set={(v) => { const b = [...a]; b[i] = v; set(b); }}><Textarea id={i === 0 ? id : undefined} aria-label={`${i + 1}`} value={x} rows={3} onChange={(e) => { const b = [...a]; b[i] = e.target.value; set(b); }} className="pr-12 text-[16px]" /></Speakable>
              : <Input id={i === 0 ? id : undefined} aria-label={`${i + 1}`} value={x} onChange={(e) => { const b = [...a]; b[i] = e.target.value; set(b); }} />}
          </div>
        </li>
      ))}
    </ol>
  );
}

function Grow({ id, value, set, prefix, max, min }) {
  const a = arr(value, min);
  return (
    <div>
      <ol className="space-y-2">
        {a.map((x, i) => (
          <li key={i} className="flex items-center gap-2.5">
            <span className="tnum w-[62px] shrink-0 text-[13px] font-bold text-ivory-70">{prefix} {i + 1}</span>
            <Input id={i === 0 ? id : undefined} aria-label={`${prefix} ${i + 1}`} value={x} onChange={(e) => { const b = [...a]; b[i] = e.target.value; set(b); }} />
            {a.length > min && (
              <button type="button" onClick={() => set(a.filter((_, j) => j !== i))} className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-ivory-35 hover:bg-panel-raised hover:text-alert" aria-label={`Remove ${prefix.toLowerCase()} ${i + 1}`}>
                <Minus size={16} /></button>
            )}
          </li>
        ))}
      </ol>
      {a.length < max && <Button type="button" variant="quiet" size="sm" icon={Plus} className="mt-3" onClick={() => set([...a, ""])}>Add {prefix.toLowerCase()} {a.length + 1}</Button>}
    </div>
  );
}

function StagePick({ id, n, value, set, stages }) {
  const a = arr(value, n).map((x) => (typeof x === "object" && x ? x : { q: x || "", stage: "" }));
  const upd = (i, k, v) => { const b = a.map((x) => ({ ...x })); b[i][k] = v; set(b); };
  return (
    <div>
      {stages.length < 3 && <p className="mb-3 rounded-input bg-gold-light/15 px-3 py-2 text-[14px] text-gold-light">Name your stages above first, then pick one for each question.</p>}
      <ol className="space-y-3">
        {a.slice(0, n).map((x, i) => (
          <li key={i} className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <span className="tnum w-5 shrink-0 text-[13px] font-bold text-ivory-35">{i + 1}</span>
            <Input id={i === 0 ? id : undefined} aria-label={`Question ${i + 1}`} value={x.q} onChange={(e) => upd(i, "q", e.target.value)} className="flex-1" />
            <select aria-label={`Stage for question ${i + 1}`} value={x.stage} onChange={(e) => upd(i, "stage", e.target.value)}
              className={cx("h-11 rounded-input border border-hairline bg-panel px-3 text-[15px] sm:w-[170px]", !x.stage && "text-ivory-35")}>
              <option value="">Stage…</option>
              {stages.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </li>
        ))}
      </ol>
    </div>
  );
}

// The engagement plan, week by week: the phase (blank keeps the one before), what I do, what the client does, what they see, the number I watch.
const WEEK_PARTS = [["i_do", "What I do"], ["team", "What the client does"], ["see", "What they will see"], ["number", "The number I watch"]];
function WeekPlan({ id, max, value, set }) {
  const blank = { phase: "", i_do: "", team: "", see: "", number: "" };
  const a = (Array.isArray(value) && value.length ? value : [blank]).map((x) => (typeof x === "object" && x ? { ...blank, ...x } : { ...blank, i_do: x || "" }));
  const upd = (i, k, v) => { const b = a.map((x) => ({ ...x })); b[i][k] = v; set(b); };
  return (
    <div>
      <ol className="space-y-4">
        {a.map((w, i) => (
          <li key={i} className="rounded-card border border-hairline bg-bg p-4">
            <div className="mb-2 flex items-center gap-2.5">
              <span className="tnum w-[62px] shrink-0 text-[13px] font-bold text-ivory-70">Week {i + 1}</span>
              <Input aria-label={`Week ${i + 1} phase`} value={w.phase} onChange={(e) => upd(i, "phase", e.target.value)}
                placeholder={i ? "Phase (blank: same as before)" : "Phase, such as Diagnose"} className="flex-1" />
              {a.length > 1 && (
                <button type="button" onClick={() => set(a.filter((_, j) => j !== i))} className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-ivory-35 hover:bg-panel-raised hover:text-alert" aria-label={`Remove week ${i + 1}`}>
                  <Minus size={16} /></button>
              )}
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {WEEK_PARTS.map(([k, label]) => (
                <label key={k} className="block"><span className="mb-1 block text-[12.5px] font-semibold text-ivory-70">{label}</span>
                  <Input id={i === 0 && k === "i_do" ? id : undefined} value={w[k]} onChange={(e) => upd(i, k, e.target.value)} /></label>
              ))}
            </div>
          </li>
        ))}
      </ol>
      {a.length < max && <Button type="button" variant="quiet" size="sm" icon={Plus} className="mt-3" onClick={() => set([...a, { ...blank }])}>Add week {a.length + 1}</Button>}
    </div>
  );
}

// The proposal storyboard: for each slide, its headline (a full sentence) and the one line under it.
function Storyboard({ id, slides, value, set }) {
  const a = slides.map((_, i) => ({ headline: "", line: "", ...((Array.isArray(value) && value[i]) || {}) }));
  const upd = (i, k, v) => { const b = a.map((x) => ({ ...x })); b[i][k] = v; set(b); };
  return (
    <ol id={id} className="space-y-4">
      {slides.map((label, i) => (
        <li key={i} className="rounded-card border border-hairline bg-bg p-4">
          <div className="mb-2 text-[13.5px] font-bold text-ivory-70">Slide {i + 1} · {label}</div>
          <label className="block"><span className="sr-only">Slide {i + 1} headline</span>
            <Input value={a[i].headline} onChange={(e) => upd(i, "headline", e.target.value)} placeholder="The headline, as a full sentence" /></label>
          <label className="mt-2 block"><span className="sr-only">Slide {i + 1}: the line under it</span>
            <Textarea rows={2} value={a[i].line} onChange={(e) => upd(i, "line", e.target.value)} placeholder="The line under it" className="min-h-[56px] text-[15px]" /></label>
        </li>
      ))}
    </ol>
  );
}

// The four dials (Client Brief, Box 3): one side of each, as the workbook asks the participant to circle.
function Dials({ id, dials, value, set }) {
  const v = value && typeof value === "object" && !Array.isArray(value) ? value : {};
  return (
    <div id={id} className="space-y-3">
      {dials.map((d) => (
        <div key={d.key} role="radiogroup" aria-label={d.label} className="grid items-center gap-2 sm:grid-cols-[110px_1fr]">
          <span className="text-[14px] font-semibold text-ivory-70">{d.label}</span>
          <div className="grid grid-cols-2 gap-2">
            {d.options.map(([val, label]) => {
              const on = v[d.key] === val;
              return (
                <button type="button" key={val} role="radio" aria-checked={on} onClick={() => set({ ...v, [d.key]: val })}
                  className={cx("min-h-[44px] rounded-[12px] border px-3 py-2 text-[14.5px] font-medium transition-colors",
                    on ? "border-gold bg-gold text-ink" : "border-hairline bg-bg hover:border-gold/40")}>{label}</button>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

function Choices({ id, n, value, set, options }) {
  const a = Array.isArray(value) ? value.filter(Boolean) : [];
  const [own, setOwn] = useState("");
  const toggle = (o) => set(a.includes(o) ? a.filter((x) => x !== o) : a.length < n ? [...a, o] : a);
  const extra = a.filter((x) => !options.includes(x));
  return (
    <div id={id}>
      <p className="mb-2 text-[13px] font-semibold text-ivory-70">{a.length} of {n} chosen</p>
      <div className="flex flex-wrap gap-2">
        {[...options, ...extra].map((o) => {
          const on = a.includes(o);
          return (
            <button type="button" key={o} onClick={() => toggle(o)} aria-pressed={on}
              className={cx("min-h-[44px] rounded-[12px] border px-4 py-2 text-left text-[14.5px] font-medium transition-colors",
                on ? "border-gold bg-gold text-ink" : "border-hairline bg-bg hover:border-gold/40", !on && a.length >= n && "opacity-50")}>{o}</button>
          );
        })}
      </div>
      {a.length < n && (
        <div className="mt-3 flex gap-2">
          <Input aria-label="Another tactic" placeholder="Another tactic, in your words" value={own} onChange={(e) => setOwn(e.target.value)} />
          <Button type="button" variant="quiet" disabled={!own.trim()} onClick={() => { toggle(own.trim()); setOwn(""); }}>Add</Button>
        </div>
      )}
    </div>
  );
}

function Findings({ id, value, set }) {
  const a = (Array.isArray(value) && value.length ? value : [{ what: "", why: "", so_what: "" }]).map((x) => ({ what: "", why: "", so_what: "", ...x }));
  const upd = (i, k, v) => { const b = a.map((x) => ({ ...x })); b[i][k] = v; set(b); };
  const parts = [["what", "What I found"], ["why", "Why it is happening"], ["so_what", "So what: what it means and what to do"]];
  return (
    <div className="space-y-4">
      {a.map((x, i) => (
        <fieldset key={i} className="rounded-card border border-hairline bg-bg p-4">
          <legend className="px-1 text-[14px] font-bold">Finding {i + 1}</legend>
          <div className="space-y-3">
            {parts.map(([k, lab]) => (
              <label key={k} className="block"><span className="mb-1 block text-[13.5px] font-semibold text-ivory-70">{lab}</span>
                <Textarea id={i === 0 && k === "what" ? id : undefined} rows={2} value={x[k]} onChange={(e) => upd(i, k, e.target.value)} className="min-h-[64px] text-[16px]" /></label>
            ))}
          </div>
          {a.length > 1 && <button type="button" onClick={() => set(a.filter((_, j) => j !== i))} className="mt-3 text-[13px] font-bold text-alert hover:underline">Remove this finding</button>}
        </fieldset>
      ))}
      {a.length < 3 && <Button type="button" variant="quiet" size="sm" icon={Plus} onClick={() => set([...a, { what: "", why: "", so_what: "" }])}>Add another finding</Button>}
    </div>
  );
}

/** A photo, cropped square in the browser: drag to place it, slide to zoom. Saved as one 900 px JPEG. */
function Photo({ id, value, set }) {
  const [src, setSrc] = useState(null);
  const [busy, setBusy] = useState(false);
  if (src) return <Cropper src={src} busy={busy} onCancel={() => setSrc(null)} onDone={async (dataUrl) => {
    setBusy(true);
    try {
      const r = await post("/api/upload", { data: dataUrl, name: "photo.jpg", kind: "event_photo" });
      set(r.id);
      setSrc(null);
    } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }} />;
  return (
    <div className="flex items-center gap-4">
      {value ? <img src={`/api/uploads/${value}`} alt="Your photo" className="h-24 w-24 rounded-card object-cover" />
        : <span className="grid h-24 w-24 place-items-center rounded-card border border-dashed border-hairline text-ivory-35"><Camera size={26} aria-hidden /></span>}
      <label className="inline-flex h-11 cursor-pointer items-center gap-2 rounded-[12px] border border-hairline bg-panel-raised px-5 text-[15px] font-medium text-ivory transition-colors hover:border-ivory/20">
        <Camera size={16} aria-hidden />{value ? "Change photo" : "Add a photo"}
        <input id={id} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only"
          onChange={async (e) => { const f = e.target.files?.[0]; if (f) setSrc(await fileToDataUrl(f)); e.target.value = ""; }} />
      </label>
      {value && <button type="button" onClick={() => set("")} className="grid h-11 w-11 place-items-center rounded-full text-ivory-35 hover:bg-panel-raised" aria-label="Remove photo"><X size={17} /></button>}
    </div>
  );
}

function Cropper({ src, onDone, onCancel, busy }) {
  const S = 280;
  const img = useRef(null);
  const [nat, setNat] = useState(null);
  const [zoom, setZoom] = useState(1);
  const [pos, setPos] = useState({ x: 0, y: 0 });
  const drag = useRef(null);
  useEffect(() => {
    const i = new Image();
    i.onload = () => { img.current = i; setNat({ w: i.naturalWidth, h: i.naturalHeight }); };
    i.src = src;
  }, [src]);
  if (!nat) return null;
  const base = S / Math.min(nat.w, nat.h);
  const w = nat.w * base * zoom, h = nat.h * base * zoom;
  const clamp = (p) => ({ x: Math.min(0, Math.max(S - w, p.x)), y: Math.min(0, Math.max(S - h, p.y)) });
  const at = clamp(pos.x === 0 && pos.y === 0 ? { x: (S - w) / 2, y: (S - h) / 2 } : pos);
  function save() {
    const c = document.createElement("canvas");
    c.width = c.height = 900;
    const k = 900 / S;
    c.getContext("2d").drawImage(img.current, at.x * k, at.y * k, w * k, h * k);
    onDone(c.toDataURL("image/jpeg", 0.88));
  }
  return (
    <div className="max-w-[320px]">
      <div className="relative cursor-grab touch-none overflow-hidden rounded-card bg-panel-raised active:cursor-grabbing" style={{ width: S, height: S }}
        onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); drag.current = { x: e.clientX - at.x, y: e.clientY - at.y }; }}
        onPointerMove={(e) => { if (drag.current) setPos(clamp({ x: e.clientX - drag.current.x, y: e.clientY - drag.current.y })); }}
        onPointerUp={() => { drag.current = null; }}>
        <img src={src} alt="" draggable={false} style={{ position: "absolute", left: at.x, top: at.y, width: w, height: h, maxWidth: "none" }} />
        <span className="pointer-events-none absolute inset-0 rounded-card ring-1 ring-inset ring-black/10" />
      </div>
      <label className="mt-3 flex items-center gap-3 text-[13px] font-semibold text-ivory-70">Zoom
        <input type="range" min={1} max={3} step={0.01} value={zoom} onChange={(e) => setZoom(Number(e.target.value))} className="flex-1 accent-[rgb(var(--c-gold))]" /></label>
      <p className="mt-1 text-[13px] text-ivory-35">Drag the photo to place it in the square.</p>
      <div className="mt-3 flex gap-2"><Button variant="primary" busy={busy} onClick={save}>Use this photo</Button><Button variant="quiet" onClick={onCancel}>Cancel</Button></div>
    </div>
  );
}

// Dictation: speak instead of typing (Chrome and Edge, Indian English). Shown only where the browser can do it.
const Recognition = typeof window !== "undefined" ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null;

// What each recognition error means for the participant. A silent failure looks like a dead button.
const DICTATION_ERRORS = {
  "not-allowed": "Allow the microphone for this site in your browser, then press the mic again.",
  "service-not-allowed": "Allow the microphone for this site in your browser, then press the mic again.",
  "audio-capture": "No microphone found. Check one is connected and not in use.",
  network: "Dictation needs an internet connection. Type it for now.",
  "no-speech": "Didn't hear anything. Press the mic and try again.",
  "language-not-supported": "Dictation isn't available in this browser. Type it instead.",
};

function Speakable({ value, set, children }) {
  const [on, setOn] = useState(false);
  const rec = useRef(null);
  const base = useRef("");
  useEffect(() => () => rec.current?.stop(), []);
  if (!Recognition) return children;
  function start() {
    const r = new Recognition();
    r.lang = "en-IN";
    r.continuous = true;
    r.interimResults = true;
    base.current = value ? value.replace(/\s*$/, " ") : "";
    r.onresult = (e) => {
      let done = "", live = "";
      for (let i = 0; i < e.results.length; i++) (e.results[i].isFinal ? (done += e.results[i][0].transcript) : (live += e.results[i][0].transcript));
      set((base.current + done + live).replace(/\s+/g, " ").trimStart());
    };
    r.onend = () => setOn(false);
    r.onerror = (e) => {
      setOn(false);
      // "aborted" is our own stop or unmount, not something to report.
      if (e.error !== "aborted") toast(DICTATION_ERRORS[e.error] || "Dictation stopped. Press the mic to try again.", "error");
    };
    rec.current = r;
    try {
      r.start();
    } catch {
      toast("Dictation couldn't start. Press the mic to try again.", "error");
      return;
    }
    setOn(true);
  }
  return (
    <div className="relative">
      {children}
      <button type="button" onClick={() => (on ? rec.current?.stop() : start())} aria-pressed={on} aria-label={on ? "Stop dictation" : "Speak instead of typing"}
        className={cx("absolute bottom-2 right-2 grid h-9 w-9 place-items-center rounded-full transition-colors", on ? "bg-alert text-white" : "bg-panel-raised text-ivory-70 hover:text-ivory")}>
        {on ? <Square size={13} aria-hidden /> : <Mic size={16} aria-hidden />}
      </button>
      {on && <p className="mt-1 text-[13px] font-semibold text-alert" role="status">Listening… speak, then press stop.</p>}
    </div>
  );
}
