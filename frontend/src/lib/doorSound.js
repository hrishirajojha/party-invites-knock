// The host's own doorbell recording, played once on tap; decoded ahead of the tap so it starts instantly.
const CHIME_URL = "https://customer-assets-7cd3h4nn.emergentagent.net/job_party-invites-knock--8az0eb0z/artifacts/45da61060dcc46aa_doorbell.mp3";
export const DONG_MS = 140; // the chime's second note, measured from the recording
export const CHIME_MS = 920;
let ctx = null;
let ready = null;

export const loadChime = () => {
  if (ready) return ready;
  try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch { ctx = null; }
  ready = !ctx ? Promise.resolve(null)
    : fetch(CHIME_URL).then((r) => r.arrayBuffer()).then((b) => ctx.decodeAudioData(b)).catch(() => null);
  return ready;
};

// how long after the tap the speaker actually starts, so the door can wait for the real second note
export const chimeDelay = () => (ctx ? Math.round(((ctx.outputLatency || 0) + (ctx.baseLatency || 0)) * 1000) : 0);

// Never throws: a missing sound or a silenced phone must not stop the door.
export const playChime = async () => {
  try {
    if (!ctx) return;
    if (ctx.state !== "running") ctx.resume();
    const buf = await ready;
    if (!buf) return;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.connect(ctx.destination);
    src.start();
  } catch { /* the door opens anyway */ }
};

// any opening's own recording (from the studio), decoded ahead of the tap; silent when there is none
const sounds = {};
export const loadSound = (url) => {
  if (sounds[url]) return sounds[url];
  try { ctx = ctx || new (window.AudioContext || window.webkitAudioContext)(); } catch { return Promise.resolve(null); }
  sounds[url] = fetch(url).then((r) => r.arrayBuffer()).then((b) => ctx.decodeAudioData(b)).catch(() => null);
  return sounds[url];
};
export const playSound = async (url, volume = 1) => {
  try {
    if (!ctx) return;
    if (ctx.state !== "running") ctx.resume();
    const buf = await loadSound(url);
    if (!buf) return;
    const src = ctx.createBufferSource();
    const gain = ctx.createGain();
    gain.gain.value = volume;
    src.buffer = buf;
    src.connect(gain).connect(ctx.destination);
    src.start();
  } catch { /* the opening plays on without sound */ }
};
