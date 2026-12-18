import { useState } from "react";
import { Loader2, Minus, Plus } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { GUEST } from "@/constants/testIds";
import { EmergentLine } from "@/components/guest/EmergentCredit";
import { BringReminder } from "@/components/guest/BringReminder";

const ANSWERS = [["in", "I'm in"], ["maybe", "maybe"], ["out", "can't"]];
const US_ANSWERS = [["in", "attending"], ["out", "not attending"]];
const CONFIRM = { in: "you're in", maybe: "noted as a maybe", out: "sorry you can't make it" };
const START = (inv) => (inv.occasion === "indian_wedding" ? "out" : "");

const Stepper = ({ value, max, onChange }) => (
  <div className="stepper">
    <button type="button" className="pill icon-pill" onClick={() => onChange(Math.max(0, value - 1))} aria-label="fewer plus-ones" data-testid={GUEST.plusMinus}><Minus size={16} /></button>
    <span className="stepper-n" data-testid={GUEST.plusCount}>+{value}</span>
    <button type="button" className="pill icon-pill" disabled={value >= max} onClick={() => onChange(Math.min(max, value + 1))} aria-label="more plus-ones" data-testid={GUEST.plusPlus}><Plus size={16} /></button>
  </div>
);

const ClaimPicker = ({ bring, mine, value, onChange }) => (
  <div className="claim-list">
    <button type="button" className={`pill ${!value ? "pill-on" : ""}`} onClick={() => onChange(null)} data-testid={GUEST.claimNone}>nothing, just me</button>
    {bring.map((b, i) => {
      const taken = b.claimed_by && b.item !== mine;
      return (
        <button key={b.item} type="button" disabled={taken} className={`pill ${value === b.item ? "pill-on" : ""}`}
          onClick={() => onChange(b.item)} data-testid={GUEST.claim(i)}>{b.item}{taken ? " · taken" : ""}</button>
      );
    })}
  </div>
);

// Indian wedding: one switch per event, and which side the guest is from
const WeddingAnswers = ({ inv, form, setForm }) => {
  const flip = (k) => setForm((f) => {
    const events = { ...f.events, [k]: !f.events[k] };
    return { ...f, events, answer: Object.values(events).some(Boolean) ? "in" : "out" };
  });
  return (
    <>
      <div className="rsvp-stack" data-testid={GUEST.events}>
        {inv.events.map((e) => (
          <button key={e.key} type="button" role="switch" aria-checked={!!form.events[e.key]} className={`pill ev-row ${form.events[e.key] ? "pill-on" : ""}`}
            onClick={() => flip(e.key)} data-testid={GUEST.rsvpEvent(e.key)}>
            {e.label} <span className="ev-when">· {e.when_label}</span>
          </button>
        ))}
      </div>
      <div className="rsvp-stack"><span className="mono-label">i'm from</span>
        <div className="claim-list" role="group" aria-label="side">
          {[["bride", "the bride's side"], ["groom", "the groom's side"]].map(([k, label]) => (
            <button key={k} type="button" className={`pill ${form.side === k ? "pill-on" : ""}`} aria-pressed={form.side === k}
              onClick={() => setForm((f) => ({ ...f, side: k }))} data-testid={GUEST.side(k)}>{label}</button>
          ))}
        </div>
      </div>
    </>
  );
};

