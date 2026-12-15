import { useRef, useState } from "react";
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
  const fileRef = useRef(null);
  const full = refs.length >= MAX;

  const addPin = async () => {
    if (!link.trim() || full) return;
    setBusy(true); setError("");
    try {
      const { data } = await api.post("/inspo/pin", { url: link.trim() });
      if (refs.some((r) => r.pinId === data.pin_id)) setError("That pin is already added.");
      else onChange([...refs, { kind: "pin", pinId: data.pin_id, url: artUrl(data.image_url) }]);
      setLink("");
    } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  };

  const addFiles = (list) => {
    setError("");
    const room = MAX - refs.length;
    const picked = [...list].filter((f) => f.type.startsWith("image/"));
    if (picked.length < list.length) setError("Only images can be uploaded.");
    if (picked.length > room) setError(`Up to ${MAX} images in total.`);
    onChange([...refs, ...picked.slice(0, room).map((f) => ({ kind: "upload", file: f, url: URL.createObjectURL(f) }))]);
  };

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
      <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" multiple hidden
        onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} data-testid={INSPO.fileInput} />
      <button type="button" className="pill" disabled={full} onClick={() => fileRef.current?.click()} data-testid={INSPO.upload}>
        <ImagePlus size={15} /> upload images
      </button>
      <p className="field-hint">up to {MAX} images in total. Instagram links can't be read, so upload a screenshot instead.</p>
      {error && (
        <div className="src-error" role="alert" data-testid={INSPO.error}>
          <p>{error}</p>
          {!full && <button type="button" className="pill" onClick={() => fileRef.current?.click()} data-testid={INSPO.errorUpload}><ImagePlus size={15} /> upload instead</button>}
        </div>
      )}
      {refs.length > 0 && (
        <div className="ref-row">
          {refs.map((r, i) => <Thumb key={r.url} r={r} i={i} onRemove={() => onChange(refs.filter((x) => x !== r))} />)}
        </div>
      )}
    </section>
  );
};
