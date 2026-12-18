import { HOST } from "@/constants/testIds";

const LABEL = { in: "I'm in", maybe: "maybe", out: "can't" };
const US_LABEL = { in: "attending", out: "not attending" };
const groupsFor = (occasion) => Object.entries(occasion === "us_wedding" ? US_LABEL : LABEL);

export const Counts = ({ counts, occasion }) => (
  <div className="h-counts">
    {[...groupsFor(occasion), ["heads", "heads incl. plus-ones"]].map(([k, l]) => (
      <div key={k} className="h-count" data-testid={HOST.count(k)}>
        <span className="h-count-n">{counts[k]}</span>
        <span className="mono-label">{l}</span>
      </div>
    ))}
  </div>
);


// Listed by answer, so maybes sit apart from the confirmed guests.
// outdoor parties: who needs a ride and who can offer one, side by side for the host
const Rides = ({ guests }) => {
  const live = guests.filter((g) => g.answer !== "out");
  const need = live.filter((g) => g.ride === "need"), offer = live.filter((g) => g.ride === "offer");
  if (!need.length && !offer.length) return null;
  return (
    <div className="rides hint-card" data-testid="host-rides">
      <p><strong>need a ride:</strong> {need.map((g) => g.name).join(", ") || "nobody"}</p>
      <p><strong>can offer a ride:</strong> {offer.map((g) => g.name).join(", ") || "nobody"}</p>
    </div>
  );
};

// Indian wedding: guests (with their plus-ones) per event and per side
const LABELS = { haldi: "Haldi", mehendi: "Mehendi", sangeet: "Sangeet", wedding: "Wedding", reception: "Reception" };
const WeddingCounts = ({ guests }) => {
  const heads = (g) => 1 + (g.plus_ones || 0);
  const keys = Object.keys(LABELS).filter((k) => guests.some((g) => g.events && k in g.events));
  if (!keys.length) return null;
  const sum = (fn) => guests.filter(fn).reduce((n, g) => n + heads(g), 0);
  return (
    <div className="rides hint-card" data-testid="host-wedding-counts">
      {keys.map((k) => <p key={k} data-testid={`host-event-count-${k}`}><strong>{LABELS[k]}:</strong> {sum((g) => g.events?.[k])} coming</p>)}
      <p data-testid="host-side-counts"><strong>bride's side:</strong> {sum((g) => g.answer === "in" && g.side === "bride")} · <strong>groom's side:</strong> {sum((g) => g.answer === "in" && g.side === "groom")}</p>
    </div>
  );
};

// US wedding: replies by answer and by meal
const MealCounts = ({ guests }) => {
  if (!guests.some((g) => g.meal || g.song_request)) return null;
  const meals = {};
  guests.filter((g) => g.answer === "in" && g.meal).forEach((g) => { meals[g.meal] = (meals[g.meal] || 0) + 1; });
  const n = (a) => guests.filter((g) => g.answer === a).length;
  return (
    <div className="rides hint-card" data-testid="host-meal-counts">
      <p><strong>attending:</strong> {n("in")} · <strong>not attending:</strong> {n("out")}</p>
      {Object.entries(meals).map(([m, c]) => <p key={m} data-testid={`host-meal-${m}`}><strong>{m}:</strong> {c}</p>)}
    </div>
  );
};

export const GuestList = ({ guests, limit = 5, occasion }) => (
  <section>
    <h2 className="h-title">guest <em>list</em></h2>
    {!guests.length && <p className="field-hint">no answers yet. share the link.</p>}
    <Rides guests={guests} />
    <WeddingCounts guests={guests} />
    <MealCounts guests={guests} />
    {groupsFor(occasion).map(([k, label]) => {
      const group = guests.map((g, i) => [g, i]).filter(([g]) => g.answer === k);
      return group.length > 0 && <GuestGroup key={k} k={k} label={label} group={group} limit={limit} labels={Object.fromEntries(groupsFor(occasion))} />;
    })}
  </section>
);

const GuestGroup = ({ k, label, group, limit, labels }) => (
  <div className="h-group" data-testid={HOST.guestGroup(k)}>
    <h3 className="mono-label h-group-title">{label} · {group.length}</h3>
    <ul className="h-guests">
      {group.map(([g, i]) => (
        <li key={g.id} className="h-guest" data-testid={HOST.guestRow(i)}>
          <div className="h-guest-top">
            <span className="h-guest-name">{g.name}{g.plus_ones ? ` +${g.plus_ones}` : ""}</span>
            {g.answer !== "out" && g.plus_ones > limit && <span className="h-over" data-testid={HOST.overLimit(i)}>over the limit of {limit}</span>}
            <span className={`ans ans-${g.answer}`}>{labels[g.answer]}</span>
          </div>
          {g.claim && <span className="mono-label keep-case">bringing {g.claim}</span>}
          {g.meal && <span className="mono-label" data-testid={`host-meal-of-${g.id}`}>meal: {g.meal}</span>}
          {g.song_request && <span className="mono-label" data-testid={`host-song-${g.id}`}>song: {g.song_request}</span>}
          {g.side && <span className="mono-label" data-testid={`host-side-${g.id}`}>{g.side === "bride" ? "bride's side" : "groom's side"}</span>}
          {g.events && Object.keys(g.events).length > 0 && <span className="mono-label" data-testid={`host-events-${g.id}`}>
            {Object.entries(g.events).filter(([, v]) => v).map(([k]) => LABELS[k]).join(", ") || "not coming"}</span>}
          {g.ride && <span className="mono-label" data-testid={`host-ride-${g.id}`}>{g.ride === "need" ? "needs a ride" : "can offer a ride"}</span>}
          {g.note && <span className="h-note">“{g.note}”</span>}
        </li>
      ))}
    </ul>
  </div>
);

export const Claims = ({ bring }) => bring.length > 0 && (
  <section>
    <h2 className="h-title">who's bringing <em>what</em></h2>
    <ul className="h-claims">
      {bring.map((b, i) => (
        <li key={b.item} data-testid={HOST.claimRow(i)}>
          <span>{b.item}</span>
          <span className={`mono-label ${b.claimed_by ? "keep-case" : ""}`}>{b.claimed_by || "unclaimed"}</span>
        </li>
      ))}
    </ul>
  </section>
);
