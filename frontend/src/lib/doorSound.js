// Recorded CC0 sounds from BigSoundBank, decoded ahead of the tap so they start instantly.
const FILES = { chime: "/sounds/doorbell.mp3", door: "/sounds/door-open.mp3" };
export const DONG_MS = 380;
export const CHIME_MS = 1400;
let ctx = null;
let ready = null;

export const loadDoorSounds = () => {
  if (ready) return ready;
  try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch { ctx = null; }
  ready = !ctx ? Promise.resolve({}) : Promise.all(Object.entries(FILES).map(async ([k, url]) => {
    try { return [k, await ctx.decodeAudioData(await (await fetch(url)).arrayBuffer())]; } catch { return [k, null]; }
  })).then(Object.fromEntries);
  return ready;
};

// Never throws: a missing sound or a silenced phone must not stop the door.
export const playDoorSound = async (name, volume) => {
  try {
    if (!ctx) return;
    if (ctx.state !== "running") ctx.resume();
    const buf = (await ready)[name];
    if (!buf) return;
    const src = ctx.createBufferSource();
    const gain = ctx.createGain();
    gain.gain.value = volume;
    src.buffer = buf;
    src.connect(gain).connect(ctx.destination);
    src.start();
  } catch { /* the door opens anyway */ }
};
