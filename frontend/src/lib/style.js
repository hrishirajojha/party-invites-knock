import { layoutArea } from "@/lib/fit";
import { offer, onPanel, panelFor, quantiles, snapFor } from "@/lib/reading";
// `spot` is the server's reading of the text box at the sliders' values: its colours, panel and alignment.
export const usesPanel = (spot, pick) => !!spot?.panel && (!!pick.panel || !spot.colours.length);
export const coloursFor = (spot, panel) => (panel ? spot.panel_colours : spot.colours);

// Same maths as the server's spot_box, so the box follows the committed sliders without waiting for a reply.
const boxFor = (f, x, y) => ({ x: f.bounds.x + ((f.bounds.w - f.w) * x) / 100, y: f.bounds.y + ((f.bounds.h - f.h) * y) / 100, w: f.w, h: f.h });
const atStart = (meta, pick) => Math.abs(pick.x - meta.slider.start.x) < 0.5 && Math.abs(pick.y - meta.slider.start.y) < 0.5;

const moving = (template, meta, pick) => ({
  ...template, text_areas: [boxFor(meta.slider, pick.x, pick.y)], plate: null, plate_fit: false, title_band: false,
  move: { fx: pick.x / 100, fy: pick.y / 100, bounds: meta.slider.bounds }, align: alignFor(pick.x), valign: valignFor(pick.y),
});

const savedOk = (meta) => meta.default_position === "saved" && !!meta.positions.find((p) => p.key === "saved")?.colours.length;
const savedSpot = (meta) => {
  const pos = meta.positions.find((p) => p.key === "saved");
  return { saved: true, colours: pos.colours, panel: null, panel_colours: [], panel_needed: false };
};

// Everything the preview needs at these slider values, worked out here so dragging and letting go draw the same thing.
export const readSpot = (template, meta, pick, content) => {
  if (!meta || !pick) return null;
  const r = meta.reading;
  if (savedOk(meta) && atStart(meta, pick)) return savedSpot(meta);
  const p = meta.pairings[pick.pairing] || meta.pairings[0];
  const t = moving(template, meta, pick);
  const a = t.text_areas[0], W = 1080, H = 1920;
  const L = layoutArea({ ...p, color: "#000", accent_color: "#000" }, content, 0, 1, [a.x / 100 * W, a.y / 100 * H, a.w / 100 * W, a.h / 100 * H],
    W, H, template.kind === "custom", t.valign, t.move, !template.text_w, null);
  const [bx, by, bw, bh] = L.box;
  const rect = { x: (bx / W) * 100, y: (by / H) * 100, w: (bw / W) * 100, h: (bh / H) * 100 };
  let snap = snapFor(r, rect);
  if (snap !== null && r.spaces[snap].kind === "band") {
    if (savedOk(meta)) return savedSpot(meta);
    snap = null;  // a band is made for the name alone: without the designed layout the block stays free
  }
  const own = template.variants?.[0]?.color;
  if (snap !== null) {
    const area = r.spaces[snap].area;
    const colours = offer(r, quantiles(r, area), own);
    if (colours.length) return { snap, area, colours, panel: null, panel_colours: [], panel_needed: false };
  }
  const q = quantiles(r, rect);
  const colours = offer(r, q, own);
  const panel = panelFor(r, q);
  return { colours, panel, panel_colours: onPanel(r, panel), panel_needed: !colours.length };
};

// The host's picks as they apply at this spot: a colour that isn't offered here falls back to the best one.
export const effective = (pick, spot) => {
  const panel = usesPanel(spot, pick);
  const list = coloursFor(spot, panel);
  return { ...pick, panel, colour: list.some((c) => c.hex === pick.colour) ? pick.colour : list[0]?.hex };
};

export const applyStyle = (template, meta, pick, spot) => {
  if (!meta || !pick || !spot) return template;
  const pairing = meta.pairings[pick.pairing] || meta.pairings[0];
  const { colour, panel } = effective(pick, spot);
  const v = { display: pairing.display, accent: pairing.accent, detail: pairing.detail, caps: pairing.caps, color: colour, accent_color: colour };
  if (spot.saved) {
    const own = template.spaces ? template.variants[0] : null;  // each designed space keeps its own colour
    return { ...template, text_areas: meta.positions.find((p) => p.key === "saved").areas, plate: null, plate_fit: false, move: null,
      align: template.align, valign: "middle", title_band: !!own && !!template.title_band,
      variants: [{ ...v, color: own ? own.color : colour, accent_color: own ? own.accent_color : colour }] };
  }
  if (spot.snap != null) {
    return { ...template, text_areas: [spot.area], plate: null, plate_fit: false, move: null, align: "center", valign: "middle", title_band: false, variants: [v] };
  }
  const plate = panel ? spot.panel : null;
  return { ...moving(template, meta, pick), plate, plate_fit: !!plate, variants: [v] };
};

export const defaultPick = (meta) => ({ pairing: 0, x: meta.slider.start.x, y: meta.slider.start.y, panel: false, panelByHost: false, colour: null });

export const alignFor = (x) => (x < 100 / 3 ? "left" : x > 200 / 3 ? "right" : "center");
export const valignFor = (y) => (y < 100 / 3 ? "top" : y > 200 / 3 ? "bottom" : "middle");

// what the server needs to rebuild the same style
export const stylePayload = (pick, spot) => {
  const e = effective(pick, spot);
  return { pairing: e.pairing, colour: e.colour, panel: e.panel, panel_colour: e.panel ? spot.panel : null,
    snap: spot.saved ? "saved" : spot.snap != null ? `space:${spot.snap}` : null, x: e.x, y: e.y };
};
