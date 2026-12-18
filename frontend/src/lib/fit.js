import { HEAVY_TITLE, fontStack, fontWeight, hasItalic, isScript } from "@/lib/fonts";

// Mirror of layout_area in backend/render.py, so preview, invite and download match.
const FIT_STEP = 0.92, FIT_ROUNDS = 40;
const MIN_TITLE = 0.058, MIN_LINE = 0.037, MIN_META = 0.031;
const DEVANAGARI = /[\u0900-\u097F]/;

const ctx = typeof document !== "undefined" ? document.createElement("canvas").getContext("2d") : null;

export const fontCss = (family, italic, size, heavy = false) => {
  const it = italic && hasItalic(family);
  return `${it ? "italic " : ""}${fontWeight(family, heavy, it)} ${size}px ${fontStack(family)}`;
};

// track: letter spacing in em, added between letters (same as the server)
const width = (text, family, italic, size, heavy, track = 0) => {
  ctx.font = fontCss(family, italic, size, heavy);
  return ctx.measureText(text).width + track * size * Math.max(0, [...text].length - 1);
};

const wrap = (text, family, italic, size, max, heavy, track = 0) => {
  const fits = (t) => width(t, family, italic, size, heavy, track) <= max;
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

// House party: details in their own font, capitals, wide spaced, a little apart from the line; the line in sentence case.
const TRACK = 0.14, PRE = 1.0;
const house = (v) => !!v.detail;
export const sentence = (text) => {
  let t = text.trim();
  if ([...t].filter((c) => c !== c.toLowerCase()).length > 1 && t === t.toUpperCase()) t = t.toLowerCase();
  return t.charAt(0).toUpperCase() + t.slice(1);
};
const lineText = (v, content) => (house(v) ? sentence(content.line) : content.line);

const metas = (v, content, base, low, heavy, after) => {
  const family = v.detail || v.accent, out = [];
  [content.when, content.where].filter(Boolean).forEach((m) => out.push({
    text: m.toUpperCase(), family, italic: false, base, low, color: v.accent_color, lh: lineHeight("meta", family, m), kind: "meta",
    heavy: heavy && !house(v), track: house(v) && !DEVANAGARI.test(m) ? TRACK : 0, pre: house(v) && after && !out.length,
  }));
  return out;
};

// the couple's initials, small and wide spaced above the names; the families line under the tagline
const MONO_TRACK = 0.2;
const mono = (v, content, base, low, heavy) => (content.mono ? [{ text: content.mono, family: v.display, italic: false, base, low, color: v.color,
  lh: lineHeight("meta", v.display, content.mono), kind: "mono", heavy, track: DEVANAGARI.test(content.mono) ? 0 : MONO_TRACK }] : []);
const blessingBlock = (v, content, base, low) => (content.blessing ? [{ text: content.blessing, family: v.accent, italic: true, base, low,
  color: v.accent_color, lh: lineHeight("line", v.accent, content.blessing), kind: "blessing" }] : []);

const blocks = (v, content, i, n, aw, W) => {
  const out = [];
  const k = isScript(v.display) ? 0.18 : v.caps ? 0.14 : 0.16;
  if (i === 0) {
    const title = v.caps ? (content.title || "").toUpperCase() : content.title || "";
    out.push(...mono(v, content, 0.38 * k * aw, MIN_META * W, false));
    out.push({ text: title, family: v.display, italic: false, base: k * aw, low: MIN_TITLE * W, color: v.color, lh: lineHeight("title", v.display, title), kind: "title", heavy: HEAVY_TITLE.has(v.display) });
    if (content.line) out.push({ text: lineText(v, content), family: v.accent, italic: true, base: 0.52 * k * aw, low: MIN_LINE * W, color: v.accent_color, lh: lineHeight("line", v.accent, content.line), kind: "line" });
    out.push(...blessingBlock(v, content, 0.4 * k * aw, MIN_META * W));
  }
  // the one line is about half the height of the party name; house party details are clearly smaller again
  if (n === 1 || i === 1) out.push(...metas(v, content, (house(v) ? 0.29 : 0.52) * k * aw, MIN_META * W, false, out.length > 0));
  return out;
};

// Generated looks: big, bold text; the name aims for about three quarters of the invite width.
const BOLD_TARGET = 0.75, BOLD_MAX = 0.28, BOLD_ROOM = 0.42, BOLD_WIDTH = 0.84, BOLD_MIN_TITLE = 0.075, BOLD_MIN_LINE = 0.04, BOLD_MIN_META = 0.04, BOLD_META = 0.045;

const BOLD_LINES = [[1, 0.1], [2, 0.085], [3, 0.075]];

const boldBlocks = (v, content, i, n, iw, W) => {
  const out = [];
  const title = v.caps ? (content.title || "").toUpperCase() : content.title || "";
  let size = BOLD_MAX * W;
  const target = Math.min(iw, BOLD_TARGET * W);
  if (i === 0 && title) {
    const words = title.split(/\s+/).filter(Boolean);
    const fits = (sz, k) => {
      const lines = wrap(title, v.display, false, sz, target, true);
      return lines.length <= k && words.every((w) => width(w, v.display, false, sz, true) <= target)
        && Math.max(...lines.map((ln) => width(ln, v.display, false, sz, true))) <= target;
    };
    for (const [k, floor] of BOLD_LINES) {
      size = BOLD_MAX * W;
      while (size > floor * W && !fits(size, k)) size *= 0.95;
      if (fits(size, k) && size >= floor * W) break;
    }
    out.push(...mono(v, content, 0.38 * size, BOLD_MIN_META * W, true));
    out.push({ text: title, family: v.display, italic: false, base: size, low: BOLD_MIN_TITLE * W, color: v.color, lh: lineHeight("title", v.display, title), kind: "title", heavy: true });
    if (content.line) out.push({ text: lineText(v, content), family: v.accent, italic: true, base: 0.5 * size, low: BOLD_MIN_LINE * W, color: v.accent_color, lh: lineHeight("line", v.accent, content.line), kind: "line", heavy: !house(v) });
    out.push(...blessingBlock(v, content, 0.36 * size, BOLD_MIN_META * W));
  }
  if (n === 1 || i === 1) {
    if (house(v)) out.push(...metas(v, content, Math.min(Math.max(MIN_META * W, 0.28 * size), 0.036 * W), MIN_META * W, false, out.length > 0));
    else out.push(...metas(v, content, Math.max(BOLD_META * W, 0.52 * size), BOLD_MIN_META * W, true, out.length > 0));
  }
  return out;
};

// The party name on a title band: as wide as the band on one line, or two lines when one would be too small.
const bandTitle = (v, title, iw, ih) => {
  const lh = lineHeight("title", v.display, title);
  const one = Math.min((iw / Math.max(1, width(title, v.display, false, 100, true))) * 100, ih / lh);
  if (title.split(/\s+/).filter(Boolean).length < 2) return one;
  let size = ih / (2 * lh);
  const bad = (sz) => { const ls = wrap(title, v.display, false, sz, iw, true); return ls.length > 2 || Math.max(...ls.map((l) => width(l, v.display, false, sz, true))) > iw; };
  while (size > 4 && bad(size)) size *= 0.97;
  return one >= 0.9 * size ? one : size;  // one line unless two lines make the name clearly bigger
};

// Text for a blank space the artwork made: the band takes the name, the details space the rest, a lone panel all of it.
const spaceBlocks = (v, content, space, iw, ih, W) => {
  const title = v.caps ? (content.title || "").toUpperCase() : content.title || "";
  if (space === "band" && title) {
    const size = bandTitle(v, title, iw, ih);
    return [{ text: title, family: v.display, italic: false, base: size, color: v.color, lh: lineHeight("title", v.display, title), kind: "title", heavy: true }];
  }
  const size = BOLD_MAX * W, out = [];
  if (space === "panel" && title) out.push(...mono(v, content, 0.38 * size, 0, true));
  if (space === "panel" && title) out.push({ text: title, family: v.display, italic: false, base: size, color: v.color, lh: lineHeight("title", v.display, title), kind: "title", heavy: true });
  const lineSize = space === "panel" ? 0.5 * size : 1.4 * BOLD_META * W;
  if (content.line) out.push({ text: lineText(v, content), family: v.accent, italic: true, base: lineSize, color: v.accent_color, lh: lineHeight("line", v.accent, content.line), kind: "line", heavy: !house(v) });
  out.push(...blessingBlock(v, content, 0.75 * lineSize, 0));
  const meta = house(v) ? 0.56 * lineSize : space === "panel" ? Math.max(BOLD_META * W, 0.52 * size) : BOLD_META * W * 1.1;
  out.push(...metas(v, content, meta, 0, true, out.length > 0));
  return out;
};

// In a designed space the text shrinks as far as needed, so it never crosses the space's edge (same maths as the server).
const layoutSpace = (v, content, space, box, W) => {
  const [ax, ay, aw, ah] = box;
  const pad = space === "band" ? Math.min(0.05 * aw, 0.14 * ah) : 0.07 * Math.min(aw, ah);
  const padX = space === "band" ? pad : Math.max(pad, 0.06 * aw);  // panels keep clear side margins too
  const iw = aw - 2 * padX, ih = ah - 2 * pad, gap = 0.018 * aw;
  const bl = spaceBlocks(v, content, space, iw, ih, W);
  let scale = 1, laid = [], total = 0, widest = 0;
  for (let r = 0; r < FIT_ROUNDS * 2; r += 1) {
    laid = []; total = 0; widest = 0;
    for (const b of bl) {
      const size = b.base * scale, pre = b.pre ? PRE * gap : 0;
      const lines = wrap(b.text, b.family, b.italic, size, iw, b.heavy, b.track);
      lines.forEach((ln) => { widest = Math.max(widest, width(ln, b.family, b.italic, size, b.heavy, b.track)); });
      laid.push({ ...b, lines, size, step: size * b.lh, pre });
      total += size * b.lh * lines.length + pre;
    }
    total += gap * Math.max(0, laid.length - 1);
    if (total <= ih && widest <= iw + 0.5) break;
    scale *= 0.96;
  }
  return { box, laid, total, widest, top: ay + pad + (ih - total) / 2, padX, iw, gap };
};

// Which designed space an area is, while the text sits where the artwork made room for it (not moved).
export const areaSpace = (t, i) => (!t.spaces || t.move ? null : t.title_band ? (i === 0 ? "band" : "details") : "panel");

const MOVE_PAD = 0.035;

// Name, line and date as one block whose edges travel evenly from margin to margin (same maths as the server).
const placeBlock = (L, move, W, H) => {
  const p = MOVE_PAD * W, bw = L.widest + 2 * p, bh = L.total + 2 * p, b = move.bounds;
  const left = (b.x / 100) * W + Math.max(0, (b.w / 100) * W - bw) * move.fx;
  const top = (b.y / 100) * H + Math.max(0, (b.h / 100) * H - bh) * move.fy;
  return { ...L, box: [left, top, bw, bh], top: top + p, padX: p, iw: L.widest };
};

export const layoutArea = (v, content, i, n, box0, W, H, bold = false, valign = "middle", move = null, widen = true, space = null) => {
  if (space) return layoutSpace(v, content, space, box0, W);
  let box = box0;
  if (bold && widen && box[2] < BOLD_WIDTH * W) {
    const ax = Math.min(Math.max(box[0] + box[2] / 2 - (BOLD_WIDTH * W) / 2, 0.02 * W), 0.98 * W - BOLD_WIDTH * W);
    box = [ax, box[1], BOLD_WIDTH * W, box[3]];
  }
  const [ax, , aw, ah0] = box;
  let ay = box[1], ah = ah0;
  const padX = 0.04 * aw, padY = 0.03 * aw, gap = 0.025 * aw;
  const iw = aw - 2 * padX;
  let ih = ah - 2 * padY;
  const bl = bold ? boldBlocks(v, content, i, n, iw, W) : blocks(v, content, i, n, aw, W);
  const room = bold ? Math.max(ih, BOLD_ROOM * H - 2 * padY) : ih;
  const sizeOf = (b, s) => Math.max(b.base * s, Math.min(b.base, b.low));
  let scale = 1, laid = [], total = 0, widest = 0;
  for (let r = 0; r < FIT_ROUNDS; r += 1) {
    laid = []; total = 0; widest = 0;
    for (const b of bl) {
      const size = sizeOf(b, scale), pre = b.pre ? PRE * gap : 0;
      const lines = wrap(b.text, b.family, b.italic, size, iw, b.heavy, b.track);
      lines.forEach((ln) => { widest = Math.max(widest, width(ln, b.family, b.italic, size, b.heavy, b.track)); });
      laid.push({ ...b, lines, size, step: size * b.lh, pre });
      total += size * b.lh * lines.length + pre;
    }
    total += gap * Math.max(0, laid.length - 1);
    const atMin = bl.every((b) => sizeOf(b, scale) <= Math.min(b.base, b.low) + 0.01);
    if ((total <= room && widest <= iw + 0.5) || atMin) break;
    scale *= FIT_STEP;
  }
  if (total > ih) {
    ah = total + 2 * padY;
    const grow = valign === "top" ? 0 : valign === "bottom" ? ah - ah0 : (ah - ah0) / 2;
    ay = Math.min(Math.max(ay - grow, 0.01 * H), 0.99 * H - ah);
    ih = total;
  }
  const top = valign === "top" ? ay + padY : valign === "bottom" ? ay + padY + ih - total : ay + padY + (ih - total) / 2;
  const L = { box: [ax, ay, aw, ah], laid, total, widest, top, padX, iw, gap };
  return move ? placeBlock(L, move, W, H) : L;
};

const alignX = (align, left, iw, w) => (align === "left" ? left : align === "right" ? left + iw - w : left + (iw - w) / 2);

// Positions every line in px; widths come from the same measuring rules as the server.
export const placeLines = (L, align) => {
  const [ax] = L.box;
  let y = L.top;
  const out = [];
  L.laid.forEach((b) => {
    y += b.pre || 0;
    b.lines.forEach((ln) => {
      const w = width(ln, b.family, b.italic, b.size, b.heavy, b.track);
      const x = alignX(align, ax + L.padX, L.iw, w);
      out.push({ text: ln, x, y, w, size: b.size, step: b.step, family: b.family, italic: b.italic, heavy: b.heavy, color: b.color, kind: b.kind, track: b.track || 0 });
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
    y += k(l.pre || 0);
    const w = k(l.w);
    const x = alignX(a.align, L.box[0] + L.padX, L.iw, w);
    const out = { ...l, x, y, w, size: k(l.size), step: k(l.step) };
    y += out.step + (l.gap_after ? L.gap : 0);
    return out;
  });
  return { L, lines };
};
