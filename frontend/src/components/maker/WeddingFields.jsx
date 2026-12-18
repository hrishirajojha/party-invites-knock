import { useState } from "react";
import { Field } from "@/components/maker/Field";
import { isoDay } from "@/components/maker/DateStrip";
import { WhenPicker } from "@/components/maker/WhenPicker";
import { WhereField } from "@/components/maps/WhereField";
import { MAKER } from "@/constants/testIds";

export const EVENTS = [["haldi", "Haldi"], ["mehendi", "Mehendi"], ["sangeet", "Sangeet"], ["wedding", "Wedding"], ["reception", "Reception"]];

// Indian wedding, optional: "with the blessings of the Sharma family & the Verma family" under the tagline
export const FamiliesField = ({ fields, set }) => (
  <div className="field" data-testid="families-field">
    <span className="mono-label">with the blessings of (optional)</span>
    <div className="wedding-names">
      <div className="field">
        <label className="mono-label" htmlFor="f-bride-family">bride's family</label>
        <input id="f-bride-family" className="ink-input" maxLength={40} value={fields.bride_family || ""} placeholder="the Sharma family"
          onChange={(e) => set("bride_family")(e.target.value)} data-testid="field-bride-family" />
      </div>
      <div className="field">
        <label className="mono-label" htmlFor="f-groom-family">groom's family</label>
        <input id="f-groom-family" className="ink-input" maxLength={40} value={fields.groom_family || ""} placeholder="the Verma family"
          onChange={(e) => set("groom_family")(e.target.value)} data-testid="field-groom-family" />
      </div>
      <p className="field-hint wedding-names-hint">shows under the tagline; type in English or Hindi</p>
    </div>
  </div>
);

// two names in English or Hindi; the heading reads "Asha & Ravi"
export const splitNames = (title = "") => { const [a = "", ...b] = title.split(" & "); return [a, b.join(" & ")]; };
export const WeddingNames = ({ title, onChange, ids = { a: "f-name-a", b: "f-name-b" }, testIds = { a: MAKER.nameA, b: MAKER.nameB } }) => {
  const [a, b] = splitNames(title);
  const put = (x, y) => onChange(y ? `${x} & ${y}` : x);
  return (
    <div className="wedding-names" data-testid="wedding-name-boxes">
      <div className="field">
        <label className="mono-label" htmlFor={ids.a}>bride's name</label>
        <input id={ids.a} className="ink-input" maxLength={20} value={a} placeholder="Asha" required aria-required="true"
          onChange={(e) => put(e.target.value.replace(/&/g, ""), b)} data-testid={testIds.a} />
      </div>
      <div className="field">
        <label className="mono-label" htmlFor={ids.b}>groom's name</label>
        <input id={ids.b} className="ink-input" maxLength={20} value={b} placeholder="Ravi" required aria-required="true"
          onChange={(e) => put(a, e.target.value.replace(/&/g, ""))} data-testid={testIds.b} />
      </div>
      <p className="field-hint wedding-names-hint">type each name in English or Hindi</p>
    </div>
  );
};

// default start times; each event switched on defaults to the day after the one above it
const TIMES = { haldi: "10:00", mehendi: "16:00", sangeet: "19:00", wedding: "10:00", reception: "19:00" };
const LABEL = Object.fromEntries(EVENTS);
const nextDay = (when) => { if (!when) return ""; const d = new Date(`${when.split("T")[0]}T00:00`); d.setDate(d.getDate() + 1); return isoDay(d); };
const blank = (key, above) => {
  const day = nextDay(above?.when);
  return { key, when: day ? `${day}T${TIMES[key]}` : "", auto: true, src: above && above.src !== "main" ? above.key : "main", where: "", area: "", place: null, dress: "" };
};

// every event's place: its own, the same as an event above it, or the main venue
export const resolveEvents = (events, main) => {
  const out = {};
  events.forEach((e) => {
    const base = e.src === "own" ? e : e.src && e.src !== "main" && out[e.src] ? out[e.src] : main;
    out[e.key] = { ...e, where: base.where || "", area: base.area || "", place: base.place || null };
  });
  return events.map((e) => out[e.key]);
};

// a later event that was never touched follows the one above it: the next day, at its own time
const cascade = (evs) => {
  let prev = null;
  return evs.map((e) => {
    const out = e.auto && prev?.when ? { ...e, when: `${nextDay(prev.when)}T${(e.when.split("T")[1]) || TIMES[e.key]}` } : e;
    prev = out;
    return out;
  });
};

const placeLine = (e) => [e.where, e.area && !e.where.toLowerCase().includes(e.area.toLowerCase()) ? e.area : ""].filter(Boolean).join(", ");

const PlaceRow = ({ ev, above, onSrc, onChange }) => {
  const offer = above && above.src !== "main";
  return (
    <div className="ev-place" data-testid={`field-event-place-${ev.key}`}>
      <p className="ev-place-line"><span aria-hidden="true">📍</span> <span data-testid={`field-event-place-text-${ev.key}`}>{placeLine(ev) || "add the main venue above"}</span> ·{" "}
        <button type="button" className="link-btn" onClick={onChange} data-testid={`field-event-change-${ev.key}`}>change</button></p>
      {offer && (
        <div className="ev-place-offer" role="group" aria-label={`${LABEL[ev.key]} place`}>
          <button type="button" className={`seg-btn ${ev.src === above.key ? "is-on" : ""}`} aria-pressed={ev.src === above.key} onClick={() => onSrc(above.key)} data-testid={`field-event-same-${ev.key}`}>same as {LABEL[above.key]}</button>
          <button type="button" className={`seg-btn ${ev.src === "main" ? "is-on" : ""}`} aria-pressed={ev.src === "main"} onClick={() => onSrc("main")} data-testid={`field-event-main-${ev.key}`}>main venue</button>
        </div>
      )}
    </div>
  );
};

