import { useEffect, useRef, useState } from "react";
import { ExternalLink, Pause, Play } from "lucide-react";
import { GUEST } from "@/constants/testIds";
import { blockedCode, embedSrc, fade, loadYT, songMeta } from "@/lib/youtube";

export const OpenButton = ({ song }) => (
  <section className="g-song" data-testid={GUEST.song}>
    <a className="pill song-open" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>
      <ExternalLink size={14} /> open in {song.provider === "spotify" ? "Spotify" : "Apple Music"}
    </a>
  </section>
);

export const isPlayable = (song) => song?.provider === "youtube" && !!song.video_id;

// "♪ the couple's song is below": a quiet line in the page flow, scrolls to the record card
export const SongHint = ({ wedding, target }) => (
  <button type="button" className="song-hint" data-testid="guest-song-hint"
    onClick={() => target.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" })}>
    ♪ {wedding ? "the couple's song" : "the party's song"} is below
  </button>
);

const Record = ({ label, spinning }) => (
  <div className={`rc-disc ${spinning ? "is-spinning" : ""}`} aria-hidden="true" data-testid="guest-record">
    <span className="rc-label">{label}</span>
  </div>
);

// The record card: plays only when the guest presses play; the square player slides out from behind the record
// and goes back when paused or finished. The host's clip window is kept (start second to end second).
export const GuestSong = ({ song, label, cardRef }) => {
  const frame = useRef(null), player = useRef(null), nudge = useRef(null);
  const [phase, setPhase] = useState("loading");  // loading, ready, playing, paused, ended, video, blocked
  const phaseRef = useRef(phase);
  const go = (p) => { phaseRef.current = p; setPhase(p); if (p !== "loading" && p !== "ready") clearTimeout(nudge.current); };
  const [open, setOpen] = useState(false);
  const end = song.end ?? song.start + 30;
  const meta = songMeta(song);

  useEffect(() => {
    let alive = true, watch;
    loadYT().then((YT) => {
      if (!alive || !frame.current) return;
      player.current = new YT.Player(frame.current, { events: {
        onReady: () => go("ready"),
        onStateChange: (e) => {
          if (e.data === 1) { go("playing"); setOpen(true); if (frame.current) frame.current.dataset.at = e.target.getCurrentTime().toFixed(1); }
          else if (e.data === 2 && phaseRef.current === "playing") { go("paused"); setOpen(false); }
          else if (e.data === 0) { go("ended"); setOpen(false); }
        },
        onError: (e) => { if (blockedCode(e.data)) go("blocked"); },
      } });
      watch = setInterval(() => {
        const p = player.current;
        if (phaseRef.current !== "playing" || !p?.getCurrentTime) return;
        if (p.getCurrentTime() >= end - 0.7) { go("ended"); setOpen(false); fade(p, 100, 0, 600).then(() => p.pauseVideo()); }
      }, 200);
    });
    const hide = () => { if (document.hidden && phaseRef.current === "playing") { player.current?.pauseVideo(); go("paused"); setOpen(false); } };
    document.addEventListener("visibilitychange", hide);
    return () => {
      alive = false; clearInterval(watch); clearTimeout(nudge.current); document.removeEventListener("visibilitychange", hide);
      try { player.current?.destroy(); } catch { /* gone */ }
    };
  }, [song.video_id]); // eslint-disable-line react-hooks/exhaustive-deps

  const press = () => {
    const p = player.current;
    if (!p) return;
    if (phase === "playing") { p.pauseVideo(); go("paused"); setOpen(false); return; }
    setOpen(true);  // the player is out and on screen before it starts
    if (phase !== "paused") { p.setVolume(0); p.seekTo(song.start, true); fade(p, 0, 100, 1200); }
    p.playVideo();
    clearTimeout(nudge.current);
    nudge.current = setTimeout(() => { if (phaseRef.current !== "playing" && phaseRef.current !== "blocked") go("video"); }, 2500);
  };
  const playing = phase === "playing";
  return (
    <section ref={cardRef} className={`g-song record-card ${open ? "is-open" : ""}`} data-testid={GUEST.nowPlaying} data-phase={phase}>
      <div className="rc-pill">
        <Record label={label} spinning={playing} />
        <div className="rc-meta">
          <span className="mono-label">now playing</span>
          <p className="song-name" data-testid={GUEST.song}>{meta.title}</p>
          {(meta.by || meta.year) && <p className="rc-by" data-testid="guest-song-by">{[meta.by, meta.year].filter(Boolean).join(" · ")}</p>}
        </div>
        <button type="button" className="rc-play" onClick={press} disabled={phase === "loading" || phase === "blocked"}
          aria-label={playing ? "pause our song" : "play our song"} data-testid={GUEST.songPause}>
          {playing ? <Pause size={22} /> : <Play size={22} />}
        </button>
      </div>
      <div className="rc-video" aria-hidden={!open}>
        <iframe ref={frame} className="yt-guest" title={meta.title} src={embedSrc(song.video_id, song.start, end)} allow="autoplay; encrypted-media" />
      </div>
      {phase === "video" && <p className="np-hint" data-testid={GUEST.songTapVideo}>tap the play button on the video to start our song</p>}
      {phase === "blocked" && <p className="np-hint">this song can't play here. <a className="link-btn" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>open it on YouTube</a></p>}
    </section>
  );
};
