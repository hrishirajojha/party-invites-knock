import asyncio
from playwright.async_api import async_playwright
import art_contrast as A
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); ctx = await b.new_context(viewport={"width": 390, "height": 844}); page = await ctx.new_page()
        await page.goto(f"{A.BASE}/make/house_party/hp-megaphone-collage", wait_until="domcontentloaded")
        await page.get_by_test_id("style-pairing-0").wait_for(timeout=60000)
        await page.wait_for_timeout(800)
        await page.get_by_test_id("field-party-name").fill("House Party")
        await page.set_viewport_size({"width": 390, "height": 1400}); await page.wait_for_timeout(700)
        print("after resize", repr(await page.get_by_test_id("field-party-name").input_value()))
        await page.set_viewport_size({"width": 390, "height": 844})
        await page.get_by_test_id("editor-preview").click(); await page.wait_for_timeout(1500)
        print("open", repr(await page.get_by_test_id("field-party-name").input_value()))
        await page.get_by_test_id("editor-preview-full").screenshot(path="/tmp/x.jpg", type="jpeg")
        await page.evaluate(A.GRAB)
        print("shot", repr(await page.get_by_test_id("field-party-name").input_value()))
        await page.keyboard.press("Escape"); await page.wait_for_timeout(600)
        for i in range(2):
            await page.wait_for_timeout(500)
            print(i, repr(await page.get_by_test_id("field-party-name").input_value()), await page.evaluate("location.href"))
        await b.close()
asyncio.run(main())
