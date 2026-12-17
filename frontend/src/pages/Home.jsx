import { Link } from "react-router-dom";
import { OCCASIONS, SEASONAL } from "@/config/occasions";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { useOpening } from "@/lib/queries";
import { artUrl } from "@/lib/api";
import { Img } from "@/components/common/Img";

const CardBody = ({ o, thumb }) => (
  <>
    <div className="oc-text">
      <span className="oc-label">{o.label}</span>
      <span className="oc-opens">{o.opens}</span>
      <span className="mono-label">{o.live ? "start here" : "coming soon"}</span>
    </div>
    {thumb && <span className="oc-thumb ph"><Img src={thumb} alt="" loading="lazy" /></span>}
  </>
);

export default function HomePage() {
  const { data: opening } = useOpening("house_party");
  return (
    <main className="maker maker-looks home fade-in">
      <MakerTop />
      <h1 className="headline">What are we <em>celebrating?</em></h1>
      <Link to={`/make/${SEASONAL.id}`} className="oc-card oc-wide is-live rise" data-testid={MAKER.occasionCard(SEASONAL.id)}>
        <CardBody o={SEASONAL} />
      </Link>
      <div className="oc-grid">
        {OCCASIONS.filter((o) => !o.wide).map((o, i) => o.live ? (
          <Link key={o.id} to={`/make/${o.id}`} className="oc-card is-live rise" style={{ animationDelay: `${i * 70}ms` }}
            data-testid={MAKER.occasionCard(o.id)}>
            <CardBody o={o} thumb={artUrl(opening?.thumb_url)} />
          </Link>
        ) : (
          <div key={o.id} className="oc-card is-soon rise" style={{ animationDelay: `${i * 70}ms` }}
            aria-disabled="true" data-testid={MAKER.occasionCard(o.id)}>
            <CardBody o={o} />
          </div>
        ))}
      </div>
    </main>
  );
}
