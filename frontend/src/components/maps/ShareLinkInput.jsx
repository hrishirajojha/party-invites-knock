import { useState } from "react";
import { Loader2 } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { MAKER } from "@/constants/testIds";

// The third way to set the place: a link copied from Google Maps' Share button. Guests open it exactly as pasted.
export const ShareLinkInput = ({ onPlace, onCancel }) => {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const use = async () => {
    setBusy(true); setError("");
    try {
      const { data } = await api.get("/maps/share", { params: { url: url.trim() } });
      onPlace(data);
    } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  };
  return (
    <div className="share-link">
      <input className="ink-input" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://maps.app.goo.gl/…" inputMode="url"
        aria-label="Google Maps link" data-testid={MAKER.shareInput} />
      <div className="s-row">
        <button type="button" className="pill pill-ink" onClick={use} disabled={busy || url.trim().length < 10} data-testid={MAKER.shareUse}>
          {busy && <Loader2 size={14} className="spin" />} use this link
        </button>
        <button type="button" className="link-btn" onClick={onCancel} data-testid={MAKER.shareCancel}>cancel</button>
      </div>
      {error && <FailNote text={error} onRetry={use} testId={MAKER.shareError} />}
    </div>
  );
};
