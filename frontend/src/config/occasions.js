export const SAMPLE = {
  house_party: {
    title: "Rooftop Riot",
    line: "bring your loudest laugh",
    when: "Sat 14 Feb · 9 pm",
    where: "address after you RSVP",
  },
  outdoor_party: {
    title: "Sunday in the Garden",
    line: "bring a hat and an appetite",
    when: "Sun 22 Feb · 1 pm",
    where: "place after you RSVP",
  },
  indian_wedding: {
    title: "Asha & Ravi",
    line: "with the blessings of our families",
    when: "Sat 14 Feb · 7 pm",
    where: "address after you RSVP",
  },
  us_wedding: {
    title: "Emma & James",
    line: "together with their families",
    when: "Sat 13 Jun · 4 pm",
    where: "address after you RSVP",
  },
  birthday: {
    title: "Riya turns 25",
    line: "come hungry, leave with cake",
    when: "Sat 14 Feb · 8 pm",
    where: "address after you RSVP",
  },
  seasonal_party: {
    title: "Midnight at Mira's",
    line: "bring something that sparkles",
    when: "Wed 31 Dec · 9 pm",
    where: "address after you RSVP",
  },
};
export const SEASONAL = { id: "seasonal_party", label: "Seasonal party", opens: "Christmas and New Year's Eve are open now", live: true };

// birthday opens to hosts only once its cake opening is approved in the studio
export const BIRTHDAY = { id: "birthday", label: "Birthday", opens: "blow out the candles to open", needsOpening: true };

// the first screen's order: two by two
export const OCCASIONS = [
  BIRTHDAY,
  SEASONAL,
  { id: "house_party", label: "House party", opens: "rings a doorbell, then the door swings open", live: true },
  { id: "outdoor_party", label: "Outdoor party", opens: "unfolds like a picnic blanket", live: true },
  { id: "indian_wedding", needsLooks: 4, label: "Indian wedding", opens: "arched doors part when you pull the tassel" },
  { id: "us_wedding", needsLooks: 4, label: "US wedding", opens: "break the wax seal to open" },
];

export const HIDDEN_WHERE = "address unlocks when you RSVP";
