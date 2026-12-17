async () => {
  // Contrast of text sitting straight on the fixed background picture: against lightest & darkest washed pixels behind it.
  const before = getComputedStyle(document.body, "::before").backgroundImage;
  const m = before.match(/url\("([^"]+)"\)/); if (!m) return { err: "no bg url" };
  const img = new Image(); img.src = m[1]; await img.decode();
  const vw = innerWidth, vh = innerHeight;
  const c = document.createElement("canvas"); c.width = vw; c.height = vh; const ctx = c.getContext("2d");
  const s = Math.max(vw / img.width, vh / img.height); const dw = img.width * s, dh = img.height * s;
  ctx.drawImage(img, (vw - dw) / 2, (vh - dh) / 2, dw, dh);
  ctx.fillStyle = "rgba(251,246,234,0.3)"; ctx.fillRect(0, 0, vw, vh);
  const data = ctx.getImageData(0, 0, vw, vh).data;
  const lum = (r, g, b) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const parse = (s) => s.match(/[\d.]+/g).map(Number);
  const opaqueBehind = (el) => { for (let e = el; e && e !== document.body; e = e.parentElement) { const cs = getComputedStyle(e); const bg = parse(cs.backgroundColor); if ((bg.length < 4 || bg[3] > 0.9) && cs.backgroundColor !== "rgba(0, 0, 0, 0)") return true; if (cs.backgroundImage !== "none") return true; } return false; };
  const out = [];
  for (const el of document.querySelectorAll("body *")) {
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1 || r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) continue;
    const cs = getComputedStyle(el); if (cs.visibility === "hidden" || parseFloat(cs.opacity) === 0) continue;
    if (opaqueBehind(el)) continue;
    let lo = 1, hi = 0;
    const x0 = Math.max(0, r.left | 0), x1 = Math.min(vw - 1, r.right | 0), y0 = Math.max(0, r.top | 0), y1 = Math.min(vh - 1, r.bottom | 0);
    for (let y = y0; y <= y1; y += 2) for (let x = x0; x <= x1; x += 2) { const i = (y * vw + x) * 4; const L = lum(data[i], data[i + 1], data[i + 2]); if (L < lo) lo = L; if (L > hi) hi = L; }
    const [tr, tg, tb, ta] = parse(cs.color); const T = lum(tr, tg, tb);
    const cr = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const worst = Math.min(cr(T, lo), cr(T, hi));
    out.push({ t: el.textContent.trim().slice(0, 30), tag: el.tagName, color: cs.color, op: cs.opacity, worst: +worst.toFixed(2), vsDark: +cr(T, lo).toFixed(2), vsLight: +cr(T, hi).toFixed(2) });
  }
  return { n: out.length, fails: out.filter((o) => o.worst < 4.5), sample: out.slice(0, 12) };
}
