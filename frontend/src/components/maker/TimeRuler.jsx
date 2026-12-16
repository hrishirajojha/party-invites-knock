import { useLayoutEffect, useRef, useState } from "react";
import { MAKER } from "@/constants/testIds";

const START = 8 * 60, END = 23 * 60 + 45, STEP = 15, TICK = 16;
const COUNT = (END - START) / STEP;
const parts = (min) => {
  const h = Math.floor(min / 60), m = min % 60;
  return { clock: `${h % 12 || 12}:${String(m).padStart(2, "0")}`, half: h < 12 ? "am" : "pm" };
};
export const toHHMM = (min) => `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;
export const fromHHMM = (s) => { const [h, m] = (s || "19:00").split(":").map(Number); return h * 60 + m; };
const clampI = (i) => Math.min(COUNT, Math.max(0, i));
const QUICK = [19, 20, 21, 22];

// A radio-tuner ruler: the ticks slide under a fixed needle and settle on every quarter hour.
export const TimeRuler = ({ value, onChange }) => {
  const root = useRef(null), band = useRef(null);
  const pos = useRef((value - START) / STEP);
  const drag = useRef(null);
  const [shown, setShown] = useState(value);
  const paint = (i) => {
    pos.current = i;
    band.current?.style.setProperty("--shift", `${-i * TICK}px`);
    const min = START + Math.round(i) * STEP;
    root.current?.setAttribute("aria-valuetext", `${parts(min).clock} ${parts(min).half}`);
    setShown((s) => (s === min ? s : min));
  };
  useLayoutEffect(() => { if (!drag.current) paint((value - START) / STEP); }, [value]); // eslint-disable-line react-hooks/exhaustive-deps
  const target = useRef(null), frame = useRef(0);
  const ease = (to) => {
    cancelAnimationFrame(frame.current);  // one ease at a time, aimed at the latest target
    target.current = to;
    const from = pos.current, t0 = performance.now();
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 220), e = 1 - (1 - k) ** 3;
      paint(from + (to - from) * e);
      if (k < 1) frame.current = requestAnimationFrame(step);
      else { target.current = null; onChange(START + to * STEP); }
    };
    frame.current = requestAnimationFrame(step);
  };
  const set = (i) => { const n = clampI(i); navigator.vibrate?.(5); ease(n); };
  const down = (e) => { cancelAnimationFrame(frame.current); target.current = null; root.current.setPointerCapture(e.pointerId); drag.current = { x: e.clientX, i: pos.current, last: Math.round(pos.current) }; };
  const move = (e) => {
    const d = drag.current;
    if (!d) return;
    const i = clampI(d.i - (e.clientX - d.x) / TICK);
    if (Math.round(i) !== d.last) { d.last = Math.round(i); navigator.vibrate?.(4); }
    paint(i);
  };
  const up = () => { if (drag.current) { drag.current = null; ease(Math.round(pos.current)); } };
  const onKey = (e) => {
    const d = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key];
    if (d === undefined) return;
    e.preventDefault();
    set((target.current ?? Math.round(pos.current)) + d * (e.shiftKey ? 4 : 1));
  };
  const p = parts(shown);
  return (
    <div className="time-pick">
      <div className="answer-row quick-row">
        {QUICK.map((h) => (
          <button key={h} type="button" className={`pill ${value === h * 60 ? "pill-lime" : ""}`} onClick={() => set((h * 60 - START) / STEP)}
            data-testid={MAKER.quickTime(h)}>{h - 12} pm</button>
        ))}
      </div>
      <p className="time-big" aria-hidden="true" data-testid={MAKER.timeShown}>{p.clock}<em>{p.half}</em></p>
      <div ref={root} className="time-ruler" role="slider" tabIndex={0} aria-label="party start time" aria-valuemin={0} aria-valuemax={COUNT}
        aria-valuenow={Math.round((value - START) / STEP)} onKeyDown={onKey} onPointerDown={down} onPointerMove={move}
        onPointerUp={up} onPointerCancel={up} data-testid={MAKER.timeRuler}>
        <div ref={band} className="time-band">
          {Array.from({ length: COUNT + 1 }, (_, i) => {
            const min = START + i * STEP;
            const hour = min % 60 === 0;
            return (
              <span key={i} className={`tick ${hour ? "is-hour" : ""}`} style={{ left: i * TICK }}>
                {hour && <span className="tick-label mono-label">{parts(min).clock.replace(":00", "")}{parts(min).half}</span>}
              </span>
            );
          })}
        </div>
        <span className="time-needle" />
      </div>
    </div>
  );
};
