import { fontStack } from "@/lib/fonts";
import { MAKER } from "@/constants/testIds";

export const VariantPicker = ({ template, value, onChange }) => (
  <div className="variant-row" role="radiogroup" aria-label="type pairing">
    {template.variants.map((v, i) => (
      <button key={i} type="button" role="radio" aria-checked={value === i}
        className={`variant ${value === i ? "is-on" : ""}`} onClick={() => onChange(i)}
        title={`${v.display} + ${v.accent}`} data-testid={MAKER.variant(i)}>
        <span style={{ fontFamily: fontStack(v.display) }}>Aa</span>
        <em style={{ fontFamily: fontStack(v.accent) }}>aa</em>
      </button>
    ))}
  </div>
);
