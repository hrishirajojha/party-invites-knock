"""Iteration 51 regression: making a brand-new invite still says 'make my invite' and lands on /parties/<id>/out (390px).
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter51_new_invite_regress.py
"""
import asyncio
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, sign_in  # noqa: E402

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path(), args=["--no-sandbox"])
        pg = await (await b.new_context(viewport={"width": 390, "height": 844})).new_page()
        await sign_in(pg)
        await pg.goto(f"{URL}/make/house_party/hp-megaphone-collage", wait_until="networkidle")
        await pg.locator("[data-testid=field-party-name]").wait_for(timeout=20000)
        await pg.fill("[data-testid=field-party-name]", "TEST_NewRegress")
        await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
        await pg.click("[data-testid=style-next-button]")
        h1 = await pg.locator("h1.headline").inner_text()
        print("[{}] headline_make {}".format("PASS" if h1.strip() == "Make it yours" else "FAIL", h1))
        print("[{}] no_change_look_pill".format("PASS" if await pg.locator("[data-testid=edit-change-look]").count() == 0 else "FAIL"))
        await pg.click("[data-testid=when-quick-next-saturday]")
        await pg.fill("[data-testid=field-where]", "TEST rooftop")
        await pg.keyboard.press("Tab")
        await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
        lbl = await pg.locator("[data-testid=create-invite-button]").inner_text()
        print("[{}] button_label {}".format("PASS" if "make my invite" in lbl else "FAIL", lbl))
        await pg.click("[data-testid=create-invite-button]")
        await pg.wait_for_url("**/parties/*/out", timeout=30000)
        iid = pg.url.split("/parties/")[1].split("/")[0]
        print("[PASS] lands_on_out", pg.url)
        await pg.screenshot(path="/app/test_reports/shots/iter51/new_out.jpg", quality=40, type="jpeg")
        await b.close()
        d = db.invites.find_one({"id": iid, "fields.title": "TEST_NewRegress"})
        print("[{}] saved edit_seq={}".format("PASS" if d else "FAIL", d and d.get("edit_seq")))
        if d:
            db.invites.delete_one({"id": iid})
            print("cleaned", iid)

asyncio.run(main())
