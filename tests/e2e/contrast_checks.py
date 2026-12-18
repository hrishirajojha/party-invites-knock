"""Shared browser checks: every button's text against its own background, and every sheet/dialog inside the screen."""

BUTTONS_JS = r"""() => {
  const rgb = (s) => { const m = s.match(/[\d.]+/g); return m ? m.map(Number) : [0, 0, 0, 0]; };
  const lum = ([r, g, b]) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const mix = (top, under) => { const a = top[3] ?? 1; return [0, 1, 2].map((i) => top[i] * a + under[i] * (1 - a)); };
  const bgOf = (el) => {
    const stack = [];
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.backgroundImage && cs.backgroundImage !== 'none' && !cs.backgroundImage.startsWith('linear-gradient(rgba')) return { picture: true };
      const c = rgb(cs.backgroundColor); if (c.length === 3) c.push(1);
      if (c[3] > 0) { stack.push(c); if (c[3] >= 0.98) break; }
    }
    let out = [255, 255, 255];
    for (const c of stack.reverse()) out = mix(c, out);
    return { color: out };
  };
  const out = [];
  document.querySelectorAll('button, a.pill, [role=button], [role=switch], .pill, .seg-btn').forEach((el) => {
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    const text = (el.innerText || '').trim();
    if (!text || r.width < 2 || r.height < 2 || cs.visibility === 'hidden' || +cs.opacity === 0 || el.disabled) return;
    if (r.bottom < 0 || r.top > innerHeight) return;
    const bg = bgOf(el); if (bg.picture) return;
    const fg = mix(rgb(cs.color).length === 3 ? [...rgb(cs.color), 1] : rgb(cs.color), bg.color);
    const [a, b] = [lum(fg), lum(bg.color)].sort((x, y) => y - x);
    const ratio = (a + 0.05) / (b + 0.05);
    out.push({ text: text.slice(0, 30), testid: el.dataset.testid || '', ratio: Math.round(ratio * 100) / 100 });
  });
  return out;
}"""

INSIDE_JS = r"""() => [...document.querySelectorAll('[role=dialog], [data-radix-popper-content-wrapper], .howto-sheet')].map((el) => {
  const r = el.getBoundingClientRect();
  return { testid: el.dataset.testid || el.className.toString().slice(0, 40), top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
           inside: r.top >= -0.5 && r.left >= -0.5 && r.bottom <= innerHeight + 0.5 && r.right <= innerWidth + 0.5 };
})"""


async def settle(pg):
    """let colour transitions finish; a resting pointer would otherwise leave a half-faded hover state"""
    await pg.mouse.move(1, 1)
    await pg.wait_for_timeout(450)


async def check_buttons(pg, step, tag, need=4.5, hover=False):
    if not hover:
        await settle(pg)
    else:
        await pg.wait_for_timeout(450)
    res = await pg.evaluate(BUTTONS_JS)
    bad = [x for x in res if x["ratio"] < need]
    step(f"{tag}_button_contrast", not bad and len(res) > 0, f"{len(res)} buttons; low: {bad[:6]}")
    return res


async def check_inside(pg, step, tag):
    res = await pg.evaluate(INSIDE_JS)
    step(f"{tag}_panels_inside_screen", all(x["inside"] for x in res), res)
    return res
