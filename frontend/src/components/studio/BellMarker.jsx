import { Slider } from "@/components/ui/slider";
import { STUDIO } from "@/constants/testIds";

const r2 = (n) => Math.round(n * 100) / 100;
const DEFAULT_D = 5;

// Click the photo to put the bell's centre there. Saved as % of the image, so it holds at any size.
export const BellMarker = ({ templateId, bell, onChange }) => {
  const place = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    onChange({ x: r2(((e.clientX - box.left) / box.width) * 100), y: r2(((e.clientY - box.top) / box.height) * 100), d: bell?.d ?? DEFAULT_D });
  };
  return (
    <div className="bell-mark-layer" onClick={place} data-testid={STUDIO.bellLayer(templateId)}>
      {bell && <span className="bell-mark" style={{ left: `${bell.x}%`, top: `${bell.y}%`, width: `${bell.d}%` }}
        data-testid={STUDIO.bellDot(templateId)}><span className="bell-mark-dot" /></span>}
      {!bell && <span className="area-tag">tap the centre of the bell</span>}
    </div>
  );
};

export const BellSize = ({ templateId, bell, onChange }) => (
  <div className="bell-size">
    <span className="mono-label">bell size</span>
    <Slider min={1} max={15} step={0.1} value={[bell?.d ?? DEFAULT_D]} disabled={!bell} aria-label="bell size"
      onValueChange={([d]) => onChange({ ...bell, d: r2(d) })} data-testid={STUDIO.bellSize(templateId)} />
    <span className="mono-label" data-testid={STUDIO.bellReadout(templateId)}>
      {bell ? `${bell.x}% · ${bell.y}% · ${bell.d}% wide` : "not marked"}
    </span>
  </div>
);
