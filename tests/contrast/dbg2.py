import asyncio
from playwright.async_api import async_playwright
import art_contrast as A
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); page = await b.new_page(viewport={"width": 390, "height": 844})
        page.on("pageerror", lambda e: print("PAGEERR", str(e)[:400]))
        await page.goto(f"{A.BASE}/make/house_party/hp-megaphone-collage", wait_until="domcontentloaded")
        await page.get_by_test_id("field-party-name").fill("House Party", timeout=30000)
        await page.wait_for_timeout(2000)
        print(await page.get_by_test_id("style-next-button").is_disabled())
        print(await page.evaluate("document.querySelector('.style-step')?.innerText.slice(-200)"))
        await b.close()
asyncio.run(main())
