import { useCallback } from "react";

// Every slider move is the new position straight away: the preview redraws from it, so letting go changes nothing.
export const useTextMove = (meta, pick, setPick) => {
  const set = useCallback((axis, v) => setPick((p) => ({ ...p, [axis]: Math.round(v * 10) / 10 })), [setPick]);
  if (!meta || !pick) return { move: null };
  const move = {
    x: (v) => set("x", v),
    y: (v) => set("y", v),
    commitX: (v) => set("x", v),
    commitY: (v) => set("y", v),
    reset: () => {
      const s = meta.slider.start;
      setPick((p) => ({ ...p, x: s.x, y: s.y, panel: false, panelByHost: false, colour: null }));
    },
  };
  return { root: null, move };
};
