// Opening sounds: each opening plays its own recording as it is, at 70%, decoded with the opening's images
// so it starts inside the guest's tap. A guest's mute choice is remembered on their phone.
const CHIME_URL = "https://customer-assets-7cd3h4nn.emergentagent.net/job_party-invites-knock--8az0eb0z/artifacts/45da61060dcc46aa_doorbell.mp3";
export const DONG_MS = 140; // the chime's second note, measured from the recording
export const CHIME_MS = 920;
const MUTE_KEY = "kk-opening-sound-muted";
let ctx = null, master = null;
const sounds = {};
const playing = new Set();

const audio = () => {
  if (ctx) return ctx;
  try {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    master = ctx.createGain();
    master.gain.value = isMuted() ? 0 : 1;
    master.connect(ctx.destination);
  } catch { ctx = null; }
  return ctx;
};

export const isMuted = () => { try { return localStorage.getItem(MUTE_KEY) === "1"; } catch { return false; } };
export const setMuted = (m) => {
  try { localStorage.setItem(MUTE_KEY, m ? "1" : "0"); } catch { /* private mode */ }
  if (master) master.gain.value = m ? 0 : 1;
};

// call inside any tap so phones let sound play later (e.g. a microphone blow is not a tap)
export const unlockAudio = () => { const c = audio(); if (c && c.state !== "running") c.resume(); };

export const loadSound = (url) => {
  if (sounds[url]) return sounds[url];
  if (!audio()) return Promise.resolve(null);
  sounds[url] = fetch(url).then((r) => r.arrayBuffer()).then((b) => new Promise((ok, no) => ctx.decodeAudioData(b, ok, no))).catch(() => null);
  return sounds[url];
};
export const loadChime = () => loadSound(CHIME_URL);

const leads = new WeakMap();
const leadIn = (buf) => {
  if (!leads.has(buf)) {
    const d = buf.getChannelData(0);
    let i = 0;
    while (i < d.length && Math.abs(d[i]) < 0.02) i++;
    leads.set(buf, Math.max(0, i / buf.sampleRate - 0.005));
  }
  return leads.get(buf);
};

// how long after the tap the speaker actually starts, so the door can wait for the real second note
export const chimeDelay = () => (ctx ? Math.round(((ctx.outputLatency || 0) + (ctx.baseLatency || 0)) * 1000) : 0);

// plays once, `delayMs` after now on the audio clock; never throws, a silenced phone must not stop the opening
export const playSound = async (url, volume = 0.7, delayMs = 0) => {
  try {
    unlockAudio();
    if (!ctx) return;
    const at = ctx.currentTime + delayMs / 1000;
    const buf = await loadSound(url);
    if (!buf) return;
    const src = ctx.createBufferSource(), gain = ctx.createGain();
    gain.gain.value = volume;
    src.buffer = buf;
    src.connect(gain).connect(master);
    src.onended = () => playing.delete(src);
    playing.add(src);
    // the recording plays as it is, from its first sound, so a quiet lead-in doesn't make it late
    src.start(Math.max(at, ctx.currentTime), leadIn(buf));
  } catch { /* the opening plays on without sound */ }
};
export const playChime = () => playSound(CHIME_URL, 0.7);

// the song never plays over an opening sound
export const stopOpeningSounds = () => { playing.forEach((s) => { try { s.stop(); } catch { /* already ended */ } }); playing.clear(); };
