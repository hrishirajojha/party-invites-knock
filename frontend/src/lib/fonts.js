const SERIF = new Set(["Cormorant Garamond", "Playfair Display", "Instrument Serif", "DM Serif Display", "Marcellus", "Cinzel", "Old London", "Marcellus SC", "Fraunces", "Cinzel Decorative", "Gloock", "Italiana"]);
const SCRIPT = new Set(["Pinyon Script", "Great Vibes", "Yellowtail", "Pacifico", "Damion", "Yesteryear", "Old London", "Sedgwick Ave Display"]);
const HAND = new Set(["Caveat", "Kalam", "Gochi Hand", "Covered By Your Grace"]);

// Devanagari partner for each template face so Hindi names match the look.
const HINDI = { "Yatra One": "Yatra One", Gloock: "Rozha One" };
export const fontStack = (family) => {
  if (HINDI[family]) return `"${family}", "${HINDI[family]}", serif`;
  if (HAND.has(family)) return `"${family}", "Kalam", cursive`;
  if (SERIF.has(family) || SCRIPT.has(family)) return `"${family}", "Tiro Devanagari Hindi", serif`;
  return `"${family}", "Mukta", sans-serif`;
};

export const isScript = (family) => SCRIPT.has(family) || HAND.has(family);

const WEIGHTS = { "DM Mono": 500, "Space Mono": 700, Fraunces: 600, "Josefin Sans": 600, "DM Sans": 600, "Archivo Narrow": 600, "Playfair Display": 500, "Cormorant Garamond": 600, Caveat: 700, Kalam: 700, Oswald: 600, Cinzel: 500, "Cinzel Decorative": 700 };
const ITALICS = new Set(["Instrument Serif", "Playfair Display", "Cormorant Garamond", "DM Serif Display", "DM Mono", "Fraunces"]);
const ITALIC_WEIGHT = { "Playfair Display": 600 };

// same weights and italics as the server's font files
// three-font pairings with a heavy party name: Postcard (Playfair 800), Garden serif (Cormorant 700)
export const HEAVY_TITLE = new Set(["Playfair Display", "Cormorant Garamond"]);
const HEAVY = { "Playfair Display": 800, "Cormorant Garamond": 700, Caveat: 700, Oswald: 700, Cinzel: 700 };
export const fontWeight = (family, heavy = false, italic = false) =>
  (heavy && HEAVY[family]) || (italic && ITALIC_WEIGHT[family]) || WEIGHTS[family] || 400;
export const hasItalic = (family) => ITALICS.has(family);
