"""Pictures for the "how to use" sheet, taken from the app's own screens at 390px.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/howto_shots.py <invite-id>
"""
import asyncio, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip

URL, INV = tip.URL, sys.argv[1]
OUT = Path("/app/test_reports/howto_raw"); OUT.mkdir(parents=True, exist_ok=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = await ctx.new_page()
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(1500)
        await pg.screenshot(path=str(OUT / "1.png"))
        await pg.goto(f"{URL}/make/birthday", wait_until="networkidle"); await pg.wait_for_timeout(2500)
        await pg.screenshot(path=str(OUT / "2.png"))
        await tip.sign_in(pg)
        await pg.goto(f"{URL}/make/house_party/hp-megaphone-collage", wait_until="networkidle")
        await pg.locator("[data-testid=field-party-name]").first.fill("Rooftop Riot")
        await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
        await pg.click("[data-testid=style-next-button]")
        await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
        await pg.fill("[data-testid=field-one-line]", "bring your loudest laugh")
        await pg.wait_for_timeout(800)
        await pg.screenshot(path=str(OUT / "3a.png"))
        await pg.locator("[data-testid=field-song]").scroll_into_view_if_needed()
        await pg.screenshot(path=str(OUT / "3b.png"))
        g = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        gp = await g.new_page()
        await gp.goto(f"{URL}/i/{INV}", wait_until="networkidle")
        await gp.locator("[data-testid=guest-doorbell]").wait_for(timeout=25000)
        await gp.screenshot(path=str(OUT / "4a.png"))
        await gp.click("[data-testid=guest-doorbell]", force=True)
        await gp.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
        await gp.wait_for_timeout(3500)
        await gp.screenshot(path=str(OUT / "4b.png"))
        await b.close()


asyncio.run(main())
