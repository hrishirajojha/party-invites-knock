import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Cake, Upload } from "lucide-react";
import { api, artUrl } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { STUDIO } from "@/constants/testIds";
import { FileSwap } from "@/components/studio/PairCard";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { CakeOpening } from "@/components/guest/CakeOpening";

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// two photos of the same cake, candles lit and blown out; the flames are found from the difference
export const CakeUpload = ({ token, refresh }) => {
  const [lit, setLit] = useState(null);
  const [out, setOut] = useState(null);
  const [busy, setBusy] = useState(false);
  const send = async () => {
    setBusy(true);
    try {
      const body = new FormData();
      body.append("lit", lit);
      body.append("out", out);
      await api.post("/studio/cakes", body, { headers: { "X-Studio-Token": token } });
      toast.success("Cake added: check the flame dots, then try it");
      setLit(null); setOut(null);
      refresh();
    } catch (e) { failToast(e); } finally { setBusy(false); }
  };
  const pick = (setter) => (e) => { setter(e.target.files?.[0] || null); e.target.value = ""; };
  return (
    <div className="s-cake-upload" data-testid={STUDIO.cakeUpload}>
      <label className="pill"><Upload size={15} /> {lit ? `lit: ${lit.name}` : "cake, candles lit"}
        <input type="file" accept="image/*" hidden onChange={pick(setLit)} data-testid={STUDIO.cakeLit} /></label>
      <label className="pill"><Upload size={15} /> {out ? `out: ${out.name}` : "same cake, blown out"}
        <input type="file" accept="image/*" hidden onChange={pick(setOut)} data-testid={STUDIO.cakeOut} /></label>
      <button type="button" className="pill pill-ink" disabled={!lit || !out || busy} onClick={send} data-testid={STUDIO.cakeSend}>
        {busy ? "adding…" : "add the cake"}</button>
    </div>
  );
};

const TryCake = ({ t, open, setOpen }) => {
  const [round, setRound] = useState(0);
  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); setRound((n) => n + 1); }}>
      <DialogContent className="try-door">
        <DialogTitle className="mono-label">tap the cake</DialogTitle>
        <CakeOpening key={round} opening={t} onOpened={() => setTimeout(() => setRound((n) => n + 1), 1200)}>
          <div className="try-card">the invite</div>
        </CakeOpening>
      </DialogContent>
    </Dialog>
  );
};

// tap the photo to add a flame, tap a dot to remove it; approving saves straight away
export const CakeCard = ({ t, token, onChanged }) => {
  const [flames, setFlames] = useState(t.flames);
  const [trying, setTrying] = useState(false);
  useEffect(() => { setFlames(t.flames); }, [t.flames]);
  const dirty = !same(flames, t.flames);
  const headers = { "X-Studio-Token": token };
  const patch = async (body, msg) => {
    try { await api.patch(`/studio/templates/${t.id}`, body, { headers }); toast.success(msg); onChanged(); } catch (e) { failToast(e); }
  };
  const add = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    setFlames([...flames, { x: +(((e.clientX - r.left) / r.width) * 100).toFixed(1), y: +(((e.clientY - r.top) / r.height) * 100).toFixed(1) }]);
  };
  return (
    <article className="s-card" data-testid={STUDIO.card(t.id)}>
      <header className="s-card-head"><h3 className="s-name">{t.name}</h3><span className="status">your photos</span></header>
      <div className="s-cake-art" onClick={add} data-testid={STUDIO.cakeFlames(t.id)}>
        <img src={artUrl(t.image_url)} alt={`${t.name}, candles lit`} />
        {flames.map((f, i) => (
          <button key={i} type="button" className="s-cake-dot" style={{ left: `${f.x}%`, top: `${f.y}%` }} aria-label={`remove flame ${i + 1}`}
            onClick={(e) => { e.stopPropagation(); setFlames(flames.filter((_, j) => j !== i)); }} data-testid={STUDIO.cakeDot(t.id, i)} />
        ))}
      </div>
      <FileSwap t={t} token={token} onChanged={onChanged} />
      <p className="mono-label">{flames.length} flame{flames.length === 1 ? "" : "s"} · tap the photo to add one, a dot to remove it</p>
      <div className="s-row">
        <button type="button" className="pill" onClick={() => setTrying(true)} disabled={dirty || !t.out_url}
          title={dirty ? "save first" : undefined} data-testid={STUDIO.cakeTry(t.id)}><Cake size={15} /> try the cake</button>
        <button type="button" role="switch" aria-checked={t.approved} className={`toggle ${t.approved ? "is-on" : ""}`} disabled={dirty}
          onClick={() => patch({ approved: !t.approved }, `${t.name} ${t.approved ? "unapproved" : "approved"}`)} data-testid={STUDIO.approved(t.id)}>
          <span className="toggle-dot" /> approved</button>
      </div>
      <button type="button" className="pill pill-ink s-save" disabled={!dirty} onClick={() => patch({ flames }, "Flames saved")}
        data-testid={STUDIO.save(t.id)}>{dirty ? "save flames" : "saved"}</button>
      <TryCake t={t} open={trying} setOpen={setTrying} />
    </article>
  );
};
