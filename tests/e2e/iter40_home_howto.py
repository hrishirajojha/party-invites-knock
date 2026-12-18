"""First screen header + "how to use" sheet at 390 and 1280.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter40_home_howto.py
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip

URL = tip.URL
OUT = Path("/app/test_reports/shots/iter40"); OUT.mkdir(parents=True, exist_ok=True)
RES = {}


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:300]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:300]}", flush=True)


async def run(b, W, signed):
    tag = f"{W}_{'in' if signed else 'out'}"
    ctx = await b.new_context(viewport={"width": W, "height": 844 if W == 390 else 800})
    pg = await ctx.new_page()
    if signed:
        await tip.sign_in(pg)
    await pg.goto(URL, wait_until="networkidle")
    await pg.locator("[data-testid=how-to-use-link]").wait_for(timeout=15000)
    await pg.wait_for_timeout(1200)
    info = await pg.evaluate("""() => {
      const f = (s) => { const e = document.querySelector(s); if (!e) return null; const c = getComputedStyle(e);
        return { text: e.textContent.trim(), font: c.fontFamily.split(',')[0], size: c.fontSize, underline: c.textDecorationLine, x: Math.round(e.getBoundingClientRect().x) }; };
      return { mark: f('[data-testid=wordmark-link]'), how: f('[data-testid=how-to-use-link]'), mine: f('[data-testid=host-my-parties]') || f('.host-menu-link[href="/parties"]'),
        h1: f('[data-testid=home-heading]'), lede: f('[data-testid=home-lede]'), cards: document.querySelectorAll('.oc-grid .oc-card').length,
        overflow: document.documentElement.scrollWidth > window.innerWidth };
    }""")
    step(f"{tag}_header", info["mark"]["size"] == "20px" and "Instrument Serif" in info["mark"]["font"] and info["how"]["size"] == "14px"
         and "DM Mono" in info["how"]["font"] and "underline" in info["how"]["underline"] and not info["overflow"], info)
    step(f"{tag}_my_invites", bool(info["mine"]) == signed and (not signed or info["mine"]["x"] > info["how"]["x"]), info["mine"])
    step(f"{tag}_heading", info["h1"]["text"] == "Make your own invitations and RSVPs" and "Instrument Serif" in info["h1"]["font"]
         and info["lede"]["text"] == "Pick an occasion, make it yours, and share one link. Guests reply right on the invite." and "DM Mono" in info["lede"]["font"] and info["cards"] >= 6, info)
    await pg.screenshot(path=str(OUT / f"{tag}_first_screen.jpg"), quality=75, type="jpeg")
    if signed:
        await ctx.close(); return
    await pg.click("[data-testid=how-to-use-link]")
    sheet = pg.locator("[data-testid=how-to-use-sheet]")
    await sheet.wait_for(timeout=5000)
    await pg.wait_for_timeout(700)
    g = await pg.evaluate("""() => { const s = document.querySelector('[data-testid=how-to-use-sheet]').getBoundingClientRect();
      const imgs = [...document.querySelectorAll('.howto-pic')].map(i => i.complete && i.naturalWidth > 0);
      return { top: Math.round(s.top), bottom: Math.round(s.bottom), left: Math.round(s.left), right: Math.round(s.right), vh: innerHeight, vw: innerWidth,
        steps: [...document.querySelectorAll('.howto-step')].map(x => x.innerText.replace(/\\n/g, ' ')), imgs }; }""")
    phone = W == 390
    placed = (g["bottom"] == g["vh"] and g["left"] == 0) if phone else (abs((g["left"] + g["right"]) / 2 - g["vw"] / 2) < 3 and g["top"] > 0 and g["bottom"] < g["vh"])
    step(f"{tag}_sheet_placed", placed, g)
    step(f"{tag}_four_steps_pictures", len(g["steps"]) == 4 and all(g["imgs"]) and g["steps"][0].startswith("1") and "Apple Music" in g["steps"][2], g["steps"])
    await pg.screenshot(path=str(OUT / f"{tag}_how_to_use.jpg"), quality=75, type="jpeg")
    await sheet.evaluate("(e) => e.scrollTo(0, e.scrollHeight)")
    await pg.wait_for_timeout(300)
    await pg.screenshot(path=str(OUT / f"{tag}_how_to_use_bottom.jpg"), quality=75, type="jpeg")
    await pg.click("[data-testid=how-to-use-close]")
    await pg.wait_for_timeout(500)
    step(f"{tag}_close_button", await sheet.count() == 0)
    await pg.click("[data-testid=how-to-use-link]")
    await sheet.wait_for(timeout=5000)
    await pg.click("[data-testid=how-to-use-start]")
    await pg.wait_for_timeout(1500)
    top, atmax = await pg.evaluate("[Math.round(document.querySelector('.oc-grid').getBoundingClientRect().top), Math.abs(scrollY + innerHeight - document.documentElement.scrollHeight) < 3]")
    step(f"{tag}_start_making_scrolls", await sheet.count() == 0 and (abs(top) < 40 or (atmax and top < 200)), f"grid top {top} page at bottom {atmax}")
    await ctx.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        for W in (390, 1280):
            for signed in (False, True):
                try:
                    await run(b, W, signed)
                except Exception as e:
                    step(f"{W}_{signed}_exception", False, repr(e)[:240])
        await b.close()
    (OUT / "result.json").write_text(json.dumps(RES, indent=1))
    fails = [k for k, v in RES.items() if not v["pass"]]
    print("SUMMARY", f"{len(RES) - len(fails)}/{len(RES)} pass; fails={fails}")


asyncio.run(main())
