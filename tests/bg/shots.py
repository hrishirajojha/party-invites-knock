import asyncio, os
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in ((390, 844), (1280, 800)):
            for sel in ("lime", "gold"):
                pg = await b.new_page(viewport={"width": w, "height": h})
                await pg.goto(f"{URL}/?bg=bg-gold-1&sel={sel}", wait_until="networkidle")
                await pg.wait_for_timeout(1500)
                print(w, sel, await pg.evaluate("document.body.className"))
                await pg.screenshot(path=f"first-{w}-{sel}.jpg", quality=60, type="jpeg")
                await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
                await pg.wait_for_timeout(2000)
                tiles = pg.locator("[data-testid^='look-tile-']")
                pass
                tabs = pg.locator("[data-testid^='look-tab-'], [data-testid^='filter-']")
                print(' tiles', await tiles.count(), 'tabs', await tabs.count())
                await pg.screenshot(path=f"pick-{w}-{sel}.jpg", quality=60, type="jpeg")
                await pg.close()
        await b.close()
asyncio.run(main())
