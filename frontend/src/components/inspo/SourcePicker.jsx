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
  const [note, setNote] = useState("");
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef(null);
  const addRef = useRef(null);
  const full = refs.length >= MAX;

  const addPin = async () => {
    if (!link.trim() || full) return;
    setBusy(true); setError(""); setNote("");
    try {
      const { data } = await api.post("/inspo/pin", { url: link.trim() });
      if (refs.some((r) => r.pinId === data.pin_id)) setError("That pin is already added.");
      else onChange([...refs, { kind: "pin", pinId: data.pin_id, url: artUrl(data.image_url) }]);
      setLink("");
    } catch (e) {
      if (e.response?.data?.code === "signin") { setNote(errorText(e)); setLink(""); } else setError(errorText(e));
    } finally { setBusy(false); }
  };

  const addFiles = (list) => {
    setError(""); setNote("");
    if (!list.length) return;
    const room = MAX - refs.length;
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

  const uploadInstead = !full && <button type="button" className="pill" onClick={() => fileRef.current?.click()} data-testid={INSPO.errorUpload}><ImagePlus size={15} /> upload instead</button>;

  return (
    <section className="src">
      <div className="field">
        <label className="mono-label" htmlFor="pin-link">paste a pinterest pin link</label>
        <div className="inline-row">
          <input id="pin-link" className="ink-input" value={link} disabled={full} placeholder="pin.it/… or pinterest.com/pin/…"
            onChange={(e) => setLink(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addPin()} data-testid={INSPO.pinInput} />
          <button type="button" className="pill" onClick={addPin} disabled={busy || full || !link.trim()} data-testid={INSPO.pinAdd}>
            {busy ? <Loader2 size={15} className="spin" /> : <Link2 size={15} />} add
          </button>
        </div>
      </div>
      <div className="src-or mono-label">or</div>
      <input ref={fileRef} type="file" accept="image/*" multiple hidden
        onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} data-testid={INSPO.fileInput} />
      <button type="button" className="pill" disabled={full} onClick={() => fileRef.current?.click()} data-testid={INSPO.upload}>
        <ImagePlus size={15} /> upload images
      </button>
      <p className="field-hint">up to {MAX} images in total. Some pins and all Instagram links can't be read, so save the image and upload it instead.</p>
      <p className="mono-label src-tip">you can also paste or drop images here</p>
      {note && (
        <div className="src-note" role="status" data-testid={INSPO.signinNote}>
          <p>{note}</p>
          <p className="field-hint">In Pinterest, open the pin, tap the three dots, then Download image.</p>
          {uploadInstead}
        </div>
      )}
      {error && (
        <div className="src-error" role="alert" data-testid={INSPO.error}>
          <p>{error}</p>
          {uploadInstead}
        </div>
      )}
      {refs.length > 0 && (
        <div className="ref-row">
          {refs.map((r, i) => <Thumb key={r.url} r={r} i={i} onRemove={() => onChange(refs.filter((x) => x !== r))} />)}
        </div>
      )}
      {dragging && !full && <div className="drop-overlay" data-testid={INSPO.dropZone}><ImagePlus size={28} /><span>drop to add your images</span></div>}
    </section>
  );
};
