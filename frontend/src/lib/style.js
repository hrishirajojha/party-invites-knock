// `spot` is the server's reading of the text box at the sliders' values: its colours, panel and alignment.
export const usesPanel = (spot, pick) => !!spot?.panel && (!!pick.panel || !spot.colours.length);
export const coloursFor = (spot, panel) => (panel ? spot.panel_colours : spot.colours);

export const applyStyle = (template, meta, pick, spot) => {
  if (!meta || !pick || !spot) return template;
  const pairing = meta.pairings[pick.pairing] || meta.pairings[0];
  const panel = usesPanel(spot, pick);
  const colour = pick.colour || coloursFor(spot, panel)[0]?.hex;
  const plate = spot.saved ? spot.plate : panel ? spot.panel : null;
  return {
    ...template,
    text_areas: spot.saved ? spot.areas : [spot.box],
    plate,
    plate_fit: !spot.saved && !!plate,
    align: spot.align,
    valign: spot.saved ? "middle" : spot.valign,
    variants: [{ display: pairing.display, accent: pairing.accent, caps: pairing.caps, color: colour, accent_color: colour }],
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
