// Same rules as the server (backend/invites.py): the couple's initials and the families line.
export const WEDDINGS = ["indian_wedding", "us_wedding"];

const initial = (name) => {
  const n = name.trim();
  if (!n) return "";
  let out = n[0];
  for (const ch of n.slice(1)) { if (!/\p{M}/u.test(ch)) break; out += ch; }
  return out.replace(/\u094d$/, "").toUpperCase();
};

export const monogram = (title = "") => {
  const i = title.indexOf(" & ");
  if (i < 0) return "";
  const parts = [initial(title.slice(0, i)), initial(title.slice(i + 3))];
  return parts.every(Boolean) ? parts.join(" · ") : "";
};

export const blessing = (f) => {
  const fams = [f.bride_family, f.groom_family].map((x) => (x || "").trim()).filter(Boolean);
  return fams.length ? `with the blessings of ${fams.join(" & ")}` : "";
};

export const weddingExtras = (occasion, f) => (WEDDINGS.includes(occasion)
  ? { mono: monogram(f.title), blessing: occasion === "indian_wedding" ? blessing(f) : "" } : {});
