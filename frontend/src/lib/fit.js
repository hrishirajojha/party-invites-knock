import { fontStack, fontWeight, hasItalic, isScript } from "@/lib/fonts";

// Mirror of layout_area in backend/render.py, so preview, invite and download match.
const FIT_STEP = 0.92, FIT_ROUNDS = 40;
const MIN_TITLE = 0.058, MIN_LINE = 0.037, MIN_META = 0.031;
const DEVANAGARI = /[\u0900-\u097F]/;

const ctx = typeof document !== "undefined" ? document.createElement("canvas").getContext("2d") : null;

export const fontCss = (family, italic, size) =>
  `${italic && hasItalic(family) ? "italic " : ""}${fontWeight(family)} ${size}px ${fontStack(family)}`;

const width = (text, family, italic, size) => {
  ctx.font = fontCss(family, italic, size);
  return ctx.measureText(text).width;
};

const wrap = (text, family, italic, size, max) => {
  const fits = (t) => width(t, family, italic, size) <= max;
  const lines = [];
  let cur = "";
  for (let w of text.split(/\s+/).filter(Boolean)) {
    while (!fits(w) && w.length > 1) {
      let cut = w.length - 1;
      while (cut > 1 && !fits(w.slice(0, cut))) cut -= 1;
      if (cur) { lines.push(cur); cur = ""; }
      lines.push(w.slice(0, cut));
      w = w.slice(cut);
    }
    const test = cur ? `${cur} ${w}` : w;
    if (fits(test) || !cur) cur = test;
    else { lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  return lines;
};

const lineHeight = (kind, family, text) => {
  const hindi = DEVANAGARI.test(text || "");
  if (kind === "title") return hindi ? 1.4 : isScript(family) ? 1.25 : 1.14;
  return hindi ? 1.5 : 1.3;
};

const blocks = (v, content, i, n, aw, W) => {
  const out = [];
  if (i === 0) {
    const title = v.caps ? (content.title || "").toUpperCase() : content.title || "";
    const k = isScript(v.display) ? 0.18 : v.caps ? 0.14 : 0.16;
    out.push({ text: title, family: v.display, italic: false, base: k * aw, low: MIN_TITLE * W, color: v.color, lh: lineHeight("title", v.display, title), kind: "title" });
    if (content.line) out.push({ text: content.line, family: v.accent, italic: true, base: 0.075 * aw, low: MIN_LINE * W, color: v.accent_color, lh: lineHeight("line", v.accent, content.line), kind: "line" });
  }
  if (n === 1 || i === 1) {
    const k = i === 1 ? 0.09 : 0.054;
    [content.when, content.where].filter(Boolean).forEach((m) => out.push({
      text: m.toUpperCase(), family: v.accent, italic: false, base: k * 0.82 * aw, low: MIN_META * W, color: v.accent_color, lh: lineHeight("meta", v.accent, m), kind: "meta",
    }));
  }
  return out;
};

export const layoutArea = (v, content, i, n, box, W, H) => {
  const [ax, , aw, ah0] = box;
  let ay = box[1], ah = ah0;
  const padX = 0.04 * aw, padY = 0.03 * aw, gap = 0.025 * aw;
  const iw = aw - 2 * padX;
  let ih = ah - 2 * padY;
  const bl = blocks(v, content, i, n, aw, W);
  const sizeOf = (b, s) => Math.max(b.base * s, Math.min(b.base, b.low));
  let scale = 1, laid = [], total = 0, widest = 0;
  for (let r = 0; r < FIT_ROUNDS; r += 1) {
    laid = []; total = 0; widest = 0;
    for (const b of bl) {
      const size = sizeOf(b, scale);
      const lines = wrap(b.text, b.family, b.italic, size, iw);
      lines.forEach((ln) => { widest = Math.max(widest, width(ln, b.family, b.italic, size)); });
      laid.push({ ...b, lines, size, step: size * b.lh });
      total += size * b.lh * lines.length;
    }
    total += gap * Math.max(0, laid.length - 1);
    const atMin = bl.every((b) => sizeOf(b, scale) <= Math.min(b.base, b.low) + 0.01);
    if ((total <= ih && widest <= iw + 0.5) || atMin) break;
    scale *= FIT_STEP;
  }
  if (total > ih) {
    ah = total + 2 * padY;
    ay = Math.min(Math.max(ay - (ah - ah0) / 2, 0.01 * H), 0.99 * H - ah);
    ih = total;
  }
  return { box: [ax, ay, aw, ah], laid, total, widest, top: ay + padY + (ih - total) / 2, padX, iw, gap };
};

// Positions every line in px; widths come from the same measuring rules as the server.
export const placeLines = (L, align) => {
  const [ax] = L.box;
  let y = L.top;
  const out = [];
  L.laid.forEach((b) => {
    b.lines.forEach((ln) => {
      const w = width(ln, b.family, b.italic, b.size);
      const x = align === "left" ? ax + L.padX : ax + L.padX + (L.iw - w) / 2;
      out.push({ text: ln, x, y, w, size: b.size, step: b.step, family: b.family, italic: b.italic, color: b.color, kind: b.kind });
      y += b.step;
    });
    y += L.gap;
  });
  return out;
};

// The server's layout (units of invite width) placed in px, so the page draws exactly what the download draws.
export const fromServer = (a, W) => {
  const k = (x) => x * W;
  const L = { box: a.box.map(k), top: k(a.top), total: k(a.total), widest: k(a.widest), padX: k(a.pad_x), iw: k(a.iw), gap: k(a.gap) };
  let y = L.top;
  const lines = a.lines.map((l) => {
    const w = k(l.w);
    const x = a.align === "left" ? L.box[0] + L.padX : L.box[0] + L.padX + (L.iw - w) / 2;
    const out = { ...l, x, y, w, size: k(l.size), step: k(l.step) };
    y += out.step + (l.gap_after ? L.gap : 0);
    return out;
  });
  return { L, lines };
};
