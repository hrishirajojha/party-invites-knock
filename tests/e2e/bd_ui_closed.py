"""UI checks while Birthday is closed: home grid/order, coming soon, redirect, PickLook pills, studio sections + try the cake."""
import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, "/app/tests/e2e")
from bd_helpers import CAKE, URL, _env  # noqa: E402
from test_inspiration_path import browser_path  # noqa: E402

OUT = Path("/app/tests/e2e/artifacts/bd"); OUT.mkdir(parents=True, exist_ok=True)
R = {}


def step(k, ok, info=""):
    R[k] = {"ok": bool(ok), "info": info}; print(("PASS " if ok else "FAIL ") + k, info)


ORDER = ["birthday", "seasonal_party", "house_party", "outdoor_party", "indian_wedding", "us_wedding"]


async def home(b, w, h):
    ctx = await b.new_context(viewport={"width": w, "height": h}); pg = await ctx.new_page()
    await pg.goto(URL + "/", wait_until="networkidle"); await pg.wait_for_timeout(1500)
    cards = await pg.evaluate("""() => [...document.querySelectorAll('[data-testid^=occasion-card-]')].map(e => {
        const r = e.getBoundingClientRect(); return {id: e.dataset.testid.replace('occasion-card-',''), tag: e.tagName, x: Math.round(r.left), y: Math.round(r.top), text: e.innerText}; })""")
    ids = [c["id"] for c in cards]
    rows = sorted({c["y"] for c in cards})
    step(f"home_{w}_order", ids == ORDER, str(ids))
    step(f"home_{w}_2col_3rows", len(rows) == 3 and all(cards[i]["y"] == cards[i + 1]["y"] and cards[i]["x"] < cards[i + 1]["x"] for i in (0, 2, 4)),
         str([(c["x"], c["y"]) for c in cards]))
    bd = cards[0] if cards else {}
    step(f"home_{w}_birthday_line", "blow out the candles to open" in bd.get("text", ""), bd.get("text", "").replace("\n", " | "))
    R.setdefault("live_birthday", {})[w] = bd.get("tag")
    await pg.screenshot(path=str(OUT / f"home_{w}.jpg"), quality=40, type="jpeg")
    await ctx.close()
    return bd


async def main(phase):
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        for w, h in ((390, 844), (1280, 800)):
            bd = await home(b, w, h)
            if phase == "closed":
                step(f"home_{w}_birthday_soon", bd.get("tag") == "DIV" and "coming soon" in bd.get("text", ""), bd.get("tag"))
            else:
                step(f"home_{w}_birthday_live", bd.get("tag") == "A" and "start here" in bd.get("text", ""), bd.get("tag"))
        ctx = await b.new_context(viewport={"width": 1280, "height": 800}); pg = await ctx.new_page()
        if phase == "closed":
            await pg.goto(URL + "/make/birthday", wait_until="networkidle"); await pg.wait_for_timeout(2000)
            step("make_birthday_redirects_home", pg.url.rstrip("/") == URL, pg.url)
        for occ in ("house_party", "outdoor_party"):
            await pg.goto(URL + f"/make/{occ}", wait_until="networkidle"); await pg.wait_for_timeout(2500)
            txt = (await pg.inner_text("body")).lower()
            tiles = await pg.evaluate("() => [...document.querySelectorAll('[data-testid^=look-tile-]')].map(e => e.dataset.testid)")
            pills = await pg.evaluate("() => [...document.querySelectorAll('.pill, .pill-tab')].map(e => e.innerText.trim().toLowerCase())")
            step(f"picklook_{occ}_no_theme_pills", not [x for x in pills if x in ("any party", "birthday")] and "any party" not in txt, str(pills))
            step(f"picklook_{occ}_no_bd_tiles", tiles and not [t for t in tiles if "bd-" in t], f"{len(tiles)} tiles")
        await pg.screenshot(path=str(OUT / "picklook_outdoor.jpg"), quality=40, type="jpeg")
        # studio
        await pg.goto(URL + "/studio", wait_until="networkidle"); await pg.wait_for_timeout(1500)
        pw = pg.locator("input[type=password]")
        if await pw.count():
            await pw.first.fill(_env("STUDIO_PASSCODE")); await pg.keyboard.press("Enter")
        await pg.locator(f"[data-testid=studio-try-cake-{CAKE}]").wait_for(timeout=30000)
        await pg.wait_for_timeout(1500)
        body = await pg.inner_text("body")
        step("studio_has_birthday_sections", "Birthday opening" in body and "Birthday" in body)
        for i in ("bd-candle-glow", "bd-balloon-bunch", "bd-party-hat-collage", "bd-kids-pop", "bd-evening-glam", "bd-soft-pastel"):
            n = await pg.locator(f"[data-testid*='{i}']").count()
            step(f"studio_look_{i}", n > 0, f"{n} nodes")
        for t in ("studio-cake-lit-input", "studio-cake-out-input", "studio-cake-send"):
            step(f"studio_{t}", await pg.locator(f"[data-testid={t}]").count() == 1)
        dots = await pg.locator(f"[data-testid^=studio-cake-dot-{CAKE}-]").count()
        step("studio_cake_5_dots", dots == 5, str(dots))
        await pg.locator(f"[data-testid=studio-try-cake-{CAKE}]").scroll_into_view_if_needed()
        await pg.screenshot(path=str(OUT / "studio_cake.jpg"), quality=40, type="jpeg")
        await pg.click(f"[data-testid=studio-try-cake-{CAKE}]")
        cake = pg.locator("[role=dialog] [data-testid=guest-cake]")
        if not await cake.count():
            cake = pg.locator("[data-testid=guest-cake]")
        await cake.first.wait_for(timeout=15000); await pg.wait_for_timeout(1500)
        await pg.evaluate("""() => { window.__st = []; const el = document.querySelector('[data-testid=guest-cake]');
            const log = () => { const s = el.dataset.stage; if (window.__st[window.__st.length-1] !== s) window.__st.push(s); };
            log(); new MutationObserver(log).observe(el, {attributes: true}); }""")
        await cake.first.click()
        await pg.wait_for_timeout(3500)
        st = await pg.evaluate("window.__st")
        step("studio_try_cake_stages", st[:4] == ["lit", "blowing", "out", "enter"], str(st))
        await pg.screenshot(path=str(OUT / "studio_try_after.jpg"), quality=40, type="jpeg")
        await ctx.close(); await b.close()
    Path(OUT / f"ui_{phase}.json").write_text(json.dumps(R, indent=1))


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "closed"))
