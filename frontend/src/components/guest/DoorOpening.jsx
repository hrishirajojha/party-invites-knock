import { useEffect, useRef, useState } from "react";
import { artUrl } from "@/lib/api";
import { GUEST } from "@/constants/testIds";
import { CHIME_MS, DONG_MS, loadDoorSounds, playDoorSound } from "@/lib/doorSound";

// the door starts to swing on the "dong"; the invite opens only after the chime has finished
const T_OPEN = DONG_MS, T_ENTER = DONG_MS + 740, T_DONE = Math.max(DONG_MS + 1320, CHIME_MS + 60);
const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const pct = (v) => `${v}%`;
const rect = (a) => ({ left: pct(a.x), top: pct(a.y), width: pct(a.w), height: pct(a.h) });

// The photo stays as the wall; the door leaf is the same photo cropped to the door, turned in 3D on its left hinge.
const Leaf = ({ src, door }) => (
  <div className="leaf" style={rect(door)}>
    <div className="leaf-front" style={{
      backgroundImage: `url(${src})`,
      backgroundSize: `${(100 / door.w) * 100}% ${(100 / door.h) * 100}%`,
      backgroundPosition: `${door.w < 100 ? (door.x / (100 - door.w)) * 100 : 0}% ${door.h < 100 ? (door.y / (100 - door.h)) * 100 : 0}%`,
    }} />
    <div className="leaf-glint" />
    <div className="leaf-shade" />
    <div className="leaf-edge" />
  </div>
);

export const DoorOpening = ({ opening, children, onOpened }) => {
  const [stage, setStage] = useState("closed");
  const done = useRef(false);
  const [door, box] = opening.text_areas.length > 1 ? opening.text_areas : [{ x: 0, y: 0, w: 100, h: 100 }, opening.text_areas[0]];
  const bell = opening.bell || { x: box.x + box.w / 2, y: box.y + box.h / 2, d: box.w };
  useEffect(() => { loadDoorSounds(); }, []);
  const src = artUrl(opening.image_url);
  const inner = useRef(null);
  // hand the invite's last position to the full-screen invite, so it slides into place instead of jumping
  const finish = () => { if (!done.current) { done.current = true; onOpened(inner.current?.getBoundingClientRect().left ?? null); } };
  const ring = () => {
    if (stage !== "closed") return;
    playDoorSound("chime", 0.8);
    try { navigator.vibrate?.(30); } catch { /* not every phone can */ }
    setStage("ring");
    if (reduced()) { setTimeout(() => setStage("fade"), T_OPEN); setTimeout(finish, T_DONE); return; }
    setTimeout(() => { setStage("open"); playDoorSound("door", 0.28); }, T_OPEN);
    setTimeout(() => setStage("enter"), T_ENTER);
    setTimeout(finish, T_DONE);
  };
  // the invite starts as a small card in the doorway and comes forward to fill the screen
  const s = door.h / 100;
  const from = `translate(${door.x + door.w / 2 - 50}%, ${door.y + door.h / 2 - 50}%) scale(${s})`;
  // on tall phones the photo is cropped at the sides; keep the door and the bell both in view
  const fx = Math.min(59, Math.max(41, (door.x + bell.x + bell.d / 2) / 2));
  const at = { left: pct(bell.x), top: pct(bell.y) };
  return (
    <div className="door-wrap">
      <div className={`door-stage is-${stage}`} data-testid={GUEST.door} data-stage={stage}>
        <div className="door-inner" ref={inner} style={{ "--fx": fx }}>
          <img className="door-wall" src={src} alt="A closed walnut door" draggable={false} />
          <div className="doorway" style={rect(door)}><div className="doorway-shadow" /></div>
          <div className="door-spill" style={{ left: pct(door.x), top: pct(door.y + door.h), width: pct(door.w) }} />
          <div className="door-3d"><Leaf src={src} door={door} /></div>
          <div className="door-invite" style={{ "--from": from }}>{children}</div>
          <span className="bell-glow" style={{ ...at, width: pct(bell.d * 1.3) }} data-testid={GUEST.bellGlow} />
          <button type="button" className="door-bell" aria-label="ring the doorbell" onClick={ring}
            style={{ ...at, width: `max(44px, ${pct(bell.d * 1.3)})` }} data-testid={GUEST.bell} />
        </div>
      </div>
      <p className={`door-hint ${stage !== "closed" ? "is-gone" : ""}`}>ring the bell to come in</p>
    </div>
  );
};

export const PlainOpening = ({ children, onOpened }) => (
  <div className="door-wrap">
    <div className="door-stage">{children}</div>
    <button type="button" className="pill pill-ink door-plain" onClick={onOpened} data-testid={GUEST.openPlain}>open the invite</button>
  </div>
);

// When no opening is set up: a plain closed card in the artwork's own colour, never the invite behind a button.
export const ClosedCard = ({ title, theme, onOpened }) => {
  const [going, setGoing] = useState(false);
  const open = () => {
    if (going) return;
    setGoing(true);
    const quick = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setTimeout(onOpened, quick ? 0 : 450);
  };
  return (
    <button type="button" className={`closed-card ${going ? "is-going" : ""}`} onClick={open} data-testid={GUEST.openPlain}
      style={{ background: theme?.details_bg, color: theme?.details_ink }}>
      <span className="closed-card-title" data-testid={GUEST.closedTitle}>{title}</span>
      <span className="closed-card-tap">tap to open</span>
    </button>
  );
};
