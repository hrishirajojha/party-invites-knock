"""Iteration 47 repro: first typed bring item + tap 'make my invite' with no chips yet (layout shift on blur). Signed out.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter47_first_item_tap.py
"""
import asyncio
import json
import sys
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path  # noqa: E402

LOOK = "hp-megaphone-collage"
B = "[data-testid=field-bring-input]"
C = "[data-testid=create-invite-button]"


async def details(pg):
    await pg.goto(f"{URL}/make/house_party/{LOOK}", wait_until="networkidle")
    await pg.locator("[data-testid=field-party-name]").wait_for(timeout=20000)
    await pg.fill("[data-testid=field-party-name]", "TEST_Tap Party")
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
    await pg.click("[data-testid=when-quick-next-saturday]")
    if await pg.locator("[data-testid=when-quick-time-20]").count():
        await pg.click("[data-testid=when-quick-time-20]")
    await pg.fill("[data-testid=field-where]", "TEST_ 9 Chip Lane")
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(1200)
    await pg.wait_for_selector(f"{C}:not([disabled])", timeout=10000)


async def trial(b, mode):
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, has_touch=(mode == "tap"), is_mobile=(mode == "tap"))
    pg = await ctx.new_page()
    try:
        await details(pg)
        await pg.fill(B, "speaker")
        await pg.locator(C).scroll_into_view_if_needed()
        y0 = (await pg.locator(C).bounding_box())["y"]
        if mode == "tap":
            await pg.tap(C)
        elif mode == "click":
            await pg.click(C)
        await pg.wait_for_timeout(2500)
        y1 = (await pg.locator(C).bounding_box())["y"] if await pg.locator(C).count() else None
        d = await pg.evaluate(f"sessionStorage.getItem('kk_draft_{LOOK}')")
        chips = await pg.locator("[data-testid^=field-bring-item-]").all_inner_texts() if "/sign-in" not in pg.url else "-"
        ok = "/sign-in" in pg.url
        print(f"[{'PASS' if ok else 'FAIL'}] {mode}: url={pg.url.replace(URL, '')[:60]} button_y {y0:.0f}->{y1} chips={chips} draft_bring={json.loads(d)['fields']['bring'] if d else None}")
        if not ok and mode == "click":
            await pg.click(C)  # second tap
            await pg.wait_for_timeout(2500)
            d = await pg.evaluate(f"sessionStorage.getItem('kk_draft_{LOOK}')")
            print(f"   second click -> url={pg.url.replace(URL, '')[:60]} draft_bring={json.loads(d)['fields']['bring'] if d else None}")
    finally:
        await ctx.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        for mode in ("click", "tap", "click"):
            await trial(b, mode)
        await b.close()


asyncio.run(main())
