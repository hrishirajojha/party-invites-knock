import { useCallback, useLayoutEffect, useRef } from "react";
import { alignFor } from "@/lib/style";

// Slider moves shift the preview text with a transform (no re-render); a release commits the new spot.
export const useTextMove = (meta, pick, setPick, requestSpot) => {
  const root = useRef(null);
  const live = useRef({ x: 0, y: 0 });
  // the block's edges travel from margin to margin, so its travel is the bounds minus its own size
  const travel = (axis) => {
    const b = meta.slider.bounds, s = limits.current?.size;
    return Math.max(0, axis === "x" ? b.w - (s?.w ?? meta.slider.w) : b.h - (s?.h ?? meta.slider.h));
  };
  const limits = useRef(null);
  // how far the drawn text may shift before it would leave the artwork (3% margin), measured once per spot
  const measure = () => {
    const frame = root.current?.querySelector(".inv-move");
    if (!frame) return { x: [-100, 100], y: [-100, 100] };
    const f = frame.getBoundingClientRect();
    const parts = [...frame.querySelectorAll(".inv-text, .inv-plate")].map((e) => e.getBoundingClientRect());
    if (!parts.length) return { x: [-100, 100], y: [-100, 100] };
    const l = Math.min(...parts.map((r) => r.left)), r = Math.max(...parts.map((r2) => r2.right));
    const t = Math.min(...parts.map((r2) => r2.top)), b = Math.max(...parts.map((r2) => r2.bottom));
    const px = (v, size) => (v / size) * 100;
    const plate = frame.querySelector(".inv-paper")?.getBoundingClientRect();
    const pad = plate ? 0 : (0.035 * f.width) * 2;  // the block carries its padding even without a panel
    return {
      x: [px(f.left - l, f.width) + 3, px(f.right - r, f.width) - 3],
      y: [px(f.top - t, f.height) + 3, px(f.bottom - b, f.height) - 3],
      size: { w: px(r - l + pad, f.width), h: px(b - t + pad, f.height) },
    };
  };
  const shift = (axis, v) => {
    live.current[axis] = v;
    if (!limits.current) limits.current = measure();
    const [lo, hi] = limits.current[axis];
    const d = Math.min(Math.max(((v - pick[axis]) / 100) * travel(axis), Math.min(lo, 0)), Math.max(hi, 0));
    root.current?.style.setProperty(axis === "x" ? "--tx" : "--ty", `${d}%`);
  };
  useLayoutEffect(() => {
    root.current?.style.setProperty("--tx", "0%");
    root.current?.style.setProperty("--ty", "0%");
    if (pick) live.current = { x: pick.x, y: pick.y };
    limits.current = null;
  }, [pick?.x, pick?.y]); // eslint-disable-line react-hooks/exhaustive-deps
  const commit = useCallback((axis, v) => {
    setPick((p) => ({ ...p, [axis]: Math.round(v * 10) / 10 }));
    const at = { ...live.current, [axis]: v };
    requestSpot(at.x, at.y, true);
  }, [setPick, requestSpot]);
  if (!meta || !pick) return { root, move: null };
  const move = {
    x: (v) => {
      if (alignFor(v) !== alignFor(pick.x)) { commit("x", v); return; }  // a new third changes the alignment
      shift("x", v); requestSpot(v, live.current.y);
    },
    y: (v) => { shift("y", v); requestSpot(live.current.x, v); },
    commitX: (v) => commit("x", v),
    commitY: (v) => commit("y", v),
    reset: () => {
      const s = meta.slider.start;
      setPick((p) => ({ ...p, x: s.x, y: s.y, panel: false, panelByHost: false, colour: null }));
      requestSpot(s.x, s.y, true);
    },
  };
  return { root, move };
};
