import { useEffect, useRef, useState } from "react";
import { ExternalLink, Music } from "lucide-react";
import { GUEST } from "@/constants/testIds";

const lum = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const inkOn = (bg) => ((lum(bg) + 0.05) / 0.0545 >= 1.05 / (lum(bg) + 0.05) ? "#15130F" : "#F4EFE4");

let apiPromise;
const spotifyApi = () => {
  apiPromise ??= new Promise((resolve) => {
    window.onSpotifyIframeApiReady = resolve;
    const s = document.createElement("script");
    s.src = "https://open.spotify.com/embed/iframe-api/v1";
    s.async = true;
    document.body.appendChild(s);
  });
  return apiPromise;
};

const spotifyUri = (embed) => {
  const m = /embed\/([a-z]+)\/([A-Za-z0-9]+)/.exec(embed);
  return m ? `spotify:${m[1]}:${m[2]}` : null;
};

// Nothing loads or plays until the guest taps.
export const PlaySong = ({ song, bg }) => {
  const [open, setOpen] = useState(false);
  const holder = useRef(null);
  const isSpotify = song.provider === "spotify";

  useEffect(() => {
    if (!open || !isSpotify || !holder.current) return;
    let cancelled = false;
    spotifyApi().then((IFrameAPI) => {
      if (cancelled || !holder.current) return;
      IFrameAPI.createController(holder.current, { uri: spotifyUri(song.embed_url), width: "100%", height: song.height },
        (controller) => controller.addListener("ready", () => controller.play()));
    });
    return () => { cancelled = true; };
  }, [open, isSpotify, song]);

  return (
    <section className="g-song" data-testid={GUEST.song}>
      <div className="song-bar">
        {!open && (
          <button type="button" className="play-song" style={{ background: bg, color: inkOn(bg) }} onClick={() => setOpen(true)} data-testid={GUEST.playSong}>
            <Music size={16} /> <span>play our song</span>
            {song.title && <em className="song-title">{song.title}</em>}
          </button>
        )}
        <a className="pill song-open" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>
          <ExternalLink size={14} /> open in {isSpotify ? "Spotify" : "Apple Music"}
        </a>
      </div>
      {open && (isSpotify ? <div className="song-frame-holder"><div ref={holder} /></div> : (
        <iframe title="party song" src={song.embed_url} height={song.height} className="song-frame"
          allow="autoplay *; encrypted-media *; clipboard-write" />
      ))}
    </section>
  );
};
