import { useState } from "react";
import { Plus, X } from "lucide-react";
import { MAKER } from "@/constants/testIds";
import { Field } from "@/components/maker/Field";

const KINDS = {
  bring: { label: "what to bring (optional)", hint: "guests can claim one item each", ph: "ice, a speaker, chips…", max: 15, ids: (i) => i },
  meals: { label: "meal choices (optional)", hint: "guests who are coming pick one", ph: "chicken, fish, vegetarian…", max: 6, ids: (i) => `meal-${i}` },
  carry: { label: "what to carry (optional)", hint: "every guest sees this list", ph: "sunscreen, a hat, a mat…", max: 12, ids: (i) => `carry-${i}` },
};

export const BringList = ({ items, onChange, kind = "bring" }) => {
  const k = KINDS[kind];
  const [draft, setDraft] = useState("");
  const add = () => {
    const v = draft.trim();
    if (v && !items.some((i) => i.toLowerCase() === v.toLowerCase()) && items.length < k.max) onChange([...items, v]);
    setDraft("");
  };
  return (
    <Field label={k.label} htmlFor={`f-${kind}`} hint={k.hint}>
      <div className="chips">
        {items.map((it, i) => (
          <span key={it} className="chip" data-testid={MAKER.bringItem(k.ids(i))}>
            {it}
            <button type="button" aria-label={`remove ${it}`} onClick={() => onChange(items.filter((x) => x !== it))}
              data-testid={MAKER.bringRemove(k.ids(i))}><X size={14} /></button>
          </span>
        ))}
      </div>
      <div className="inline-row">
        <input id={`f-${kind}`} className="ink-input" value={draft} maxLength={40} placeholder={k.ph}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} data-testid={kind === "bring" ? MAKER.bringInput : "field-carry-input"} />
        <button type="button" className="pill icon-pill" onClick={add} aria-label="add item" data-testid={kind === "bring" ? MAKER.bringAdd : "field-carry-add"}>
          <Plus size={18} />
        </button>
      </div>
    </Field>
  );
};
