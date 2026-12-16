export const applyStyle = (template, meta, pick) => {
  if (!meta || !pick) return template;
  const pos = meta.positions.find((p) => p.key === pick.position) || meta.positions[0];
  const pairing = meta.pairings[pick.pairing] || meta.pairings[0];
  const panel = usesPanel(pos, pick);
  const colour = pick.colour || coloursFor(pos, panel)[0]?.hex;
  const plate = panel ? pos.panel : pos.plate;
  return {
    ...template,
    text_areas: pos.areas,
    plate,
    plate_fit: pos.key !== "saved" && !!plate,
    align: pos.key === "saved" ? template.align : "center",
    variants: [{ display: pairing.display, accent: pairing.accent, caps: pairing.caps, color: colour, accent_color: colour }],
  };
};

// a panel is offered on every position except a preset's own design; forced when nothing reads on the art
export const usesPanel = (pos, pick) => !!pos.panel && (!!pick.panel || !pos.colours.length);
export const coloursFor = (pos, panel) => (panel ? pos.panel_colours : pos.colours);

export const pickFor = (pos, pick) => {
  const panel = !!pos.panel && (pos.panel_needed || !pos.colours.length);
  return { ...pick, position: pos.key, panel, colour: coloursFor(pos, panel && !!pos.panel)[0]?.hex };
};

// strongest contrast comes first from the server
export const defaultPick = (meta) => {
  const pos = meta.positions.find((p) => p.key === meta.default_position) || meta.positions[0];
  return pickFor(pos, { pairing: 0 });
};
