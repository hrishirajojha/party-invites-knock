export const applyStyle = (template, meta, pick) => {
  if (!meta || !pick) return template;
  const pos = meta.positions.find((p) => p.key === pick.position) || meta.positions[0];
  const pairing = meta.pairings[pick.pairing] || meta.pairings[0];
  const colour = pick.colour || pos.colours[0]?.hex;
  return {
    ...template,
    text_areas: pos.areas,
    plate: pos.plate,
    plate_fit: pos.key !== "saved" && !!pos.plate,
    align: pos.key === "saved" ? template.align : "center",
    variants: [{ display: pairing.display, accent: pairing.accent, caps: pairing.caps, color: colour, accent_color: colour }],
  };
};

// strongest contrast comes first from the server
export const defaultPick = (meta) => {
  const pos = meta.positions.find((p) => p.key === meta.default_position) || meta.positions[0];
  return { position: pos.key, pairing: 0, colour: pos.colours[0]?.hex };
};
