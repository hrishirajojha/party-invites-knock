import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { stopOpeningSounds } from "@/lib/doorSound";
import { ExternalLink, Pause, Play, X } from "lucide-react";
import { GUEST } from "@/constants/testIds";
import { blockedCode, embedSrc, fade, loadYT, songMeta } from "@/lib/youtube";
import { loadSpotify } from "@/lib/spotify";
import { ServiceIcon, SERVICE_NAME } from "@/components/song/ServiceIcon";

export const isPlayable = (song) => !!song && ["youtube", "spotify", "apple"].includes(song.provider) && !!(song.video_id || song.track_id || song.song_id);

export const OpenButton = ({ song }) => (
  <section className="g-song" data-testid={GUEST.song}>
    <a className="pill song-open" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>
      <ExternalLink size={14} /> open the song
    </a>
  </section>
);

// "♪ the couple's song is below": a quiet line in the page flow, scrolls to the record card
export const SongHint = ({ wedding, target }) => (
  <button type="button" className="song-hint" data-testid="guest-song-hint"
    onClick={() => target.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" })}>
    ♪ {wedding ? "the couple's song" : "the party's song"} is below
  </button>
);

const words = (song) => {
  if (song.show_title) return { title: song.show_title, by: song.show_by || "", year: song.year || "" };
  const m = songMeta(song);
  return { ...m, year: m.year || song.year || "" };
};

// keeps the last two words together so no word sits alone on a second line
const keepPair = (t) => { const w = (t || "").trim().split(/\s+/); return w.length < 3 ? t : `${w.slice(0, -1).join(" ")}\u00a0${w[w.length - 1]}`; };

// the title steps down a size only when two lines at the type-system size can't hold it
const useFitTitle = (text) => {
  const ref = useRef(null);
  const [size, setSize] = useState(0);
  useLayoutEffect(() => { setSize(0); }, [text]);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || size >= 2) return;
    const line = parseFloat(getComputedStyle(el).lineHeight) || 26;
    if (el.scrollHeight > line * 2 + 2) setSize(size + 1);
  }, [size, text]);
  return [ref, size];
};

// The shell every service shares: one card with the vinyl, NOW PLAYING, title, artist line and round button;
// on play it grows downwards and the service's own player sits inside it. "open in" link under the card.
const RecordCard = ({ song, label, cardRef, open, spinning, phase, onPress, pressLabel, PressIcon, children, note }) => {
  const w = words(song);
  const [titleRef, size] = useFitTitle(w.title);
  return (
    <section ref={cardRef} className={`g-song record-card ${open ? "is-open" : ""}`} data-testid={GUEST.nowPlaying} data-phase={phase} data-provider={song.provider}>
      <div className="rc-card" data-testid="guest-record-card">
        <div className="rc-row">
          <div className={`rc-disc ${spinning ? "is-spinning" : ""}`} aria-hidden="true" data-testid="guest-record"><span className="rc-label" data-testid="guest-record-label">{label}</span></div>
          <div className="rc-meta">
            <span className="mono-label">now playing</span>
            <p ref={titleRef} className={`song-name rc-title fit-${size}`} data-testid={GUEST.song}>{keepPair(w.title)}</p>
            {(w.by || w.year) && <p className="rc-by" data-testid="guest-song-by">{keepPair([w.by, w.year].filter(Boolean).join(" · "))}</p>}
          </div>
          <button type="button" className="rc-play" onClick={onPress} disabled={phase === "loading" || phase === "blocked"} aria-label={pressLabel} data-testid={GUEST.songPause}>
            <PressIcon size={22} />
          </button>
        </div>
        <div className={`rc-video rc-${song.provider}`} aria-hidden={!open} data-testid="guest-song-panel">
          <div className="rc-video-in">
            {note && <p className="np-hint" data-testid={GUEST.songTapVideo}>{note}</p>}
            {children}
          </div>
        </div>
      </div>
      <a className="rc-open" href={song.url} target="_blank" rel="noopener noreferrer" data-testid={GUEST.openSong}>
        <ServiceIcon provider={song.provider} size={14} /> open in <span className="keep-case">{SERVICE_NAME[song.provider]}</span>
      </a>
    </section>
  );
};

// YouTube: the square player plays the host's clip window
const YouTubeCard = ({ song, label, cardRef }) => {
  const frame = useRef(null), player = useRef(null), nudge = useRef(null);
  const [phase, setPhase] = useState("loading");
  const phaseRef = useRef(phase);
  const go = (p) => { phaseRef.current = p; setPhase(p); if (p !== "loading" && p !== "ready") clearTimeout(nudge.current); };
  const [open, setOpen] = useState(false);
  const end = song.end ?? song.start + 30;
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
    return () => { alive = false; clearInterval(watch); clearTimeout(nudge.current); document.removeEventListener("visibilitychange", hide); try { player.current?.destroy(); } catch { /* gone */ } };
  }, [song.video_id]); // eslint-disable-line react-hooks/exhaustive-deps
  const press = () => {
    stopOpeningSounds();
    const p = player.current;
    if (!p) return;
    if (phase === "playing") { p.pauseVideo(); go("paused"); setOpen(false); return; }
    setOpen(true);
    if (phase !== "paused") { p.setVolume(0); p.seekTo(song.start, true); fade(p, 0, 100, 1200); }
    p.playVideo();
    clearTimeout(nudge.current);
    nudge.current = setTimeout(() => { if (phaseRef.current !== "playing" && phaseRef.current !== "blocked") go("video"); }, 2500);
  };
  const playing = phase === "playing";
  const note = phase === "video" ? "tap the play button on the video to start our song" : phase === "blocked" ? "this song can't play here. open it on YouTube below." : null;
  return (
    <RecordCard song={song} label={label} cardRef={cardRef} open={open || phase === "blocked"} spinning={playing} phase={phase} onPress={press}
      pressLabel={playing ? "pause our song" : "play our song"} PressIcon={playing ? Pause : Play} note={note}>
      <iframe ref={frame} className="yt-guest" title={words(song).title} src={embedSrc(song.video_id, song.start, end)} allow="autoplay; encrypted-media" />
    </RecordCard>
  );
};