const Dress = ({ ev, put }) => {
  const [open, setOpen] = useState(!!ev.dress);
  if (!open) return <button type="button" className="link-btn ev-add" onClick={() => setOpen(true)} data-testid={`field-event-dress-toggle-${ev.key}`}>+ dress note</button>;
  return (
    <Field label={`${LABEL[ev.key]}: dress (optional)`}>
      <input className="ink-input" maxLength={80} value={ev.dress} placeholder="yellow, comfortable" autoFocus={!ev.dress}
        onChange={(e) => put({ dress: e.target.value })} data-testid={MAKER.eventDress(ev.key)} />
    </Field>
  );
};

const EventBody = ({ ev, above, put, setWhen }) => {
  const [editing, setEditing] = useState(false);
  const own = ev.src === "own";
  return (
    <div className="wedding-event-fields">
      <Field label={`${LABEL[ev.key]}: when`}><WhenPicker value={ev.when} defaultTime={TIMES[ev.key]} onChange={setWhen} /></Field>
      {own && editing ? (
        <Field label={`${LABEL[ev.key]}: where`} htmlFor={`f-where-${ev.key}`} hint="the exact place shows to guests coming to this event">
          <WhereField fields={ev} setFields={put} id={`f-where-${ev.key}`} label={`${LABEL[ev.key]} place`} />
          <div className="s-row">
            <button type="button" className="pill" disabled={!ev.where.trim()} onClick={() => setEditing(false)} data-testid={`field-event-done-${ev.key}`}>use this place</button>
            <button type="button" className="link-btn" onClick={() => { setEditing(false); put({ src: "main", where: "", area: "", place: null }); }} data-testid={`field-event-cancel-${ev.key}`}>use the main venue</button>
          </div>
        </Field>
      ) : (
        <PlaceRow ev={ev} above={above} onSrc={(src) => put({ src })}
          onChange={() => { setEditing(true); if (!own) put({ src: "own", where: "", area: "", place: null }); }} />
      )}
      <Dress ev={ev} put={put} />
    </div>
  );
};

// main venue first; the events the host switches on each use it unless changed
// every change applies to the latest events, so a late callback (the time ruler settling) never wipes a typed place
export const WeddingEvents = ({ events, update, main, setMain }) => {
  const shown = resolveEvents(events, main);
  const byKey = Object.fromEntries(shown.map((e) => [e.key, e]));
  const aboveOf = (key) => { const i = EVENTS.findIndex(([k]) => k === key); return [...EVENTS.slice(0, i)].reverse().map(([k]) => byKey[k]).find(Boolean); };
  const toggle = (key) => update((evs) => {
    if (evs.some((e) => e.key === key)) return cascade(evs.filter((e) => e.key !== key).map((e) => (e.src === key ? { ...e, src: "main" } : e)));
    const i = EVENTS.findIndex(([k]) => k === key);
    const above = [...EVENTS.slice(0, i)].reverse().map(([k]) => evs.find((e) => e.key === k)).find(Boolean);
    return cascade(EVENTS.map(([k]) => evs.find((e) => e.key === k) || (k === key ? blank(k, above) : null)).filter(Boolean));
  });
  const put = (key) => (fn) => update((evs) => evs.map((e) => (e.key === key ? (typeof fn === "function" ? { ...e, ...fn(e) } : { ...e, ...fn }) : e)));
  const setWhen = (key) => (v) => update((evs) => {
    const cur = evs.find((e) => e.key === key);
    if (!cur || cur.when === v) return evs;
    return cascade(evs.map((e) => (e.key === key ? { ...e, when: v, auto: false } : e)));
  });
  return (
    <>
      <Field label="main venue" htmlFor="f-where" hint="every event uses this place unless you change it">
        <WhereField fields={main} setFields={setMain} label="main venue" />
      </Field>
      <div className="wedding-events" data-testid={MAKER.events}>
        <span className="field-label">the events</span>
        {EVENTS.map(([key, label]) => (
          <section key={key} className={`wedding-event ${byKey[key] ? "is-on" : ""}`} data-testid={MAKER.event(key)}>
            <button type="button" role="switch" aria-checked={!!byKey[key]} className={`toggle ${byKey[key] ? "is-on" : ""}`}
              onClick={() => toggle(key)} data-testid={MAKER.eventSwitch(key)}><span className="toggle-dot" /> {label}</button>
            {byKey[key] && <EventBody ev={byKey[key]} above={aboveOf(key)} put={put(key)} setWhen={setWhen(key)} />}
          </section>
        ))}
      </div>
    </>
  );
};

export const eventsReady = (events, main) => !!main.where.trim() && events.length > 0 && resolveEvents(events, main).every((e) => e.when && e.where.trim());
