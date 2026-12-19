import { useEffect, useState } from "react";
import { blockedCode, embedSrc, fade, loadYT } from "@/lib/youtube";
import { isMuted } from "@/lib/doorSound";

// The host's YouTube song, made once when the invite page loads and kept in one iframe for the whole visit:
// cued at the host's start second before the guest taps, started inside the opening tap, then moved (never re-parented,
// which would reload it) from the opening scene's corner into the record card. Phases: loading, ready, playing, paused,
// ended, blocked (the video can't be embedded), needtap (the browser refused to start it from the tap).
const S = { song: null, box: null, frame: null, player: null, phase: "loading", subs: new Set(), slot: null, mode: "corner", watch: null, check: null, wanted: false };
const set = (phase) => { S.phase = phase; if (S.box) S.box.dataset.phase = phase; S.subs.forEach((f) => f(phase)); };
const endOf = (song) => song.end ?? song.start + 30;

const place = () => {
  if (!S.box) return;
  const b = S.box.style;
  if (S.mode === "dock") {  // just below the screen, where the record card will be: out of the scene before the invite grows in
    Object.assign(b, { top: `${window.scrollY + window.innerHeight + 24}px`, opacity: "1", pointerEvents: "none", zIndex: "60" });
    return;
  }
  if (S.mode === "slot" && S.slot) {
    const r = S.slot.getBoundingClientRect();
    const shown = S.slot.closest(".record-card")?.classList.contains("is-open") && r.height > 40;
    Object.assign(b, { top: `${r.top + window.scrollY}px`, left: `${r.left + window.scrollX}px`, width: `${r.width}px`, height: `${r.height}px`,
      opacity: shown ? "1" : "0", pointerEvents: shown ? "auto" : "none", zIndex: "5" });
    return;
  }
  // the opening scene's bottom-right corner, 200 x 200, inside the phone frame
  const scene = document.querySelector(".guest-door .phone, .guest-bg .phone");
  const r = scene ? scene.getBoundingClientRect() : { right: window.innerWidth, bottom: window.innerHeight };
  const bottom = Math.min(r.bottom, window.innerHeight);
  // invisible (but on the page, loaded and cued) until the opening tap shows it
  Object.assign(b, { top: `${bottom - 212 + window.scrollY}px`, left: `${r.right - 212 + window.scrollX}px`, width: "200px", height: "200px",
    opacity: S.shown ? "1" : "0", pointerEvents: S.shown ? "auto" : "none", zIndex: "60" });
};

export const prepareSong = (song) => {
  if (S.song?.video_id === song.video_id && S.box) return;
  releaseSong();
  S.song = song;
  S.box = Object.assign(document.createElement("div"), { className: "yt-float" });
  S.box.style.opacity = "0";  // never seen before the tap
  S.box.dataset.testid = "guest-song-player";
  S.frame = Object.assign(document.createElement("iframe"), { title: song.title || "our song", src: embedSrc(song.video_id, song.start, endOf(song)) });
  S.frame.setAttribute("allow", "autoplay; encrypted-media");
  S.frame.setAttribute("allowfullscreen", "");
  S.box.appendChild(S.frame);
  document.body.appendChild(S.box);
  S.mode = "corner";
  place();
  set("loading");
  loadYT().then((YT) => {
    if (S.song !== song) return;
    S.player = new YT.Player(S.frame, { events: {
      onReady: (e) => {
        e.target.cueVideoById({ videoId: song.video_id, startSeconds: song.start || 0, endSeconds: endOf(song) });
        if (!S.wanted) set("ready");
        else if (S.mode === "corner") { S.wanted = false; show(); tryPlay(); }  // still in the opening: show it in the corner, then play
        else { S.wanted = false; set("needtap"); }  // the invite is already growing in: the record card asks for a tap instead
      },
      onStateChange: (e) => {
        if (e.data === 1) {
          clearTimeout(S.check);
          if (e.target.isMuted?.() && !isMuted()) { e.target.pauseVideo(); set("needtap"); return; }  // the browser started it silent: let the guest start it
          S.frame.dataset.at = e.target.getCurrentTime().toFixed(1);
          set("playing");
          if (S.mode === "corner" && S.dockBy) dock(S.dockBy - performance.now());  // started: leave the scene now
        } else if (e.data === 3) S.buffering = true;  // on its way: a slow connection is not a refusal
        else if (e.data === 2 && S.phase === "playing") set("paused");
        else if (e.data === 0) set("ended");
      },
      onError: (e) => { if (S.box) S.box.dataset.error = String(e.data); if (blockedCode(e.data)) { clearTimeout(S.check); set("blocked"); } },
    } });
  });
  S.watch = setInterval(() => {
    place();
    const p = S.player;
    if (S.phase === "playing" && p?.getCurrentTime && p.getCurrentTime() >= endOf(song) - 0.7) { set("ended"); fade(p, 100, 0, 600).then(() => p.pauseVideo()); }
  }, 200);
};

