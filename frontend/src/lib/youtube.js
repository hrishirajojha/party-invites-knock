// YouTube's own IFrame player, loaded once. The iframe is ours so it can carry allow="autoplay".
let ready;
export const loadYT = () => {
  ready ??= new Promise((resolve) => {
    if (window.YT?.Player) { resolve(window.YT); return; }
    const prev = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => { prev?.(); resolve(window.YT); };
    const s = document.createElement("script");
    s.src = "https://www.youtube.com/iframe_api";
    s.async = true;
    document.body.appendChild(s);
  });
  return ready;
};

export const embedSrc = (videoId, start = 0, end = null) => {
  const q = new URLSearchParams({ enablejsapi: "1", playsinline: "1", controls: "1", rel: "0", modestbranding: "1",
    start: String(Math.floor(start)), origin: window.location.origin });
  if (end) q.set("end", String(Math.ceil(end)));
  return `https://www.youtube.com/embed/${videoId}?${q}`;
};

export const NO_EMBED = "this video can't be played here. try another upload of the same song.";
export const blockedCode = (code) => code === 101 || code === 150 || code === 100;

export const clock = (s) => { const t = Math.max(0, Math.round(s)); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`; };

// a short fade so the clip doesn't start or stop with a jolt
export const fade = (player, from, to, ms = 1200) => new Promise((done) => {
  const t0 = performance.now();
  const step = () => {
    const k = Math.min(1, (performance.now() - t0) / ms);
    try { player.setVolume(Math.round(from + (to - from) * k)); } catch { /* player gone */ }
    if (k < 1) requestAnimationFrame(step); else done();
  };
  step();
});

// "Tujhe Kitna Chahne Lage | Kabir Singh | Mithoon ft. Arijit Singh | T-Series" -> title, film/artist and year for the record card
const NOISE = /\s*[([][^)\]]*\b(official|video|audio|lyrics?|full song|hd|4k|remaster(ed)?|visuali[sz]er|music|song|mv)\b[^)\]]*[)\]]/gi;
export const songMeta = (song = {}) => {
  const raw = (song.title || "").replace(/#\S+/g, "").trim();
  const year = (raw.match(/\b(19[5-9]\d|20[0-4]\d)\b/) || [])[0] || "";
  const parts = raw.replace(NOISE, "").replace(/\b(19[5-9]\d|20[0-4]\d)\b/g, "").split(/\s+\|\s+/).map((x) => x.replace(/[\s(),-]+$/, "").trim()).filter(Boolean);
  let title = parts[0] || "our song", by = parts[1] || "";
  const dash = title.match(/^(.+?)\s+[-–—]\s+(.+)$/);
  if (dash) { by = by || dash[1]; title = dash[2]; }
  if (!by && song.author) by = song.author.replace(/\s*(-\s*Topic|VEVO|Official)$/i, "").trim();
  return { title: title.replace(/^["“]|["”]$/g, ""), by, year };
};
