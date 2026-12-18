// Hand-drawn line pictures for the "how to use" steps: warm-gold pen lines with a soft cream wash.
const Ink = ({ children, label }) => (
  <svg className="howto-pic" viewBox="0 0 96 96" width="96" height="96" role="img" aria-label={label}
    fill="none" stroke="#a9853f" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">{children}</svg>
);
const WASH = { fill: "#f3e8cf", stroke: "none", opacity: 0.85 };

// 1: four little doors, each a different shape
export const DoorsArt = () => (
  <Ink label="four small doors">
    <path d="M6 70.5 Q48 69 90.5 70.8" />
    <path {...WASH} d="M8 69 V44 Q8 33 14.5 33 Q21 33.4 21 44 V69 Z" />
    <path d="M8 69.3 V44.5 Q8.2 33.2 14.6 33 Q21.2 33.3 21 44.2 V69.4" />
    <path d="M17.6 52.5 l0.2 0.1" />
    <path {...WASH} d="M27 69 V36 H44 V69 Z" />
    <path d="M27.2 69.2 V36.4 Q35 35.7 43.8 36.2 V69.3" /><path d="M35.4 36.5 Q35.7 52 35.3 69.1" />
    <path d="M33.3 53 l0.1 0.2 M37.6 53 l0.1 0.2" />
    <path {...WASH} d="M50 69 V45 A8 8 0 0 1 66 45 V69 Z" />
    <path d="M50.2 69.3 V45.6 Q50.6 37.2 58.2 37 Q65.8 37.4 65.9 45.3 V69.2" /><circle cx="58" cy="45.5" r="3.2" />
    <path d="M62.6 56 l0.2 0.1" />
    <path {...WASH} d="M72 69 V35 H88 V69 Z" />
    <path d="M72.3 69.2 Q71.8 52 72.1 35.3 Q80 34.8 87.8 35.2 Q88.2 52 87.9 69.3" />
    <rect x="75" y="38.5" width="10" height="11.5" rx="0.8" /><rect x="75.2" y="53.5" width="9.8" height="12" rx="0.8" />
  </Ink>
);

// 2: an invitation card with a paintbrush resting across its corner
export const CardBrushArt = () => (
  <Ink label="an invitation card and a paintbrush">
    <path {...WASH} d="M24 14 H66 V80 H24 Z" />
    <path d="M24.3 14.2 Q45 13.6 65.8 14.3 Q66.4 47 65.9 79.8 Q45 80.4 24.2 79.7 Q23.7 47 24.3 14.2" />
    <path d="M30.5 21.2 Q45 20.6 59.6 21.3 Q60 47 59.5 73 Q45 73.5 30.4 72.8 Q30 47 30.5 21.2" />
    <path d="M40 40.5 Q45 38 50.2 40.4" /><path d="M37.5 47 Q45 46.2 52.6 47.1" />
    <path d="M56 63 L80.5 86.5" /><path d="M58.2 60.8 L82.7 84.3" />
    <path d="M56 63 Q53.8 60.4 56.2 58.6 Q58.8 57 60.4 59.4 L58.2 60.8" />
    <path {...WASH} d="M52.5 58 Q47.5 52.5 49.6 49.8 Q53.4 49 58.4 54.2 Z" />
    <path d="M56.4 58.4 Q50.8 54.6 49.6 50 Q53.6 49.4 58.6 55.6" />
    <path d="M80.5 86.5 Q82.6 87.6 82.7 84.3" />
  </Ink>
);

// 3: a card with a map pin and a music note
export const PinNoteArt = () => (
  <Ink label="a card with a map pin and a music note">
    <path {...WASH} d="M16 20 H80 V76 H16 Z" />
    <path d="M16.2 20.3 Q48 19.6 79.8 20.2 Q80.3 48 79.9 75.8 Q48 76.4 16.1 75.7 Q15.7 48 16.2 20.3" />
    <path d="M36 58.5 Q27.8 47.6 27.6 41.5 Q27.8 33.2 36 33 Q44.3 33.3 44.4 41.4 Q44.2 47.5 36 58.5" />
    <circle cx="36" cy="41.3" r="3.3" />
    <path d="M30 64.5 Q36 66.3 42.2 64.4" />
    <path d="M58.4 58.2 V33.4 Q64 35.2 69.5 33.1 V53.5" />
    <ellipse cx="54.6" cy="58.6" rx="4" ry="3" transform="rotate(-18 54.6 58.6)" />
    <ellipse cx="65.8" cy="54" rx="4" ry="3" transform="rotate(-18 65.8 54)" />
    <path d="M58.6 38.6 Q64 40.3 69.4 38.3" />
  </Ink>
);

// 4: a door slightly open, light coming out
export const OpenDoorArt = () => (
  <Ink label="a door slightly open with light coming out">
    <path d="M14 80.5 Q48 79.6 82.5 80.6" />
    <path {...WASH} d="M30 80 V18 H62 V80 Z" />
    <path d="M30.2 80.2 Q29.8 49 30.3 18.2 Q46 17.6 61.8 18.3 Q62.3 49 61.9 80.1" />
    <path d="M47 18.6 L58.5 22.8 Q58.9 50 58.4 76.6 L47.1 79.8 Q46.6 49 47 18.6" />
    <path d="M50.6 50.3 l0.2 0.1" />
    <path d="M66.5 34.5 L75 30.8" /><path d="M67.6 46.2 L78.6 45.6" /><path d="M66.8 58 L76.2 61.4" />
    <path d="M65.8 69.6 L72.5 74.2" /><path d="M65.5 24.8 L70.6 19.6" />
  </Ink>
);
