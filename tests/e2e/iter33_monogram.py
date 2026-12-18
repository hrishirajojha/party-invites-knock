"""Monogram above the couple's names, the optional families line (Indian wedding) and Hindi names, through the browser.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter33_monogram.py <indian|us> <width> <hi|en> <host-email> [hi-families]
"""
import asyncio, json, re, sys, urllib.request
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip

KIND, W, LANG, HOST = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
HI_FAM = "hi-families" in sys.argv
H = 844 if W == 390 else 800
OCC = "indian_wedding" if KIND == "indian" else "us_wedding"
LOOK = "iw-palace-scroll" if KIND == "indian" else "us-golden-sun"
NA, NB = {("indian", "hi"): ("आशा", "रवि"), ("indian", "en"): ("Asha", "Ravi"), ("us", "en"): ("Emma", "James"), ("us", "hi"): ("आशा", "रवि")}[(KIND, LANG)]
MONO = {"आशा": "आ", "रवि": "र", "Asha": "A", "Ravi": "R", "Emma": "E", "James": "J"}
WANT_MONO = f"{MONO[NA]} · {MONO[NB]}"
FA, FB = ("शर्मा परिवार", "वर्मा परिवार") if HI_FAM else ("the Sharma family", "the Verma family")
WANT_BLESS = f"with the blessings of {FA} & {FB}"
TAG = f"{KIND}_{W}_{LANG}{'_hifam' if HI_FAM else ''}"
OUT = Path(f"/app/test_reports/shots/iter33/{TAG}"); OUT.mkdir(parents=True, exist_ok=True)
URL = tip.URL
tip.HOST_EMAIL = HOST
R = {"steps": {}}


def step(k, ok, info=""):
    R["steps"][k] = {"pass": bool(ok), "info": str(info)[:300]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:300]}", flush=True)


