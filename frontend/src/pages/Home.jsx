import { useRef } from "react";
import { Link } from "react-router-dom";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { useCardPatterns, useHomeOpenings, useLiveOccasions, useTemplates } from "@/lib/queries";
import { artUrl } from "@/lib/api";
import { OpeningPeek } from "@/components/home/OpeningPeek";

// two of the occasion's approved looks, lying fanned behind the opening photo
const Fan = ({ occasion, group }) => {
  const { data } = useTemplates(occasion, occasion === "seasonal_party" ? { group, enabled: !!group } : {});
  const two = (data || []).filter((t) => t.thumb_url).slice(0, 2);
  return two.map((t, i) => <img key={t.id} className={`oc-fan oc-fan-${i}`} src={artUrl(t.thumb_url)} alt="" loading="lazy" decoding="async" />);
};

const CardBody = ({ o, opening, kind, card }) => (
  <>
    <div className="oc-text">
      <span className="oc-label">{o.label}</span>
      <span className="oc-opens">{o.opens}</span>
      <span className="mono-label" data-testid={MAKER.occasionStatus(o.id)}>{o.live ? "start here" : "coming soon"}</span>
    </div>
    {opening?.image_url && (
      <span className="oc-art" aria-hidden="true">
        <Fan occasion={o.id} group={kind} />
        <span className="oc-thumb"><OpeningPeek o={opening} card={card} /></span>
      </span>
    )}
  </>
);

const OccasionCard = ({ o, i, opening, kind, tile }) => {  // kind: the seasonal kind in season now; tile: the card's approved printed pattern
  const card = useRef(null);
  const props = { ref: card, className: `oc-card oc-${o.id} ${o.live ? "is-live" : "is-soon"} ${opening?.image_url ? "" : "no-thumb"} ${tile ? "has-tile" : ""} rise`,
    style: { animationDelay: `${i * 70}ms`, ...(tile ? { "--tile": `url(${artUrl(tile)})` } : {}), "--pat": `url(/patterns/${o.id === "seasonal_party" ? (kind === "christmas" ? "christmas" : "new_year") : o.id}.svg)`,
    ...(o.id === "us_wedding" ? { "--lace": "url(/patterns/lace.svg)", "--lace-b": "url(/patterns/lace-bottom.svg)" } : {}) }, "data-testid": MAKER.occasionCard(o.id) };
  const body = <CardBody o={o} opening={opening} kind={kind} card={card} />;
  return o.live ? <Link to={`/make/${o.id}`} {...props}>{body}</Link> : <div {...props} aria-disabled="true">{body}</div>;
};

export default function HomePage() {
  const { openings, kind } = useHomeOpenings();
  const { occasions } = useLiveOccasions();
  const tiles = useCardPatterns();
  return (
    <main className="maker maker-looks home fade-in">
      <MakerTop home />
      <h1 className="headline" data-testid="home-heading">Make your own invitations and RSVPs</h1>
      <p className="home-lede" data-testid="home-lede">Pick an occasion, make it yours, and share one link. Guests reply right on the invite.</p>
      <div className="oc-grid">
        {occasions.map((o, i) => <OccasionCard key={o.id} o={o} i={i} opening={openings[o.id]} kind={kind} tile={tiles[o.id]} />)}
      </div>
    </main>
  );
}
