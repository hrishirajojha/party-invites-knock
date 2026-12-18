import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Move, Play, Upload } from "lucide-react";
import { api, artUrl } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { STUDIO } from "@/constants/testIds";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { AreaHandles } from "@/components/studio/AreaHandles";
import { PairOpening } from "@/components/guest/PairOpening";

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const LINE = { doors: "centre split, % across", envelope: "fold line, % down" };

// replace an opening's closed photo, open photo or sound with the host's own file, used as it is
export const FileSwap = ({ t, token, onChanged }) => {
  const [busy, setBusy] = useState("");
  const send = (which) => async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(which);
    try {
      const body = new FormData();
      body.append("file", file);
      await api.post(`/studio/openings/${t.id}/file`, body, { params: { which }, headers: { "X-Studio-Token": token } });
      toast.success(`${t.name}: ${which} ${which === "sound" ? "file" : "photo"} replaced`);
      onChanged();
    } catch (err) { failToast(err); } finally { setBusy(""); }
  };
  const slots = [...(t.effect === "envelope" ? [] : [["closed", "closed photo"]]), ["open", "open photo"], ["sound", t.sound_url ? "replace sound" : "add a sound"]];
  return (
    <div className="s-row s-swap">
      {slots.map(([k, label]) => (
        <label key={k} className="pill" data-testid={STUDIO.swap(t.id, k)}>
          <Upload size={14} /> {busy === k ? "uploading…" : label}
          <input type="file" accept={k === "sound" ? "audio/mpeg,audio/*" : "image/*"} hidden onChange={send(k)} disabled={!!busy} />
        </label>
      ))}
      {t.sound_url && <audio controls src={artUrl(t.sound_url)} className="s-audio" data-testid={STUDIO.sound(t.id)} />}
    </div>
  );
};

const TryPair = ({ t, open, setOpen }) => {
  const [round, setRound] = useState(0);
  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); setRound((n) => n + 1); }}>
      <DialogContent className="try-door">
        <DialogTitle className="mono-label">tap the tap point</DialogTitle>
        <PairOpening key={round} opening={t} title="Asha & Ravi" onOpened={() => setTimeout(() => setRound((n) => n + 1), 1200)}>
          <div className="try-card">the invite</div>
        </PairOpening>
      </DialogContent>
    </Dialog>
  );
};

// a photo-pair opening: drag the moving part and the tap point, set the hinge or fold line, try it, approve it
export const PairCard = ({ t, token, onChanged }) => {
  const [areas, setAreas] = useState(t.text_areas);
  const [line, setLine] = useState(t.line);
  const [editing, setEditing] = useState(false);
  const [trying, setTrying] = useState(false);
  useEffect(() => { setAreas(t.text_areas); setLine(t.line); }, [t.text_areas, t.line]);
  const dirty = !same(areas, t.text_areas) || line !== t.line;
  const headers = { "X-Studio-Token": token };
  const patch = async (body, msg) => {
    try { await api.patch(`/studio/templates/${t.id}`, body, { headers }); toast.success(msg); onChanged(); } catch (e) { failToast(e); }
  };
  return (
    <article className="s-card" data-testid={STUDIO.card(t.id)}>
      <header className="s-card-head"><h3 className="s-name">{t.name}</h3><span className="status">your photos</span></header>
      <div className="s-cake-art">
        <img src={artUrl(t.image_url)} alt={`${t.name}, closed`} />
        {LINE[t.effect] && line != null && <span className={`s-line s-line-${t.effect}`} style={t.effect === "doors" ? { left: `${line}%` } : { top: `${line}%` }} />}
        {editing && <AreaHandles templateId={t.id} areas={areas} onChange={setAreas} label="moving part, then tap point" />}
      </div>
      <FileSwap t={t} token={token} onChanged={onChanged} />
      {LINE[t.effect] && (
        <label className="mono-label s-row">{LINE[t.effect]}
          <input type="range" min={0} max={100} step={0.5} value={line ?? 50} onChange={(e) => setLine(+e.target.value)} data-testid={STUDIO.line(t.id)} /> {line}
        </label>
      )}
      <div className="s-row">
        <button type="button" className={`pill ${editing ? "pill-lime" : ""}`} onClick={() => setEditing(!editing)} data-testid={STUDIO.editArea(t.id)}>
          <Move size={15} /> {editing ? "done adjusting" : "mark moving part and tap point"}</button>
        <button type="button" className="pill" onClick={() => setTrying(true)} disabled={dirty} data-testid={STUDIO.tryPair(t.id)}><Play size={15} /> try it</button>
        <button type="button" role="switch" aria-checked={t.approved} className={`toggle ${t.approved ? "is-on" : ""}`} disabled={dirty}
          onClick={() => patch({ approved: !t.approved }, `${t.name} ${t.approved ? "unapproved" : "approved"}`)} data-testid={STUDIO.approved(t.id)}>
          <span className="toggle-dot" /> approved</button>
      </div>
      <button type="button" className="pill pill-ink s-save" disabled={!dirty} onClick={() => patch({ text_areas: areas, line }, `${t.name} saved`)}
        data-testid={STUDIO.save(t.id)}>{dirty ? "save" : "saved"}</button>
      <TryPair t={t} open={trying} setOpen={setTrying} />
    </article>
  );
};
