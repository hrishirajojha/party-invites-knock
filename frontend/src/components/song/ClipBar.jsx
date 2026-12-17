import { useRef } from "react";
import { clock } from "@/lib/youtube";

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

// The whole song as a bar, with a window for the clip that drags like the text position sliders.
export const ClipBar = ({ dur, start, length, onMove, testId }) => {
  const root = useRef(null);
  const grab = useRef(null);
  const max = Math.max(0, dur - length);
  const at = (e) => { const r = root.current.getBoundingClientRect(); return ((e.clientX - r.left) / r.width) * dur; };
  const move = (e) => onMove(Math.round(clamp(at(e) - grab.current, 0, max)));
  const onKey = (e) => {
    const d = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10 }[e.key];
    if (d === undefined) return;
    e.preventDefault();
    onMove(clamp(start + (e.shiftKey ? d * 5 : d), 0, max));
  };
  const w = dur ? Math.min(100, (length / dur) * 100) : 100;
  return (
    <div ref={root} className="clip-bar" role="slider" tabIndex={0} aria-label="the part of the song that plays"
      aria-valuemin={0} aria-valuemax={Math.round(max)} aria-valuenow={Math.round(start)} aria-valuetext={`${clock(start)} to ${clock(start + length)}`}
      data-testid={testId} onKeyDown={onKey}
      onPointerDown={(e) => {
        root.current.setPointerCapture(e.pointerId);
        const p = at(e);
        grab.current = p >= start && p <= start + length ? p - start : length / 2;
        move(e);
      }}
      onPointerMove={(e) => { if (grab.current !== null) move(e); }}
      onPointerUp={() => { grab.current = null; }} onPointerCancel={() => { grab.current = null; }}>
      <span className="place-rail" />
      <span className="clip-window" style={{ left: `${dur ? (start / dur) * 100 : 0}%`, width: `${w}%` }} />
    </div>
  );
};
