import { useState } from "react";
import { Plus, X } from "lucide-react";
import { MAKER } from "@/constants/testIds";
import { Field } from "@/components/maker/Field";

export const BringList = ({ items, onChange }) => {
  const [draft, setDraft] = useState("");
  const add = () => {
    const v = draft.trim();
    if (v && !items.some((i) => i.toLowerCase() === v.toLowerCase()) && items.length < 15) onChange([...items, v]);
    setDraft("");
  };
  return (
    <Field label="what to bring (optional)" htmlFor="f-bring" hint="guests can claim one item each">
      <div className="chips">
        {items.map((it, i) => (
          <span key={it} className="chip" data-testid={MAKER.bringItem(i)}>
            {it}
            <button type="button" aria-label={`remove ${it}`} onClick={() => onChange(items.filter((x) => x !== it))}
              data-testid={MAKER.bringRemove(i)}><X size={14} /></button>
          </span>
        ))}
      </div>
      <div className="inline-row">
        <input id="f-bring" className="ink-input" value={draft} maxLength={40} placeholder="ice, a speaker, chips…"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} data-testid={MAKER.bringInput} />
        <button type="button" className="pill icon-pill" onClick={add} aria-label="add item" data-testid={MAKER.bringAdd}>
          <Plus size={18} />
        </button>
      </div>
    </Field>
  );
};
