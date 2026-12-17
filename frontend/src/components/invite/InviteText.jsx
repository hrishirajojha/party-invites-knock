import { useEffect, useRef, useState } from "react";
import { fontCss, fromServer, layoutArea, placeLines } from "@/lib/fit";

// Re-measure once web fonts arrive so wrapping matches the downloaded image.
const useFontsTick = () => {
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

const Area = ({ L, lines, template }) => {
  const [ax, ay, aw, ah] = L.box;
  const plate = template.plate;
  const fit = plate && template.plate_fit;
  const hug = plate && template.move;  // a paper panel hugging the moved block, equal padding all round
  const bw = L.widest + 0.14 * aw;
  const bx = template.align === "left" ? ax : template.align === "right" ? ax + aw - bw : ax + (aw - bw) / 2;
  return (
    <>
      <div className="inv-area" style={{ left: ax, top: ay, width: aw, height: ah, background: plate && !fit && !hug ? plate : "transparent" }} />
      {hug && <div className="inv-plate inv-paper" style={{ left: ax, top: ay, width: aw, height: ah, background: plate, "--paper-c": plate }} />}
      {fit && !hug && <div className="inv-plate" style={{ left: bx, top: L.top - 0.05 * aw, width: bw, height: L.total + 0.1 * aw, background: plate }} />}
      {lines.map((l, i) => (
        <div key={i} className={`inv-text inv-${l.kind}`} style={{
          left: l.x, top: l.y, height: l.step, lineHeight: `${l.step}px`, font: fontCss(l.family, l.italic, l.size, l.heavy), color: l.color,
        }}>{l.text}</div>
      ))}
    </>
  );
};

const local = (v, content, i, n, a, W, H, align, bold, valign, move, widen) => {
  const L = layoutArea(v, content, i, n, [a.x / 100 * W, a.y / 100 * H, a.w / 100 * W, a.h / 100 * H], W, H, bold, valign, move, widen);
  return { L, lines: placeLines(L, align) };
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
        <Area key={i} template={template} {...(layout?.[i] ? fromServer({ ...layout[i], align: template.align }, W)
          : local(v, content, i, list.length, a, W, H, template.align, template.kind === "custom", template.valign, template.move, !template.text_w))} />
      ))}
    </div>
  );
};
