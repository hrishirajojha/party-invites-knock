import { useEffect, useRef, useState } from "react";
import { Play } from "lucide-react";
import { MAKER } from "@/constants/testIds";
import { NO_EMBED, blockedCode, clock, embedSrc, loadYT } from "@/lib/youtube";
import { ClipBar } from "@/components/song/ClipBar";

const LENGTHS = [15, 30, 45, 60];

// After a YouTube link: the host's own player, the clip window, its length, and whether it starts on opening.
export const ClipPicker = ({ song, clip, onChange }) => {
  const frame = useRef(null);
  const player = useRef(null);
  const stopAt = useRef(null);
  const [dur, setDur] = useState(0);
  const [blocked, setBlocked] = useState(false);
  useEffect(() => {
    let alive = true;
    loadYT().then((YT) => {
      if (!alive || !frame.current) return;
      player.current = new YT.Player(frame.current, { events: {
        onReady: (e) => { const d = e.target.getDuration(); if (d) setDur(d); },
        onStateChange: (e) => { const d = e.target.getDuration(); if (d) setDur(d); },
        onError: (e) => { if (blockedCode(e.data)) setBlocked(true); },
      } });
    });
    return () => { alive = false; clearInterval(stopAt.current); try { player.current?.destroy(); } catch { /* gone */ } };
  }, [song.video_id]);
  const set = (k) => (v) => onChange({ ...clip, [k]: v });
  const length = dur ? Math.min(clip.length, Math.floor(dur)) : clip.length;
  const start = Math.min(clip.start, Math.max(0, dur - length));
  const playClip = () => {
    const p = player.current;
    if (!p) return;
    clearInterval(stopAt.current);
    p.seekTo(start, true);
    p.playVideo();
    stopAt.current = setInterval(() => {
      if (p.getCurrentTime() >= start + length) { p.pauseVideo(); clearInterval(stopAt.current); }
    }, 150);
  };
  if (blocked) return <p className="hint-card" role="alert" data-testid={MAKER.songBlocked}>{NO_EMBED}</p>;
  return (
    <div className="clip-picker fade-in" data-testid={MAKER.clipPicker}>
      <iframe ref={frame} className="yt-frame" title={song.title || "your song"} src={embedSrc(song.video_id)}
        allow="autoplay; encrypted-media; picture-in-picture" />
      <span className="mono-label">the part that plays</span>
      <ClipBar dur={dur} start={start} length={length} onMove={set("start")} testId={MAKER.clipBar} />
      <p className="clip-times" data-testid={MAKER.clipTimes}>{clock(start)} to {clock(start + length)}</p>
      <div className="s-row" role="group" aria-label="clip length">
        {LENGTHS.map((n) => (
          <button key={n} type="button" className={`pill ${clip.length === n ? "pill-lime" : ""}`} aria-pressed={clip.length === n}
            onClick={() => set("length")(n)} data-testid={MAKER.clipLength(n)}>{n} s</button>
        ))}
      </div>
      <div className="s-row">
        <button type="button" className="pill pill-ink" onClick={playClip} disabled={!dur} data-testid={MAKER.clipPlay}><Play size={15} /> play my clip</button>
        <button type="button" role="switch" aria-checked={clip.autoplay} className={`toggle ${clip.autoplay ? "is-on" : ""}`}
          onClick={() => set("autoplay")(!clip.autoplay)} data-testid={MAKER.clipAutoplay}>
          <span className="toggle-dot" /> start the song when the invite opens
        </button>
      </div>
    </div>
  );
};
