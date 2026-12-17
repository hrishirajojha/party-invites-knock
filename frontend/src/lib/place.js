// "Jolly Gunj, Whitefield": the place, a comma, then its area, unless the name already says it (same rule as the server).
const key = (s) => (s || "").toLowerCase().replace(/[^a-z0-9]/g, "");
export const placeLine = (where, area) => {
  const hood = (area || "").split(",")[0].trim();
  return hood && !key(where).includes(key(hood)) ? `${where}, ${hood}` : where;
};
