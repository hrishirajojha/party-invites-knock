import asyncio
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in ((390, 844), (1280, 800)):
            pg = await b.new_page(viewport={"width": w, "height": h})
            await pg.goto(f"{URL}/i/merNLo9", wait_until="networkidle")
            await pg.locator("[data-testid=guest-door-front]").wait_for(timeout=20000); await pg.wait_for_timeout(1000)
            await pg.click("[data-testid=guest-doorbell]")
            await pg.evaluate("() => { for (const a of document.getAnimations()) { a.pause(); a.currentTime = 200; } }")
            g = await pg.locator("[data-testid=guest-doorbell-glow]").bounding_box()
            bt = await pg.locator("[data-testid=guest-doorbell]").bounding_box()
            print(w, "glow centre", round(g["x"]+g["width"]/2,1), round(g["y"]+g["height"]/2,1), "bell centre", round(bt["x"]+bt["width"]/2,1), round(bt["y"]+bt["height"]/2,1))
            await pg.screenshot(path=f"glow-{w}.jpg", quality=80, type="jpeg", clip={"x": g["x"]-60, "y": g["y"]-60, "width": g["width"]+120, "height": g["height"]+120})
            await pg.close()
        await b.close()
asyncio.run(main())
