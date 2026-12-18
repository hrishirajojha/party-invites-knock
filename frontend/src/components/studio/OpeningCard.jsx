import { useEffect, useState } from "react";
import { toast } from "sonner";
import { DoorOpen, Loader2 } from "lucide-react";
import { api } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { STUDIO } from "@/constants/testIds";
import { FileSwap } from "@/components/studio/PairCard";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { DoorOpening } from "@/components/guest/DoorOpening";
import { BellSize } from "@/components/studio/BellMarker";
import { DoorHandles } from "@/components/studio/DoorHandles";

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const HingePick = ({ id, hinge, setHinge }) => (
  <div className="seg" role="group" aria-label="hinge side">
    {["left", "right"].map((side) => (
      <button key={side} type="button" className={`seg-btn ${hinge === side ? "is-on" : ""}`}
        onClick={() => setHinge(side)} data-testid={STUDIO.hinge(id, side)}>hinge {side}</button>
    ))}
  </div>
);

const TryDoor = ({ t, open, setOpen }) => {
  const [round, setRound] = useState(0);
  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); setRound((n) => n + 1); }}>
      <DialogContent className="try-door">
        <DialogTitle className="mono-label">tap the bell</DialogTitle>
        <DoorOpening key={round} opening={t} onOpened={() => setTimeout(() => setRound((n) => n + 1), 1200)}>
          <div className="try-card">the invite</div>
        </DoorOpening>
      </DialogContent>
    </Dialog>
  );
};

// An uploaded door photo: drag its four corners and the bell, pick the hinge side, then try it.
export const OpeningCard = ({ t, token, onChanged }) => {
  const [corners, setCorners] = useState(t.corners);
  const [bell, setBell] = useState(t.bell);
  const [hinge, setHinge] = useState(t.hinge);
  const [approved, setApproved] = useState(t.approved);
  const [busy, setBusy] = useState(false);
  const [trying, setTrying] = useState(false);
  useEffect(() => { setApproved(t.approved); }, [t.approved]);
  const dirty = !same(corners, t.corners) || !same(bell, t.bell) || hinge !== t.hinge;

  const save = async () => {
    setBusy(true);
    try {
      await api.patch(`/studio/templates/${t.id}`, { corners, bell, hinge }, { headers: { "X-Studio-Token": token } });
      toast.success(`${t.name} saved`);
      onChanged();
    } catch (e) { failToast(e); setApproved(t.approved); } finally { setBusy(false); }
  };

  const toggleApproved = async () => {
    const next = !approved;
    setApproved(next);
    try {
      await api.patch(`/studio/templates/${t.id}`, { approved: next }, { headers: { "X-Studio-Token": token } });
      toast.success(`${t.name} ${next ? "approved" : "unapproved"}`);
      onChanged();
    } catch (e) { failToast(e); setApproved(t.approved); }
  };

  return (
    <article className="s-card" data-testid={STUDIO.card(t.id)}>
      <header className="s-card-head"><h3 className="s-name">{t.name}</h3><span className="status">your photo</span></header>
      <ArtFrame template={t} testId={STUDIO.art(t.id)} pendingTestId={STUDIO.pending(t.id)}>
        <DoorHandles id={t.id} corners={corners} bell={bell} hinge={hinge} onCorners={setCorners} onBell={setBell} />
      </ArtFrame>
      <p className="mono-label s-readout" data-testid={STUDIO.cornerReadout(t.id)}>
        door {corners.map((c) => `${c.x}·${c.y}`).join("  ")}
      </p>
      {t.effect && <FileSwap t={t} token={token} onChanged={onChanged} />}
      <div className="s-row"><BellSize templateId={t.id} bell={bell} onChange={setBell} /></div>
      <div className="s-row">
        <HingePick id={t.id} hinge={hinge} setHinge={setHinge} />
        <button type="button" className="pill" onClick={() => setTrying(true)} disabled={dirty}
          title={dirty ? "save first" : undefined} data-testid={`studio-try-door-${t.id}`}><DoorOpen size={15} /> try the door</button>
      </div>
      <div className="s-row">
        <button type="button" role="switch" aria-checked={approved} className={`toggle ${approved ? "is-on" : ""}`}
          onClick={toggleApproved} disabled={dirty} title={dirty ? "save first" : undefined} data-testid={STUDIO.approved(t.id)}><span className="toggle-dot" /> approved</button>
      </div>
      <button type="button" className="pill pill-ink s-save" onClick={save} disabled={busy || !dirty} data-testid={STUDIO.save(t.id)}>
        {busy ? <Loader2 className="spin" size={15} /> : null} {busy ? "cutting the door…" : "save"}
      </button>
      <TryDoor t={t} open={trying} setOpen={setTrying} />
    </article>
  );
};
