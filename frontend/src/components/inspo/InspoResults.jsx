import { Link } from "react-router-dom";
import { Loader2, Sparkles } from "lucide-react";
import { SAMPLE } from "@/config/occasions";
import { INSPO } from "@/constants/testIds";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";

const LookTile = ({ look }) => {
  if (look.status === "generating") {
    return (
      <div className="look-tile" data-testid={INSPO.look(look.id)}>
        <div className="art-frame"><div className="art-pending making"><Loader2 className="spin" size={20} /><span className="mono-label">making your look</span></div></div>
        <span className="look-name">{look.name}</span>
      </div>
    );
  }
  if (look.status !== "ready") {
    return (
      <div className="look-tile" data-testid={INSPO.look(look.id)}>
        <div className="art-frame"><div className="art-pending"><span className="mono-label">this one didn't work out</span></div></div>
        <span className="look-name">{look.name}</span>
      </div>
    );
  }
  return (
    <Link to={`/make/house_party/${look.id}`} className="look-tile rise" data-testid={INSPO.look(look.id)}>
      <ArtFrame template={look} thumb><InviteText template={look} content={SAMPLE.house_party} /></ArtFrame>
      <span className="look-name">{look.name}</span>
      <span className="mono-label">{look.source === "instant" ? "instant" : "new artwork"}</span>
    </Link>
  );
};

export const InspoResults = ({ s, onGenerate, busy, capMessage }) => (
  <section className="inspo-results fade-in">
    <div className="palette" data-testid={INSPO.palette}>
      {s.palette.map((c) => <span key={c} className="swatch" style={{ background: c }} title={c} />)}
    </div>
    <p className="style-note" data-testid={INSPO.styleNote}>
      <span className="mono-label">{s.style.medium} · {s.style.mood}</span>
      {s.style.note}
    </p>
    <div className="look-grid">
      {s.looks.map((l) => <LookTile key={l.id} look={l} />)}
    </div>
    <div className="gen-row">
      {s.generating ? (
        <p className="making-line" data-testid={INSPO.making}><Loader2 size={16} className="spin" /> making your look. this takes about a minute.</p>
      ) : s.rounds_left > 0 ? (
        <button type="button" className="pill pill-ink" onClick={onGenerate} disabled={busy} data-testid={INSPO.generate}>
          <Sparkles size={15} /> {s.rounds_used === 0 ? "make 2 new artworks" : "make 2 more (last round)"}
        </button>
      ) : null}
      {capMessage && <p className="form-error" role="alert" data-testid={INSPO.cap}>{capMessage}</p>}
      {!s.generating && s.rounds_left === 0 && !capMessage && (
        <p className="field-hint" data-testid={INSPO.cap}>you've used both rounds of new artwork for this invite.</p>
      )}
    </div>
  </section>
);
