import { useState } from "react";
import { INSPO } from "@/constants/testIds";
import { earlyFields } from "@/lib/earlyFields";
import { SAMPLE } from "@/config/occasions";
import { WeddingNames } from "@/components/maker/WeddingFields";

const WEDDINGS = ["indian_wedding", "us_wedding"];

// While the looks are painted, the host can already write the name (two names for a wedding) and the tagline.
export const EarlyFields = ({ occasion }) => {
  const [f, setF] = useState(() => ({ title: "", line: "", ...earlyFields.get() }));
  const put = (next) => { setF(next); earlyFields.set(next); };
  const set = (k, max) => (e) => put({ ...f, [k]: e.target.value.slice(0, max) });
  const sample = SAMPLE[occasion] || SAMPLE.house_party;
  const wedding = WEDDINGS.includes(occasion);
  return (
    <div className="early-fields" data-testid={INSPO.earlyFields}>
      <p className="mono-label">while you wait</p>
      {wedding ? <WeddingNames title={f.title} onChange={(title) => put({ ...f, title })}
        ids={{ a: "early-title", b: "early-title-b" }} testIds={{ a: INSPO.earlyTitle, b: "inspo-early-title-b" }} /> : <>
        <label className="mono-label" htmlFor="early-title">{occasion === "birthday" ? "whose birthday" : "party name"}</label>
        <input id="early-title" className="ink-input" value={f.title} onChange={set("title", 40)} placeholder={sample.title} data-testid={INSPO.earlyTitle} />
      </>}
      <label className="mono-label" htmlFor="early-line">tagline</label>
      <input id="early-line" className="ink-input" value={f.line} onChange={set("line", 90)} placeholder={sample.line} data-testid={INSPO.earlyLine} />
    </div>
  );
};
