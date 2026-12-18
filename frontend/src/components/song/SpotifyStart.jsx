import { clock } from "@/lib/youtube";

// Spotify: where the song starts, in seconds.
export const SpotifyStart = ({ duration, start, onChange }) => {
  const max = Math.max(0, (duration || 240) - 5);
  return (
    <div className="spotify-start" data-testid="song-spotify-start">
      <label className="mono-label" htmlFor="f-spotify-start">start at <span className="keep-case">{clock(Math.min(start, max))}</span></label>
      <input id="f-spotify-start" type="range" min={0} max={max} step={1} value={Math.min(start, max)}
        onChange={(e) => onChange(Number(e.target.value))} data-testid="song-spotify-start-slider" />
      <p className="field-hint" data-testid="song-spotify-note">guests signed in to Spotify start here; others hear Spotify's own 30-second preview</p>
    </div>
  );
};
