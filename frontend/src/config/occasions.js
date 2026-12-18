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
  seasonal_party: {
    title: "Midnight at Mira's",
    line: "bring something that sparkles",
    when: "Wed 31 Dec · 9 pm",
    where: "address after you RSVP",
  },
};
// birthday is a theme inside these occasions, not an occasion of its own
export const BIRTHDAY_OCCASIONS = ["house_party", "outdoor_party"];

export const SEASONAL = { id: "seasonal_party", label: "Seasonal party", opens: "Christmas and New Year's Eve are open now", live: true, wide: true };

export const OCCASIONS = [
  SEASONAL,
  { id: "house_party", label: "House party", opens: "rings a doorbell, then the door swings open", live: true },
  { id: "outdoor_party", label: "Outdoor party", opens: "unfolds like a picnic blanket", live: true },
  { id: "indian_wedding", label: "Indian wedding", opens: "arched doors part when you pull the tassel" },
  { id: "us_wedding", label: "US wedding", opens: "break the wax seal and the ribbon falls away" },
];

export const HIDDEN_WHERE = "address unlocks when you RSVP";
