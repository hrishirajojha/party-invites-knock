import { useState } from "react";
import { CalendarPlus, Download, Loader2 } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { placeLine } from "@/lib/place";

const stamp = (d) => `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}T${String(d.getHours()).padStart(2, "0")}${String(d.getMinutes()).padStart(2, "0")}00`;
const esc = (s) => s.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\n/g, "\\n");

// the calendar entry: party time as written by the host, three hours long, reminder the day before
const entry = (inv, item) => {
  const start = new Date(inv.when);
  const end = new Date(start.getTime() + 3 * 3600 * 1000);
  const exact = inv.where ? [placeLine(inv.where, inv.area), inv.address_line].filter(Boolean).join(", ") : "";
  return { title: inv.title, start: stamp(start), end: stamp(end), where: exact || inv.area || "",
    details: `You're bringing: ${item}\n${window.location.origin}/i/${inv.id}` };
};

const googleLink = (e) => `https://calendar.google.com/calendar/render?${new URLSearchParams({ action: "TEMPLATE", text: e.title, dates: `${e.start}/${e.end}`, details: e.details, location: e.where })}`;

const downloadIcs = (e, id, seq) => {
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//knock knock//invite//EN", "BEGIN:VEVENT", `UID:${id}@knockknock`, `SEQUENCE:${seq || 0}`,
    `DTSTAMP:${new Date().toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`, `DTSTART:${e.start}`, `DTEND:${e.end}`,
    `SUMMARY:${esc(e.title)}`, `LOCATION:${esc(e.where)}`, `DESCRIPTION:${esc(e.details)}`,
    "BEGIN:VALARM", "ACTION:DISPLAY", `DESCRIPTION:${esc(e.details.split("\n")[0])}`, "TRIGGER:-P1D", "END:VALARM",
    "END:VEVENT", "END:VCALENDAR"].join("\r\n");
  const url = URL.createObjectURL(new Blob([ics], { type: "text/calendar" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "party.ics" });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

const EmailReminder = ({ inv, token, saved }) => {
  const [email, setEmail] = useState(saved || "");
  const [done, setDone] = useState(saved || "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const call = async (method, data) => {
    setBusy(true); setError("");
    try {
      const { data: out } = await api.request({ method, url: `/invites/${inv.id}/reminder`, data, headers: { "X-Guest-Token": token } });
      setDone(out.reminder_email || ""); if (!out.reminder_email) setEmail("");
    } catch (e) { setError(e.response?.status === 422 ? "that email doesn't look right. check it and try again." : errorText(e)); } finally { setBusy(false); }
  };
  if (done) return (
    <p className="field-hint" data-testid="reminder-email-saved">we'll email {done} the day before.{" "}
      <button type="button" className="link-btn" disabled={busy} onClick={() => call("delete")} data-testid="reminder-email-cancel">cancel</button>
    </p>
  );
  return (
    <form className="rsvp-stack" onSubmit={(e) => { e.preventDefault(); if (email.trim()) call("put", { email: email.trim(), tz: Intl.DateTimeFormat().resolvedOptions().timeZone }); }}>
      <label className="mono-label" htmlFor="reminder-email">want an email reminder the day before?</label>
      <div className="inline-row">
        <input id="reminder-email" type="email" className="ink-input" value={email} maxLength={200} placeholder="you@example.com"
          onChange={(e) => setEmail(e.target.value)} data-testid="reminder-email-input" />
        <button type="submit" className="pill nowrap" disabled={busy || !email.trim()} data-testid="reminder-email-save">
          {busy && <Loader2 size={14} className="spin" />} remind me
        </button>
      </div>
      {error && <p className="field-hint" role="alert" data-testid="reminder-email-error">{error}</p>}
    </form>
  );
};

export const BringReminder = ({ inv, me, token }) => {
  const e = entry(inv, me.claim);
  return (
    <div className="bring-remind" data-testid="bring-reminder">
      <div className="s-row">
        <a className="pill" href={googleLink(e)} target="_blank" rel="noopener noreferrer" data-testid="calendar-google"><CalendarPlus size={15} /> add to <span className="keep-case">Google Calendar</span></a>
        <button type="button" className="pill" onClick={() => downloadIcs(e, inv.id, inv.edit_seq)} data-testid="calendar-ics"><Download size={15} /> <span className="keep-case">Apple / Outlook</span> (.ics)</button>
      </div>
      <EmailReminder inv={inv} token={token} saved={me.reminder_email} />
    </div>
  );
};
