import { Field } from "@/components/maker/Field";
import { WhenPicker } from "@/components/maker/WhenPicker";
import { WhereField } from "@/components/maps/WhereField";
import { MAKER } from "@/constants/testIds";

export const EVENTS = [["haldi", "Haldi"], ["mehendi", "Mehendi"], ["sangeet", "Sangeet"], ["wedding", "Wedding"], ["reception", "Reception"]];
const blank = (key) => ({ key, when: "", where: "", area: "", place: null, dress: "" });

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

// the events the host switches on, each with its own date, time, place and dress note
// every change applies to the latest events, so a late callback (the time ruler settling) never wipes a typed place
export const WeddingEvents = ({ events, update }) => {
  const byKey = Object.fromEntries(events.map((e) => [e.key, e]));
  const toggle = (key) => update((evs) => (evs.some((e) => e.key === key) ? evs.filter((e) => e.key !== key)
    : EVENTS.map(([k]) => evs.find((e) => e.key === k) || (k === key ? blank(k) : null)).filter(Boolean)));
  const put = (key) => (fn) => update((evs) => evs.map((e) => (e.key === key ? (typeof fn === "function" ? fn(e) : { ...e, ...fn }) : e)));
  return (
    <div className="wedding-events" data-testid={MAKER.events}>
      <span className="field-label">the events</span>
      {EVENTS.map(([key, label]) => (
        <section key={key} className={`wedding-event ${byKey[key] ? "is-on" : ""}`} data-testid={MAKER.event(key)}>
          <button type="button" role="switch" aria-checked={!!byKey[key]} className={`toggle ${byKey[key] ? "is-on" : ""}`}
            onClick={() => toggle(key)} data-testid={MAKER.eventSwitch(key)}><span className="toggle-dot" /> {label}</button>
          {byKey[key] && (
            <div className="wedding-event-fields">
              <Field label={`${label}: when`}><WhenPicker value={byKey[key].when} onChange={(v) => put(key)({ when: v })} /></Field>
              <Field label={`${label}: where`} htmlFor={`f-where-${key}`} hint="the exact place shows to guests coming to this event">
                <WhereField fields={byKey[key]} setFields={put(key)} id={`f-where-${key}`} label={`${label} place`} />
              </Field>
              <Field label={`${label}: dress (optional)`}>
                <input className="ink-input" maxLength={80} value={byKey[key].dress} placeholder="yellow, comfortable"
                  onChange={(e) => put(key)({ dress: e.target.value })} data-testid={MAKER.eventDress(key)} />
              </Field>
            </div>
          )}
        </section>
      ))}
    </div>
  );
};

export const eventsReady = (events) => events.length > 0 && events.every((e) => e.when && e.where.trim());
