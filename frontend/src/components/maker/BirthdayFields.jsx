import { Field } from "@/components/maker/Field";
import { MAKER } from "@/constants/testIds";

const GIFTS = [["", "say nothing"], ["no gifts please", "no gifts please"], ["gifts welcome", "gifts welcome"]];

export const birthdayHeading = (f) => (f.turning && f.show_age !== false ? `${f.title} turns ${f.turning}` : f.title);

// birthday only: the age (and whether it joins the name in the heading), and an optional gifts line
export const BirthdayFields = ({ fields, set }) => {
  const own = fields.gifts && !GIFTS.some(([v]) => v === fields.gifts);
  const [ownOn, setOwn] = [own || fields.gifts_own, (on) => set("gifts_own")(on)];
  return (
    <>
      <Field label="turning (optional)" htmlFor="f-turning">
        <div className="s-row">
          <input id="f-turning" className="ink-input turning-input" type="number" inputMode="numeric" min={1} max={120}
            value={fields.turning ?? ""} placeholder="25" data-testid={MAKER.turning}
            onChange={(e) => { const n = parseInt(e.target.value, 10); set("turning")(n >= 1 && n <= 120 ? n : null); }} />
          {fields.turning && (
            <button type="button" role="switch" aria-checked={fields.show_age !== false} data-testid={MAKER.showAge}
              className={`toggle ${fields.show_age !== false ? "is-on" : ""}`} onClick={() => set("show_age")(fields.show_age === false)}>
              <span className="toggle-dot" /> show “{fields.title || "Riya"} turns {fields.turning}” in the heading
            </button>
          )}
        </div>
      </Field>
      <Field label="gifts (optional)" htmlFor="f-gifts">
        <div className="occ-pills" role="group" aria-label="gifts">
          {GIFTS.map(([v, label]) => (
            <button key={label} type="button" className={`pill ${!ownOn && fields.gifts === v ? "pill-lime" : ""}`} aria-pressed={!ownOn && fields.gifts === v}
              onClick={() => { setOwn(false); set("gifts")(v); }} data-testid={MAKER.gifts(v || "none")}>{label}</button>
          ))}
          <button type="button" className={`pill ${ownOn ? "pill-lime" : ""}`} aria-pressed={!!ownOn}
            onClick={() => { setOwn(true); if (!own) set("gifts")(""); }} data-testid={MAKER.gifts("own")}>my own words</button>
        </div>
        {ownOn && <input id="f-gifts" className="ink-input" maxLength={80} value={fields.gifts} placeholder="your presence is the present"
          onChange={(e) => set("gifts")(e.target.value)} data-testid={MAKER.giftsText} />}
      </Field>
    </>
  );
};
