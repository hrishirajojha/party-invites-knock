import asyncio, sys
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
INV = "merNLo9"
async def still(b, w, h, name, at):
    pg = await b.new_page(viewport={"width": w, "height": h})
    await pg.goto(f"{URL}/i/{INV}", wait_until="networkidle")
    await pg.locator("[data-testid=guest-door-front]").wait_for(timeout=20000)
    await pg.wait_for_timeout(1200)
    if at is not None:
        await pg.click("[data-testid=guest-doorbell]")
        await pg.wait_for_function("document.querySelector('[data-testid=guest-door]').dataset.stage==='open'", polling="raf")
        await pg.evaluate(f"""() => {{ for (const a of document.getAnimations()) {{ a.pause(); a.currentTime = {at}; }} }}""")
        await pg.wait_for_timeout(100)
        print(w, name, await pg.evaluate("getComputedStyle(document.querySelector('[data-testid=guest-door-leaf]')).transform"))
    await pg.screenshot(path=f"/app/tests/door/{name}-{w}.jpg", quality=80, type="jpeg")
    await pg.close()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in ((390, 844), (1280, 800)):
            await still(b, w, h, "closed", None)
            await still(b, w, h, "half-open", 290)
            await still(b, w, h, "fully-open", 899)
        await b.close()
asyncio.run(main())
