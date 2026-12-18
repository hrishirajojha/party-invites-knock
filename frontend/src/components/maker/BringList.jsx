import { useRef, useState } from "react";
import { Check, Plus, X } from "lucide-react";
import { MAKER } from "@/constants/testIds";

const KINDS = {
  bring: { label: "what to bring (optional)", hint: "guests can claim one item each", ph: "ice, a speaker, chips…", max: 15, ids: (i) => i },
  meals: { label: "meal choices (optional)", hint: "guests who are coming pick one", ph: "chicken, fish, vegetarian…", max: 6, ids: (i) => `meal-${i}` },
  carry: { label: "what to carry (optional)", hint: "every guest sees this list", ph: "sunscreen, a hat, a mat…", max: 12, ids: (i) => `carry-${i}` },
};

// adds typed text (one or several comma-separated items) to a list, skipping repeats and anything past the limit
export const mergeItems = (items, text, max) => {
  const out = [...items];
  for (const raw of text.split(",")) {
    const v = raw.trim().slice(0, 40);
    if (v && out.length < max && !out.some((i) => i.toLowerCase() === v.toLowerCase())) out.push(v);
  }
  return out;
};
export const BRING_MAX = Object.fromEntries(Object.entries(KINDS).map(([k, v]) => [k, v.max]));

// a blur caused by pressing a button waits for the release, so the list growing can't move that button away mid-tap
let held = false;
if (typeof window !== "undefined") {
  window.addEventListener("pointerdown", () => { held = true; }, true);
  for (const ev of ["pointerup", "pointercancel"]) window.addEventListener(ev, () => { held = false; }, true);
}
const afterRelease = (fn) => {
  if (!held) return void setTimeout(fn, 0);
  let done = false;
  const run = () => { if (!done) { done = true; setTimeout(fn, 0); } };
  for (const ev of ["pointerup", "pointercancel"]) window.addEventListener(ev, run, { once: true });
};

export const BringList = ({ items, onChange, kind = "bring", drafts, none, onNone }) => {
  const k = KINDS[kind];
  const tid = (a, b) => (kind === "bring" ? a : b);
  const [draft, setDraftState] = useState("");
  const latest = useRef({});
  latest.current.items = items;
  const setDraft = (v) => { setDraftState(v); latest.current.draft = v; if (drafts) drafts.current[kind] = v; };
  const commit = (text) => {
    if (text.trim()) { onChange(mergeItems(latest.current.items, text, k.max)); onNone?.(false); }
    setDraft("");
  };
  const type = (v) => {
    const cut = v.lastIndexOf(",");
    if (cut < 0) return setDraft(v);
    onChange(mergeItems(items, v.slice(0, cut), k.max));
    if (v.slice(0, cut).trim()) onNone?.(false);
    setDraft(v.slice(cut + 1).trimStart());
  };
  const paste = (e) => {
    const text = e.clipboardData.getData("text");
    if (!text.includes(",")) return;
    e.preventDefault();
    commit(draft + text);
  };
  return (
    <div className="field" data-testid={tid("bring-field", `${kind}-field`)}>
      <label className="mono-label" htmlFor={`f-${kind}`}>{k.label}</label>
      <p className="bring-tip" data-testid={tid("bring-enter-hint", `${kind}-enter-hint`)}>press enter after each item</p>
      {onNone && (
        <button type="button" className={`chip chip-none${none ? " is-on" : ""}`} aria-pressed={!!none}
          onClick={() => { const on = !none; onNone(on); if (on) { onChange([]); setDraft(""); } }} data-testid="bring-none-chip">
          {none && <Check size={14} aria-hidden="true" />} nothing, just yourselves
        </button>
      )}
      <div className="inline-row">
        <input id={`f-${kind}`} className="ink-input" value={draft} maxLength={200} placeholder={k.ph}
          onChange={(e) => type(e.target.value)} onPaste={paste} onBlur={() => afterRelease(() => commit(latest.current.draft || ""))}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); commit(draft); } }} data-testid={tid(MAKER.bringInput, "field-carry-input")} />
        <button type="button" className="pill icon-pill" onClick={() => commit(draft)} aria-label="add item" data-testid={tid(MAKER.bringAdd, "field-carry-add")}>
          <Plus size={18} />
        </button>
      </div>
      <div className="chips" data-testid={tid("bring-chips", `${kind}-chips`)}>
        {items.map((it, i) => (
          <span key={it} className="chip" data-testid={MAKER.bringItem(k.ids(i))}>
            {it}
            <button type="button" aria-label={`remove ${it}`} onClick={() => onChange(items.filter((x) => x !== it))}
              data-testid={MAKER.bringRemove(k.ids(i))}><X size={14} /></button>
          </span>
        ))}
      </div>
      <p className="field-hint">{none && kind === "bring" ? "guests will see “just bring yourselves”" : k.hint}</p>
    </div>
  );
};
