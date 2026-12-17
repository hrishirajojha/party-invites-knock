import asyncio, sys
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); page = await b.new_page(viewport={"width": 390, "height": 844})
        page.on("console", lambda m: print("CONSOLE", m.type, m.text[:300]) if m.type in ("error",) else None)
        page.on("pageerror", lambda e: print("PAGEERR", str(e)[:400]))
        await page.goto(f"https://party-invites-knock--8az0eb0z.preview.emergentagent.com/make/house_party/{sys.argv[1]}")
        await page.wait_for_timeout(6000)
        await page.get_by_test_id("field-party-name").fill("House Party")
        await page.wait_for_timeout(2000)
        print("before", await page.get_by_test_id("style-next-button").is_disabled())
        await page.get_by_test_id("editor-preview").click(); await page.wait_for_timeout(1500)
        await page.keyboard.press("Escape"); await page.wait_for_timeout(600)
        print("name", await page.get_by_test_id("field-party-name").input_value())
        print(await page.get_by_test_id("style-next-button").is_disabled(), await page.evaluate("[...document.querySelectorAll('[data-testid^=style-colour-]')].map(e=>e.getAttribute('aria-label'))"))
        print(await page.evaluate("document.querySelector('.style-step')?.innerText.slice(-400)"))
        await b.close()
asyncio.run(main())
