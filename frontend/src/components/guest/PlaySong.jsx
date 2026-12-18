import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ExternalLink, Music, Pause, Play, RotateCcw } from "lucide-react";
import { GUEST } from "@/constants/testIds";
import { blockedCode, embedSrc, fade, loadYT } from "@/lib/youtube";

export const OpenButton = ({ song }) => (
  <section className="g-song" data-testid={GUEST.song}>
    <a className="pill song-open" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>
      <ExternalLink size={14} /> open in {song.provider === "spotify" ? "Spotify" : "Apple Music"}
    </a>
  </section>
);

export const isPlayable = (song) => song?.provider === "youtube" && !!song.video_id;

// Where the record card sits in the invite; the player itself lives outside, so it never reloads.
export const SongSlot = ({ slotRef }) => <div className="song-slot" ref={slotRef} data-testid="guest-song-slot" />;

const Controls = ({ phase, toggle, play, song }) => (
  <div className="np-actions">
    {(phase === "playing" || phase === "paused") && (
      <button type="button" className="pill pill-ink np-btn" onClick={toggle} data-testid={GUEST.songPause}>
        {phase === "playing" ? <><Pause size={16} /> pause</> : <><Play size={16} /> play</>}
      </button>
    )}
    {(phase === "tap" || phase === "ready") && (
      <button type="button" className={`pill pill-ink np-btn ${phase === "tap" ? "np-pulse" : ""}`} onClick={() => play(true)} data-testid={GUEST.songTap}>
        <Music size={16} /> {phase === "tap" ? "tap to play" : "play our song"}
      </button>
    )}
    {phase === "video" && <p className="np-hint" data-testid={GUEST.songTapVideo}>tap the play button on the video to start our song</p>}
    {phase === "ended" && <button type="button" className="pill np-btn" onClick={() => play(false)} data-testid={GUEST.songAgain}><RotateCcw size={16} /> play again</button>}
    {phase === "blocked" && <p className="field-hint">this song can't play here. it opens on YouTube.</p>}
    <a className="link-btn" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>open on YouTube</a>
  </div>
);

// The host's clip. Loaded and cued with the page; the opening tap calls play straight away (the tap allows sound),
// with the player pinned on screen as a mini player; it docks into the record card when the clip ends or the guest reaches it.
export const GuestSong = ({ song, api, slot, opened, vars }) => {
  const wrap = useRef(null), frame = useRef(null), player = useRef(null), pending = useRef(false);
  const [phase, setPhase] = useState("loading");  // loading, ready, playing, paused, ended, tap, video, blocked
  const phaseRef = useRef(phase);
  const go = (p) => { phaseRef.current = p; setPhase(p); };
  const [mode, setModeState] = useState("cued");  // cued (loaded, out of sight), mini (pinned), docked (in the record card)
  const modeRef = useRef(mode);
  const setMode = (m) => { modeRef.current = m; if (wrap.current) wrap.current.dataset.mode = m; setModeState(m); };
  const [pos, setPos] = useState(null);
  const end = song.end ?? song.start + 30;

  const play = (fromTap) => {
    const p = player.current;
    if (fromTap && modeRef.current === "cued") setMode("mini");  // on screen before play, in the same tap
    if (!p) { pending.current = true; return; }
    p.setVolume(0);
    p.seekTo(song.start, true);
    p.playVideo();
    fade(p, 0, 100, 1200);
    const next = phaseRef.current === "tap" || phaseRef.current === "video" ? "video" : "tap";
    setTimeout(() => { if (!["playing", "ended"].includes(phaseRef.current)) go(next); }, 2500);
  };
  api.current = { tapPlay: () => { if (song.autoplay && phaseRef.current !== "blocked") play(true); } };

  useEffect(() => {
    let alive = true, watch;
    loadYT().then((YT) => {
      if (!alive || !frame.current) return;
      player.current = new YT.Player(frame.current, { events: {
        onReady: () => { if (pending.current) play(false); else go("ready"); },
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

  // once open: no tap-start means the card is simply in its place; a finished clip docks back
  useEffect(() => { if (opened && modeRef.current === "cued") setMode("docked"); }, [opened]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (phase === "ended" && modeRef.current === "mini") setMode("docked"); }, [phase]); // eslint-disable-line react-hooks/exhaustive-deps
  // the guest scrolls down to the song: the mini player docks into the card
  useEffect(() => {
    if (!opened || !slot.current) return undefined;
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting && modeRef.current === "mini") setMode("docked"); }, { threshold: 0.6 });
    io.observe(slot.current);
    return () => io.disconnect();
  }, [opened, slot]);
  // docked: sit exactly over the slot, which keeps the card's height in the page
  useLayoutEffect(() => {
    if (mode !== "docked" || !slot.current) return undefined;
    const place = () => {
      const s = slot.current, w = wrap.current;
      if (!s || !w) return;
      s.style.height = `${w.offsetHeight}px`;
      const r = s.getBoundingClientRect();
      setPos({ top: r.top + window.scrollY, left: r.left + window.scrollX, width: r.width });
    };
    place();
    const ro = new ResizeObserver(place);
    ro.observe(document.body);
    if (wrap.current) ro.observe(wrap.current);
    window.addEventListener("resize", place);
    return () => { ro.disconnect(); window.removeEventListener("resize", place); };
  }, [mode, slot, opened]);

  const toggle = () => {
    const p = player.current;
    if (phase === "playing") { p.pauseVideo(); go("paused"); } else { p.playVideo(); }
  };
  const style = { ...vars, ...(mode === "docked" && pos ? { top: pos.top, left: pos.left, width: pos.width } : {}) };
  return (
    <section ref={wrap} className="g-song now-playing song-dock" data-mode={mode} style={style}
      data-testid={GUEST.nowPlaying} data-phase={phase} aria-hidden={mode === "cued" ? "true" : undefined}>
      <span className="mono-label">now playing</span>
      {song.title && <p className="song-name" data-testid={GUEST.song}>{song.title}</p>}
      <div className="np-row">
        <iframe ref={frame} className="yt-guest" title={song.title || "our song"} src={embedSrc(song.video_id, song.start, end)}
          allow="autoplay; encrypted-media" />
        <Controls phase={phase} toggle={toggle} play={play} song={song} />
      </div>
    </section>
  );
};
