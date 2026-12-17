import { useEffect, useRef, useState } from "react";
import { areaSpace, fontCss, fromServer, layoutArea, placeLines } from "@/lib/fit";

// Re-measure once web fonts arrive so wrapping matches the downloaded image.
export const useFontsTick = () => {
  const [, setTick] = useState(0);
  useEffect(() => {
    if (!document.fonts) return undefined;
    const bump = () => setTick((t) => t + 1);
    document.fonts.ready.then(bump);
    document.fonts.addEventListener("loadingdone", bump);
    return () => document.fonts.removeEventListener("loadingdone", bump);
  }, []);
};

const useWidth = (ref) => {
  const [w, setW] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return w;
};

// A torn paper edge: small, steady wobbles along every side (the same shape each time for the same size).
const torn = (w, h) => {
  let seed = Math.round(w * 7 + h * 13) || 1;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const d = Math.max(1.2, Math.min(w, h) * 0.04), n = 26, pts = [];
  const side = (fx, fy) => { for (let i = 0; i < n; i += 1) pts.push(fx(i / n, (rnd() - 0.2) * d)); };
  side((t, o) => [t * w, o]);
  side((t, o) => [w - o, t * h]);
  side((t, o) => [w - t * w, h - o]);
  side((t, o) => [o, h - t * h]);
  return `polygon(${pts.map(([x, y]) => `${x.toFixed(1)}px ${y.toFixed(1)}px`).join(",")})`;
};

// Wide-spaced details; a centred line is nudged by one space so the trailing gap doesn't pull it left.
const tracking = (l, centred) => (l.track ? { letterSpacing: `${l.track}em`, textIndent: centred ? `${l.track}em` : undefined } : {});

// A designed space keeps its own tilt and, for a calm details area, its own paper.
const Space = ({ L, lines, tilt, paper }) => {
  const [ax, ay, aw, ah] = L.box;
  return (
    <div className="inv-space" style={{ transform: tilt ? `rotate(${tilt}deg)` : undefined, transformOrigin: `${ax + aw / 2}px ${ay + ah / 2}px` }}>
      {paper && <div className="inv-plate inv-paper" style={{ left: ax, top: ay, width: aw, height: ah, background: paper, "--paper-c": paper }} />}
      {lines.map((l, i) => (
        // centred by the browser on the space's own axis, so small font-width differences never shift a line
        <div key={i} className={`inv-text inv-${l.kind}`} style={{
          left: ax + L.padX, width: L.iw, textAlign: "center", top: l.y, height: l.step, lineHeight: `${l.step}px`,
          font: fontCss(l.family, l.italic, l.size, l.heavy), color: l.color, ...tracking(l, true),
        }}>{l.text}</div>
      ))}
    </div>
  );
};

const Area = ({ L, lines, template, space, area }) => {
  if (space) return <Space L={L} lines={lines} tilt={area.tilt} paper={area.plate} />;
  const [ax, ay, aw, ah] = L.box;
  const plate = template.plate;
  const fit = plate && template.plate_fit;
  const hug = plate && template.move;  // a paper panel hugging the moved block, equal padding all round
  const bw = L.widest + 0.14 * aw;
  const bx = template.align === "left" ? ax : template.align === "right" ? ax + aw - bw : ax + (aw - bw) / 2;
  return (
    <>
      <div className="inv-area" style={{ left: ax, top: ay, width: aw, height: ah, background: plate && !fit && !hug ? plate : "transparent" }} />
      {hug && <div className="inv-plate inv-paper" style={{ left: ax, top: ay, width: aw, height: ah, background: plate, clipPath: torn(aw, ah) }} />}
      {fit && !hug && <div className="inv-plate" style={{ left: bx, top: L.top - 0.05 * aw, width: bw, height: L.total + 0.1 * aw, background: plate }} />}
      {lines.map((l, i) => (
        <div key={i} className={`inv-text inv-${l.kind}`} style={{
          left: l.x, top: l.y, height: l.step, lineHeight: `${l.step}px`, font: fontCss(l.family, l.italic, l.size, l.heavy), color: l.color, ...tracking(l, false),
        }}>{l.text}</div>
      ))}
    </>
  );
};

const local = (v, content, i, n, a, W, H, align, bold, valign, move, widen, space) => {
  const L = layoutArea(v, content, i, n, [a.x / 100 * W, a.y / 100 * H, a.w / 100 * W, a.h / 100 * H], W, H, bold, valign, move, widen, space);
  return { L, lines: placeLines(L, space ? "center" : align) };
};

// Live HTML text laid over the artwork. `layout` is the server's fitted layout; without it we fit locally the same way.
export const InviteText = ({ template, variantIndex = 0, areas, content, layout }) => {
  const ref = useRef(null);
  const W = useWidth(ref);
  useFontsTick();
  const v = template.variants[variantIndex] || template.variants[0];
  const list = areas || template.text_areas;
  const H = (W * 16) / 9;
  return (
    <div className="inv-layer inv-move" ref={ref}>
      {W > 0 && list.map((a, i) => (
        <Area key={i} template={template} space={areaSpace(template, i)} area={a} {...(layout?.[i] ? fromServer({ ...layout[i], align: areaSpace(template, i) ? "center" : template.align }, W)
          : local(v, content, i, list.length, a, W, H, template.align, template.kind === "custom", template.valign, template.move, !template.text_w, areaSpace(template, i)))} />
      ))}
    </div>
  );
};
