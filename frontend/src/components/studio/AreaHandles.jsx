import { useRef } from "react";
import { STUDIO } from "@/constants/testIds";

const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

const startDrag = (e, mode, area, frame, onChange) => {
  e.preventDefault();
  e.stopPropagation();
  const rect = frame.getBoundingClientRect();
  const sx = e.clientX, sy = e.clientY;
  const move = (ev) => {
    const dx = ((ev.clientX - sx) / rect.width) * 100;
    const dy = ((ev.clientY - sy) / rect.height) * 100;
    const r = (n) => Math.round(n * 10) / 10;
    if (mode === "move") {
      onChange({ ...area, x: r(clamp(area.x + dx, 0, 100 - area.w)), y: r(clamp(area.y + dy, 0, 100 - area.h)) });
    } else {
      onChange({ ...area, w: r(clamp(area.w + dx, 4, 100 - area.x)), h: r(clamp(area.h + dy, 4, 100 - area.y)) });
    }
  };
  const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
};

// Drag a box to move a text area, drag its corner to resize. Values are % of the frame.
export const AreaHandles = ({ templateId, areas, onChange, label = "area" }) => {
  const ref = useRef(null);
  const update = (i) => (a) => onChange(areas.map((old, j) => (j === i ? a : old)));
  return (
    <div ref={ref} className="area-layer">
      {areas.map((a, i) => (
        <div key={i} className="area-box" data-testid={STUDIO.areaBox(templateId, i)}
          style={{ left: `${a.x}%`, top: `${a.y}%`, width: `${a.w}%`, height: `${a.h}%` }}
          onPointerDown={(e) => startDrag(e, "move", a, ref.current, update(i))}>
          <span className="area-tag">{label} {i + 1}</span>
          <span className="area-resize" data-testid={STUDIO.areaResize(templateId, i)}
            onPointerDown={(e) => startDrag(e, "resize", a, ref.current, update(i))} />
        </div>
      ))}
    </div>
  );
};
