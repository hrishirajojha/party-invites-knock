import { useRef, useState } from "react";
import { artUrl } from "@/lib/api";
import { GUEST } from "@/constants/testIds";

const SWING_MS = 1150;
const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// The door art covers the invite; tapping the bell swings it open on its hinge.
export const DoorOpening = ({ opening, children, onOpened }) => {
  const [open, setOpen] = useState(false);
  const done = useRef(false);
  const zone = opening.text_areas[0];
  const ring = () => {
    if (open) return;
    setOpen(true);
    setTimeout(() => { if (!done.current) { done.current = true; onOpened(); } }, reduced() ? 250 : SWING_MS);
  };
  return (
    <div className="door-wrap">
      <div className="door-stage" data-testid={GUEST.door}>
        <div className="door-inner">
        <div className="door-behind">{children}</div>
        <div className={`door-leaf ${open ? "is-open" : ""}`}>
          <img src={artUrl(opening.image_url)} alt="A closed front door" draggable={false} />
        </div>
        <button type="button" className="door-bell" aria-label="ring the doorbell" onClick={ring}
          style={{ left: `${zone.x}%`, top: `${zone.y}%`, width: `${zone.w}%`, height: `${zone.h}%` }}
          data-testid={GUEST.bell} />
        </div>
      </div>
      <p className={`door-hint ${open ? "is-gone" : ""}`}>ring the bell to come in</p>
    </div>
  );
};

export const PlainOpening = ({ children, onOpened }) => (
  <div className="door-wrap">
    <div className="door-stage">{children}</div>
    <button type="button" className="pill pill-ink door-plain" onClick={onOpened} data-testid={GUEST.openPlain}>open the invite</button>
  </div>
);
