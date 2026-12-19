import { dockSongBy } from "@/lib/songPlayer";
import { useEffect, useRef, useState } from "react";
import { artUrl } from "@/lib/api";
import { GUEST } from "@/constants/testIds";
import { useBlowDetector } from "@/lib/useBlowDetector";
import { loadSound, playSound, unlockAudio } from "@/lib/doorSound";

// flames go out left to right within 400 ms, smoke rises, the blown-out photo brightens in, the invite comes forward
const OUT_SPAN = 400, SMOKE_MS = 700, BRIGHT_MS = 700, ENTER_MS = 800;
const PATCH = 9; // % of the photo's width covered by each flame's blown-out patch
const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// a small circle of the blown-out photo, laid exactly over one flame
const Flame = ({ f, i, step, out }) => {
  const h = PATCH * 9 / 16;
  const left = f.x - PATCH / 2, top = f.y - h / 2;
  return (
    <div className="cake-flame" style={{ left: `${left}%`, top: `${top}%`, width: `${PATCH}%`, "--d": `${i * step}ms` }} data-testid={GUEST.cakeFlame(i)}>
      <span className="cake-patch" style={{ backgroundImage: `url(${out})`, backgroundSize: `${10000 / PATCH}% auto`,
        backgroundPosition: `${(left / (100 - PATCH)) * 100}% ${(top / (100 - h)) * 100}%` }} />
      <span className="cake-glow" />
      <span className="cake-smoke"><i /><i /><i /></span>
    </div>
  );
};

export const CakeOpening = ({ opening, children, onOpened, onTap, ready = true }) => {
  const [stage, setStage] = useState("lit");
  const done = useRef(false);
  const flames = [...(opening.flames || [])].sort((a, b) => a.x - b.x);
  const step = flames.length > 1 ? OUT_SPAN / (flames.length - 1) : 0;
  const out = artUrl(opening.out_url);
  const sound = opening.sound_url && artUrl(opening.sound_url);
  useEffect(() => { const img = new Image(); img.src = out; if (sound) loadSound(sound); }, [out, sound]);
  // a tap is never ignored: before the blown-out photo is in, the sound and song start and the candles go out the moment it is
  const [pending, setPending] = useState(false);
  const run = () => {
    const quick = reduced();
    const gone = quick ? 0 : OUT_SPAN + 120;
    setStage("blowing");
    dockSongBy(gone + (quick ? 300 : SMOKE_MS + BRIGHT_MS));
    setTimeout(() => setStage("out"), gone + (quick ? 0 : SMOKE_MS));
    setTimeout(() => setStage("enter"), gone + (quick ? 300 : SMOKE_MS + BRIGHT_MS));
    setTimeout(() => { if (!done.current) { done.current = true; onOpened(); } }, gone + (quick ? 700 : SMOKE_MS + BRIGHT_MS + ENTER_MS));
  };
  const blow = () => {
    if (stage !== "lit" || pending) return;
    onTap?.();
    if (sound) playSound(sound, 0.7);  // the first flame goes out on the blow itself
    try { navigator.vibrate?.(20); } catch { /* not every phone can */ }
    if (ready) run(); else setPending(true);
  };
  useEffect(() => { if (pending && ready) { setPending(false); run(); } }, [pending, ready]); // eslint-disable-line react-hooks/exhaustive-deps
  const mic = useBlowDetector(blow, stage === "lit" && !pending);
  const start = useRef(null);
  const down = (e) => { unlockAudio(); start.current = e.clientY; };
  const up = (e) => { if (start.current == null || start.current - e.clientY > -30) blow(); start.current = null; };
  return (
    <div className="door-wrap">
      <div className={`door-stage cake-stage is-${stage} ${pending ? "is-pending" : ""}`} data-testid={GUEST.cake} data-stage={stage} data-pending={pending || undefined}
        onPointerDown={down} onPointerUp={up} role="button" tabIndex={0} aria-label="blow out the candles"
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && blow()}>
        <div className="door-inner" style={{ "--fx": 50 }}>
          <img className="cake-photo" src={artUrl(opening.image_url)} alt="A birthday cake with lit candles" draggable={false} />
          <img className="cake-photo cake-out" src={out} alt="" draggable={false} />
          {flames.map((f, i) => <Flame key={i} f={f} i={i} step={step} out={out} />)}
          <div className="cake-light" />
          <div className="door-invite" style={{ "--from": "scale(0.42)" }}>{children}</div>
        </div>
      </div>
      <div className={`cake-hint ${stage !== "lit" || pending ? "is-gone" : ""}`} data-testid="guest-opening-hint">
        <p className="door-hint" data-testid={GUEST.cakeHint}>{mic.state === "on" ? "blow now" : "tap the cake or swipe up to blow out the candles"}</p>
        {mic.state !== "on" && (
          <button type="button" className="cake-mic" onClick={(e) => { unlockAudio(); mic.start(e); }} disabled={mic.state === "asking"} data-testid={GUEST.cakeMic}>
            {mic.state === "denied" ? "no microphone, tap the cake instead" : "or blow into your phone"}
          </button>
        )}
      </div>
    </div>
  );
};
