import { useEffect, useState } from "react";
import { GUEST } from "@/constants/testIds";
import { dockSongBy } from "@/lib/songPlayer";

export const ClosedCard = ({ title, theme, onOpened, onTap, ready = true }) => {
  const [going, setGoing] = useState(false);
  // a tap is never ignored: the card goes as soon as the invite's picture is in
  const open = () => { if (going) return; onTap?.(); setGoing(true); };
  useEffect(() => {
    if (!going || !ready) return undefined;
    const quick = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    dockSongBy(quick ? 0 : 450);
    const t = setTimeout(onOpened, quick ? 0 : 450);
    return () => clearTimeout(t);
  }, [going, ready]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <button type="button" className={`closed-card ${going ? "is-going" : ""}`} onClick={open} data-testid={GUEST.openPlain}
      style={{ background: theme?.details_bg, color: theme?.details_ink }}>
      <span className="closed-card-title" data-testid={GUEST.closedTitle}>{title}</span>
      <span className="closed-card-tap">tap to open</span>
    </button>
  );
};