async def texts(pg, scope, kind):
    return await pg.locator(f"{scope} .inv-{kind}").all_inner_texts()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        ctx = await b.new_context(viewport={"width": W, "height": H})
        pg = await ctx.new_page()
        pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:160]))
        try:
            await tip.sign_in(pg)
            await pg.goto(f"{URL}/make/{OCC}/{LOOK}", wait_until="networkidle")
            await pg.locator("[data-testid=field-name-a]").wait_for(timeout=20000)
            await pg.fill("[data-testid=field-name-a]", NA)
            await pg.fill("[data-testid=field-name-b]", NB)
            await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
            await pg.wait_for_timeout(1500)
            prev = "[data-testid=editor-preview]"
            mono = await texts(pg, prev, "mono")
            step("style_preview_monogram", mono == [WANT_MONO], mono)
            title = " ".join(await texts(pg, prev, "title"))
            step("style_preview_heading", title.replace("  ", " ") == f"{NA} & {NB}", title)
            fam = await pg.evaluate("() => getComputedStyle(document.querySelector('[data-testid=editor-preview] .inv-title')).fontFamily")
            if LANG == "hi":
                step("hindi_font_in_stack", any(f in fam for f in ("Devanagari", "Hind", "Yatra", "Martel", "Tiro", "Rozha", "Kalam", "Mukta", "Laila", "Eczar", "Amita")), fam)
            await pg.locator("[data-testid=wedding-name-boxes]").first.screenshot(path=str(OUT / "name_boxes.jpg"), quality=60, type="jpeg")
            await pg.click("[data-testid=style-next-button]")
            await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
            await pg.fill("[data-testid=field-one-line]", "together with their families")
            if KIND == "indian":
                step("families_field_shown", await pg.locator("[data-testid=families-field]").count() == 1)
                await pg.fill("[data-testid=field-bride-family]", FA)
                await pg.fill("[data-testid=field-groom-family]", FB)
                await pg.click("[data-testid=field-event-switch-wedding]")
                sec = pg.locator("[data-testid=field-event-wedding]")
                await sec.locator("[data-testid=when-quick-next-saturday]").click()
                if await sec.locator("[data-testid=when-quick-time-19]").count():
                    await sec.locator("[data-testid=when-quick-time-19]").click()
                await pg.wait_for_timeout(400)
                await sec.locator("[data-testid=field-where]").fill(f"TEST_Palace Lawn i33{W}, 9 Fort Road")
                await pg.keyboard.press("Tab")
                await pg.wait_for_timeout(1200)
                if await sec.locator("[data-testid=field-where-area]").count():
                    await sec.locator("[data-testid=field-where-area]").fill("TEST Amer, Jaipur")
            else:
                step("no_families_field_on_us", await pg.locator("[data-testid=families-field]").count() == 0)
                await pg.click("[data-testid=when-quick-next-saturday]")
                if await pg.locator("[data-testid=when-quick-time-17]").count():
                    await pg.click("[data-testid=when-quick-time-17]")
                await pg.wait_for_timeout(400)
                await pg.fill("[data-testid=field-where]", f"TEST_Rosewood Hall i33{W}, 12 Elm St")
                await pg.keyboard.press("Tab")
                await pg.wait_for_timeout(1200)
                if await pg.locator("[data-testid=field-where-area]").count():
                    await pg.fill("[data-testid=field-where-area]", "TEST Napa, CA")
            await pg.wait_for_timeout(2500)
            bless = " ".join(await texts(pg, prev, "blessing"))
            if KIND == "indian":
                step("details_preview_blessing", bless.replace("  ", " ") == WANT_BLESS, bless)
            else:
                step("no_blessing_on_us", not bless, bless)
            step("details_preview_monogram", await texts(pg, prev, "mono") == [WANT_MONO], await texts(pg, prev, "mono"))
            await pg.locator(prev).screenshot(path=str(OUT / "maker_preview.jpg"), quality=60, type="jpeg")
            await pg.click("[data-testid=create-invite-button]")
            await pg.wait_for_url("**/parties/*/out", timeout=40000)
            inv = pg.url.split("/parties/")[1].split("/")[0]
            step("invite_made", True, inv)
            await pg.goto(f"{URL}/parties/{inv}", wait_until="networkidle")
            await pg.locator("h1.headline").wait_for(timeout=20000)
            h1 = await pg.inner_text("h1.headline")
            step("host_heading", h1.startswith(f"{NA} & {NB}"), h1)
            g = await ctx.browser.new_context(viewport={"width": W, "height": H})
            gp = await g.new_page()
            await gp.goto(f"{URL}/i/{inv}", wait_until="networkidle")
            tap = gp.locator("[data-testid=guest-opening-tap]")
            await tap.wait_for(timeout=25000)
            await tap.click(timeout=10000)
            await gp.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
            await gp.wait_for_timeout(3000)
            hero = "[data-testid=guest-hero]"
            gm, gt, gb = await texts(gp, hero, "mono"), " ".join(await texts(gp, hero, "title")), " ".join(await texts(gp, hero, "blessing"))
            step("guest_monogram", gm == [WANT_MONO], gm)
            step("guest_heading", gt.replace("  ", " ") == f"{NA} & {NB}", gt)
            step("guest_blessing", (gb.replace("  ", " ") == WANT_BLESS) if KIND == "indian" else not gb, gb)
            await gp.locator(f"{hero} .art-frame").first.screenshot(path=str(OUT / "guest_invite.jpg"), quality=70, type="jpeg")
            await g.close()
            with urllib.request.urlopen(urllib.request.Request(f"{URL}/api/invites/{inv}/image.jpg?qr=0", headers={"User-Agent": "kk-e2e"}), timeout=120) as r:
                data = r.read()
            (OUT / "download.jpg").write_bytes(data)
            step("download_image", len(data) > 20000, f"{len(data)}B")
        except Exception as e:
            step("exception", False, repr(e)[:300])
            await pg.screenshot(path=str(OUT / "exception.jpg"), quality=40, type="jpeg")
        finally:
            (OUT / "result.json").write_text(json.dumps(R, indent=1, ensure_ascii=False))
            fails = [k for k, v in R["steps"].items() if not v["pass"]]
            print("SUMMARY", TAG, f"{len(R['steps']) - len(fails)}/{len(R['steps'])} pass; fails={fails}")
            await ctx.close(); await b.close()


asyncio.run(main())
