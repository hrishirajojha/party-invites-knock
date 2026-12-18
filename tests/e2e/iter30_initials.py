"""Iteration 30: US seal initials per name ('Mary Ann & James' -> 'M&J'). Creates one invite via API (line 'TEST_ initials check'), not published."""
import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).parent))
from bd_helpers import api, host_token  # noqa: E402
from test_inspiration_path import URL, browser_path  # noqa: E402
from test_us_wedding_backend import STYLE, LOOK, fields  # noqa: E402


async def main():
    auth = {"Authorization": "Bearer " + host_token()}
    s, d = api("POST", "/api/invites", {"template_id": LOOK, "style": STYLE, "fields": fields(title="Mary Ann & James", line="TEST_ initials check")}, auth)
    print("create", s, d.get("id") if isinstance(d, dict) else d)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=browser_path())
        pg = await (await b.new_context(viewport={"width": 390, "height": 844})).new_page()
        await pg.goto(f"{URL}/i/{d['id']}", wait_until="networkidle")
        await pg.locator("[data-testid=guest-opening-tap]").wait_for(timeout=25000)
        await pg.wait_for_timeout(1200)
        ini = await pg.locator("[data-testid=guest-seal-initials] b").all_inner_texts()
        print(f"[{'PASS' if ini and all(x == 'M&J' for x in ini) else 'FAIL'}] seal_initials_mary_ann_james {ini}")
        await pg.screenshot(path="/app/test_reports/shots/iter30/checks/maryann_opening.jpg", quality=40, type="jpeg")
        await b.close()

asyncio.run(main())
