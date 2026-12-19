import { dockSongBy } from "@/lib/songPlayer";
import { useEffect, useRef, useState } from "react";
import { artUrl } from "@/lib/api";
import { GUEST } from "@/constants/testIds";
import { CHIME_MS, DONG_MS, chimeDelay, loadChime, loadSound, playChime, playSound } from "@/lib/doorSound";

// the door starts to swing on the chime's second note; the whole opening is over in under 2 seconds
const SWING_MS = 900, ENTER_AFTER = 900, DONE_AFTER = 1500;
const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const pct = (v) => `${v}%`;
const rect = (a) => ({ left: pct(a.x), top: pct(a.y), width: pct(a.w), height: pct(a.h) });
const quad = (corners, box) => `polygon(${corners.map((c) => `${((c.x - box.x) / box.w) * 100}% ${((c.y - box.y) / box.h) * 100}%`).join(", ")})`;

// Older generated doors: the leaf is the photo itself, cropped to the door.
const PhotoLeaf = ({ src, door }) => (
  <div className="leaf-front" style={{
    backgroundImage: `url(${src})`,
    backgroundSize: `${(100 / door.w) * 100}% ${(100 / door.h) * 100}%`,
    backgroundPosition: `${door.w < 100 ? (door.x / (100 - door.w)) * 100 : 0}% ${door.h < 100 ? (door.y / (100 - door.h)) * 100 : 0}%`,
  }} />
);

// Only the door leaf moves: it turns inward on its hinge, with its thickness showing at the free edge.
const Leaf = ({ opening, src, door }) => {
  const clip = opening.corners ? quad(opening.corners, door) : undefined;
  return (
    <div className={`leaf hinge-${opening.hinge || "left"}`} style={{ ...rect(door), "--swing": `${SWING_MS}ms` }} data-testid={GUEST.doorLeaf}>
      {opening.leaf_url ? <img className="leaf-front" src={artUrl(opening.leaf_url)} alt="" draggable={false} /> : <PhotoLeaf src={src} door={door} />}
      <div className="leaf-shade" style={{ clipPath: clip }} />
      <div className="leaf-edge" style={opening.edge ? { backgroundColor: opening.edge } : undefined} />
    </div>
  );
};

export const DoorOpening = ({ opening, children, onOpened, onTap, ready = true }) => {
  const [stage, setStage] = useState("closed");
  const done = useRef(false);
  const [door, box] = opening.text_areas.length > 1 ? opening.text_areas : [{ x: 0, y: 0, w: 100, h: 100 }, opening.text_areas[0]];
  const bell = opening.bell || { x: box.x + box.w / 2, y: box.y + box.h / 2, d: box.w };
  // a door from the host's photo pair plays its own doorbell (or nothing) and opens onto the open photo
  const own = !!opening.out_url;
  const sound = opening.sound_url && artUrl(opening.sound_url);
  useEffect(() => { if (!own) loadChime(); else if (sound) loadSound(sound); }, [own, sound]);
  const src = artUrl(opening.image_url);
  const inner = useRef(null);
  // hand the invite's last position to the full-screen invite, so it slides into place instead of jumping
  const finish = () => { if (!done.current) { done.current = true; onOpened(inner.current?.getBoundingClientRect().left ?? null); } };
  const ring = () => {
    if (stage !== "closed" || !ready) return;  // not until every picture is decoded
    onTap?.();
    if (!own) playChime(); else if (sound) playSound(sound, 0.7);
    try { navigator.vibrate?.(30); } catch { /* not every phone can */ }
    setStage("ring");
    const open = own ? 200 : DONG_MS + chimeDelay();
    if (reduced()) { dockSongBy(open); setTimeout(() => setStage("fade"), open); setTimeout(finish, open + 500); return; }
    dockSongBy(open + ENTER_AFTER);
    setTimeout(() => setStage("open"), open);
    setTimeout(() => setStage("enter"), open + ENTER_AFTER);
    setTimeout(finish, own ? open + DONE_AFTER : Math.max(open + DONE_AFTER, CHIME_MS));
  };
  // the invite starts as a small card in the doorway and comes forward to fill the screen
  const s = door.h / 100;
  const from = `translate(${door.x + door.w / 2 - 50}%, ${door.y + door.h / 2 - 50}%) scale(${s})`;
  // on tall phones the photo is cropped at the sides; keep the door and the bell both in view
  const fx = Math.min(59, Math.max(41, (door.x + bell.x + bell.d / 2) / 2));
  const at = { left: pct(bell.x), top: pct(bell.y) };
  const clip = opening.corners ? quad(opening.corners, door) : undefined;
  return (
    <div className="door-wrap">
      <div className={`door-stage is-${stage}`} data-testid={GUEST.door} data-stage={stage}>
        <div className="door-inner" ref={inner} style={{ "--fx": fx }}>
          <img className={`door-wall ${own ? "door-closed-photo" : ""}`} src={src} alt="A closed front door" draggable={false} />
          {own ? <img className="door-wall" src={artUrl(opening.out_url)} alt="" draggable={false}
              style={{ clipPath: `polygon(${(opening.corners || []).map((c) => `${c.x}% ${c.y}%`).join(", ")})` }} data-testid={GUEST.doorOpenPhoto} />
            : <div className={`doorway hinge-${opening.hinge || "left"}`} style={{ ...rect(door), clipPath: clip }}><div className="doorway-glow" /><div className="doorway-shadow" /></div>}
          <div className="door-3d"><Leaf opening={opening} src={src} door={door} /></div>
          {opening.front_url && <img className="door-front" src={artUrl(opening.front_url)} alt="" draggable={false} data-testid={GUEST.doorFront} />}
          {!own && <div className="door-spill" style={{ left: pct(door.x - door.w * 0.12), top: pct(door.y + door.h - 1), width: pct(door.w * 1.24) }} />}
          <div className="door-invite" style={{ "--from": from }}>{children}</div>
          <span className="bell-glow" style={{ ...at, width: pct(bell.d * 1.7) }} data-testid={GUEST.bellGlow} />
          <button type="button" className="door-bell" aria-label="ring the doorbell" onClick={ring}
            style={{ ...at, width: `max(44px, ${pct(bell.d * 1.3)})` }} data-testid={GUEST.bell} />
        </div>
      </div>
      <p className={`door-hint ${stage !== "closed" ? "is-gone" : ""}`}>ring the bell to come in</p>
    </div>
  );
};

export const PlainOpening = ({ children, onOpened, onTap }) => (
  <div className="door-wrap">
    <div className="door-stage">{children}</div>
    <button type="button" className="pill pill-ink door-plain" onClick={() => { onTap?.(); dockSongBy(0); onOpened(); }} data-testid={GUEST.openPlain}>open the invite</button>
  </div>
);

// When no opening is set up: a plain closed card in the artwork's own colour, never the invite behind a button.
export const ClosedCard = ({ title, theme, onOpened, onTap, ready = true }) => {
  const [going, setGoing] = useState(false);
  const open = () => {
    if (going || !ready) return;
    onTap?.();
    setGoing(true);
    const quick = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    dockSongBy(quick ? 0 : 450);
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
