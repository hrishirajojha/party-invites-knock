import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { MAKER } from "@/constants/testIds";

const DAYS = 183;
const WD = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const pad = (n) => String(n).padStart(2, "0");
export const isoDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const today = () => { const t = new Date(); return new Date(t.getFullYear(), t.getMonth(), t.getDate()); };
const nextDow = (from, dow) => addDays(from, (dow - from.getDay() + 7) % 7);

const quickDays = () => {
  const t = today();
  const sat = nextDow(t, 6);
  return [["tonight", t], ["this friday", nextDow(t, 5)], ["this saturday", sat], ["next saturday", addDays(sat, 7)]];
};

// An in-page month grid, for dates further along the strip.
const MonthGrid = ({ value, onPick, first, last }) => {
  const start = value ? new Date(`${value}T00:00`) : first;
  const [view, setView] = useState(new Date(start.getFullYear(), start.getMonth(), 1));
  const lead = view.getDay();
  const count = new Date(view.getFullYear(), view.getMonth() + 1, 0).getDate();
  const canPrev = view > new Date(first.getFullYear(), first.getMonth(), 1);
  const canNext = new Date(view.getFullYear(), view.getMonth() + 1, 1) <= last;
  return (
    <div className="month-grid" data-testid={MAKER.monthGrid}>
      <div className="month-head">
        <button type="button" className="icon-pill" aria-label="previous month" disabled={!canPrev}
          onClick={() => setView(new Date(view.getFullYear(), view.getMonth() - 1, 1))} data-testid={MAKER.monthPrev}><ChevronLeft size={18} /></button>
        <span className="month-title">{MON[view.getMonth()]} <em>{view.getFullYear()}</em></span>
        <button type="button" className="icon-pill" aria-label="next month" disabled={!canNext}
          onClick={() => setView(new Date(view.getFullYear(), view.getMonth() + 1, 1))} data-testid={MAKER.monthNext}><ChevronRight size={18} /></button>
      </div>
      <div className="month-cells">
        {WD.map((w) => <span key={w} className="mono-label month-wd">{w[0]}</span>)}
        {Array.from({ length: lead }, (_, i) => <span key={`b${i}`} />)}
        {Array.from({ length: count }, (_, i) => {
          const d = new Date(view.getFullYear(), view.getMonth(), i + 1);
          const iso = isoDay(d);
          return (
            <button key={iso} type="button" disabled={d < first || d > last} onClick={() => onPick(iso)}
              className={`month-day ${iso === value ? "is-on" : ""}`} aria-label={`${WD[d.getDay()]} ${i + 1} ${MON[d.getMonth()]}`}
              data-testid={MAKER.monthDay(iso)}>{i + 1}</button>
          );
        })}
      </div>
    </div>
  );
};

// A swipeable strip of day cards, today to six months ahead.
export const DateStrip = ({ value, onChange }) => {
  const first = useMemo(today, []);
  const last = addDays(first, DAYS - 1);
  const days = useMemo(() => Array.from({ length: DAYS }, (_, i) => addDays(first, i)), [first]);
  const strip = useRef(null);
  const drag = useRef(null);
  const [grid, setGrid] = useState(false);
  // centres the chosen day inside the strip only, so the page itself never jumps
  const glide = (iso, smooth = true) => {
    const box = strip.current, el = box?.querySelector(`[data-day="${iso}"]`);
    if (!el) return;
    const b = box.getBoundingClientRect(), r = el.getBoundingClientRect();
    box.scrollTo({ left: box.scrollLeft + r.left - b.left - (b.width - r.width) / 2, behavior: smooth ? "smooth" : "auto" });
  };
  const seen = useRef(false);
  useEffect(() => { if (value) requestAnimationFrame(() => glide(value, seen.current)); seen.current = true; }, [value]); // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (iso) => { onChange(iso); navigator.vibrate?.(6); };
  const onKey = (e) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const cur = value ? new Date(`${value}T00:00`) : addDays(first, -1);
    const next = addDays(cur, step);
    if (next < first || next > last) return;
    const iso = isoDay(next);
    pick(iso);
    strip.current?.querySelector(`[data-day="${iso}"]`)?.focus({ preventScroll: true });
  };
  // mouse drag scrolls the strip on laptops; touch uses native swiping
  const down = (e) => { if (e.pointerType === "mouse") drag.current = { x: e.clientX, left: strip.current.scrollLeft, moved: false }; };
  const move = (e) => {
    const d = drag.current;
    if (!d) return;
    if (Math.abs(e.clientX - d.x) > 4) { d.moved = true; strip.current.classList.add("is-dragging"); }
    strip.current.scrollLeft = d.left - (e.clientX - d.x);
  };
  const up = () => { strip.current?.classList.remove("is-dragging"); setTimeout(() => { drag.current = null; }, 0); };
  return (
    <div className="date-pick">
      <div className="answer-row quick-row">
        {quickDays().map(([label, d]) => (
          <button key={label} type="button" className={`pill ${isoDay(d) === value ? "pill-on" : ""}`} onClick={() => pick(isoDay(d))}
            data-testid={MAKER.quickDay(label.replace(/ /g, "-"))}>{label}</button>
        ))}
      </div>
      <div ref={strip} className="day-strip" role="radiogroup" aria-label="date" onKeyDown={onKey}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={up} data-testid={MAKER.dayStrip}>
        {days.map((d) => {
          const iso = isoDay(d);
          const on = iso === value;
          return (
            <button key={iso} type="button" role="radio" aria-checked={on} data-day={iso} tabIndex={on || (!value && iso === isoDay(first)) ? 0 : -1}
              aria-label={`${WD[d.getDay()]} ${d.getDate()} ${MON[d.getMonth()]}`} className={`day-card ${on ? "is-on" : ""}`}
              onClick={() => { if (!drag.current?.moved) pick(iso); }} data-testid={MAKER.day(iso)}>
              <span className="mono-label">{WD[d.getDay()]}</span>
              <span className="day-num">{d.getDate()}</span>
              <span className="day-mon">{MON[d.getMonth()]}</span>
            </button>
          );
        })}
      </div>
      <button type="button" className="link-btn" onClick={() => setGrid((g) => !g)} aria-expanded={grid} data-testid={MAKER.laterDate}>
        {grid ? "close the calendar" : "pick a later date"}
      </button>
      {grid && <MonthGrid value={value} first={first} last={last} onPick={(iso) => { setGrid(false); pick(iso); }} />}
    </div>
  );
};
