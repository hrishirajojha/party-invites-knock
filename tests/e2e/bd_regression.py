"""Regression: house party guest page opens with the door; outdoor invite opens. Creates one outdoor invite via API."""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, "/app/tests/e2e")
from bd_helpers import URL, api, host_token  # noqa: E402
from test_inspiration_path import browser_path  # noqa: E402

OUT = Path("/app/tests/e2e/artifacts/bd")
HOUSE = sys.argv[1]
auth = {"Authorization": "Bearer " + host_token()}
s, t = api("GET", "/api/templates?occasion=outdoor_party")
s, inv = api("POST", "/api/invites", {"template_id": t[0]["id"], "fields": {"title": "TEST_Picnic", "when": "2027-03-06T13:00",
          "where": "Central Park", "turning": 30, "gifts": "gifts welcome"}}, auth)
OUTDOOR = inv.get("id") or inv.get("invite", {}).get("id")
print("outdoor create", s, OUTDOOR, "turning cleared:", api("GET", f"/api/invites/{OUTDOOR}")[1].get("turning"))


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        for iid, name in ((HOUSE, "house"), (OUTDOOR, "outdoor")):
            ctx = await b.new_context(viewport={"width": 390, "height": 844}); pg = await ctx.new_page()
            await pg.goto(f"{URL}/i/{iid}", wait_until="networkidle"); await pg.wait_for_timeout(2500)
            door = await pg.locator("[data-testid=guest-door-leaf], [data-testid=guest-doorbell]").count()
            cake = await pg.locator("[data-testid=guest-cake]").count()
            await pg.screenshot(path=str(OUT / f"reg_{name}_closed.jpg"), quality=40, type="jpeg")
            print(name, "door elements:", door, "cake:", cake)
            btn = pg.locator("[data-testid=guest-open-button], [data-testid=guest-doorbell]").first
            await btn.click(timeout=15000)
            await pg.locator("[data-testid=guest-invite]").wait_for(timeout=20000); await pg.wait_for_timeout(1500)
            txt = await pg.inner_text("[data-testid=guest-invite]")
            print(name, "PASS opened" if "TEST_" in txt else "FAIL opened", "| gifts row:", await pg.locator("[data-testid=guest-gifts]").count(),
                  "| note ph:", await pg.get_attribute("[data-testid=rsvp-note]", "placeholder"))
            await ctx.close()
        await b.close()

asyncio.run(main())
