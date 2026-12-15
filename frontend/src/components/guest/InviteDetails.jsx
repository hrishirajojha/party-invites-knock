import { Lock, MapPin } from "lucide-react";
import { GUEST } from "@/constants/testIds";

const Row = ({ label, children, testId }) => (
  <div className="g-row" data-testid={testId}>
    <span className="mono-label">{label}</span>
    <span className="g-row-value">{children}</span>
  </div>
);

export const InviteDetails = ({ inv }) => (
  <section className="g-details">
    <Row label="when" testId={GUEST.when}>{inv.when_label}</Row>
    {inv.where ? (
      <Row label="where" testId={GUEST.where}>
        {inv.where}
        <a className="g-map" href={`https://maps.google.com/?q=${encodeURIComponent(inv.where)}`} target="_blank" rel="noopener noreferrer">
          <MapPin size={14} /> map
        </a>
      </Row>
    ) : (
      <Row label="where" testId={GUEST.whereLocked}><Lock size={14} /> the address unlocks when you say “I'm in”</Row>
    )}
    {inv.dress_code && <Row label="dress code" testId={GUEST.dress}>{inv.dress_code}</Row>}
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

export const SongPlayer = ({ song }) => (
  <section className="g-song" data-testid={GUEST.song}>
    <iframe title="party song" src={song.embed_url} height={song.height} loading="lazy"
      allow="autoplay *; encrypted-media *; clipboard-write" className="song-frame" />
  </section>
);

export const Notes = ({ notes }) => notes.length > 0 && (
  <section className="g-notes" data-testid={GUEST.notes}>
    <h3 className="mono-label">signed by the guests</h3>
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
