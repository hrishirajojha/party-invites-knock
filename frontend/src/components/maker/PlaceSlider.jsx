import { useLayoutEffect, useRef } from "react";

const STOPS = [0, 50, 100];
const PULL = 7;
const clamp = (v) => Math.min(100, Math.max(0, v));

// A horizontal slider that reports every move instantly and eases into top/middle/bottom-style stops on release.
export const PlaceSlider = ({ label, name, value, onMove, onCommit, stopNames, testId, mark }) => {
  const root = useRef(null);
  const live = useRef(value);
  const dragging = useRef(false);
  const near = useRef(null);
  const text = (v) => {
    const stop = STOPS.findIndex((s) => Math.abs(s - v) < 1);
    return stop >= 0 ? stopNames[stop] : `${Math.round(v)} percent`;
  };
  const paint = (v) => {
    live.current = v;
    const el = root.current;
    if (!el) return;
    el.style.setProperty("--v", v);
    el.setAttribute("aria-valuenow", Math.round(v));
    el.setAttribute("aria-valuetext", text(v));
  };
  useLayoutEffect(() => { if (!dragging.current) paint(value); }, [value]); // eslint-disable-line react-hooks/exhaustive-deps

  const move = (v) => {
    paint(v);
    const stop = STOPS.find((s) => Math.abs(s - v) < 1.5) ?? null;
    if (stop !== null && stop !== near.current) navigator.vibrate?.(8);
    near.current = stop;
    onMove(v);
  };
  const fromPointer = (e) => {
    const r = root.current.getBoundingClientRect();
    return clamp(((e.clientX - r.left - 22) / (r.width - 44)) * 100);
  };
  const settle = () => {
    const from = live.current;
    const to = STOPS.find((s) => Math.abs(s - from) < PULL) ?? from;
    if (to === from) { onCommit(from); return; }
    const t0 = performance.now();
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 200);
      const e = 1 - (1 - k) ** 3;
      move(from + (to - from) * e);
      if (k < 1) requestAnimationFrame(step); else onCommit(to);
    };
    requestAnimationFrame(step);
  };
  const onKey = (e) => {
    const d = { ArrowRight: 2, ArrowUp: 2, ArrowLeft: -2, ArrowDown: -2, PageUp: 10, PageDown: -10 }[e.key];
    let v = d !== undefined ? clamp(live.current + (e.shiftKey ? d * 5 : d)) : e.key === "Home" ? 0 : e.key === "End" ? 100 : null;
    if (v === null) return;
    e.preventDefault();
    move(v);
    onCommit(v);
  };
  return (
    <div className="place-slider">
      <span className="mono-label place-label" aria-hidden="true">{label}</span>
      <div ref={root} className="place-track" role="slider" tabIndex={0} aria-label={name} aria-valuemin={0} aria-valuemax={100}
        data-testid={testId} onKeyDown={onKey}
        onPointerDown={(e) => { root.current.setPointerCapture(e.pointerId); dragging.current = true; move(fromPointer(e)); }}
        onPointerMove={(e) => { if (dragging.current) move(fromPointer(e)); }}
        onPointerUp={() => { if (dragging.current) { dragging.current = false; settle(); } }}
        onPointerCancel={() => { if (dragging.current) { dragging.current = false; settle(); } }}>
        <span className="place-rail"><span className="place-fill" /></span>
        {mark != null && <span className="place-mark" style={{ "--m": mark }} title="where the look was designed" data-testid={`${testId}-original-mark`} />}
        <span className="place-thumb" />
      </div>
      <div className="place-stops mono-label" aria-hidden="true">{stopNames.map((s) => <span key={s}>{s}</span>)}</div>
    </div>
  );
};
