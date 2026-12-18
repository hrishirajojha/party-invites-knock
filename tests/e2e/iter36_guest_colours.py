"""Guest page colours from the look: RSVP section and "you're in" card at 390px, with a contrast check of every text, border and icon.

Run: python3 /app/tests/e2e/iter36_guest_colours.py
"""
import asyncio, glob, json
from pathlib import Path
from playwright.async_api import async_playwright

URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
EXE = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1]
RUNS = [("COLmd", "Maroon durbar", "guest-opening-tap", "indian"), ("COLps", "Palace scroll", "guest-opening-tap", "indian"),
        ("COLts", "Theatre stage", "guest-opening-tap", "indian"), ("COLns", "Night sky", "guest-opening-tap", "us"),
        ("COLhp", "Megaphone collage (house)", "guest-doorbell", "house")]
OUT = Path("/app/test_reports/shots/iter36"); OUT.mkdir(parents=True, exist_ok=True)

CHECK = """(root) => {
  const P = (c) => { const m = c.match(/rgba?\\(([^)]+)\\)/); if (!m) return null; const v = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number); return { r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1 }; };
  const L = (c) => { const f = (x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const R = (a, b) => { const x = L(a), y = L(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const bgOf = (el) => { for (let e = el; e; e = e.parentElement) { const c = P(getComputedStyle(e).backgroundColor); if (c && c.a > 0.5) return c; } return { r: 255, g: 255, b: 255, a: 1 }; };
  const hex = (c) => '#' + [c.r, c.g, c.b].map((x) => Math.round(x).toString(16).padStart(2, '0')).join('');
  const neon = (c) => { const mx = Math.max(c.r, c.g, c.b), mn = Math.min(c.r, c.g, c.b), s = mx ? (mx - mn) / mx : 0;
    const lime = c.g > 200 && c.r > 170 && c.b < 120 && c.g >= c.r; const blue = c.b > 150 && c.b - Math.max(c.r, c.g) > 70; return s > 0.5 && (lime || blue); };
  const fails = [], neonHits = []; let texts = 0, edges = 0;
  for (const el of root.querySelectorAll('*')) {
    if (el.closest('iframe, .art-frame, .g-hero, .map-thumb')) continue;
    const s = getComputedStyle(el); const box = el.getBoundingClientRect();
    if (s.display === 'none' || s.visibility === 'hidden' || box.width === 0 || s.opacity === '0') continue;
    const bg = bgOf(el.parentElement || el), own = bgOf(el);
    for (const c of [P(s.backgroundColor), P(s.color), P(s.borderTopColor)]) if (c && c.a > 0.3 && neon(c)) neonHits.push(el.className.toString().slice(0, 30) + ' ' + hex(c));
    const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()) || ['INPUT'].includes(el.tagName);
    if (hasText) { texts++; const r = R(P(s.color), own); if (r < 4.5) fails.push(`text ${el.tagName}.${el.className.toString().slice(0, 24)} ${hex(P(s.color))} on ${hex(own)} = ${r.toFixed(2)}`); }
    if (el.tagName === 'INPUT') { const ph = P(getComputedStyle(el, '::placeholder').color); if (ph) { const r = R(ph, own); if (r < 4.5) fails.push(`placeholder ${hex(ph)} on ${hex(own)} = ${r.toFixed(2)}`); } }
    const bw = parseFloat(s.borderTopWidth), bc = P(s.borderTopColor);
    if (bw > 0 && bc && bc.a > 0.5 && s.borderTopStyle !== 'none' && ['BUTTON', 'INPUT', 'A', 'TEXTAREA'].includes(el.tagName)) {
      edges++; const r = Math.max(R(bc, bg), R(own, bg)); if (r < 3) fails.push(`edge ${el.tagName}.${el.className.toString().slice(0, 24)} ${hex(bc)} vs ${hex(bg)} = ${r.toFixed(2)}`); }
    if (el.tagName === 'svg') { edges++; const r = R(P(s.color), own); if (r < 3) fails.push(`icon ${hex(P(s.color))} on ${hex(own)} = ${r.toFixed(2)}`); }
  }
  return { texts, edges, fails: fails.slice(0, 12), nfails: fails.length, neon: [...new Set(neonHits)].slice(0, 8) };
}"""


async def one(b, iid, name, sel, kind):
    r = {"look": name, "invite": iid}
    ctx = await b.new_context(viewport={"width": 390, "height": 844})
    pg = await ctx.new_page()
    try:
        await pg.goto(f"{URL}/i/{iid}", wait_until="networkidle")
        await pg.locator(f"[data-testid={sel}]").wait_for(timeout=25000)
        await pg.click(f"[data-testid={sel}]", force=True)
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
        await pg.wait_for_timeout(3000)
        r["theme"] = await pg.evaluate("() => { const s = getComputedStyle(document.querySelector('.guest-open')); return ['--g-bg','--g-ink','--g-accent','--g-on-accent','--g-card'].map(k => k + ' ' + s.getPropertyValue(k).trim()).join(', '); }")
        await pg.fill("[data-testid=rsvp-name]", "TEST_Tharini")
        if kind == "indian":
            await pg.click("[data-testid=rsvp-event-haldi]")
            await pg.click("[data-testid=rsvp-event-wedding]")
            await pg.click("[data-testid=rsvp-side-bride]")
        else:
            await pg.click("[data-testid=rsvp-answer-in]")
            if kind == "us" and await pg.locator("[data-testid=rsvp-meal-0]").count():
                await pg.click("[data-testid=rsvp-meal-0]")
        await pg.mouse.move(2, 2)
        await pg.wait_for_timeout(400)
        form = pg.locator("form.rsvp")
        await form.scroll_into_view_if_needed()
        await form.screenshot(path=str(OUT / f"{iid}_rsvp.jpg"), quality=70, type="jpeg")
        r["rsvp_check"] = await pg.evaluate(CHECK, await form.element_handle())
        r["page_check"] = await pg.evaluate(CHECK, await pg.locator(".g-sheet").element_handle())
        await pg.click("[data-testid=rsvp-submit]")
        card = pg.locator("[data-testid=rsvp-confirmation]")
        await card.wait_for(timeout=20000)
        await pg.wait_for_timeout(800)
        await card.scroll_into_view_if_needed()
        await card.screenshot(path=str(OUT / f"{iid}_youre_in.jpg"), quality=70, type="jpeg")
        r["card_check"] = await pg.evaluate(CHECK, await card.element_handle())
        r["card_text"] = await pg.inner_text("[data-testid=rsvp-confirmation] .rsvp-done-title")
    except Exception as e:
        r["error"] = repr(e)[:200]
        await pg.screenshot(path=str(OUT / f"{iid}_error.jpg"), quality=40, type="jpeg")
    await ctx.close()
    print(json.dumps(r, ensure_ascii=False), flush=True)
    return r


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        res = [await one(b, *x) for x in RUNS]
        await b.close()
    (OUT / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


asyncio.run(main())
