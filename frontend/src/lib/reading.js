// Reads contrast behind the text on the host's own device, from the small luminance map the server sends,
// so the preview can show the right colour, panel or snap while the sliders move.
const cache = new WeakMap();
const map = (r) => {
  if (!cache.has(r)) cache.set(r, Uint8Array.from(atob(r.lum), (c) => c.charCodeAt(0)));
  return cache.get(r);
};
const decode = (e) => (e / 255) ** 2.2;
const contrast = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
const LIGHT = 0.179;  // above this, a colour reads better on black than on white
export const isLight = (L) => L > LIGHT;

// 5th, 50th and 95th percentile luminance inside an area given in percent
export const quantiles = (r, a) => {
  const px = map(r), hist = new Uint32Array(256);
  const x0 = Math.max(0, Math.floor((a.x / 100) * r.w)), x1 = Math.min(r.w, Math.max(x0 + 1, Math.ceil(((a.x + a.w) / 100) * r.w)));
  const y0 = Math.max(0, Math.floor((a.y / 100) * r.h)), y1 = Math.min(r.h, Math.max(y0 + 1, Math.ceil(((a.y + a.h) / 100) * r.h)));
  let n = 0;
  for (let y = y0; y < y1; y += 1) for (let x = x0; x < x1; x += 1) { hist[px[y * r.w + x]] += 1; n += 1; }
  const at = (p) => {
    const target = p * (n - 1);
    let cum = 0;
    for (let v = 0; v < 256; v += 1) { cum += hist[v]; if (cum > target) return decode(v); }
    return 1;
  };
  return { lo: at(0.05), mid: at(0.5), hi: at(0.95) };
};

// Light and dark colours both tried; on dark artwork light text leads. One light and one dark are offered whenever both pass.
export const offer = (r, q, own) => {
  const worst = (L) => Math.min(contrast(L, q.lo), contrast(L, q.hi));
  const pass = r.cands.map((c) => ({ ...c, contrast: Math.round(worst(c.L) * 100) / 100 })).filter((c) => c.contrast >= r.min)
    .sort((a, b) => b.contrast - a.contrast);
  const lightFirst = !isLight(q.mid);
  const lights = pass.filter((c) => isLight(c.L)), darks = pass.filter((c) => !isLight(c.L));
  const ownC = own && pass.find((c) => c.hex === own.toUpperCase() && isLight(c.L) === lightFirst);
  const out = [];
  const add = (c) => { if (c && out.length < 3 && out.every((o) => contrast(o.L, c.L) >= 1.25)) out.push(c); };
  add(ownC || (lightFirst ? lights : darks)[0]);
  add((lightFirst ? darks : lights)[0]);
  pass.forEach(add);
  return out.map(({ hex, contrast: k }) => ({ hex, contrast: k }));
};

// A panel only from the artwork's own colours: the one closest to what's behind the text that still lets a colour read.
export const panelFor = (r, q) => {
  if (r.pref && offer(r, { lo: lumOf(r, r.pref), mid: 0, hi: lumOf(r, r.pref) }).length) return r.pref;  // a preset's own panel
  const ok = r.art.filter((p) => offer(r, { lo: p.L, mid: p.L, hi: p.L }).length)
    .sort((a, b) => Math.abs(a.L - q.mid) - Math.abs(b.L - q.mid));
  return ok[0]?.hex || r.fallback_panel;
};

const hexL = (hex) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const n = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)); return 0.2126 * f(n[0]) + 0.7152 * f(n[1]) + 0.0722 * f(n[2]); };
function lumOf(r, hex) { return hexL(hex); }
export const onPanel = (r, hex) => { const L = lumOf(r, hex); return offer(r, { lo: L, mid: L, hi: L }); };

// The artwork's own band or panel the text has come close to, if any: most of the block over it, or its centre inside.
export const snapFor = (r, rect) => {
  let best = null, bestShare = 0;
  r.spaces.forEach((s, i) => {
    const a = s.area;
    const ox = Math.max(0, Math.min(rect.x + rect.w, a.x + a.w) - Math.max(rect.x, a.x));
    const oy = Math.max(0, Math.min(rect.y + rect.h, a.y + a.h) - Math.max(rect.y, a.y));
    const share = (ox * oy) / (a.w * a.h);
    const cx = rect.x + rect.w / 2, cy = rect.y + rect.h / 2;
    const inside = cx > a.x && cx < a.x + a.w && cy > a.y && cy < a.y + a.h;
    if ((share >= 0.45 || inside) && share >= bestShare) { best = i; bestShare = share; }
  });
  return best;
};
