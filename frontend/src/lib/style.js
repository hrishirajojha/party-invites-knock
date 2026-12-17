// `spot` is the server's reading of the text box at the sliders' values: its colours, panel and alignment.
export const usesPanel = (spot, pick) => !!spot?.panel && (!!pick.panel || !spot.colours.length);
export const coloursFor = (spot, panel) => (panel ? spot.panel_colours : spot.colours);

// Same maths as the server's spot_box, so the box follows the committed sliders without waiting for a reply.
const boxFor = (f, x, y) => ({ x: f.bounds.x + ((f.bounds.w - f.w) * x) / 100, y: f.bounds.y + ((f.bounds.h - f.h) * y) / 100, w: f.w, h: f.h });
const atStart = (meta, pick) => Math.abs(pick.x - meta.slider.start.x) < 0.5 && Math.abs(pick.y - meta.slider.start.y) < 0.5;

export const applyStyle = (template, meta, pick, spot) => {
  if (!meta || !pick || !spot) return template;
  const pairing = meta.pairings[pick.pairing] || meta.pairings[0];
  const saved = meta.default_position === "saved" && atStart(meta, pick);
  const savedPos = saved && meta.positions.find((p) => p.key === "saved");
  const panel = !saved && usesPanel(spot, pick);
  const colour = pick.colour || coloursFor(spot, panel)[0]?.hex;
  const own = saved && template.spaces ? template.variants[0] : null;  // each designed space keeps its own colour
  const plate = !saved && panel ? spot.panel : null;  // the designed spot opens as designed, with no panel
  return {
    ...template,
    text_areas: saved ? savedPos.areas : [boxFor(meta.slider, pick.x, pick.y)],
    plate,
    plate_fit: !!plate,
    move: saved ? null : { fx: pick.x / 100, fy: pick.y / 100, bounds: meta.slider.bounds },
    align: saved ? template.align : alignFor(pick.x),
    valign: saved ? "middle" : valignFor(pick.y),
    title_band: !!own && !!template.title_band,
    variants: [{ display: pairing.display, accent: pairing.accent, detail: pairing.detail, caps: pairing.caps, color: own ? own.color : colour, accent_color: own ? own.accent_color : colour }],
  };
};

// After a new reading: the panel switches on by itself where needed, and off again unless the host turned it on.
export const reconcile = (pick, spot) => {
  const needed = !!spot.panel && (spot.panel_needed || !spot.colours.length);
  let { panel, panelByHost } = pick;
  if (!spot.panel) panel = false;
  else if (needed && !panel) { panel = true; panelByHost = false; }
  else if (!needed && panel && !panelByHost) panel = false;
  const list = coloursFor(spot, panel && !!spot.panel);
  const colour = list.some((c) => c.hex === pick.colour) ? pick.colour : list[0]?.hex;
  return { ...pick, panel, panelByHost, colour };
};

export const defaultPick = (meta) => ({ pairing: 0, x: meta.slider.start.x, y: meta.slider.start.y, panel: false, panelByHost: false, colour: null });

export const alignFor = (x) => (x < 100 / 3 ? "left" : x > 200 / 3 ? "right" : "center");
export const valignFor = (y) => (y < 100 / 3 ? "top" : y > 200 / 3 ? "bottom" : "middle");

// what the server needs to rebuild the same style
export const stylePayload = (pick) => ({ pairing: pick.pairing, colour: pick.colour, panel: !!pick.panel, x: pick.x, y: pick.y });
