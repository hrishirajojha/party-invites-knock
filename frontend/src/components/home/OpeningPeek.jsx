import { useEffect, useRef, useState } from "react";
import { artUrl } from "@/lib/api";

const pct = (v) => `${v}%`;
// a piece of a full-frame photo, placed exactly where it sits in the photo (same maths as the real openings)
const crop = (src, a) => ({
  left: pct(a.x), top: pct(a.y), width: pct(a.w), height: pct(a.h), backgroundImage: `url(${src})`,
  backgroundSize: `${(100 / a.w) * 100}% ${(100 / a.h) * 100}%`,
  backgroundPosition: `${a.w < 100 ? (a.x / (100 - a.w)) * 100 : 0}% ${a.h < 100 ? (a.y / (100 - a.h)) * 100 : 0}%`,
});
const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const hoverable = () => window.matchMedia?.("(hover: hover) and (pointer: fine)").matches;

// the moving piece of each opening, cut from its own closed photo, with the open photo showing behind it
const Moving = ({ o, closed, open }) => {
  const [part, tap] = o.text_areas || [];
  if (!part) return null;
  if (o.effect === "door") {
    const left = !tap || tap.x > part.x + part.w / 2;  // the handle on the right means the hinge is on the left
    return <><i className="pk-under" style={crop(open, part)} /><i className={`pk-piece pk-door ${left ? "hinge-l" : "hinge-r"}`} style={crop(closed, part)} /></>;
  }
  if (o.effect === "doors") {
    const half = { ...part, w: part.w / 2 };
    return <><i className="pk-under pk-marigold" style={crop(open, part)} />
      <i className="pk-piece pk-leaf-l" style={crop(closed, half)} /><i className="pk-piece pk-leaf-r" style={crop(closed, { ...half, x: part.x + part.w / 2 })} /></>;
  }
  if (o.effect === "cake") return <i className="pk-piece pk-out" style={{ inset: 0, backgroundImage: `url(${open})`, backgroundSize: "cover" }} />;
  if (o.effect === "gift") return <><i className="pk-under pk-glow" style={crop(open, part)} /><i className="pk-piece pk-lid" style={crop(closed, part)} />
    <i className="pk-piece pk-bow" style={crop(closed, tap)} /></>;
  if (o.effect === "blanket") return <><i className="pk-under" style={crop(open, part)} /><i className="pk-piece pk-corner" style={crop(closed, part)} /></>;
  if (o.effect === "envelope") {
    const fold = o.line ?? part.y + part.h;
    const flap = { ...part, h: fold - part.y };
    return <><i className="pk-under" style={crop(open, flap)} /><i className="pk-piece pk-flap" style={crop(closed, flap)} /></>;
  }
  if (o.effect === "cork") return <i className="pk-piece pk-cork" style={crop(closed, part)} />;
  return null;
};

// the occasion card's opening photo, with a one-second, silent peek of how it opens: on hover (laptops) or once in view (phones)
export const OpeningPeek = ({ o, card }) => {
  const [peek, setPeek] = useState(false);
  const box = useRef(null);
  const closed = artUrl(o.image_url), open = artUrl(o.out_url || o.image_url);
  useEffect(() => {
    if (reduced()) return undefined;
    const run = () => { setPeek(false); requestAnimationFrame(() => setPeek(true)); };
    const host = card?.current;
    if (hoverable()) {
      host?.addEventListener("mouseenter", run);
      return () => host?.removeEventListener("mouseenter", run);
    }
    const seen = new IntersectionObserver(([e]) => { if (e.isIntersecting) { seen.disconnect(); setTimeout(run, 250); } }, { threshold: 0.7 });
    if (box.current) seen.observe(box.current);
    return () => seen.disconnect();
  }, [card]);
  return (
    <span ref={box} className={`pk fx-${o.effect} ${peek ? "is-peek" : ""}`} onAnimationEnd={(e) => { if (e.target.classList.contains("pk-piece")) setPeek(false); }}
      data-testid={`opening-peek-${o.occasion}`} data-peek={peek ? "on" : "off"}>
      <i className="pk-photo" style={{ backgroundImage: `url(${closed})` }} />
      <Moving o={o} closed={closed} open={open} />
    </span>
  );
};
