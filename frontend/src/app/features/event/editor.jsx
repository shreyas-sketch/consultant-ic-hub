// Edit the text of a finished event document, section by section. Each section is edited in the shape it has
// (paragraphs, points, question and answer, table rows...), so nothing can break the layout. Fees, names and sources
// come from the profile and the research, and aren't edited here.
import { useState } from "react";
import { act } from "@/shared/api";
import { Button, Input, Textarea, cx, toast } from "@/app/ui";

const LABEL = { q: "Question", why: "Why it is asked", listen: "Listen for", a: "", b: "", title: "Title", text: "Text", headline: "Headline", points: "Points",
  label: "Label", stage: "Stage", low: "What 1 means", high: "What 5 means", instruction: "Instruction", story: "The story", short: "The one-line answer",
  what: "What", evidence: "Evidence", trend: "Trend", means: "What it means", name: "Name", must_be_true: "What would have to be true", do_now: "What to do now",
  action: "Action" };
const HIDDEN = new Set(["source", "url", "type", "week", "date", "view", "facts"]);

export function SectionEditor({ feature, version, onSaved }) {
  const parts = [];
  for (const o of feature.outputs) {
    const got = version.outputs[o.key] || {};
    const fixed = new Set((o.sections || []).filter((x) => x.hidden || x.code).map((x) => x.key));
    for (const [k, v] of Object.entries(got)) {
      if (fixed.has(k)) continue;
      if (v === null || v === undefined || typeof v === "number" || typeof v === "boolean") continue;
      if (["levels", "fees", "remember", "form", "reach", "headline", "sentence", "number", "stages", "stage_names", "walkaway_point", "fee", "term",
        "launch", "hours", "practice", "numbers", "monthly", "book", "left_out"].includes(k) && o.key !== "page") continue;
      if (o.key === "page" && ["sentence", "number", "left_out"].includes(k)) continue;
      parts.push({ o, k, v });
    }
  }
  return (
    <div className="space-y-6">
      <p className="text-[14.5px] text-ivory-70">Change any words. Fees, your name and the sources come from your profile and the research, so they stay exact.</p>
      {parts.map(({ o, k, v }) => <Part key={`${o.key}.${k}`} featureKey={feature.key} output={o} section={k} value={v} onSaved={onSaved} />)}
    </div>
  );
}

function Part({ featureKey, output, section, value, onSaved }) {
  const [v, setV] = useState(value);
  const [busy, setBusy] = useState(false);
  const dirty = JSON.stringify(v) !== JSON.stringify(value);
  async function save() {
    setBusy(true);
    try { await act("event.edit_section", { key: featureKey, output: output.key, section, value: v }); toast("Saved"); onSaved(); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <section className="rounded-card border border-hairline bg-panel p-4">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="text-[14px] font-bold text-ivory-70">{output.title} · {nice(section)}</h3>
        <Button size="sm" variant={dirty ? "primary" : "quiet"} disabled={!dirty} busy={busy} onClick={save}>Save</Button>
      </div>
      <Value v={v} set={setV} />
    </section>
  );
}

const nice = (k) => ({ script: "Text", story: "The story", glance: "At a glance", changed: "Recently", find_out: "To find out", openings: "Openings" }[k]
  || k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase()));

function Value({ v, set, label }) {
  if (typeof v === "string") {
    const long = v.length > 70;
    return (
      <label className="block">{label && <span className="mb-1 block text-[12.5px] font-bold text-ivory-70">{label}</span>}
        {long ? <Textarea value={v} rows={Math.min(8, Math.ceil(v.length / 70) + 1)} onChange={(e) => set(e.target.value)} className="text-[15.5px] leading-relaxed" />
          : <Input value={v} onChange={(e) => set(e.target.value)} />}</label>
    );
  }
  if (Array.isArray(v)) {
    return (
      <div className="space-y-3">
        {label && <span className="block text-[12.5px] font-bold text-ivory-70">{label}</span>}
        {v.map((x, i) => (
          <div key={i} className={cx(typeof x === "object" && x !== null && "rounded-input border border-hairline p-3")}>
            {Array.isArray(x)
              ? <div className="grid gap-2 sm:grid-cols-2">{x.map((c, j) => <Input key={j} aria-label={`Cell ${j + 1}`} value={c} onChange={(e) => { const r = [...x]; r[j] = e.target.value; const b = [...v]; b[i] = r; set(b); }} />)}</div>
              : <Value v={x} set={(nv) => { const b = [...v]; b[i] = nv; set(b); }} />}
          </div>
        ))}
      </div>
    );
  }
  if (v && typeof v === "object") {
    return (
      <div className="space-y-2.5">
        {Object.entries(v).filter(([k]) => !HIDDEN.has(k)).map(([k, x]) => (
          <Value key={k} v={x} label={LABEL[k] ?? nice(k)} set={(nv) => set({ ...v, [k]: nv })} />
        ))}
      </div>
    );
  }
  return null;
}
