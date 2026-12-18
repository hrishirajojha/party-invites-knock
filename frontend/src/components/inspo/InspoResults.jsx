import { useState } from "react";
import { Link } from "react-router-dom";
import { Loader2, Sparkles } from "lucide-react";
import { SAMPLE } from "@/config/occasions";
import { INSPO } from "@/constants/testIds";
import { EarlyFields } from "@/components/inspo/EarlyFields";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";

const Chips = ({ label, items, on, toggle, kind }) => items.length > 0 && (
  <div className="brief-group">
    <span className="mono-label">{label}</span>
    <div className="chips">
      {items.map((it, i) => (
        <button key={it} type="button" aria-pressed={on.includes(it)} className={`chip-toggle ${on.includes(it) ? "is-on" : ""}`}
          onClick={() => toggle(it)} data-testid={INSPO.chip(kind, i)}>{it}</button>
      ))}
    </div>
  </div>
);

const OptionTile = ({ look }) => {
  if (look.status === "generating") {
    return (
      <div className="look-tile" data-testid={INSPO.look(look.id)}>
        <div className="paper-wait" data-testid={INSPO.placeholder(look.id)}><span className="mono-label">{STAGE_WORDS[look.stage] || "choosing colours"}</span></div>
        <span className="look-name">&nbsp;</span>
      </div>
    );
  }
  if (look.status !== "ready") {
    return null;  // an option that didn't come out is never shown as a tile
  }
  return (
    <Link to={`/make/${look.occasion || "house_party"}/${look.id}`} className="look-tile rise" data-testid={INSPO.look(look.id)}>
      <ArtFrame template={look} thumb><InviteText template={look} content={SAMPLE[look.occasion] || SAMPLE.house_party} /></ArtFrame>
      <span className="look-name">{look.name}</span>
      {look.qa_note && <span className="qa-note" data-testid={INSPO.qaNote(look.id)}>heads up: {look.qa_note}</span>}
    </Link>
  );
};

const STAGE_WORDS = { colours: "choosing colours", painting: "painting", "painting again": "painting it again", checking: "checking it" };

// one plain line for where the round is: choosing colours, painting your first look, checking it
const stageLine = (looks) => {
  const ready = looks.filter((l) => l.status === "ready").length;
  const going = looks.filter((l) => l.status === "generating").map((l) => l.stage);
  if (going.includes("checking")) return ready ? "checking your second look" : "checking it";
  if (!going.length || going.every((g) => !g || g === "colours")) return "choosing colours";
  const which = ready ? "your second look" : "your first look";
  return going.includes("painting again") && !going.includes("painting") ? `painting ${which} again` : `painting ${which}`;
};

export const InspoResults = ({ s, onGenerate, onRetry, busy, capMessage }) => {
  const failed = s.looks.filter((l) => l.status === "failed").length;
  const [keep, setKeep] = useState(s.brief.keep);
  const [deco, setDeco] = useState(s.brief.decorations);
  const [back, setBack] = useState([]);
  const flip = (list, set) => (it) => set(list.includes(it) ? list.filter((x) => x !== it) : [...list, it]);
  return (
    <section className="inspo-results fade-in">
      <div className="brief" data-testid={INSPO.brief}>
        <Chips label="keeping" items={s.brief.keep} on={keep} toggle={flip(keep, setKeep)} kind="keep" />
        <Chips label="decorations" items={s.brief.decorations} on={deco} toggle={flip(deco, setDeco)} kind="deco" />
        <Chips label="leaving out · tap one to bring it back" items={s.brief.drop} on={back} toggle={flip(back, setBack)} kind="drop" />
        <p className="style-note" data-testid={INSPO.styleNote}>{s.brief.medium}. {s.brief.composition}.</p>
        {s.brief.has_people && <p className="style-note" data-testid="inspo-people-note">Those pictures have people in them, so we kept the setting and left them out.</p>}
        <div className="palette" data-testid={INSPO.palette}>
          {s.palette.map((c) => <span key={c} className="swatch" style={{ background: c }} title={c} />)}
        </div>
      </div>
      {s.looks.some((l) => l.status !== "failed") && <div className="look-grid">{s.looks.map((l) => <OptionTile key={l.id} look={l} />)}</div>}
      {(s.generating || s.looks.length > 0) && <EarlyFields occasion={s.occasion} />}
      {failed > 0 && !s.generating && (
        <p className="field-hint inspo-failed" data-testid={INSPO.failedLine}>
          {failed === 1 ? "one look didn't come out." : `${failed} looks didn't come out.`}{" "}
          <button type="button" className="link-btn" onClick={onRetry} disabled={busy} data-testid={INSPO.retry}>try again</button>
        </p>
      )}
      <div className="gen-row">
        {s.generating ? (
          <p className="making-line" data-testid={INSPO.making}><Loader2 size={16} className="spin" /> <span data-testid={INSPO.stage}>{stageLine(s.looks)}</span></p>
        ) : s.rounds_left > 0 && !capMessage && !failed ? (
          <button type="button" className="pill pill-ink pill-big" onClick={() => onGenerate(keep, deco, back)} disabled={busy || !keep.length} data-testid={INSPO.generate}>
            <Sparkles size={15} /> {s.rounds_used === 0 ? "make my look" : s.rounds_left > 1 ? "make 2 more" : "make 2 more (last round)"}
          </button>
        ) : null}
        {!keep.length && <p className="field-hint">keep at least one thing switched on.</p>}
        {capMessage}
        {!s.generating && s.rounds_left === 0 && !capMessage && (
          <p className="field-hint" data-testid={INSPO.cap}>you've used both rounds of new artwork for this invite.</p>
        )}
      </div>
    </section>
  );
};
