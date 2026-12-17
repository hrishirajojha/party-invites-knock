() => {
  // Scan visible elements for forbidden colours and report body/background state.
  const bad = ["61, 72, 168", "251, 250, 248", "244, 239, 228"];
  const hits = [];
  const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none" && parseFloat(cs.opacity) > 0; };
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    const props = { color: el.childNodes && [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) ? cs.color : "",
      bg: cs.backgroundColor, bgimg: cs.backgroundImage, outline: cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0 ? cs.outlineColor : "",
      shadow: cs.boxShadow, fill: el instanceof SVGElement ? cs.fill + " " + cs.stroke : "", deco: cs.textDecorationLine !== "none" ? cs.textDecorationColor : "" };
    for (const s of ["Top", "Right", "Bottom", "Left"]) if (parseFloat(cs["border" + s + "Width"]) > 0 && cs["border" + s + "Style"] !== "none") props["b" + s] = cs["border" + s + "Color"];
    for (const [k, v] of Object.entries(props)) if (v && bad.some(b => v.includes(b))) hits.push(`${el.tagName.toLowerCase()}.${(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className || "").toString().slice(0, 40)}[${el.dataset.testid || ""}] ${k}=${v.slice(0, 80)}`);
  }
  const before = getComputedStyle(document.body, "::before");
  return { cls: document.body.className, beforeBg: before.backgroundImage.slice(0, 300), beforePos: before.position,
    beforeAnim: before.animationName, bodyBg: getComputedStyle(document.body).backgroundColor,
    cobalt: getComputedStyle(document.body).getPropertyValue("--cobalt"), lime: getComputedStyle(document.body).getPropertyValue("--lime"),
    hits: [...new Set(hits)].slice(0, 30), nhits: hits.length };
}
