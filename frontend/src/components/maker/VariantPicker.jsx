import { fontStack } from "@/lib/fonts";
import { MAKER } from "@/constants/testIds";

export const VariantPicker = ({ template, value, onChange }) => (
  <div className="variant-row" role="radiogroup" aria-label="type pairing">
    {template.variants.map((v, i) => (
      <button key={i} type="button" role="radio" aria-checked={value === i}
        className={`variant ${value === i ? "is-on" : ""}`} onClick={() => onChange(i)}
        aria-label={`${i === 0 ? "Main pairing" : `Alternate ${i}`}: ${v.display} headline with ${v.accent} italic`}
        title={`${v.display} + ${v.accent}`} data-testid={MAKER.variant(i)}>
        <span aria-hidden="true" style={{ fontFamily: fontStack(v.display) }}>Aa</span>
        <em aria-hidden="true" style={{ fontFamily: fontStack(v.accent) }}>aa</em>
      </button>
    ))}
  </div>
);
