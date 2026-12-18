"""390px screenshots of the app's own screens after the two-typeface change, plus a computed-font audit."""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip

URL = tip.URL
tip.HOST_EMAIL = "asha+clerk_test@example.com"
OUT = Path("/app/test_reports/shots/iter35"); OUT.mkdir(parents=True, exist_ok=True)
AUDIT = {}
JS = """(sel) => { const out = {}; const root = sel ? document.querySelector(sel) : document.body; if (!root) return out;
  for (const el of root.querySelectorAll('*')) {
    if (el.closest('.inv-text, .art-frame, .pairing-head, .pairing-detail, .pairing-line, .variant, .closed-card-title, .env-initials, iframe, svg, [class*=cl-]')) continue;
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !['INPUT','TEXTAREA','BUTTON'].includes(el.tagName)) continue;
    const s = getComputedStyle(el); if (s.display === 'none' || s.visibility === 'hidden') continue;
    const k = s.fontFamily.split(',')[0].replace(/"/g, '') + ' ' + s.fontWeight + ' ' + s.fontSize + (s.fontStyle === 'italic' ? ' italic' : '');
    (out[k] = out[k] || []).push((el.className && el.className.baseVal === undefined ? el.className : el.tagName).toString().slice(0, 40));
  } return Object.fromEntries(Object.entries(out).map(([k, v]) => [k, [...new Set(v)].slice(0, 8)])); }"""


async def shot(pg, name, sel=None):
    await pg.wait_for_timeout(900)
    await pg.screenshot(path=str(OUT / f"{name}.jpg"), quality=55, type="jpeg")
    AUDIT[name] = await pg.evaluate(JS, sel)
    print(name, json.dumps(AUDIT[name])[:600], flush=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        g = await b.new_context(viewport={"width": 390, "height": 844})
        pg = await g.new_page()
        await pg.goto(f"{URL}/", wait_until="networkidle"); await shot(pg, "1_first_screen")
        await pg.goto(f"{URL}/make/house_party", wait_until="networkidle"); await shot(pg, "2_pick_a_look")
        await pg.click("[data-testid=look-tab-inspiration]"); await shot(pg, "4_my_own_inspiration")
        await pg.goto(f"{URL}/i/SONGhp", wait_until="networkidle")
        await pg.click("[data-testid=guest-doorbell]", force=True)
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
        await pg.wait_for_timeout(3500)
        await pg.locator(".g-details").first.scroll_into_view_if_needed()
        await shot(pg, "5_guest_below_invite")
        await pg.fill("[data-testid=rsvp-name]", "Tharini")
        await pg.click("[data-testid=rsvp-answer-in]")
        await pg.click("[data-testid=rsvp-submit]")
        await pg.locator("[data-testid=rsvp-confirmation]").wait_for(timeout=20000)
        await pg.locator("[data-testid=rsvp-confirmation]").scroll_into_view_if_needed()
        await shot(pg, "6_rsvp_confirmation")
        await g.close()
        h = await b.new_context(viewport={"width": 390, "height": 844})
        pg = await h.new_page()
        await tip.sign_in(pg)
        await pg.goto(f"{URL}/make/house_party/hp-megaphone-collage", wait_until="networkidle")
        await pg.locator("[data-testid=field-party-name]").first.fill("Rooftop Riot") if await pg.locator("[data-testid=field-party-name]").count() else None
        await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
        await pg.click("[data-testid=style-next-button]")
        await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
        await shot(pg, "3_details")
        await pg.goto(f"{URL}/parties", wait_until="networkidle")
        await pg.locator("a.party-row").first.click()
        await pg.locator("h1.headline").wait_for(timeout=20000)
        await shot(pg, "7_host_page")
        await h.close(); await b.close()
    (OUT / "audit.json").write_text(json.dumps(AUDIT, indent=1))


asyncio.run(main())
