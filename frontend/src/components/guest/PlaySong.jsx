import { useEffect, useRef, useState } from "react";
import { ExternalLink, Music, Pause, Play, RotateCcw } from "lucide-react";
import { GUEST } from "@/constants/testIds";
import { blockedCode, embedSrc, fade, loadYT } from "@/lib/youtube";

const OpenButton = ({ song }) => (
  <section className="g-song" data-testid={GUEST.song}>
    <a className="pill song-open" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>
      <ExternalLink size={14} /> open in {song.provider === "spotify" ? "Spotify" : "Apple Music"}
    </a>
  </section>
);

// The host's clip: starts once the door has opened (the bell tap allows sound), fades in, stops at the host's end point.
const NowPlaying = ({ song }) => {
  const frame = useRef(null);
  const player = useRef(null);
  const [phase, setPhase] = useState("loading");  // loading, ready, playing, paused, ended, tap, video, blocked
  const phaseRef = useRef(phase);
  const go = (p) => { phaseRef.current = p; setPhase(p); };
  const end = song.end ?? song.start + 30;

  const start = () => {
    const p = player.current;
    if (!p) return;
    p.setVolume(0);
    p.seekTo(song.start, true);
    p.playVideo();
    fade(p, 0, 100, 1200);
    // a phone that blocks the automatic start leaves the player waiting: offer a tap instead
    // some phones (iPhone) only allow sound from a tap on YouTube's own player: then point to it
    const next = phaseRef.current === "tap" || phaseRef.current === "video" ? "video" : "tap";
    setTimeout(() => { if (!["playing", "ended"].includes(phaseRef.current)) go(next); }, 2500);
  };

  useEffect(() => {
    let alive = true;
    let watch;
    loadYT().then((YT) => {
      if (!alive || !frame.current) return;
      player.current = new YT.Player(frame.current, { events: {
        onReady: () => { if (song.autoplay) start(); else go("ready"); },
        onStateChange: (e) => {
          if (e.data === 1) { go("playing"); if (frame.current) frame.current.dataset.at = e.target.getCurrentTime().toFixed(1); }
          else if (e.data === 2 && phaseRef.current === "playing") go("paused");
          else if (e.data === 2 && phaseRef.current === "tap") go("video");
          else if (e.data === 0) go("ended");
        },
        onError: (e) => { if (blockedCode(e.data)) go("blocked"); },
      } });
      watch = setInterval(() => {
        const p = player.current;
        if (phaseRef.current !== "playing" || !p?.getCurrentTime) return;
        if (p.getCurrentTime() >= end - 0.7) { go("ended"); fade(p, 100, 0, 600).then(() => p.pauseVideo()); }
      }, 200);
    });
    const hide = () => { if (document.hidden && phaseRef.current === "playing") { player.current?.pauseVideo(); go("paused"); } };
    document.addEventListener("visibilitychange", hide);
    return () => {
      alive = false; clearInterval(watch); document.removeEventListener("visibilitychange", hide);
      try { player.current?.destroy(); } catch { /* gone */ }
    };
  }, [song.video_id]); // eslint-disable-line react-hooks/exhaustive-deps

  const toggle = () => {
    const p = player.current;
    if (phase === "playing") { p.pauseVideo(); go("paused"); } else { p.playVideo(); }
  };
  return (
    <section className="g-song now-playing" data-testid={GUEST.nowPlaying} data-phase={phase}>
      <span className="mono-label">now playing</span>
      {song.title && <p className="song-name" data-testid={GUEST.song}>{song.title}</p>}
      <div className="np-row">
        <iframe ref={frame} className="yt-guest" title={song.title || "our song"} src={embedSrc(song.video_id, song.start, end)}
          allow="autoplay; encrypted-media; picture-in-picture" />
        <div className="np-actions">
          {(phase === "playing" || phase === "paused") && (
            <button type="button" className="pill pill-ink np-btn" onClick={toggle} data-testid={GUEST.songPause}>
              {phase === "playing" ? <><Pause size={16} /> pause</> : <><Play size={16} /> play</>}
            </button>
          )}
          {(phase === "tap" || phase === "ready") && (
            <button type="button" className="pill pill-ink np-btn" onClick={start} data-testid={GUEST.songTap}>
              <Music size={16} /> {phase === "tap" ? "tap to play our song" : "play our song"}
            </button>
          )}
          {phase === "video" && <p className="np-hint" data-testid={GUEST.songTapVideo}>tap the play button on the video to start our song</p>}
          {phase === "ended" && (
            <button type="button" className="pill np-btn" onClick={start} data-testid={GUEST.songAgain}><RotateCcw size={16} /> play again</button>
          )}
          {phase === "blocked" && <p className="field-hint">this song can't play here. it opens on YouTube.</p>}
          <a className="link-btn" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>open on YouTube</a>
        </div>
      </div>
    </section>
  );
};

export const PlaySong = ({ song }) => (song.provider === "youtube" && song.video_id ? <NowPlaying song={song} /> : <OpenButton song={song} />);
