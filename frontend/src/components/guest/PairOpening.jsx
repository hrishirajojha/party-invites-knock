import { dockSongBy } from "@/lib/songPlayer";
import { useEffect, useRef, useState } from "react";
import { artUrl } from "@/lib/api";
import { GUEST } from "@/constants/testIds";
import { loadSound, playSound } from "@/lib/doorSound";

const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const pct = (v) => `${v}%`;
const rect = (a) => ({ left: pct(a.x), top: pct(a.y), width: pct(a.w), height: pct(a.h) });
// a piece of a full-frame photo, placed exactly where it sits in the photo
const crop = (src, a) => ({
  ...rect(a), backgroundImage: `url(${src})`, backgroundSize: `${(100 / a.w) * 100}% ${(100 / a.h) * 100}%`,
  backgroundPosition: `${a.w < 100 ? (a.x / (100 - a.w)) * 100 : 0}% ${a.h < 100 ? (a.y / (100 - a.h)) * 100 : 0}%`,
});
// when each effect switches stage (ms after the tap): moving, open, invite forward, done; all under 2 s
const TIMES = { doors: [0, 900, 1100, 1800], blanket: [0, 1000, 1150, 1850], envelope: [180, 800, 950, 1750],
  gift: [0, 520, 900, 1750], cork: [0, 260, 700, 1600] };
const FROM = { doors: "scale(0.5)", blanket: "scale(0.55) rotateX(28deg)", envelope: "translateY(22%) scale(0.5)", gift: "translateY(28%) scale(0.4)", cork: "translateY(60%) scale(0.6)" };

const Confetti = () => (
  <div className="pop-confetti" aria-hidden="true">
    {Array.from({ length: 28 }, (_, i) => (
      <i key={i} style={{ "--a": `${(i * 47) % 160 - 80}deg`, "--r": `${28 + ((i * 13) % 30)}vh`, "--t": `${(i % 7) * 40}ms`, "--s": `${0.5 + (i % 3) * 0.25}` }} />
    ))}
  </div>
);

// the first letter of each name ("Mary Ann & James" -> M&J, "Élodie & Jo" -> É&J)
const initialsOf = (title = "") => title.split(" & ").map((n) => (n.trim().match(/\p{L}/u) || [""])[0].toUpperCase()).filter(Boolean).join("&");

const Parts = ({ o, closed, open, title, ready }) => {
  const [part, tap] = o.text_areas;
  if (o.effect === "doors") {
    const half = { ...part, w: part.w / 2 };
    // the closed photo under the leaves, so the whole closed scene shows before the open photo is in
    return <><div className="pair-closed" style={{ backgroundImage: `url(${closed})` }} />{ready && <img className="pair-open" src={open} alt="" draggable={false} />}<div className="pair-3d">
      <div className="pair-leaf leaf-l" style={crop(closed, half)} />
      <div className="pair-leaf leaf-r" style={crop(closed, { ...half, x: part.x + part.w / 2 })} />
    </div></>;
  }
  if (o.effect === "blanket") {
    const to = o.open_area || part;
    return <>
      <div className="pair-closed" style={{ backgroundImage: `url(${closed})` }} />
      {ready && <><div className="blanket-grass" style={{ backgroundImage: `url(${open})`, clipPath: `polygon(evenodd, 0 0, 100% 0, 100% 100%, 0 100%, 0 0, ${to.x}% ${to.y}%, ${to.x + to.w}% ${to.y}%, ${to.x + to.w}% ${to.y + to.h}%, ${to.x}% ${to.y + to.h}%, ${to.x}% ${to.y}%)` }} />
      <div className="blanket-reveal" style={{ ...crop(open, to), "--x0": pct(((part.x - to.x) / to.w) * 100), "--y0": pct(((part.y - to.y) / to.h) * 100),
        "--x1": pct(((to.x + to.w - part.x - part.w) / to.w) * 100), "--y1": pct(((to.y + to.h - part.y - part.h) / to.h) * 100),
        "--mx": pct(((to.x + to.w - (part.x + part.w)) / to.w) * 50) }} /></>}
      <div className="pair-3d"><div className="blanket-flap" style={crop(closed, part)} /></div>
    </>;
  }
  if (o.effect === "envelope") {
    const fold = o.line ?? part.y + part.h;
    const seal = { left: pct(tap.x + tap.w / 2), top: pct(tap.y + tap.h / 2) };
    return <>
      <div className="env-sheet" style={{ height: pct(fold), backgroundImage: `url(${open})` }} />
      <div className="pair-3d">
        <div className="env-flap" style={{ ...crop(open, { ...part, h: fold - part.y }), transformOrigin: "50% 100%" }} />
      </div>
      <span className="env-initials" style={seal} data-testid={GUEST.sealInitials}><b>{initialsOf(title)}</b><b>{initialsOf(title)}</b></span>
      <svg className="env-crack" style={{ ...seal, width: pct(tap.w) }} viewBox="0 0 40 40" aria-hidden="true"><path d="M2 21 L10 18 L15 23 L22 17 L28 22 L38 19" /></svg>
    </>;
  }
  if (o.effect === "gift") return <>
    <div className="pair-closed" style={{ backgroundImage: `url(${closed})` }} />
    <div className="pair-3d"><div className="gift-lid" style={crop(closed, part)} /></div>
    <div className="gift-bow" style={crop(closed, tap)} />
    <div className="gift-light" style={{ "--gx": pct(tap.x + tap.w / 2), "--gy": pct(part.y + part.h) }} />
  </>;
  return <>
    <div className="pair-closed" style={{ backgroundImage: `url(${closed})` }} />
    <div className="cork" style={crop(closed, part)} />
    <div className="cork-burst" style={{ left: pct(part.x + part.w / 2), top: pct(part.y) }}><span className="foam" /><Confetti /></div>
  </>;
};

