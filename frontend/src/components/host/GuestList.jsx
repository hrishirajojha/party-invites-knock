import { HOST } from "@/constants/testIds";

const LABEL = { in: "I'm in", maybe: "maybe", out: "can't" };

export const Counts = ({ counts }) => (
  <div className="h-counts">
    {[["in", "I'm in"], ["maybe", "maybe"], ["out", "can't"], ["heads", "heads incl. plus-ones"]].map(([k, l]) => (
      <div key={k} className="h-count" data-testid={HOST.count(k)}>
        <span className="h-count-n">{counts[k]}</span>
        <span className="mono-label">{l}</span>
      </div>
    ))}
  </div>
);

const GROUPS = [["in", "I'm in"], ["maybe", "maybe"], ["out", "can't"]];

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

export const GuestList = ({ guests, limit = 5 }) => (
  <section>
    <h2 className="h-title">guest <em>list</em></h2>
    {!guests.length && <p className="field-hint">no answers yet. share the link.</p>}
    <Rides guests={guests} />
    {GROUPS.map(([k, label]) => {
      const group = guests.map((g, i) => [g, i]).filter(([g]) => g.answer === k);
      return group.length > 0 && <GuestGroup key={k} k={k} label={label} group={group} limit={limit} />;
    })}
  </section>
);

const GuestGroup = ({ k, label, group, limit }) => (
  <div className="h-group" data-testid={HOST.guestGroup(k)}>
    <h3 className="mono-label h-group-title">{label} · {group.length}</h3>
    <ul className="h-guests">
      {group.map(([g, i]) => (
        <li key={g.id} className="h-guest" data-testid={HOST.guestRow(i)}>
          <div className="h-guest-top">
            <span className="h-guest-name">{g.name}{g.plus_ones ? ` +${g.plus_ones}` : ""}</span>
            {g.answer !== "out" && g.plus_ones > limit && <span className="h-over" data-testid={HOST.overLimit(i)}>over the limit of {limit}</span>}
            <span className={`ans ans-${g.answer}`}>{LABEL[g.answer]}</span>
          </div>
          {g.claim && <span className="mono-label keep-case">bringing {g.claim}</span>}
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
