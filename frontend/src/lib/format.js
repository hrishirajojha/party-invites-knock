const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2027-02-14T21:30" -> "Sun 14 Feb · 9:30 pm" (same format as the server)
export const formatWhen = (when) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(when || "");
  if (!m) return when || "";
  const d = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
  const h = d.getHours() % 12 || 12;
  const mins = d.getMinutes() ? `:${String(d.getMinutes()).padStart(2, "0")}` : "";
  return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]} · ${h}${mins} ${d.getHours() < 12 ? "am" : "pm"}`;
};

export const copyText = async (text) => {
  await navigator.clipboard.writeText(text);
};
