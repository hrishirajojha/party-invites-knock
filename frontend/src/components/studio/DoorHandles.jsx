import { useRef } from "react";
import { STUDIO } from "@/constants/testIds";

const r1 = (n) => Math.round(Math.min(100, Math.max(0, n)) * 10) / 10;
const NAMES = ["top left", "top right", "bottom right", "bottom left"];

// drag a point; values are % of the photo so they hold at any size
const drag = (e, frame, onMove) => {
  e.preventDefault();
  e.stopPropagation();
  const box = frame.getBoundingClientRect();
  const move = (ev) => onMove(r1(((ev.clientX - box.left) / box.width) * 100), r1(((ev.clientY - box.top) / box.height) * 100));
  const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
};

// The door's four corners and the bell, fine-tuned by eye on the photo itself.
export const DoorHandles = ({ id, corners, bell, hinge, onCorners, onBell }) => {
  const ref = useRef(null);
  const pts = corners.map((c) => `${c.x},${c.y}`).join(" ");
  const hingeEdge = hinge === "left" ? [corners[0], corners[3]] : [corners[1], corners[2]];
  return (
    <div ref={ref} className="door-handles">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <polygon points={pts} />
        <line className="door-hinge-line" x1={hingeEdge[0].x} y1={hingeEdge[0].y} x2={hingeEdge[1].x} y2={hingeEdge[1].y} />
      </svg>
      {corners.map((c, i) => (
        <button key={i} type="button" className="door-corner" aria-label={`door ${NAMES[i]} corner`}
          style={{ left: `${c.x}%`, top: `${c.y}%` }} data-testid={STUDIO.doorCorner(id, i)}
          onPointerDown={(e) => drag(e, ref.current, (x, y) => onCorners(corners.map((o, j) => (j === i ? { x, y } : o))))} />
      ))}
      <button type="button" className="door-bell-handle" aria-label="bell centre"
        style={{ left: `${bell.x}%`, top: `${bell.y}%`, width: `${bell.d}%` }} data-testid={STUDIO.doorBell(id)}
        onPointerDown={(e) => drag(e, ref.current, (x, y) => onBell({ ...bell, x, y }))} />
    </div>
  );
};
