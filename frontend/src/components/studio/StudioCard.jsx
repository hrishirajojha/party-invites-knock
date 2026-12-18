import { useEffect, useState } from "react";
import { toast } from "sonner";
import { BellRing, Loader2, Move, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { SAMPLE } from "@/config/occasions";
import { STUDIO } from "@/constants/testIds";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { AreaHandles } from "@/components/studio/AreaHandles";
import { BellMarker, BellSize } from "@/components/studio/BellMarker";

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const StatusTag = ({ t }) => {
  const label = t.status === "generating" ? "generating…" : t.status === "failed" ? "failed" : t.image_url ? "ready" : "pending";
  return <span className={`status status-${t.status}`} data-testid={STUDIO.status(t.id)}>{label}</span>;
};

const ModelPick = ({ id, model, setModel }) => (
  <div className="seg" role="group" aria-label="image model">
    {["detailed", "fast"].map((m) => (
      <button key={m} type="button" className={`seg-btn ${model === m ? "is-on" : ""}`}
        onClick={() => setModel(m)} data-testid={STUDIO.model(id, m)}>{m}</button>
    ))}
  </div>
);

export const StudioCard = ({ t, token, onChanged }) => {
  const [prompt, setPrompt] = useState(t.prompt);
  const [areas, setAreas] = useState(t.text_areas);
  const [approved, setApproved] = useState(t.approved);
  const [editing, setEditing] = useState(false);
  const [bell, setBell] = useState(t.bell);
  const [marking, setMarking] = useState(false);
  const [variant, setVariant] = useState(0);
  const [model, setModel] = useState("detailed");
  const [busy, setBusy] = useState(false);
  const headers = { "X-Studio-Token": token };
  const dirty = prompt !== t.prompt || !same(areas, t.text_areas) || !same(bell, t.bell);
  const generating = t.status === "generating";
  const isOpening = t.kind === "opening";

  useEffect(() => { setApproved(t.approved); }, [t.approved]);
  useEffect(() => { setBell(t.bell); }, [t.bell?.x, t.bell?.y, t.bell?.d]); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async () => {
    setBusy(true);
    try {
      await api.patch(`/studio/templates/${t.id}`, { prompt, text_areas: areas, ...(isOpening && bell ? { bell } : {}) }, { headers });
      toast.success(`${t.name} saved`);
      onChanged();
    } catch (e) { failToast(e); setApproved(t.approved); } finally { setBusy(false); }
  };

  // approving saves at once, so it can't be lost by leaving the page
  const toggleApproved = async () => {
    const next = !approved;
    setApproved(next);
    try {
      await api.patch(`/studio/templates/${t.id}`, { approved: next }, { headers });
      toast.success(`${t.name} ${next ? "approved" : "unapproved"}`);
      onChanged();
    } catch (e) { failToast(e); setApproved(t.approved); }
  };

  const regenerate = async () => {
    setBusy(true);
    try {
      if (prompt !== t.prompt) await api.patch(`/studio/templates/${t.id}`, { prompt }, { headers });
      await api.post(`/studio/templates/${t.id}/regenerate`, { model }, { headers });
      toast(`Regenerating ${t.name}`);
      onChanged();
    } catch (e) { failToast(e); } finally { setBusy(false); }
  };

  return (
    <article className="s-card" data-testid={STUDIO.card(t.id)}>
      <header className="s-card-head">
        <h3 className="s-name">{t.name}</h3>
        <StatusTag t={t} />
      </header>
      <ArtFrame template={t} testId={STUDIO.art(t.id)} pendingTestId={STUDIO.pending(t.id)}>
        {!isOpening && t.kind !== "background" && <InviteText template={t} variantIndex={variant} areas={areas} content={SAMPLE[t.occasion] || SAMPLE.house_party} />}
        {editing && <AreaHandles templateId={t.id} areas={areas} onChange={setAreas} label={isOpening ? "door, then bell" : "area"} />}
        {marking && <BellMarker templateId={t.id} bell={bell} onChange={setBell} />}
        {generating && <div className="gen-veil"><Loader2 className="spin" size={22} /></div>}
      </ArtFrame>
      {t.kind === "background" && (t.wide_url
        ? <img className="s-wide" src={`${process.env.REACT_APP_BACKEND_URL}${t.wide_url}`} alt={`${t.name}, laptop shape`} data-testid={STUDIO.wide(t.id)} />
        : t.image_url && <p className="mono-label">making the laptop shape…</p>)}
      {t.error && <p className="form-error">That didn't work. Try regenerating.</p>}
      {isOpening && <div className="s-row">
        <button type="button" className={`pill ${marking ? "pill-lime" : ""}`} onClick={() => setMarking(!marking)} disabled={!t.image_url}
          data-testid={STUDIO.markBell(t.id)}><BellRing size={15} /> {marking ? "done marking" : "mark the bell"}</button>
        {marking && <BellSize templateId={t.id} bell={bell} onChange={setBell} />}
      </div>}
      {!isOpening && <div className="s-row">
        <span className="mono-label">type</span>
        <div className="seg">
          {t.variants.map((v, i) => (
            <button key={i} type="button" className={`seg-btn ${variant === i ? "is-on" : ""}`}
              onClick={() => setVariant(i)} data-testid={STUDIO.variant(t.id, i)}
              title={`${v.display} + ${v.accent}`}>{i === 0 ? "main" : `alt ${i}`}</button>
          ))}
        </div>
      </div>}
      {t.kind !== "background" && <>
      <label className="mono-label" htmlFor={`p-${t.id}`}>image prompt</label>
      <textarea id={`p-${t.id}`} className="ink-input s-prompt" rows={6} value={prompt}
        onChange={(e) => setPrompt(e.target.value)} data-testid={STUDIO.prompt(t.id)} />
      <div className="s-row">
        <ModelPick id={t.id} model={model} setModel={setModel} />
        <button type="button" className="pill" onClick={regenerate} disabled={busy || generating}
          data-testid={STUDIO.regenerate(t.id)}><RefreshCw size={15} /> regenerate art</button>
      </div></>}
      <div className="s-row">
        {t.kind !== "background" && <button type="button" className={`pill ${editing ? "pill-lime" : ""}`} onClick={() => setEditing(!editing)}
          data-testid={STUDIO.editArea(t.id)}><Move size={15} /> {editing ? "done adjusting" : isOpening ? "adjust door and bell" : "adjust text area"}</button>}
        <button type="button" role="switch" aria-checked={approved} className={`toggle ${approved ? "is-on" : ""}`}
          onClick={toggleApproved} disabled={!t.image_url} data-testid={STUDIO.approved(t.id)}>
          <span className="toggle-dot" /> approved
        </button>
      </div>
      <button type="button" className="pill pill-ink s-save" onClick={save} disabled={busy || !dirty}
        data-testid={STUDIO.save(t.id)}>{dirty ? "save recipe" : "saved"}</button>
    </article>
  );
};
