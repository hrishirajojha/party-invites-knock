import { useState } from "react";
import { Link } from "react-router-dom";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { useLiveOccasions, useOpeningThumbs } from "@/lib/queries";
import { artUrl } from "@/lib/api";

// the thumbnail slot shows only once its image has loaded; until then (or if it fails) the text takes the full width
const Thumb = ({ src, shown, onShown }) => (
  <span className="oc-thumb" style={shown ? undefined : { display: "none" }}>
    <img src={src} alt="" onLoad={() => onShown(true)} onError={() => onShown(false)} /></span>
);

const CardBody = ({ o, thumb, shown, onShown }) => (
  <>
    <div className="oc-text">
      <span className="oc-label">{o.label}</span>
      <span className="oc-opens">{o.opens}</span>
      <span className="mono-label" data-testid={MAKER.occasionStatus(o.id)}>{o.live ? "start here" : "coming soon"}</span>
    </div>
    {thumb && <Thumb src={thumb} shown={shown} onShown={onShown} />}
  </>
);

const OccasionCard = ({ o, i, thumb }) => {
  const [shown, setShown] = useState(false);
  const props = { className: `oc-card ${o.live ? "is-live" : "is-soon"} ${shown ? "" : "no-thumb"} rise`, style: { animationDelay: `${i * 70}ms` }, "data-testid": MAKER.occasionCard(o.id) };
  const body = <CardBody o={o} thumb={thumb && artUrl(thumb)} shown={shown} onShown={setShown} />;
  return o.live ? <Link to={`/make/${o.id}`} {...props}>{body}</Link> : <div {...props} aria-disabled="true">{body}</div>;
};

export default function HomePage() {
  const thumbs = useOpeningThumbs();
  const { occasions } = useLiveOccasions();
  return (
    <main className="maker maker-looks home fade-in">
      <MakerTop />
      <h1 className="headline">What are we <em>celebrating?</em></h1>
      <div className="oc-grid">
        {occasions.map((o, i) => <OccasionCard key={o.id} o={o} i={i} thumb={thumbs[o.id]} />)}
      </div>
    </main>
  );
}
