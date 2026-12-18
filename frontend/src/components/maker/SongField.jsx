import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { MAKER } from "@/constants/testIds";
import { Field } from "@/components/maker/Field";
import { ClipPicker } from "@/components/song/ClipPicker";
import { ServiceIcon, SERVICE_NAME } from "@/components/song/ServiceIcon";
import { SpotifyStart } from "@/components/song/SpotifyStart";

const Details = ({ song, meta, onMeta }) => (
  <div className="song-found fade-in" data-testid={MAKER.songStatus}>
    {song.cover && <img className="song-cover" src={song.cover} alt="" data-testid="song-cover" />}
    <div className="song-found-fields">
      <span className="mono-label song-service"><ServiceIcon provider={song.provider} /> <span className="keep-case">{SERVICE_NAME[song.provider]}</span></span>
      <label className="mono-label" htmlFor="f-song-title">song title</label>
      <input id="f-song-title" className="ink-input" maxLength={80} value={meta.title} onChange={(e) => onMeta({ ...meta, title: e.target.value })} data-testid="song-title-input" />
      <label className="mono-label" htmlFor="f-song-by">film or artist</label>
      <input id="f-song-by" className="ink-input" maxLength={80} value={meta.by} onChange={(e) => onMeta({ ...meta, by: e.target.value })} data-testid="song-by-input" />
      <label className="mono-label" htmlFor="f-song-year">year (optional)</label>
      <input id="f-song-year" className="ink-input song-year" inputMode="numeric" maxLength={4} placeholder="1987" value={meta.year || ""}
        onChange={(e) => onMeta({ ...meta, year: e.target.value.replace(/\D/g, "").slice(0, 4) })} data-testid="song-year-input" />
    </div>
  </div>
);

// One box for a YouTube, Spotify or Apple Music link; the server works out which and fetches its public details.
export const SongField = ({ value, onChange, onStatus, clip, onClip, meta, onMeta }) => {
  const [song, setSong] = useState(null);
  const [error, setError] = useState("");
  const [canRetry, setCanRetry] = useState(true);
  const check = async (url = value) => {
    setError(""); setSong(null);
    if (!url.trim()) { onStatus(true); return; }
    try {
      const { data } = await api.post("/song/check", { url: url.trim() });
      setSong(data); onStatus(true);
      onMeta({ title: data.show_title || "", by: data.show_by || "", year: data.year || "" });
    } catch (e) { setError(errorText(e)); setCanRetry(e.response?.status !== 400); onStatus(false); }
  };
  return (
    <Field label="paste a song link" htmlFor="f-song" hint="one song from YouTube, Spotify or Apple Music (optional)">
      <input id="f-song" className="ink-input" value={value} inputMode="url" placeholder="youtube.com/…, open.spotify.com/track/… or music.apple.com/…"
        onPaste={(e) => { const t = e.clipboardData.getData("text"); if (t) setTimeout(() => check(t), 0); }}
        onChange={(e) => { onChange(e.target.value); setError(""); setSong(null); onStatus(null); }}
        onBlur={() => check()} data-testid={MAKER.song} />
      {error && <FailNote text={error} onRetry={canRetry ? () => check() : null} testId={MAKER.songError} />}
      {song && <Details song={song} meta={meta} onMeta={onMeta} />}
      {song?.provider === "youtube" && <ClipPicker song={song} clip={clip} onChange={onClip} />}
      {song?.provider === "spotify" && <SpotifyStart duration={song.duration} start={clip.start} onChange={(start) => onClip({ ...clip, start })} />}
      {song?.provider === "apple" && <p className="field-hint" data-testid={MAKER.songNote}>Apple Music plays its own 30-second preview</p>}
    </Field>
  );
};
