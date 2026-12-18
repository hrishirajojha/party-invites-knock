""""how to use" sheet + app-wide button contrast and panels inside the screen, at 390x844, 1280x800 and 1440x800.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter42_sheet_contrast.py <guest-invite-id>
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip
from contrast_checks import BUTTONS_JS, check_buttons, check_inside

URL = tip.URL
INV = sys.argv[1] if __name__ == "__main__" else None
OUT = Path("/app/test_reports/shots/iter42"); OUT.mkdir(parents=True, exist_ok=True)
SIZES = [(390, 844), (1280, 800), (1440, 800)]
RES = {}


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:400]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:400]}", flush=True)


async def whole_page(pg, tag):
    """button contrast over the whole page, one screen at a time"""
    h = await pg.evaluate("document.documentElement.scrollHeight")
    vh = await pg.evaluate("innerHeight")
    seen, bad = {}, []
    for y in range(0, h, vh):
        await pg.evaluate(f"window.scrollTo(0, {y})")
        await pg.mouse.move(1, 1)
        await pg.wait_for_timeout(450)
        for x in await pg.evaluate(BUTTONS_JS):
            key = (x["testid"], x["text"])
            if key not in seen:
                seen[key] = x
                if x["ratio"] < 4.5:
                    bad.append(x)
    step(f"{tag}_button_contrast", seen and not bad, f"{len(seen)} buttons; low: {bad[:6]}")
    await pg.evaluate("window.scrollTo(0, 0)")


async def sheet(pg, tag, w, h):
    await pg.goto(URL, wait_until="networkidle")
    await pg.locator("[data-testid=how-to-use-link]").wait_for(timeout=15000)
    await whole_page(pg, f"{tag}_home")
    await pg.click("[data-testid=how-to-use-link]")
    await pg.locator("[data-testid=how-to-use-sheet]").wait_for(timeout=5000)
    await pg.wait_for_timeout(700)
    g = await pg.evaluate("""() => { const q = (s) => document.querySelector(s)?.getBoundingClientRect();
      const s = q('[data-testid=how-to-use-sheet]'), hd = q('.howto-heading'), c = q('[data-testid=how-to-use-close]'), b = q('[data-testid=how-to-use-start]'), st = document.querySelector('[data-testid=how-to-use-steps]');
      const sb = getComputedStyle(document.querySelector('[data-testid=how-to-use-start]'));
      return { sheet: [s.top, s.bottom, s.left, s.right].map(Math.round), vh: innerHeight, vw: innerWidth, head: [Math.round(hd.top), Math.round(hd.bottom)], close: [Math.round(c.top), Math.round(c.bottom)],
        start: [Math.round(b.top), Math.round(b.bottom), Math.round(b.width)], startBg: sb.backgroundColor, startColor: sb.color, startFont: sb.fontFamily.split(',')[0] + ' ' + sb.fontSize + ' ' + sb.fontWeight,
        stepsScroll: st.scrollHeight > st.clientHeight, svgs: document.querySelectorAll('.howto-step svg').length, imgs: document.querySelectorAll('.howto-step img').length,
        svgSize: [...document.querySelectorAll('.howto-step svg')].map(x => Math.round(x.getBoundingClientRect().width)) }; }""")
    phone = w < 768
    gap_ok = g["sheet"][0] >= 23 and (g["sheet"][1] == g["vh"] if phone else g["vh"] - g["sheet"][1] >= 23)
    step(f"{tag}_sheet_fits", gap_ok and g["head"][0] >= g["sheet"][0] and g["close"][0] >= g["sheet"][0] and g["start"][1] <= g["sheet"][1], g)
    step(f"{tag}_start_button", g["startBg"] == "rgb(31, 26, 23)" and "DM Mono" in g["startFont"] and "14px 500" in g["startFont"]
         and (g["start"][2] >= g["vw"] - 60 if phone else 230 <= g["start"][2] <= 250), g)
    step(f"{tag}_four_drawings", g["svgs"] == 4 and g["imgs"] == 0 and all(90 <= x <= 100 for x in g["svgSize"]), g["svgSize"])
    await check_inside(pg, step, f"{tag}_sheet")
    await check_buttons(pg, step, f"{tag}_sheet")
    await pg.screenshot(path=str(OUT / f"{w}x{h}_how_to_use.jpg"), quality=80, type="jpeg")
    # scrolling the steps keeps the heading and the button in place
    await pg.evaluate("document.querySelector('[data-testid=how-to-use-steps]').scrollTo(0, 9999)")
    await pg.wait_for_timeout(300)
    g2 = await pg.evaluate("() => [document.querySelector('.howto-heading').getBoundingClientRect().top, document.querySelector('[data-testid=how-to-use-start]').getBoundingClientRect().top].map(Math.round)")
    step(f"{tag}_fixed_head_and_foot", g2 == [g["head"][0], g["start"][0]], f"{g2} vs {[g['head'][0], g['start'][0]]}")
    await pg.screenshot(path=str(OUT / f"{w}x{h}_how_to_use_scrolled.jpg"), quality=80, type="jpeg")
    await pg.hover("[data-testid=how-to-use-start]")
    await pg.wait_for_timeout(250)
    await check_buttons(pg, step, f"{tag}_sheet_hover", hover=True)
    await pg.click("[data-testid=how-to-use-start]")
    await pg.wait_for_timeout(1500)
    step(f"{tag}_start_closes", await pg.locator("[data-testid=how-to-use-sheet]").count() == 0)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        for w, h in SIZES:
            tag = f"{w}x{h}"
            ctx = await b.new_context(viewport={"width": w, "height": h})
            pg = await ctx.new_page()
            try:
                await sheet(pg, tag, w, h)
                await pg.goto(f"{URL}/make/birthday", wait_until="networkidle"); await pg.wait_for_timeout(1500)
                await whole_page(pg, f"{tag}_pick_look")
                await tip.sign_in(pg)
                await pg.goto(f"{URL}/make/house_party/hp-megaphone-collage", wait_until="networkidle")
                await pg.locator("[data-testid=field-party-name]").first.fill("Rooftop Party")
                await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
                await whole_page(pg, f"{tag}_editor_style")
                await pg.click("[data-testid=style-next-button]")
                await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
                await whole_page(pg, f"{tag}_editor_details")
                await pg.goto(f"{URL}/parties", wait_until="networkidle"); await pg.wait_for_timeout(2000)
                await whole_page(pg, f"{tag}_my_invites")
                g = await b.new_context(viewport={"width": w, "height": h})
                gp = await g.new_page()
                await gp.goto(f"{URL}/i/{INV}", wait_until="networkidle")
                tap = gp.locator("[data-testid=guest-opening-tap]")
                await tap.wait_for(timeout=25000); await tap.click(timeout=10000)
                await gp.locator("[data-testid=guest-invite]").wait_for(timeout=25000); await gp.wait_for_timeout(2500)
                await whole_page(gp, f"{tag}_guest")
                await g.close()
            except Exception as e:
                step(f"{tag}_exception", False, repr(e)[:300])
            await ctx.close()
        await b.close()
    (OUT / "result.json").write_text(json.dumps(RES, indent=1))
    fails = [k for k, v in RES.items() if not v["pass"]]
    print("SUMMARY", f"{len(RES) - len(fails)}/{len(RES)} pass; fails={fails}")


if __name__ == "__main__":
    asyncio.run(main())
