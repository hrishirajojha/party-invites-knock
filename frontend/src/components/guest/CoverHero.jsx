import { useLayoutEffect, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import { GUEST } from "@/constants/testIds";

const RATIO = 9 / 16, MARGIN = 12;

// The real visible height (address and tool bars included), kept current as phone bars slide in and out.
const useScreen = () => {
  const read = () => ({ w: window.innerWidth, h: window.visualViewport?.height ?? window.innerHeight });
  const [s, set] = useState(read);
  useLayoutEffect(() => {
    const on = () => set(read());
    window.addEventListener("resize", on);
    window.visualViewport?.addEventListener("resize", on);
    return () => { window.removeEventListener("resize", on); window.visualViewport?.removeEventListener("resize", on); };
  }, []);
  return s;
};

// Sizes the invite to cover the first screen. On a narrow screen the sides are cropped, but never past the host's text.
const useCover = (frameRef, wide) => {
  const { w, h } = useScreen();
  const [shift, setShift] = useState(null);
  const [tick, setTick] = useState(0);
  useLayoutEffect(() => {  // measure again once the text and its fonts have actually landed
    const ts = [150, 600, 1500].map((ms) => setTimeout(() => setTick((t) => t + 1), ms));
    document.fonts?.ready.then(() => setTick((t) => t + 1));
    return () => ts.forEach(clearTimeout);
  }, []);
  const fw = h * RATIO;
  const colW = wide ? Math.min(fw, w) : w;
  const crop = Math.max(0, fw - colW);
  useLayoutEffect(() => {
    const f = frameRef.current;
    if (!f || !crop) return setShift(null);
    const r = f.getBoundingClientRect();
    const xs = [...f.querySelectorAll(".inv-text, .inv-paper")].map((e) => e.getBoundingClientRect());
    if (!xs.length) return setShift(null);
    const l = Math.min(...xs.map((b) => b.left)) - r.left, rr = Math.max(...xs.map((b) => b.right)) - r.left;
    // the frame's left edge may move between -crop and 0; keep the text MARGIN inside the column, centred when it can be
    const low = Math.max(-crop, MARGIN - l), high = Math.min(0, colW - MARGIN - rr);
    setShift(low > high ? (colW - (l + rr)) / 2 : Math.min(Math.max(-crop / 2, low), high));
  }, [frameRef, crop, colW, h, tick]);
  const fit = Math.min(1, colW / Math.max(1, fw));
  return { h, colW, frameW: fw, left: crop && shift != null ? shift : (colW - fw) / 2, fit };
};

export const CoverHero = ({ children, wide, scrolled, onDown, startLeft }) => {
  const frame = useRef(null);
  const c = useCover(frame, wide);
  const [from, setFrom] = useState(startLeft);
  useLayoutEffect(() => { if (from != null) requestAnimationFrame(() => requestAnimationFrame(() => setFrom(null))); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <>
      <section className="g-hero" style={{ height: c.h, width: c.colW }} data-testid={GUEST.hero}>
        <div ref={frame} className="g-hero-frame" style={{ width: c.frameW, left: from ?? c.left, transition: startLeft != null ? "left 0.45s ease" : undefined }}>{children}</div>
      </section>
      {/* in the page flow, just below the picture: nothing covers the invite */}
      <div className="g-down-row" style={{ width: c.colW }}>
        <button type="button" className="g-down" onClick={onDown} data-testid={GUEST.downPill}>
          details and rsvp <ChevronDown size={15} />
        </button>
      </div>
    </>
  );
};
