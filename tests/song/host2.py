import asyncio, glob
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
EXE = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        pg = await b.new_page(viewport={"width": 390, "height": 844})
        await pg.goto(f"{URL}/make/house_party/hp-disco-burgundy", wait_until="networkidle")
        await pg.fill("[data-testid=field-party-name]", "Song test")
        await pg.click("[data-testid=style-next-button]")
        await pg.fill("[data-testid=field-song]", "https://music.youtube.com/watch?v=dQw4w9WgXcQ")
        await pg.keyboard.press("Tab")
        await pg.locator("[data-testid=clip-picker]").wait_for(timeout=20000)
        await pg.wait_for_function("document.querySelector('[data-testid=clip-play]') && !document.querySelector('[data-testid=clip-play]').disabled", timeout=30000)
        bar = await pg.locator("[data-testid=clip-bar]").bounding_box()
        w = await pg.locator(".clip-window").bounding_box()
        await pg.mouse.move(w["x"] + w["width"] / 2, w["y"] + 10); await pg.mouse.down()
        await pg.mouse.move(bar["x"] + bar["width"] * 0.35, w["y"] + 10, steps=8)
        print("aria", await pg.get_attribute("[data-testid=clip-bar]", "aria-valuemax"), bar, w)
        print("mid-drag", await pg.inner_text("[data-testid=clip-times]"))
        await pg.mouse.up()
        await b.close()
asyncio.run(main())