// one opening for the host's photo pairs: the closed photo, a moving part in 3D, the open photo behind it, the invite forward
export const PairOpening = ({ opening: o, children, onOpened, onTap, title, ready = true }) => {
  const [stage, setStage] = useState("closed");
  const [calm, setCalm] = useState(false);
  const done = useRef(false);
  const closed = artUrl(o.image_url), open = artUrl(o.out_url);
  useEffect(() => { const i = new Image(); i.src = open; if (o.sound_url) loadSound(artUrl(o.sound_url)); }, [open, o.sound_url]);
  // a tap is never ignored: before the open photo is in, the sound and song start and the opening follows the moment it is
  const [pending, setPending] = useState(false);
  const run = () => {
    const rm = reduced();
    const [move, opened, enter, end] = rm ? [0, 0, 300, 800] : TIMES[o.effect];
    setCalm(rm);
    setStage("tap");
    dockSongBy(enter);
    setTimeout(() => setStage("go"), move);
    setTimeout(() => setStage("open"), opened);
    setTimeout(() => setStage("enter"), enter);
    setTimeout(() => { if (!done.current) { done.current = true; onOpened(); } }, end);
  };
  const go = () => {
    if (stage !== "closed" || pending) return;
    onTap?.();
    // the envelope's flap lifts a moment after the seal is pressed; every other part moves on the tap
    if (o.sound_url) playSound(artUrl(o.sound_url), 0.7, o.effect === "envelope" && !reduced() && ready ? TIMES.envelope[0] : 0);
    try { navigator.vibrate?.(20); } catch { /* not every phone can */ }
    if (ready) run(); else setPending(true);
  };
  useEffect(() => { if (pending && ready) { setPending(false); run(); } }, [pending, ready]); // eslint-disable-line react-hooks/exhaustive-deps
  const start = useRef(null);
  const [, tap] = o.text_areas;
  return (
    <div className="door-wrap">
      <div className={`door-stage pair-stage fx-${o.effect} is-${stage} ${calm ? "rm" : ""} ${pending ? "is-pending" : ""}`} data-testid={GUEST.pair} data-stage={stage} data-pending={pending || undefined}>
        <div className="door-inner" style={{ "--fx": 50 }}>
          {o.effect !== "doors" && (ready || o.effect === "envelope") && <img className="pair-open" src={open} alt="" draggable={false} />}
          <Parts o={o} closed={closed} open={open} title={title} ready={ready} />
          <div className="door-invite" style={{ "--from": FROM[o.effect] }}>{children}</div>
          <button type="button" className="pair-tap" style={rect(tap)} aria-label="open the invite" data-testid={GUEST.pairTap} onClick={go}
            onPointerDown={(e) => { start.current = e.clientY; }}
            onPointerMove={(e) => { if (o.effect === "doors" && start.current != null && e.clientY - start.current > 24) { start.current = null; go(); } }} />
        </div>
      </div>
      <p className={`door-hint ${stage !== "closed" || pending ? "is-gone" : ""}`} data-testid="guest-opening-hint">{HINT[o.effect]}</p>
    </div>
  );
};

const HINT = { doors: "pull the tassel to open", blanket: "tap the blanket to unfold it", envelope: "tap the seal to open",
  gift: "tap the bow to open", cork: "tap the cork to pop it" };
