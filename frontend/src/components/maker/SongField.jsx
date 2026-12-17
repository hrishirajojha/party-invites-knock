import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { MAKER } from "@/constants/testIds";
import { Field } from "@/components/maker/Field";

// Checks the link with the server on blur; the server re-checks on save.
export const SongField = ({ value, onChange, onStatus }) => {
  const [song, setSong] = useState(null);
  const [error, setError] = useState("");
  const check = async () => {
    setError(""); setSong(null);
    if (!value.trim()) { onStatus(true); return; }
    try {
      const { data } = await api.post("/song/check", { url: value.trim() });
      setSong(data); onStatus(true);
    } catch (e) { setError(errorText(e)); onStatus(false); }
  };
  return (
    <Field label="add a song (optional)" htmlFor="f-song" hint="it plays only after a guest opens the invite">
      <input id="f-song" className="ink-input" value={value} inputMode="url" placeholder="spotify or apple music link"
        onChange={(e) => { onChange(e.target.value); setError(""); setSong(null); onStatus(null); }}
        onBlur={check} data-testid={MAKER.song} />
      {error && <FailNote text={error} onRetry={check} testId={MAKER.songError} />}
      {song && (
        <div className="song-ok fade-in" data-testid={MAKER.songStatus}>
          <span className="mono-label">{song.provider === "spotify" ? "spotify" : "apple music"} · looks good</span>
          <iframe title="song preview" src={song.embed_url} height={song.provider === "spotify" ? 152 : 175}
            allow="encrypted-media; clipboard-write" loading="lazy" className="song-frame" />
        </div>
      )}
    </Field>
  );
};
