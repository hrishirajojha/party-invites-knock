import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); page = await b.new_page(viewport={"width": 390, "height": 844})
        await page.goto("https://party-invites-knock--8az0eb0z.preview.emergentagent.com/make/house_party/cx-be98bfbc435d448588db689f31bfb48d")
        await page.get_by_test_id("field-party-name").fill("House Party", timeout=20000)
        await page.wait_for_timeout(2000)
        await page.get_by_test_id("style-slider-y").focus()
        await page.keyboard.press("End")
        await page.wait_for_timeout(800)
        print(await page.evaluate("[...document.querySelectorAll('.inv-paper')].map(e=>getComputedStyle(e).filter+' '+getComputedStyle(e).borderRadius)"))
        print(await page.evaluate("!!document.getElementById('paper-edge')"))
        await page.get_by_test_id("editor-preview").click(); await page.wait_for_timeout(1200)
        await page.get_by_test_id("editor-preview-full").screenshot(path="edge.png")
        await b.close()
asyncio.run(main())
