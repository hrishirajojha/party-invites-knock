import asyncio
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1280, "height": 800})
        await pg.goto(f"{URL}/studio", wait_until="networkidle")
        await pg.locator("input").first.fill("studio-1012027"); await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(5000)
        c = pg.locator("[data-testid=studio-card-bg-gold-1]"); print("card", await c.count())
        if await c.count():
            await c.scroll_into_view_if_needed(); await pg.wait_for_timeout(1500)
            print(" | ".join((await c.inner_text()).split("\n"))[:400])
            await pg.screenshot(path="studio.jpg", quality=50, type="jpeg")
        await pg.goto(f"{URL}/manage/merNLo9", wait_until="networkidle"); await pg.wait_for_timeout(2500)
        for a in await pg.locator("a.pill-ink").all():
            print("ink pill:", await a.inner_text(), await a.evaluate("e=>getComputedStyle(e).color+' on '+getComputedStyle(e).backgroundColor"))
        await b.close()
asyncio.run(main())
