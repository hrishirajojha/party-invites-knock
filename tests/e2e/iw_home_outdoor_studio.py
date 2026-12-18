"""Iteration 28: first-screen Indian wedding rule, outdoor grid (5 looks) and studio removals. Read-only (studio login only)."""
import asyncio
import json
import os
import sys
import urllib.request
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path  # noqa: E402

OUT = Path("/app/test_reports/shots/iter28")
OUT.mkdir(parents=True, exist_ok=True)
WANT_OP = {"Poolside ticket", "Garden table", "Vineyard lunch", "Brunch plate", "Red marker note"}
GONE = ["op-airmail-postcard", "op-retro-sunburst", "iw-sealed-envelope", "iw-card-deck"]


def p(k, ok, info=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {info}", flush=True)


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=browser_path())
        for w in (390, 1280):
            pg = await (await b.new_context(viewport={"width": w, "height": 900})).new_page()
            await pg.goto(f"{URL}/", wait_until="networkidle")
            iw = (await pg.inner_text("[data-testid=occasion-status-indian_wedding]")).strip()
            us = (await pg.inner_text("[data-testid=occasion-status-us_wedding]")).strip()
            p(f"home_{w}_indian_coming_soon", iw.lower() == "coming soon", iw)
            p(f"home_{w}_us_start_here", us.lower() == "start here", us)
            await pg.screenshot(path=str(OUT / f"home_{w}.jpg"), quality=40, type="jpeg")
            await pg.goto(f"{URL}/make/outdoor_party", wait_until="networkidle")
            await pg.locator("[data-testid^=look-tile-]").first.wait_for(timeout=20000)
            await pg.wait_for_timeout(1000)
            tiles = await pg.locator("[data-testid^=look-tile-]").evaluate_all(
                "els => els.map(e => [e.dataset.testid.replace('look-tile-',''), (e.getAttribute('aria-label')||e.innerText||'').trim()])")
            ids = [t[0] for t in tiles]
            names = " | ".join(t[1].replace("\n", " ") for t in tiles)
            ok = len(tiles) == 5 and all(n.lower() in names.lower() for n in WANT_OP) and not any(g in ids for g in GONE)
            p(f"outdoor_grid_{w}_five_looks", ok, f"{ids} :: {names[:300]}")
            await pg.screenshot(path=str(OUT / f"outdoor_grid_{w}.jpg"), quality=40, type="jpeg")
            await pg.context.close()
        # first-screen rule via API: number of approved indian looks
        with urllib.request.urlopen(urllib.request.Request(f"{URL}/api/templates?occasion=indian_wedding", headers={"User-Agent": "kk-e2e"}), timeout=30) as r:
            data = json.load(r)
        items = data if isinstance(data, list) else data.get("templates", data.get("items", []))
        print("   indian templates (public):", [t.get("id") for t in items][:20])
        # studio list
        pg = await (await b.new_context(viewport={"width": 1280, "height": 900})).new_page()
        await pg.goto(f"{URL}/studio", wait_until="networkidle")
        await pg.fill("[data-testid=studio-passcode-input]", os.environ["STUDIO_PASSCODE"])
        await pg.click("[data-testid=studio-passcode-submit]")
        await pg.locator("[data-testid^=studio-card-]").first.wait_for(timeout=30000)
        await pg.wait_for_timeout(2000)
        cards = await pg.locator("[data-testid^=studio-card-]").evaluate_all("els => els.map(e => e.dataset.testid.replace('studio-card-',''))")
        present = [g for g in GONE if g in cards]
        p("studio_removed_looks_absent", not present, f"{len(cards)} cards; present={present}")
        iw = [c for c in cards if c.startswith("iw-")]
        appr = {}
        for c in iw:
            loc = pg.locator(f"[data-testid=studio-approved-{c}]")
            if await loc.count():
                appr[c] = await loc.evaluate("e => e.checked ?? e.getAttribute('aria-checked') ?? e.getAttribute('aria-pressed') ?? e.innerText")
        print("   studio iw cards approved:", appr)
        print("   op cards:", [c for c in cards if c.startswith("op-")])
        await b.close()

asyncio.run(main())
