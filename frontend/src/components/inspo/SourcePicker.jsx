import { useEffect, useRef, useState } from "react";
import { ImagePlus, Link2, Loader2, X } from "lucide-react";
import { api, artUrl, errorText } from "@/lib/api";
import { INSPO } from "@/constants/testIds";

const MAX = 3;

const Thumb = ({ r, i, onRemove }) => (
  <figure className="ref-thumb" data-testid={INSPO.ref(i)}>
    <img src={r.url} alt="your inspiration" />
    <figcaption className="mono-label">your inspiration</figcaption>
    <button type="button" className="ref-x" aria-label="remove this image" onClick={onRemove} data-testid={INSPO.refRemove(i)}><X size={14} /></button>
  </figure>
);

export const SourcePicker = ({ refs, onChange }) => {
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState(null);
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef(null);
  const addRef = useRef(null);
  const full = refs.length >= MAX;

  const addPin = async () => {
    if (!link.trim() || full) return;
    setBusy(true); setError(""); setNote(null);
    try {
      const { data } = await api.post("/inspo/pin", { url: link.trim() });
      if (refs.some((r) => r.pinId === data.pin_id)) setNote({ text: "That pin is already added." });
      else onChange([...refs, { kind: "pin", pinId: data.pin_id, url: artUrl(data.image_url) }]);
      setLink("");
    } catch (e) {
      const signin = e.response?.data?.code === "signin";
      setNote({ text: errorText(e), signin });
      if (signin) setLink("");
    } finally { setBusy(false); }
  };

  const addFiles = (list) => {
    setError(""); setNote(null);
    if (!list.length) return;
    const room = MAX - refs.length;
    if (room <= 0) return;  // full: nothing more is taken until one is removed
    const picked = [...list].filter((f) => f.type.startsWith("image/"));
    if (picked.length < list.length) setError("Only images can be uploaded.");
    if (picked.length > room) setError(`Up to ${MAX} images in total.`);
    onChange([...refs, ...picked.slice(0, room).map((f) => ({ kind: "upload", file: f, url: URL.createObjectURL(f) }))]);
  };
  addRef.current = addFiles;

  useEffect(() => {
    const files = (dt) => [...(dt?.files || [])];
    const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
    const onPaste = (e) => {
      const list = files(e.clipboardData).filter((f) => f.type.startsWith("image/"));
      if (list.length) { e.preventDefault(); addRef.current(list); }
    };
    const onOver = (e) => { if (hasFiles(e)) { e.preventDefault(); setDragging(true); } };
    const onLeave = (e) => { if (!e.relatedTarget) setDragging(false); };
    const onDrop = (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault(); setDragging(false); addRef.current(files(e.dataTransfer));
    };
    window.addEventListener("paste", onPaste);
    window.addEventListener("dragover", onOver);
    window.addEventListener("dragleave", onLeave);
    window.addEventListener("drop", onDrop);
    return () => {
      window.removeEventListener("paste", onPaste);
      window.removeEventListener("dragover", onOver);
      window.removeEventListener("dragleave", onLeave);
      window.removeEventListener("drop", onDrop);
    };
  }, []);

  return (
    <section className="src">
      <input ref={fileRef} type="file" accept="image/*" multiple hidden
        onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} data-testid={INSPO.fileInput} />
      <button type="button" className={`drop-area ${full ? "is-full" : ""}`} disabled={full} onClick={() => fileRef.current?.click()} data-testid={INSPO.upload}>
        <ImagePlus size={26} />
        <span className="drop-title" data-testid={INSPO.uploadTitle}>{full ? `${MAX} of ${MAX} added` : refs.length ? `${refs.length} of ${MAX} added` : `add up to ${MAX} images`}</span>
        <span className="mono-label drop-sub">{full ? "remove one to add another" : <>tap to choose<span className="src-tip">, or paste or drop them here</span></>}</span>
      </button>
      <div className="hint-card" data-testid={INSPO.limitHint}>
        <p>up to {MAX} images in total</p>
        <p>Saving from Pinterest? Open the pin, tap the three dots, then Download image.</p>
      </div>
      {error && <div className="src-error" role="alert" data-testid={INSPO.error}><p>{error}</p></div>}
      {refs.length > 0 && (
        <div className="ref-row">
          {refs.map((r, i) => <Thumb key={r.url} r={r} i={i} onRemove={() => onChange(refs.filter((x) => x !== r))} />)}
        </div>
      )}
      <div className="field src-link">
        <label className="mono-label" htmlFor="pin-link">or try a pinterest link</label>
        <div className="inline-row">
          <input id="pin-link" className="ink-input" value={link} disabled={full} placeholder="pin.it/… or pinterest.com/pin/…"
            onChange={(e) => setLink(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addPin()} data-testid={INSPO.pinInput} />
          <button type="button" className="pill" onClick={addPin} disabled={busy || full || !link.trim()} data-testid={INSPO.pinAdd}>
            {busy ? <Loader2 size={15} className="spin" /> : <Link2 size={15} />} add
          </button>
        </div>
        {note && <div className="src-note" role="status" data-testid={note.signin ? INSPO.signinNote : INSPO.linkNote}><p>{note.text}</p></div>}
        <p className="hint-card hint-card-sm">works for some pins</p>
      </div>
      {dragging && !full && <div className="drop-overlay" data-testid={INSPO.dropZone}><ImagePlus size={28} /><span>drop to add your images</span></div>}
    </section>
  );
};
