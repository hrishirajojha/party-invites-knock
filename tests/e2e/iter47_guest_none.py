"""Iteration 47: guest page for a bring_none invite at 390px: 'just bring yourselves' row, no claim picker on "I'm in".
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter47_guest_none.py
"""
import asyncio
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, clerk  # noqa: E402

OUT = Path("/app/test_reports/shots/iter47")


def make(bring_none, bring):
    uid = clerk("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]["id"]
    sess = clerk("/sessions", {"user_id": uid})
    jwt = clerk(f"/sessions/{sess['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
    body = {"template_id": "hp-megaphone-collage", "fields": {"title": "TEST_Guest None", "when": "2027-03-14T21:00", "where": "TEST 1 Road",
                                                             "bring": bring, "bring_none": bring_none}}
    req = urllib.request.Request(f"{URL}/api/invites", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "kk-e2e", "Authorization": "Bearer " + jwt})
    return json.load(urllib.request.urlopen(req, timeout=60))["id"]


async def guest(b, i, none):
    ctx = await b.new_context(viewport={"width": 390, "height": 844})
    pg = await ctx.new_page()
    try:
        await pg.goto(f"{URL}/i/{i}", wait_until="networkidle")
        await pg.wait_for_timeout(3000)
        await pg.screenshot(path=str(OUT / f"guest_{'none' if none else 'list'}_landing.jpg"), quality=40, type="jpeg")
        opener = pg.locator("[data-testid=guest-doorbell], [data-testid=guest-open-button], [data-testid=guest-opening-tap]").first
        if await opener.count():
            await opener.click(timeout=15000, force=True)
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=30000)
        await pg.wait_for_timeout(1500)
        row = pg.locator("[data-testid=guest-bring-none]")
        n_row = await row.count()
        txt = (await row.inner_text()).replace("\n", " | ") if n_row else ""
        await pg.fill("[data-testid=rsvp-name]", "TEST_Guest")
        await pg.click("[data-testid=rsvp-answer-in]")
        await pg.wait_for_timeout(500)
        claims = await pg.locator("[data-testid^=rsvp-claim-]").count()
        if none:
            print(f"[{'PASS' if n_row and 'just bring yourselves' in txt and 'what to bring' in txt else 'FAIL'}] guest_none_row '{txt}'")
            print(f"[{'PASS' if claims == 0 else 'FAIL'}] guest_none_no_claim_picker claims={claims}")
            await row.scroll_into_view_if_needed()
        else:
            print(f"[{'PASS' if n_row == 0 and claims >= 2 else 'FAIL'}] guest_list_has_claims row={n_row} claims={claims}")
        await pg.screenshot(path=str(OUT / f"guest_{'none' if none else 'list'}.jpg"), quality=40, type="jpeg")
    finally:
        await ctx.close()


async def main():
    ids = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        try:
            for none, bring in ((True, ["ice"]), (False, ["ice", "speaker"])):
                i = make(none, bring)
                ids.append(i)
                try:
                    await guest(b, i, none)
                except Exception as e:
                    print(f"[FAIL] guest {i} crashed {str(e)[:250]}")
        finally:
            await b.close()
            db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            for i in ids:
                db.rsvps.delete_many({"invite_id": i})
                db.invites.delete_one({"id": i})
            print("cleaned", ids)


asyncio.run(main())
