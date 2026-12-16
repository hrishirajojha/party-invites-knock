import { HOST } from "@/constants/testIds";

const CHOICES = [[0, "none"], [1, "1"], [2, "2"], [3, "3"], [4, "4"], [5, "5"]];

// Optional: null means guests can bring up to 5. Tapping the chosen pill again clears it.
export const PlusLimit = ({ value, onChange, disabled }) => (
  <div className="field plus-limit" role="group" aria-labelledby="plus-limit-label">
    <span id="plus-limit-label" className="mono-label">plus-ones per guest (optional)</span>
    <div className="plus-limit-pills">
      {CHOICES.map(([n, label]) => (
        <button key={n} type="button" disabled={disabled} aria-pressed={value === n}
          className={`pill ${value === n ? "pill-lime" : ""}`} onClick={() => onChange(value === n ? null : n)}
          data-testid={HOST.plusPill(label)}>{label}</button>
      ))}
    </div>
    <p className="field-hint">leave this empty and guests can bring up to 5</p>
  </div>
);
