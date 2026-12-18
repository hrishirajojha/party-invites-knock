import { MapThumb } from "@/components/maps/MapThumb";
import { Lock, MapPin } from "lucide-react";
import { GUEST } from "@/constants/testIds";

const Row = ({ label, children, testId }) => (
  <div className="g-row" data-testid={testId}>
    <span className="mono-label">{label}</span>
    <span className="g-row-value">{children}</span>
  </div>
);

// a wedding lists each event; its exact place shows once the guest says they're coming to it
const EventRow = ({ e }) => (
  <Row label={e.label} testId={GUEST.event(e.key)}>
    <span className="g-place">
      <span className="g-place-name g-date">{e.when_label}</span>
      {e.where ? <a className="g-map" href={e.place?.url} target="_blank" rel="noopener noreferrer"><MapPin size={14} /> {e.where}</a>
        : <span className="g-lock">{e.area && `${e.area} · `}<Lock size={14} aria-hidden="true" /> place unlocks when you say you're coming</span>}
      {e.dress && <span className="g-place-address">dress: {e.dress}</span>}
    </span>
  </Row>
);

export const InviteDetails = ({ inv }) => (
  <section className="g-details">
    {inv.events?.length > 0 ? inv.events.map((e) => <EventRow key={e.key} e={e} />) : <>
    <Row label="when" testId={GUEST.when}><span className="g-date">{inv.when_label}</span></Row>
    {inv.where ? (
      <Row label="where" testId={GUEST.where}>
        <span className="g-place">
          <span className="g-place-name" data-testid={GUEST.placeName}>{inv.where}</span>
          {inv.address_line && <span className="g-place-address" data-testid={GUEST.placeAddress}>{inv.address_line}</span>}
        </span>
        {inv.place?.lat != null && <MapThumb lat={inv.place.lat} lng={inv.place.lng} testId={GUEST.whereThumb} />}
        <a className="g-map" href={inv.place?.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.whereMapLink}>
          <MapPin size={14} /> open in <span className="keep-case">Google Maps</span>
        </a>
      </Row>
    ) : (
      <Row label="where" testId={GUEST.whereLocked}>
        {inv.area && <span className="g-area" data-testid={GUEST.whereArea}>{inv.area}</span>}
        <span className="g-lock" data-testid={GUEST.lockNote}><Lock size={14} aria-hidden="true" /> the exact address unlocks when you say {inv.occasion === "us_wedding" ? "you're attending" : "“I'm in”"}</span>
      </Row>
    )}
    </>}
    {inv.dress_code && <Row label="dress code" testId={GUEST.dress}>{inv.dress_code}</Row>}
    {inv.gifts && <Row label="gifts" testId={GUEST.gifts}>{inv.gifts}</Row>}
    {inv.registry_url && <Row label="registry" testId={GUEST.registry}><a className="g-map" href={inv.registry_url} target="_blank" rel="noopener noreferrer">see the registry</a></Row>}
    {inv.hotel_url && <Row label="hotel block" testId={GUEST.hotel}><a className="g-map" href={inv.hotel_url} target="_blank" rel="noopener noreferrer">book a room</a></Row>}
    {inv.carry?.length > 0 && (
      <Row label="what to carry" testId={GUEST.carry}>
        <ul className="g-bring">{inv.carry.map((c) => <li key={c}>{c}</li>)}</ul>
      </Row>
    )}
    {inv.bring_none && inv.bring.length === 0 && <Row label="what to bring" testId="guest-bring-none">just bring yourselves</Row>}
    {inv.bring.length > 0 && (
      <Row label="what to bring">
        <ul className="g-bring">
          {inv.bring.map((b, i) => (
            <li key={b.item} data-testid={GUEST.bringItem(i)} className={b.claimed_by ? "is-claimed" : ""}>
              {b.item}{b.claimed_by && <em> · {b.claimed_by} has it</em>}
            </li>
          ))}
        </ul>
      </Row>
    )}
  </section>
);


export const Notes = ({ notes, title = "signed by the guests" }) => notes.length > 0 && (
  <section className="g-notes" data-testid={GUEST.notes}>
    <h3 className="mono-label">{title}</h3>
    <ul>
      {notes.map((n, i) => (
        <li key={i} className="sig" style={{ transform: `rotate(${i % 2 ? 1.2 : -1.4}deg)` }}>
          <span className="sig-note">“{n.note}”</span>
          <span className="sig-name">— {n.name}</span>
        </li>
      ))}
    </ul>
  </section>
);
