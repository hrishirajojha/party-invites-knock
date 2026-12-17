import { useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { InspirationPanel } from "@/components/inspo/InspirationPanel";
import { OCCASIONS, SAMPLE } from "@/config/occasions";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { useTemplates } from "@/lib/queries";

const Tabs = ({ tab, setTab }) => (
  <div className="pill-tabs" role="tablist">
    {[["presets", "presets"], ["inspiration", "my own inspiration"]].map(([k, label]) => (
      <button key={k} role="tab" aria-selected={tab === k} className={`pill-tab ${tab === k ? "is-on" : ""}`}
        onClick={() => setTab(k)} data-testid={MAKER.lookTab(k)}>{label}</button>
    ))}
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
  const [tab, setTab] = useState(() => (sessionStorage.getItem("kk_inspo") ? "inspiration" : "presets"));
  if (!live) return <Navigate to="/" replace />;
  return (
    <main className="maker maker-looks fade-in">
      <MakerTop back="/" />
      <h1 className="headline">Pick a <em>look</em></h1>
      <Tabs tab={tab} setTab={setTab} />
      <OccasionPills current={occasion} />
      {tab === "inspiration" ? <InspirationPanel onPresets={() => setTab("presets")} /> : <>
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
      </>}
    </main>
  );
}
