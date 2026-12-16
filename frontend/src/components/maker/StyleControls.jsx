import { fontStack } from "@/lib/fonts";
import { coloursFor, pickFor, usesPanel } from "@/lib/style";
import { Switch } from "@/components/ui/switch";
import { MAKER } from "@/constants/testIds";
import { Field } from "@/components/maker/Field";

const PairingCard = ({ p, i, on, name, onPick }) => (
  <button type="button" role="radio" aria-checked={on} onClick={onPick} data-testid={MAKER.pairing(i)}
    aria-label={`${p.display} heading with ${p.accent} details`} className={`pairing ${on ? "is-on" : ""}`}>
    <span className="pairing-head" style={{ fontFamily: fontStack(p.display), textTransform: p.caps ? "uppercase" : "none" }}>{name}</span>
    <span className="pairing-detail" style={{ fontFamily: fontStack(p.accent) }}>Sat 14 Feb · 9 pm</span>
    <span className="mono-label">{p.display} + {p.accent}</span>
  </button>
);

export const StyleControls = ({ meta, pick, setPick, name }) => {
  const pos = meta.positions.find((p) => p.key === pick.position);
  const choosePosition = (p) => setPick(pickFor(p, pick));
  const panel = usesPanel(pos, pick);
  const colours = coloursFor(pos, panel);
  const togglePanel = (on) => setPick({ ...pick, panel: on, colour: coloursFor(pos, on)[0]?.hex });
  return (
    <div className="style-controls">
      <Field label="font pairing (best matches first)">
        <div className="pairing-grid" role="radiogroup">
          {meta.pairings.map((p, i) => (
            <PairingCard key={`${p.display}-${p.accent}`} p={p} i={i} on={pick.pairing === i} name={name || "Your party"}
              onPick={() => setPick({ ...pick, pairing: i })} />
          ))}
        </div>
      </Field>
      <Field label="text colour" hint="only colours that stay readable on this part of the artwork">
        <div className="swatch-row" role="radiogroup">
          {colours.map((c, i) => (
            <button key={c.hex} type="button" role="radio" aria-checked={pick.colour === c.hex} data-testid={MAKER.colour(i)}
              aria-label={`text colour ${c.hex}, contrast ${c.contrast} to 1`} onClick={() => setPick({ ...pick, colour: c.hex })}
              className={`colour-pick ${pick.colour === c.hex ? "is-on" : ""}`}>
              <span className="colour-dot" style={{ background: c.hex }} />
              <span className="mono-label">{c.contrast}:1</span>
            </button>
          ))}
        </div>
      </Field>
      {pos.panel && (
        <div className="panel-toggle" data-testid={MAKER.panelRow}>
          <Switch id="text-panel" checked={panel} disabled={!pos.colours.length} onCheckedChange={togglePanel} data-testid={MAKER.panelSwitch} />
          <label htmlFor="text-panel">
            <span className="mono-label">paper panel behind the text</span>
            <span className="field-hint">{!pos.colours.length ? "needed here: no colour reads on this part of the artwork"
              : pos.panel_needed ? "on because this part of the artwork is busy or low in contrast" : "optional here"}</span>
          </label>
        </div>
      )}
      <Field label="text position" hint={meta.positions.length < 4 ? "positions over busy parts of the artwork are hidden" : null}>
        <div className="answer-row" role="radiogroup">
          {meta.positions.map((p) => (
            <button key={p.key} type="button" role="radio" aria-checked={pick.position === p.key} data-testid={MAKER.position(p.key)}
              className={`pill ${pick.position === p.key ? "pill-lime" : ""}`} onClick={() => choosePosition(p)}>{p.label}</button>
          ))}
        </div>
      </Field>
    </div>
  );
};