// Spotify: its official compact embed, started at the host's start point; paused before it slides back
const SpotifyCard = ({ song, label, cardRef }) => {
  const host = useRef(null), ctl = useRef(null), seeked = useRef(false), nudge = useRef(null);
  const [phase, setPhase] = useState("loading");
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let alive = true;
    loadSpotify().then((API) => {
      if (!alive || !host.current) return;
      API.createController(host.current, { uri: `spotify:track:${song.track_id}`, width: "100%", height: 80 }, (c) => {
        ctl.current = c;
        c.addListener("ready", () => setPhase((p) => (p === "loading" ? "ready" : p)));
        c.addListener("playback_update", (e) => {
          const { isPaused, position, duration } = e.data;
          // the host's start point, only when it falls inside what Spotify plays here (a guest who isn't signed in hears a 30-second preview)
          if (!isPaused && !seeked.current && song.start > 0 && duration > song.start * 1000 + 5000 && position < song.start * 1000 - 1500) { seeked.current = true; c.seek(song.start); }
          const done = duration && position >= duration - 400;
          // "playing" only while the position is inside the track, so the record never spins over a silent player
          if (done) setPhase((p) => (p === "loading" || p === "ready" ? p : "ended"));
          else if (!isPaused && position > 0) { clearTimeout(nudge.current); setPhase("playing"); setOpen(true); }
          else if (isPaused && position > 0) setPhase("paused");
        });
      });
    });
    return () => { alive = false; clearTimeout(nudge.current); try { ctl.current?.destroy(); } catch { /* gone */ } };
  }, [song.track_id, song.start]);
  useEffect(() => { if (phase === "ended") setOpen(false); }, [phase]);
  const press = () => {
    stopOpeningSounds();
    const c = ctl.current;
    if (!c) return;
    if (phase === "playing" || phase === "video") { c.pause(); setPhase("paused"); setOpen(false); return; }
    setOpen(true);
    if (phase === "paused") c.resume(); else { seeked.current = false; c.play(); }
    clearTimeout(nudge.current);
    nudge.current = setTimeout(() => setPhase((p) => (p === "playing" ? p : "video")), 4000);
  };
  const playing = phase === "playing";
  return (
    <RecordCard song={song} label={label} cardRef={cardRef} open={open} spinning={playing} phase={phase} onPress={press}
      pressLabel={playing ? "pause our song" : phase === "video" ? "close the player" : "play our song"} PressIcon={playing ? Pause : phase === "video" ? X : Play}
      note={phase === "video" ? "press play on the Spotify player" : null}>
      <div className="sp-host"><div ref={host} /></div>
    </RecordCard>
  );
};

// Apple Music: its official embed plays its own preview; the guest presses play on it. Closing removes the player, so nothing plays unseen.
const AppleCard = ({ song, label, cardRef }) => {
  const [open, setOpen] = useState(false), [mounted, setMounted] = useState(false);
  const shut = useRef(null);
  useEffect(() => () => clearTimeout(shut.current), []);
  const press = () => {
    stopOpeningSounds();
    clearTimeout(shut.current);
    if (open) { setOpen(false); shut.current = setTimeout(() => setMounted(false), 420); return; }
    setMounted(true); setOpen(true);
  };
  return (
    <RecordCard song={song} label={label} cardRef={cardRef} open={open} spinning={open} phase={open ? "open" : "ready"} onPress={press}
      pressLabel={open ? "close the player" : "play our song"} PressIcon={open ? X : Play}
      note={mounted ? "press play on the player" : null}>
      {mounted && <iframe className="am-guest" title={words(song).title} src={`${song.embed || `https://embed.music.apple.com/${song.country || "us"}/song/${song.song_id}`}?theme=auto`}
        allow="autoplay *; encrypted-media *; clipboard-write" sandbox="allow-forms allow-popups allow-same-origin allow-scripts allow-storage-access-by-user-activation allow-top-navigation-by-user-activation" />}
    </RecordCard>
  );
};

export const GuestSong = ({ song, label, cardRef }) => {
  if (song.provider === "spotify") return <SpotifyCard song={song} label={label} cardRef={cardRef} />;
  if (song.provider === "apple") return <AppleCard song={song} label={label} cardRef={cardRef} />;
  return <YouTubeCard song={song} label={label} cardRef={cardRef} />;
};