const Confirmation = ({ inv, token, me, onChange }) => (
  <div className="rsvp-done fade-in" data-testid={GUEST.confirm}>
    <p className="rsvp-done-title">{CONFIRM[me.answer]}, {me.name.split(" ")[0]}.</p>
    {me.claim && <p className="field-hint">you're bringing {me.claim}.</p>}
    {me.claim && me.answer === "in" && inv.when && <BringReminder inv={inv} me={me} token={token} />}
    <button type="button" className="pill" onClick={onChange} data-testid={GUEST.change}>change my answer</button>
    <EmergentLine />
  </div>
);

export const RsvpBlock = ({ inv, token, onSaved, onConflict }) => {
  const me = inv.me;
  const [editing, setEditing] = useState(!me);
  const [form, setForm] = useState({ name: me?.name || "", answer: me?.answer || START(inv), plus_ones: me?.plus_ones || 0, claim: me?.claim || null, note: me?.note || "", ride: me?.ride || null,
    events: me?.events || {}, side: me?.side || null, meal: me?.meal || null, song_request: me?.song_request || "" });
  const us = inv.occasion === "us_wedding";
  const wedding = inv.occasion === "indian_wedding";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }));

  if (me && !editing) return <Confirmation inv={inv} token={token} me={me} onChange={() => setEditing(true)} />;

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const studio = localStorage.getItem("kk_studio_token");  // owner mode: no reply limit
      const headers = { ...(token ? { "X-Guest-Token": token } : {}), ...(studio ? { "X-Studio-Token": studio } : {}) };
      const { data } = await api.post(`/invites/${inv.id}/rsvp`, { ...form, claim: form.answer === "in" ? form.claim : null }, { headers });
      onSaved(data);
      setEditing(false);
    } catch (err) {
      setError(errorText(err));
      if (err?.response?.status === 409) { set("claim")(null); onConflict(); }
    } finally { setBusy(false); }
  };

  return (
    <form className="rsvp" onSubmit={submit}>
      <h2 className="rsvp-title">are you <em>coming?</em></h2>
      <input className="ink-input" placeholder="your name" maxLength={40} value={form.name} onChange={(e) => set("name")(e.target.value)} aria-label="your name" data-testid={GUEST.name} />
      {wedding ? <WeddingAnswers inv={inv} form={form} setForm={setForm} /> : <div className="answer-row">
        {(us ? US_ANSWERS : ANSWERS).map(([k, label]) => (
          <button key={k} type="button" className={`pill ${form.answer === k ? "pill-on" : ""}`} onClick={() => set("answer")(k)} data-testid={GUEST.answer(k)}>{label}</button>
        ))}
      </div>}
      {form.answer && form.answer !== "out" && (
        <>
          {inv.plus_ones_max > 0 && (
            <div className="rsvp-line" data-testid={GUEST.plusRow}>
              <span className="mono-label" data-testid={GUEST.plusLabel}>plus-ones · up to {inv.plus_ones_max}</span>
              <Stepper value={form.plus_ones} max={inv.plus_ones_max} onChange={set("plus_ones")} />
            </div>
          )}
          {us && inv.meals?.length > 0 && (
            <div className="rsvp-stack"><span className="mono-label">meal</span>
              <div className="claim-list" role="group" aria-label="meal">
                {inv.meals.map((m, i) => (
                  <button key={m} type="button" className={`pill ${form.meal === m ? "pill-on" : ""}`} aria-pressed={form.meal === m}
                    onClick={() => set("meal")(m)} data-testid={GUEST.meal(i)}>{m}</button>
                ))}
              </div>
            </div>
          )}
          {us && <input className="ink-input" placeholder="a song request for the dance floor (optional)" maxLength={80} value={form.song_request}
            onChange={(e) => set("song_request")(e.target.value)} aria-label="song request" data-testid={GUEST.songRequest} />}
          {inv.occasion === "outdoor_party" && (
            <div className="rsvp-stack"><span className="mono-label">getting there</span>
              <div className="claim-list" role="group" aria-label="rides">
                {[["need", "I need a ride"], ["offer", "I can offer a ride"]].map(([k, label]) => (
                  <button key={k} type="button" className={`pill ${form.ride === k ? "pill-on" : ""}`} aria-pressed={form.ride === k}
                    onClick={() => set("ride")(form.ride === k ? null : k)} data-testid={GUEST.ride(k)}>{label}</button>
                ))}
              </div>
            </div>
          )}
          {inv.bring.length > 0 && form.answer === "in" && (
            <div className="rsvp-stack"><span className="mono-label">i'll bring</span>
              <ClaimPicker bring={inv.bring} mine={me?.claim} value={form.claim} onChange={(v) => { setError(""); set("claim")(v); }} />
            </div>
          )}
          {inv.bring.length > 0 && form.answer === "maybe" && (
            <p className="field-hint" data-testid={GUEST.claimHint}>say “I'm in” to claim something to bring{me?.claim ? `. ${me.claim} goes back on the list` : ""}.</p>
          )}
        </>
      )}
      <input className="ink-input" placeholder={inv.occasion === "birthday" ? "leave a birthday wish (optional)" : wedding || us ? "a note to the couple (optional)" : "leave a one-line note (optional)"} maxLength={80} value={form.note} onChange={(e) => set("note")(e.target.value)} aria-label="note" data-testid={GUEST.note} />
      {error && <FailNote text={error} onRetry={() => submit({ preventDefault() {} })} testId={GUEST.error} />}
      <button type="submit" className="pill pill-ink pill-big" disabled={busy || !form.name.trim() || (wedding ? !form.side : !form.answer) || (us && form.answer === "in" && inv.meals?.length > 0 && !form.meal)} data-testid={GUEST.submit}>
        {busy && <Loader2 size={16} className="spin" />} send my answer
      </button>
    </form>
  );
};