const tryPlay = () => {
  const p = S.player;
  window.__songCalls?.push([performance.now(), navigator.userActivation ? navigator.userActivation.isActive : null, S.box?.style.opacity]);  // read by the browser tests only
  p.unMute();
  p.setVolume(100);
  p.playVideo();
  clearTimeout(S.check);
  S.buffering = false;
  const refused = () => S.phase !== "playing" && S.phase !== "blocked";
  S.check = setTimeout(() => {
    if (!refused()) return;
    if (S.buffering) S.check = setTimeout(() => { if (refused()) set("needtap"); }, 4500);
    else set("needtap");
  }, 1500);
};

// the very first thing in every opening tap: no await, timer or state update before it, so the browser counts it as the guest's
const show = () => {
  S.shown = true;
  if (S.box && S.mode === "corner") { S.box.style.transition = "none"; S.box.style.opacity = "1"; S.box.style.pointerEvents = "auto"; void S.box.offsetWidth; S.box.style.transition = ""; }
};

export const songFromTap = () => {
  if (!S.song || isMuted() || S.phase === "blocked") return;
  if (S.player?.playVideo && S.phase !== "loading") { show(); tryPlay(); }  // cued: visible in the corner first, then play, in the same tap
  else S.wanted = true;  // not cued yet: nothing in the corner; it starts as soon as it is (or the record card asks for a tap)
};

// moves the player out of the opening scene in time: its slide ends before the invite starts to grow in
const dock = (left) => {
  clearTimeout(S.dockTimer);
  if (!S.box || S.mode !== "corner") return;
  const ms = Math.max(120, Math.min(700, left - 60));
  S.box.style.transitionDuration = `${ms}ms`;
  S.mode = "dock";
  place();
  setTimeout(() => { if (S.box) S.box.style.transitionDuration = ""; }, ms + 50);
};

// each opening says how soon its invite grows in, right after the tap
export const dockSongBy = (ms) => {
  if (!S.box || S.mode !== "corner") return;
  S.dockBy = performance.now() + ms;
  clearTimeout(S.dockTimer);
  S.dockTimer = setTimeout(() => dock(S.dockBy - performance.now()), Math.max(0, ms - 760));
};

// the record card's own button
export const pressSong = () => {
  const p = S.player;
  if (!p?.playVideo) return;
  if (S.phase === "playing") { p.pauseVideo(); set("paused"); return; }
  if (S.phase !== "paused") p.seekTo(S.song.start || 0, true);
  if (S.box) S.box.style.opacity = "1";  // YouTube won't start a player it can't see
  tryPlay();
};

export const attachSlot = (el) => { clearTimeout(S.dockTimer); S.slot = el; S.mode = el ? "slot" : "dock"; place(); };

export const releaseSong = () => {
  clearInterval(S.watch); clearTimeout(S.check); clearTimeout(S.dockTimer);
  try { S.player?.destroy(); } catch { /* gone */ }
  S.box?.remove();
  Object.assign(S, { song: null, box: null, frame: null, player: null, slot: null, mode: "corner", wanted: false, dockBy: null, shown: false });
};

// the opening's speaker button quiets the song too
export const muteSong = (m) => { try { if (m) S.player?.mute(); else S.player?.unMute(); } catch { /* not ready */ } };

export const pauseSong = () => { if (S.phase === "playing") { S.player?.pauseVideo(); set("paused"); } };

// the opening's tap waits for the player to be cued too, but never more than 2 seconds after the pictures
export const useSongReady = (on, after) => {
  const phase = useSongPhase();
  const [late, setLate] = useState(false);
  useEffect(() => { if (!on || !after) return undefined; const t = setTimeout(() => setLate(true), 2000); return () => clearTimeout(t); }, [on, after]);
  return !on || late || phase !== "loading";
};

export const useSongPhase = () => {
  const [phase, setPhase] = useState(S.phase);
  useEffect(() => { S.subs.add(setPhase); setPhase(S.phase); return () => S.subs.delete(setPhase); }, []);
  return phase;
};
