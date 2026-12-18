import asyncio, glob
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
EXE = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        for w, h in ((390, 844), (1280, 800)):
            pg = await b.new_page(viewport={"width": w, "height": h})
            await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(800)
            await pg.screenshot(path=f"home-{w}.jpg", quality=60, type="jpeg")
            await pg.click("[data-testid=occasion-card-seasonal_party]"); await pg.wait_for_load_state("networkidle"); await pg.wait_for_timeout(1500)
            print(w, await pg.locator("[data-testid^=kind-pill-]").all_inner_texts(), (await pg.inner_text("main"))[-80:].replace("\n", " | "))
            await pg.screenshot(path=f"seasonal-{w}.jpg", quality=60, type="jpeg")
            await pg.goto(f"{URL}/make/outdoor_party", wait_until="networkidle")
            await pg.click("[data-testid=theme-pill-birthday]"); await pg.wait_for_timeout(800)
            print(w, "birthday tiles:", await pg.locator("[data-testid^=look-tile-]").count())
            await pg.close()
        await b.close()
asyncio.run(main())
