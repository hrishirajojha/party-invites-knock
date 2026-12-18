"""Iteration 30: first screen (both weddings 'start here'), approved look lists, FIX1 (side required, API),
FIX4 (Brunch plate tile contrast in the outdoor grid at 1280), US seal initials for 'Mary Ann & James'.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter30_checks.py
Read-only except one TEST_ US invite + one TEST_ Indian invite created through the API (not published)."""
import asyncio
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path  # noqa: E402
sys.argv[1:] = ["x-checks", "1280"]
import test_indian_wedding_contrast as iw  # noqa: E402

OUT = Path("/app/test_reports/shots/iter30/checks")
OUT.mkdir(parents=True, exist_ok=True)
RES = {}
IW = {"Maroon durbar", "Palace scroll", "Lotus garden", "Folk sunburst", "Theatre stage"}
US = {"Oxblood seal", "Stained glass", "Golden sun", "Rococo romance", "Coastal navy", "Night sky", "Lace and lilies"}


def p(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": info}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {info}", flush=True)


async def tile_contrast(pg, sel, name):
    """Measure each .inv-text line in a look tile against the pixels behind it (text hidden)."""
    tile = pg.locator(sel).first
    await tile.scroll_into_view_if_needed()
    await pg.wait_for_timeout(1500)
    info = await tile.evaluate(iw.LINES_JS)
    await tile.screenshot(path=str(OUT / f"{name}_text.png"))
    await pg.add_style_tag(content=".inv-text{color:transparent!important;text-shadow:none!important} #kk-hide{}")
    await pg.wait_for_timeout(300)
    await tile.screenshot(path=str(OUT / f"{name}_bare.png"))
    await pg.evaluate("document.querySelectorAll('style').forEach(s => s.textContent.includes('#kk-hide') && s.remove())")
    bare = np.asarray(Image.open(OUT / f"{name}_bare.png").convert("RGB"))
    out = []
    for ln in info["lines"]:
        x, y, w, h = [int(round(v)) for v in ln["r"]]
        crop = bare[max(0, y):max(0, y) + max(1, h), max(0, x):max(0, x) + max(1, w)]
        c = iw.ratio(iw.lum(crop.reshape(-1, 3)), iw.lum(np.array(iw.parse_rgb(ln["color"]))))
        need = iw.NEED.get(ln["kind"], 4.5)
        out.append({"kind": ln["kind"], "text": ln["text"][:30], "p5": round(float(np.percentile(c, 5)), 2), "min": round(float(c.min()), 2),
                    "need": need, "pass": bool(np.percentile(c, 5) >= need)})
    return out


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=browser_path())
        for w in (390, 1280):
            pg = await (await b.new_context(viewport={"width": w, "height": 900})).new_page()
            await pg.goto(f"{URL}/", wait_until="networkidle")
            iwt = (await pg.inner_text("[data-testid=occasion-status-indian_wedding]")).strip()
            ust = (await pg.inner_text("[data-testid=occasion-status-us_wedding]")).strip()
            p(f"home_{w}_both_weddings_start_here", iwt.lower() == "start here" and ust.lower() == "start here", f"indian='{iwt}' us='{ust}'")
            await pg.screenshot(path=str(OUT / f"home_{w}.jpg"), quality=40, type="jpeg")
            for occ, want in (("indian_wedding", IW), ("us_wedding", US)):
                await pg.goto(f"{URL}/make/{occ}", wait_until="networkidle")
                await pg.locator("[data-testid^=look-tile-]").first.wait_for(timeout=20000)
                await pg.wait_for_timeout(800)
                tiles = await pg.locator("[data-testid^=look-tile-]").evaluate_all(
                    "els => els.map(e => [e.dataset.testid.replace('look-tile-',''), (e.getAttribute('aria-label')||e.innerText||'').trim()])")
                names = " | ".join(t[1].replace("\n", " ") for t in tiles)
                p(f"grid_{w}_{occ}_{len(want)}_looks", len(tiles) == len(want) and all(n.lower() in names.lower() for n in want), f"{[t[0] for t in tiles]}")
            if w == 1280:
                await pg.goto(f"{URL}/make/outdoor_party", wait_until="networkidle")
                await pg.locator("[data-testid=look-tile-op-brunch-plate]").wait_for(timeout=20000)
                await pg.wait_for_timeout(2500)
                res = await tile_contrast(pg, "[data-testid=look-tile-op-brunch-plate]", "brunch_tile_1280")
                RES["brunch_tile_contrast"] = res
                for r in res:
                    print("   ", r)
                p("fix4_brunch_tile_contrast_1280", res and all(r["pass"] for r in res), json.dumps(res)[:400])
                await pg.screenshot(path=str(OUT / "outdoor_grid_1280.jpg"), quality=40, type="jpeg")
            await pg.context.close()

        await b.close()
    Path(OUT / "result.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False))

asyncio.run(main())
