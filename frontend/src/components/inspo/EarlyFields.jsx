import { useState } from "react";
import { INSPO } from "@/constants/testIds";
import { earlyFields } from "@/lib/earlyFields";

// While the looks are painted, the host can already write the name and the tagline.
export const EarlyFields = () => {
  const [f, setF] = useState(() => ({ title: "", line: "", ...earlyFields.get() }));
  const set = (k, max) => (e) => { const next = { ...f, [k]: e.target.value.slice(0, max) }; setF(next); earlyFields.set(next); };
  return (
    <div className="early-fields" data-testid={INSPO.earlyFields}>
      <p className="mono-label">while you wait</p>
      <label className="mono-label" htmlFor="early-title">party name</label>
      <input id="early-title" className="ink-input" value={f.title} onChange={set("title", 40)} placeholder="Rooftop Riot" data-testid={INSPO.earlyTitle} />
      <label className="mono-label" htmlFor="early-line">tagline</label>
      <input id="early-line" className="ink-input" value={f.line} onChange={set("line", 90)} placeholder="bring your loudest laugh" data-testid={INSPO.earlyLine} />
    </div>
  );
};
