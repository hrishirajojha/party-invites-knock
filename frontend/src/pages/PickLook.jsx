import { useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { InspirationPanel } from "@/components/inspo/InspirationPanel";
import { BIRTHDAY_OCCASIONS, OCCASIONS, SAMPLE } from "@/config/occasions";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { useSeasons, useTemplates } from "@/lib/queries";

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

// small pill rows: a seasonal party's kinds (only those in season), or "any party" / "birthday"
const PillRow = ({ label, items, value, onPick, testId }) => (
  <div className="occ-pills kind-pills" role="group" aria-label={label}>
    {items.map(([k, text]) => (
      <button key={k} type="button" className={`pill ${value === k ? "pill-lime" : ""}`} aria-pressed={value === k}
        onClick={() => onPick(k)} data-testid={testId(k)}>{text}</button>
    ))}
  </div>
);

export default function PickLookPage() {
  const { occasion } = useParams();
  const live = OCCASIONS.find((o) => o.id === occasion && o.live);
  const seasonal = occasion === "seasonal_party";
  const { data: seasons } = useSeasons(seasonal);
  const [kind, setKind] = useState(() => sessionStorage.getItem("kk_kind") || "");
  const [theme, setTheme] = useState(() => sessionStorage.getItem(`kk_theme_${occasion}`) || "any");
  const group = seasonal ? (seasons?.find((s) => s.id === kind) || seasons?.[0])?.id : undefined;
  const { data, isLoading } = useTemplates(occasion, seasonal ? { group, enabled: !!group }
    : { theme: theme === "birthday" ? "birthday" : undefined });
  const pickKind = (k) => { sessionStorage.setItem("kk_kind", k); setKind(k); };
  const pickTheme = (k) => { sessionStorage.setItem(`kk_theme_${occasion}`, k); setTheme(k); };
  const [tab, setTab] = useState(() => (sessionStorage.getItem("kk_inspo") ? "inspiration" : "presets"));
  if (!live) return <Navigate to="/" replace />;
  return (
    <main className="maker maker-looks fade-in">
      <MakerTop back="/" />
      <h1 className="headline">Pick a <em>look</em></h1>
      <Tabs tab={tab} setTab={setTab} />
      <OccasionPills current={occasion} />
      {seasonal && seasons?.length > 0 && <PillRow label="kind of party" items={seasons.map((s) => [s.id, s.label])} value={group}
        onPick={pickKind} testId={MAKER.kindPill} />}
      {seasonal && seasons && !seasons.length && <p className="hint-card">no seasonal parties are open right now</p>}
      {BIRTHDAY_OCCASIONS.includes(occasion) && tab === "presets" && <PillRow label="theme" items={[["any", "any party"], ["birthday", "birthday"]]}
        value={theme} onPick={pickTheme} testId={MAKER.themePill} />}
      {tab === "inspiration" ? <InspirationPanel occasion={occasion} onPresets={() => setTab("presets")} /> : <>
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
