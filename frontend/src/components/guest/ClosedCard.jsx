import { useState } from "react";
import { GUEST } from "@/constants/testIds";
import { dockSongBy } from "@/lib/songPlayer";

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
