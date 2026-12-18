import { useState } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router-dom";
import { InspirationPanel } from "@/components/inspo/InspirationPanel";
import { SAMPLE } from "@/config/occasions";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { useLiveOccasions, useSeasons, useTemplates } from "@/lib/queries";

const Tabs = ({ tab, setTab }) => (
  <div className="pill-tabs" role="tablist">
    {[["presets", "presets"], ["inspiration", "my own inspiration"]].map(([k, label]) => (
      <button key={k} role="tab" aria-selected={tab === k} className={`pill-tab ${tab === k ? "is-on" : ""}`}
        onClick={() => setTab(k)} data-testid={MAKER.lookTab(k)}>{label}</button>
    ))}
  </div>
);

const WEDDINGS = ["indian_wedding", "us_wedding"];
// on a wedding page only the two weddings are offered, so no party wording shows in the wedding flow
const OccasionPills = ({ current, occasions }) => (
  <div className="occ-pills">
    {occasions.filter((o) => !WEDDINGS.includes(current) || WEDDINGS.includes(o.id)).map((o) => o.live ? (
      <Link key={o.id} to={`/make/${o.id}`} className={`pill ${o.id === current ? "pill-on" : ""}`}
        data-testid={MAKER.occasionPill(o.id)}>{o.label.toLowerCase()}</Link>
    ) : (
      <span key={o.id} className="pill is-disabled" data-testid={MAKER.occasionPill(o.id)}>{o.label.toLowerCase()} · soon</span>
    ))}
  </div>
);

// small pill row: a seasonal party's kinds (only those in season)
const PillRow = ({ label, items, value, onPick, testId }) => (
  <div className="occ-pills kind-pills" role="group" aria-label={label}>
    {items.map(([k, text]) => (
      <button key={k} type="button" className={`pill ${value === k ? "pill-on" : ""}`} aria-pressed={value === k}
        onClick={() => onPick(k)} data-testid={testId(k)}>{text}</button>
    ))}
  </div>
);

export default function PickLookPage() {
  const { occasion } = useParams();
  const editId = useSearchParams()[0].get("edit");  // picking another look for an invite already sent
  const { occasions, checking } = useLiveOccasions();
  const live = occasions.find((o) => o.id === occasion && o.live);
  const seasonal = occasion === "seasonal_party";
  const { data: seasons } = useSeasons(seasonal);
  const [kind, setKind] = useState(() => sessionStorage.getItem("kk_kind") || "");
  const group = seasonal ? (seasons?.find((s) => s.id === kind) || seasons?.[0])?.id : undefined;
  const { data, isLoading } = useTemplates(occasion, seasonal ? { group, enabled: !!group } : {});
  const pickKind = (k) => { sessionStorage.setItem("kk_kind", k); setKind(k); };
  const [tab, setTab] = useState(() => (sessionStorage.getItem("kk_inspo") ? "inspiration" : "presets"));
  if (!live && !checking) return <Navigate to="/" replace />;
  if (!live) return <main className="maker"><MakerTop back="/" /><p className="mono-label">loading…</p></main>;
  return (
    <main className="maker maker-looks fade-in">
      <MakerTop back={editId ? `/parties/${editId}` : "/"} />
      <h1 className="headline">{editId ? <>Pick a new <em>look</em></> : <>Pick a <em>look</em></>}</h1>
      {!editId && <Tabs tab={tab} setTab={setTab} />}
      {!editId && <OccasionPills current={occasion} occasions={occasions} />}
      {seasonal && seasons?.length > 0 && <PillRow label="kind of party" items={seasons.map((s) => [s.id, s.label])} value={group}
        onPick={pickKind} testId={MAKER.kindPill} />}
      {seasonal && seasons && !seasons.length && <p className="hint-card">no seasonal parties are open right now</p>}
      {tab === "inspiration" && !editId ? <InspirationPanel occasion={occasion} onPresets={() => setTab("presets")} /> : <>
      {isLoading && <p className="mono-label">loading looks…</p>}
      {data && !data.length && <p className="mono-label">no looks are ready yet</p>}
      <div className="look-grid">
        {data?.map((t, i) => (
          <Link key={t.id} to={`/make/${occasion}/${t.id}${editId ? `?edit=${editId}&from=look` : ""}`} className="look-tile rise" style={{ animationDelay: `${i * 50}ms` }}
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
