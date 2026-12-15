const SERIF = new Set(["Cormorant Garamond", "Playfair Display", "Instrument Serif", "DM Serif Display", "Marcellus", "Cinzel"]);
const SCRIPT = new Set(["Pinyon Script", "Great Vibes", "Yellowtail", "Pacifico", "Damion"]);
const HAND = new Set(["Caveat", "Kalam", "Gochi Hand"]);

// Devanagari partner for each template face so Hindi names match the look.
export const fontStack = (family) => {
  if (HAND.has(family)) return `"${family}", "Kalam", cursive`;
  if (SERIF.has(family) || SCRIPT.has(family)) return `"${family}", "Tiro Devanagari Hindi", serif`;
  return `"${family}", "Mukta", sans-serif`;
};

export const isScript = (family) => SCRIPT.has(family) || HAND.has(family);
