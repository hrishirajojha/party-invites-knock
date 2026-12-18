import { useState } from "react";
import { INSPO } from "@/constants/testIds";
import { earlyFields } from "@/lib/earlyFields";
import { SAMPLE } from "@/config/occasions";
import { splitNames } from "@/components/maker/WeddingFields";

const WEDDINGS = ["indian_wedding", "us_wedding"];

// While the looks are painted, the host can already write the name (two names for a wedding) and the tagline.
export const EarlyFields = ({ occasion }) => {
  const [f, setF] = useState(() => ({ title: "", line: "", ...earlyFields.get() }));
  const put = (next) => { setF(next); earlyFields.set(next); };
  const set = (k, max) => (e) => put({ ...f, [k]: e.target.value.slice(0, max) });
  const sample = SAMPLE[occasion] || SAMPLE.house_party;
  const wedding = WEDDINGS.includes(occasion);
  const [a, b] = splitNames(f.title);
  const [pa, pb] = splitNames(sample.title);
  const name = (x, y) => put({ ...f, title: y ? `${x} & ${y}` : x });
  return (
    <div className="early-fields" data-testid={INSPO.earlyFields}>
      <p className="mono-label">while you wait</p>
      {wedding ? <>
        <label className="mono-label" htmlFor="early-title">the two names</label>
        <div className="s-row wedding-names">
          <input id="early-title" className="ink-input" maxLength={20} value={a} placeholder={pa}
            onChange={(e) => name(e.target.value.replace(/&/g, ""), b)} data-testid={INSPO.earlyTitle} />
          <span className="mono-label" aria-hidden="true">&amp;</span>
          <input className="ink-input" maxLength={20} value={b} placeholder={pb} aria-label="second name"
            onChange={(e) => name(a, e.target.value.replace(/&/g, ""))} data-testid="inspo-early-title-b" />
        </div>
      </> : <>
        <label className="mono-label" htmlFor="early-title">{occasion === "birthday" ? "whose birthday" : "party name"}</label>
        <input id="early-title" className="ink-input" value={f.title} onChange={set("title", 40)} placeholder={sample.title} data-testid={INSPO.earlyTitle} />
      </>}
      <label className="mono-label" htmlFor="early-line">tagline</label>
      <input id="early-line" className="ink-input" value={f.line} onChange={set("line", 90)} placeholder={sample.line} data-testid={INSPO.earlyLine} />
    </div>
  );
};
