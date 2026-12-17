import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { MAKER } from "@/constants/testIds";
import { Field } from "@/components/maker/Field";
import { ClipPicker } from "@/components/song/ClipPicker";

// Checks the link with the server on blur; the server re-checks on save.
export const SongField = ({ value, onChange, onStatus, clip, onClip }) => {
  const [song, setSong] = useState(null);
  const [error, setError] = useState("");
  const [canRetry, setCanRetry] = useState(true);
  const check = async (url = value) => {
    setError(""); setSong(null);
    if (!url.trim()) { onStatus(true); return; }
    try {
      const { data } = await api.post("/song/check", { url: url.trim() });
      setSong(data); onStatus(true);
    } catch (e) { setError(errorText(e)); setCanRetry(e.response?.status !== 400); onStatus(false); }
  };
  return (
    <Field label="add a song (optional)" htmlFor="f-song" hint="a YouTube or YouTube Music link; you choose the part that plays">
      <input id="f-song" className="ink-input" value={value} inputMode="url" placeholder="youtube.com/watch?v=… or music.youtube.com/…"
        onPaste={(e) => { const t = e.clipboardData.getData("text"); if (t) setTimeout(() => check(t), 0); }}
        onChange={(e) => { onChange(e.target.value); setError(""); setSong(null); onStatus(null); }}
        onBlur={() => check()} data-testid={MAKER.song} />
      {error && <FailNote text={error} onRetry={canRetry ? () => check() : null} testId={MAKER.songError} />}
      {song?.provider === "youtube" && <ClipPicker song={song} clip={clip} onChange={onClip} />}
      {song && song.provider !== "youtube" && (
        <div className="song-ok fade-in" data-testid={MAKER.songStatus}>
          <span className="mono-label">{song.provider === "spotify" ? "spotify" : "apple music"} · shown as an “open in {song.provider === "spotify" ? "Spotify" : "Apple Music"}” button</span>
          <p className="hint-card hint-card-sm" data-testid={MAKER.songNote}>{song.note}</p>
        </div>
      )}
    </Field>
  );
};
