// Pearl background audit: body classes, ::before bg, cream patches, solid cards, contrast vs solid backdrop (page text vs washed texture darkest ~rgb(195,200,225))
() => {
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const lum = ({ r, g, b }) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const L1 = lum(a), L2 = lum(b); return (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05); };
  const blend = (fg, bg) => ({ r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1 });
  const TEX_DARK = { r: 195, g: 200, b: 225, a: 1 }, TEX_LIGHT = { r: 251, g: 250, b: 248, a: 1 };
  const body = document.body, bs = getComputedStyle(body, "::before");
  const out = { url: location.pathname, bodyClass: body.className, beforeBg: bs.backgroundImage.slice(0, 400), beforePos: bs.position, beforeAnim: bs.animationName, beforeZ: bs.zIndex,
    bodyBg: getComputedStyle(body).backgroundColor, cream: [], transparent: [], lowContrast: [], solidChecks: {} };
  const CREAM = ["rgb(244, 239, 228)", "rgb(251, 248, 241)", "rgb(255, 253, 248)"];
  const all = Array.from(document.querySelectorAll("body *"));
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none"; };
  const desc = (el) => (el.getAttribute("data-testid") || el.tagName.toLowerCase() + (el.className && typeof el.className === "string" ? "." + el.className.trim().split(/\s+/).slice(0, 3).join(".") : ""));
  for (const el of all) {
    const s = getComputedStyle(el);
    if (CREAM.includes(s.backgroundColor) || CREAM.some((c) => s.backgroundImage.includes(c))) out.cream.push(desc(el) + " " + s.backgroundColor);
    if (CREAM.includes(s.borderColor)) out.cream.push("border:" + desc(el));
  }
  const SOLID = ["[data-testid^='occasion-card']", ".oc-card", ".pill-tabs", ".pill", "input.ink-input", "textarea", "select", ".pairing", ".chip-toggle", ".chip", ".seg", ".tone-opt", ".colour-pick", "[data-testid^='party-row']", ".party-card", ".panel", ".card"];
  for (const sel of SOLID) {
    const els = Array.from(document.querySelectorAll(sel)).filter(vis);
    if (!els.length) continue;
    const bgs = {};
    els.forEach((e) => { const s = getComputedStyle(e); const k = s.backgroundColor + (s.backgroundImage !== "none" ? " +img" : ""); bgs[k] = (bgs[k] || 0) + 1;
      const c = parse(s.backgroundColor); if ((!c || c.a === 0) && s.backgroundImage === "none") out.transparent.push(sel + " -> " + desc(e)); });
    out.solidChecks[sel] = bgs;
  }
  for (const el of all) {
    if (!vis(el)) continue;
    const txt = Array.from(el.childNodes).filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join("");
    const isField = ["INPUT", "TEXTAREA"].includes(el.tagName) && (el.value || el.placeholder);
    if (!txt && !isField) continue;
    const s = getComputedStyle(el);
    let op = 1, cur = el, bg = null, onTex = false, backdrop = "";
    while (cur && cur !== document.documentElement) {
      const cs = getComputedStyle(cur); op *= parseFloat(cs.opacity);
      if (cur === body) { onTex = body.classList.contains("pearl"); if (!onTex) bg = parse(cs.backgroundColor); backdrop = "body"; break; }
      const c = parse(cs.backgroundColor);
      if (cs.backgroundImage !== "none" && !cs.backgroundImage.startsWith("linear-gradient") && !bg) { bg = "img"; backdrop = desc(cur); break; }
      if (c && c.a > 0) { bg = c.a >= 1 ? c : bg ? blend(c, bg) : c; if (c.a >= 1) { backdrop = desc(cur); break; } }
      cur = cur.parentElement;
    }
    if (bg === "img") continue;
    if (op < 0.5) continue; // intentionally disabled
    let fg = parse(s.color); if (!fg) continue; fg = { ...fg, a: fg.a * op };
    const check = (b) => ratio(blend(fg, b), b);
    let r;
    if (onTex) r = Math.min(check(TEX_DARK), check(TEX_LIGHT));
    else { const base = bg && bg.a < 1 ? blend(bg, TEX_DARK) : (bg || { r: 255, g: 255, b: 255, a: 1 }); r = check(base); }
    const big = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && parseInt(s.fontWeight) >= 700);
    if (r < 4.5) out.lowContrast.push({ el: desc(el), text: (txt || el.value || el.placeholder).slice(0, 40), color: s.color, opacity: +op.toFixed(2), backdrop: onTex ? "texture" : backdrop, ratio: +r.toFixed(2), big });
    if (isField && el.placeholder) {
      const ph = getComputedStyle(el, "::placeholder"); const pc = parse(ph.color); const b = parse(s.backgroundColor);
      if (pc && b && b.a === 1) { const pr = ratio(blend({ ...pc, a: pc.a * (parseFloat(ph.opacity) || 1) }, b), b); if (pr < 4.5) out.lowContrast.push({ el: desc(el) + "::placeholder", text: el.placeholder.slice(0, 30), color: ph.color, ratio: +pr.toFixed(2) }); }
    }
  }
  out.cream = [...new Set(out.cream)].slice(0, 30);
  out.transparent = [...new Set(out.transparent)].slice(0, 30);
  return out;
}
