"""Birthday: the five looks, full flow with "Riya's 25th" at 390x844, 1280x800, 1440x800 (Ruby disco), and a test invite of each new look at 390.
The four new looks are approved in the database only for this run (never pinned); the run puts them back to unapproved.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter43_birthday_looks.py
"""
import asyncio, json, os, sys
from pathlib import Path
import pymongo
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip
from contrast_checks import check_buttons, check_inside
from iter42_sheet_contrast import whole_page, RES as WRES  # noqa: F401  (shared whole-page contrast pass)

URL = tip.URL
OUT = Path("/app/test_reports/shots/iter43"); OUT.mkdir(parents=True, exist_ok=True)
NEW = ["bd-ruby-disco", "bd-birthday-collage", "bd-martini-toast", "bd-gold-foil"]
EXPECT = {"bd-balloon-bunch", *NEW}
GONE = ["bd-candle-glow", "bd-party-hat-collage", "bd-cake-top", "bd-instant-photo"]
RES = {}
db = pymongo.MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:400]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:400]}", flush=True)


import iter42_sheet_contrast as i42  # noqa: E402
i42.step = step


async def host(pg, look, tag, full):
    await pg.goto(f"{URL}/make/birthday", wait_until="networkidle"); await pg.wait_for_timeout(2000)
    tiles = await pg.evaluate("() => [...document.querySelectorAll('[data-testid^=look-tile-]')].map(e => e.dataset.testid.replace('look-tile-', ''))")
    step(f"{tag}_grid_five_looks", set(tiles) == EXPECT and not set(tiles) & set(GONE), tiles)
    if full:
        await whole_page(pg, f"{tag}_pick_look")
    await pg.click(f"[data-testid=look-tile-{look}]")
    name = pg.locator("[data-testid=field-party-name]"); await name.wait_for(timeout=20000)
    await name.fill("Riya's 25th")
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid=field-one-line]").wait_for(timeout=15000)
    await pg.fill("[data-testid=field-one-line]", "cake at eight, dancing after")
    await pg.click("[data-testid=when-quick-next-saturday]")
    if await pg.locator("[data-testid=when-quick-time-20]").count():
        await pg.click("[data-testid=when-quick-time-20]")
    await pg.fill("[data-testid=field-where]", "TEST 12 Lake Road, Pune"); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(1000)
    await pg.fill("[data-testid=field-where-area]", "Koregaon Park")
    await pg.click("[data-testid='field-gifts-no gifts please']")
    if full:
        await whole_page(pg, f"{tag}_details")
        await pg.screenshot(path=str(OUT / f"{tag}_details.jpg"), quality=60, type="jpeg", full_page=True)
    await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
    await pg.click("[data-testid=create-invite-button]")
    await pg.wait_for_url("**/parties/*/out", timeout=40000)
    inv = pg.url.split("/parties/")[1].split("/")[0]
    step(f"{tag}_invite_created", True, inv)
    return inv


async def guest(b, inv, w, h, tag, full):
    ctx = await b.new_context(viewport={"width": w, "height": h}); pg = await ctx.new_page()
    await pg.goto(f"{URL}/i/{inv}", wait_until="networkidle")
    cake = pg.locator("[data-testid=guest-cake]"); await cake.wait_for(timeout=25000); await pg.wait_for_timeout(2000)
    box = await cake.bounding_box(); await pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.6)
    await pg.locator("[data-testid=guest-invite]").wait_for(timeout=15000); await pg.wait_for_timeout(3000)
    hero = await pg.inner_text("[data-testid=guest-invite]")
    step(f"{tag}_guest_heading", "Riya's 25th" in hero.replace("’", "'") or "RIYA'S 25TH" in hero.upper().replace("’", "'"), hero[:100].replace("\n", " | "))
    await pg.screenshot(path=str(OUT / f"{tag}_guest_invite.jpg"), quality=80, type="jpeg")
    sizes = await pg.evaluate("() => [...document.querySelectorAll('[data-testid=guest-invite] .inv-text, [data-testid=guest-invite] [class*=inv-line], [data-testid=guest-invite] span, [data-testid=guest-invite] p, [data-testid=guest-invite] div')].filter(e => e.childElementCount === 0 && e.textContent.trim()).map(e => [e.textContent.trim().slice(0, 30), parseFloat(getComputedStyle(e).fontSize)])")
    step(f"{tag}_smallest_text", True, sorted(sizes, key=lambda x: x[1])[:4])
    if full:
        await whole_page(pg, f"{tag}_guest")
        await pg.locator("[data-testid=rsvp-name]").scroll_into_view_if_needed()
        await pg.fill("[data-testid=rsvp-name]", "TEST_Meera")
        await pg.click("[data-testid=rsvp-answer-in]")
        await check_buttons(pg, step, f"{tag}_rsvp_filled")
        await pg.click("[data-testid=rsvp-submit]")
        await pg.locator("[data-testid=rsvp-confirmation]").wait_for(timeout=20000); await pg.wait_for_timeout(1500)
        step(f"{tag}_rsvp_confirmed", True)
        await check_buttons(pg, step, f"{tag}_confirmed")
        await check_inside(pg, step, f"{tag}_confirmed")
        await pg.screenshot(path=str(OUT / f"{tag}_guest_full.jpg"), quality=60, type="jpeg", full_page=True)
    await ctx.close()


async def main():
    before = {d["id"]: bool(d.get("approved")) for d in db.templates.find({"id": {"$in": NEW}}, {"id": 1, "approved": 1})}
    db.templates.update_many({"id": {"$in": NEW}}, {"$set": {"approved": True}})
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=tip.browser_path())
            runs = [(w, h, "bd-ruby-disco", True) for w, h in ((390, 844), (1280, 800), (1440, 800))] + [(390, 844, k, False) for k in NEW[1:]]
            for w, h, look, full in runs:
                tag = f"{w}x{h}_{look}"
                ctx = await b.new_context(viewport={"width": w, "height": h}); pg = await ctx.new_page()
                try:
                    await tip.sign_in(pg)
                    inv = await host(pg, look, tag, full)
                    await guest(b, inv, w, h, tag, full)
                except Exception as e:
                    step(f"{tag}_exception", False, repr(e)[:300])
                await ctx.close()
            await b.close()
    finally:
        for tid, was in before.items():
            db.templates.update_one({"id": tid}, {"$set": {"approved": was}})
    (OUT / "result.json").write_text(json.dumps(RES, indent=1))
    fails = [k for k, v in RES.items() if not v["pass"]]
    print("SUMMARY", f"{len(RES) - len(fails)}/{len(RES)} pass; fails={fails}")


asyncio.run(main())
