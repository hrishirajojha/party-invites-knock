import { fontStack, fontWeight, hasItalic } from "@/lib/fonts";
import { coloursFor, usesPanel } from "@/lib/style";
import { PlaceSlider } from "@/components/maker/PlaceSlider";
import { Switch } from "@/components/ui/switch";
import { MAKER } from "@/constants/testIds";
import { Field } from "@/components/maker/Field";
import { SAMPLE } from "@/config/occasions";

const face = (family, italic) => {
  const it = italic && hasItalic(family);
  return { fontFamily: fontStack(family), fontWeight: fontWeight(family, false, it), fontStyle: it ? "italic" : "normal" };
};

// party name, tagline and details, each in its own font, set the way the invite sets them
const PairingCard = ({ p, i, on, name, onPick, sample }) => (
  <button type="button" role="radio" aria-checked={on} onClick={onPick} data-testid={MAKER.pairing(i)}
    aria-label={`Font pairing: ${p.name || p.display}`} className={`pairing ${on ? "is-on" : ""}`}>
    <span className="pairing-head" style={{ fontFamily: fontStack(p.display), textTransform: p.caps ? "uppercase" : "none",
      fontSize: (name || "").length > 22 ? "1.05rem" : (name || "").length > 14 ? "1.2rem" : undefined }}>{name}</span>
    <span className="pairing-line" style={face(p.accent, true)}>{sample.line}</span>
    {p.detail ? (
      <span className="pairing-detail is-spaced" style={face(p.detail, false)}>{sample.when.toUpperCase()}</span>
    ) : (
      <span className="pairing-detail" style={face(p.accent, true)}>{sample.when}</span>
    )}
    <span className="mono-label">{p.name || `${p.display} + ${p.accent}`}</span>
  </button>
);

const HINDI = /[\u0900-\u097F]/;

export const StyleControls = ({ meta, pick, setPick, spot, name, move, occasion }) => {
  const sample = SAMPLE[occasion] || SAMPLE.house_party;
  const panel = usesPanel(spot, pick);
  const colours = coloursFor(spot, panel);
  const togglePanel = (on) => setPick({ ...pick, panel: on, panelByHost: on, colour: coloursFor(spot, on)[0]?.hex });
  return (
    <div className="style-controls">
      <Field label="font pairing (best matches first)">
        <div className="pairing-grid" role="radiogroup">
          {meta.pairings.map((p, i) => (
            <PairingCard key={`${p.display}-${p.accent}`} p={p} i={i} on={pick.pairing === i} name={name || sample.title} sample={sample}
              onPick={() => setPick({ ...pick, pairing: i })} />
          ))}
        </div>
        {HINDI.test(name || "") && (
          <p className="field-hint pairing-hindi" data-testid={MAKER.pairingHindi}>
            these fonts have no Hindi letters, so the Hindi words use a matching Hindi font
          </p>
        )}
      </Field>
      <Field label="text position">
        <div className="place-sliders">
          <PlaceSlider label="up · down" name="move the text up or down" value={pick.y} stopNames={["top", "middle", "bottom"]}
            onMove={move.y} onCommit={move.commitY} testId={MAKER.sliderY} mark={meta.slider.start.y} />
          <PlaceSlider label="left · right" name="move the text left or right" value={pick.x} stopNames={["left", "centre", "right"]}
            onMove={move.x} onCommit={move.commitX} testId={MAKER.sliderX} mark={meta.slider.start.x} />
        </div>
        {(Math.abs(pick.x - meta.slider.start.x) >= 0.5 || Math.abs(pick.y - meta.slider.start.y) >= 0.5) && (
          <button type="button" className="link-btn back-original" onClick={move.reset} data-testid={MAKER.backToOriginal}>back to original</button>
        )}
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
      {spot.panel && (
        <div className="panel-toggle" data-testid={MAKER.panelRow}>
          <Switch id="text-panel" checked={panel} disabled={!spot.colours.length} onCheckedChange={togglePanel} data-testid={MAKER.panelSwitch} />
          <label htmlFor="text-panel">
            <span className="mono-label">paper panel behind the text</span>
            <span className="field-hint" data-testid={MAKER.panelHint}>{!spot.colours.length
              ? "needed here: no light or dark colour reads on this part of the artwork" : "optional here: light or dark text already reads"}</span>
          </label>
        </div>
      )}
    </div>
  );
};
