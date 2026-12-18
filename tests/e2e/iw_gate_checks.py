"""Iteration 28: with only ONE of the two names, is 'next' / 'make my invite' enabled? Also: does typing the place right after a time pick lose it?"""
import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, sign_in  # noqa: E402


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        pg = await (await b.new_context(viewport={"width": 390, "height": 844})).new_page()
        await sign_in(pg)
        await pg.goto(f"{URL}/make/indian_wedding/iw-lotus-garden", wait_until="networkidle")
        await pg.fill("[data-testid=field-name-a]", "Asha")
        await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
        print("next enabled with one name: True")
        await pg.click("[data-testid=style-next-button]")
        await pg.click("[data-testid=field-event-switch-wedding]")
        sec = pg.locator("[data-testid=field-event-wedding]")
        await sec.locator("[data-testid=when-quick-next-saturday]").click()
        await sec.locator("[data-testid=when-quick-time-21]").click()
        await sec.locator("[data-testid=field-where]").fill("TEST_Fast Typist Hall")  # no pause after the time pick
        await pg.wait_for_timeout(2000)
        print("place kept after typing right after time pick:", repr(await sec.locator("[data-testid=field-where]").input_value()))
        await sec.locator("[data-testid=field-where]").fill("TEST_Slow Typist Hall")
        await pg.wait_for_timeout(1000)
        print("create disabled with one name + full event:", await pg.locator("[data-testid=create-invite-button]").is_disabled(),
              "| title in preview:", await pg.evaluate("() => document.querySelector('[data-testid=editor-preview] .inv-title')?.textContent"))
        await b.close()

asyncio.run(main())
