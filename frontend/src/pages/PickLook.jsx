import { Link, Navigate, useParams } from "react-router-dom";
import { OCCASIONS, SAMPLE } from "@/config/occasions";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { useTemplates } from "@/lib/queries";

const Tabs = () => (
  <div className="pill-tabs" role="tablist">
    <button role="tab" aria-selected="true" className="pill-tab is-on" data-testid={MAKER.lookTab("presets")}>presets</button>
    <button role="tab" aria-selected="false" disabled className="pill-tab" data-testid={MAKER.lookTab("inspiration")}>
      my own inspiration <span className="soon">soon</span>
    </button>
  </div>
);

const OccasionPills = ({ current }) => (
  <div className="occ-pills">
    {OCCASIONS.map((o) => o.live ? (
      <Link key={o.id} to={`/make/${o.id}`} className={`pill ${o.id === current ? "pill-lime" : ""}`}
        data-testid={MAKER.occasionPill(o.id)}>{o.label.toLowerCase()}</Link>
    ) : (
      <span key={o.id} className="pill is-disabled" data-testid={MAKER.occasionPill(o.id)}>{o.label.toLowerCase()} · soon</span>
    ))}
  </div>
);

export default function PickLookPage() {
  const { occasion } = useParams();
  const live = OCCASIONS.find((o) => o.id === occasion && o.live);
  const { data, isLoading } = useTemplates(occasion);
  if (!live) return <Navigate to="/" replace />;
  return (
    <main className="maker fade-in">
      <MakerTop back="/" />
      <h1 className="headline">Pick a <em>look</em></h1>
      <Tabs />
      <OccasionPills current={occasion} />
      {isLoading && <p className="mono-label">loading looks…</p>}
      {data && !data.length && <p className="mono-label">no looks are ready yet</p>}
      <div className="look-grid">
        {data?.map((t, i) => (
          <Link key={t.id} to={`/make/${occasion}/${t.id}`} className="look-tile rise" style={{ animationDelay: `${i * 50}ms` }}
            data-testid={MAKER.lookTile(t.id)}>
            <ArtFrame template={t} thumb>
              <InviteText template={t} content={SAMPLE[occasion]} />
            </ArtFrame>
            <span className="look-name">{t.name}</span>
          </Link>
        ))}
      </div>
    </main>
  );
}
