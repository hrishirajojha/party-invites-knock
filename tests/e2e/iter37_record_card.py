"""Record card under the invite: no floating player, quiet hint line, play only on press, player slides out and back.

Run: python3 /app/tests/e2e/iter37_record_card.py
"""
import asyncio, glob, json
from pathlib import Path
from playwright.async_api import async_playwright

URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
EXE = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1]
RUNS = [("SONGiw", "wedding", "guest-opening-tap"), ("SONGhp", "house", "guest-doorbell")]
OUT = Path("/app/test_reports/shots/iter37"); OUT.mkdir(parents=True, exist_ok=True)
FLOATERS = """() => [...document.querySelectorAll('body *')].filter(e => { const s = getComputedStyle(e); const r = e.getBoundingClientRect();
  return (s.position === 'fixed' || s.position === 'sticky') && r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && !e.closest('[data-sonner-toaster], .g-hero, .cover-hero'); })
  .map(e => e.className.toString().slice(0, 40) + ' ' + getComputedStyle(e).position)"""


async def one(b, iid, kind, sel, w):
    r = {"invite": iid, "kind": kind, "width": w}
    ctx = await b.new_context(viewport={"width": w, "height": 844 if w == 390 else 800})
    pg = await ctx.new_page()
    tag = f"{kind}_{w}"
    try:
        await pg.goto(f"{URL}/i/{iid}", wait_until="networkidle")
        await pg.locator(f"[data-testid={sel}]").wait_for(timeout=25000)
        await pg.click(f"[data-testid={sel}]", force=True)
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
        await pg.wait_for_timeout(3500)
        await pg.screenshot(path=str(OUT / f"{tag}_after_opening.jpg"), quality=55, type="jpeg")
        r["floating_elements"] = await pg.evaluate(FLOATERS)
        r["no_autoplay"] = await pg.get_attribute("[data-testid=guest-now-playing]", "data-phase") in ("ready", "loading")
        hint = pg.locator("[data-testid=guest-song-hint]")
        r["hint_text"] = (await hint.inner_text()).strip()
        r["hint_in_flow"] = await hint.evaluate("e => getComputedStyle(e).position") == "static"
        await hint.click()
        await pg.wait_for_timeout(1200)
        card = pg.locator("[data-testid=guest-now-playing]")
        bb = await card.bounding_box()
        r["hint_scrolls_to_card"] = 0 <= bb["y"] and bb["y"] + 60 <= pg.viewport_size["height"]
        r["vinyl_label"] = await pg.inner_text(".rc-label")
        r["title"] = await pg.inner_text("[data-testid=guest-song-player]")
        r["by"] = await pg.inner_text("[data-testid=guest-song-by]") if await pg.locator("[data-testid=guest-song-by]").count() else ""
        r["video_hidden_before_play"] = (await pg.locator(".rc-video").bounding_box())["height"] < 2
        for _ in range(40):
            if await card.get_attribute("data-phase") == "ready":
                break
            await pg.wait_for_timeout(250)
        await pg.screenshot(path=str(OUT / f"{tag}_record_card_idle.jpg"), quality=55, type="jpeg")
        await pg.click("[data-testid=guest-song-pause]")
        for _ in range(28):
            if await card.get_attribute("data-phase") in ("playing", "video", "blocked"):
                break
            await pg.wait_for_timeout(250)
        r["after_press"] = await card.get_attribute("data-phase")
        r["started_at_s"] = await pg.get_attribute("iframe.yt-guest", "data-at")
        await pg.wait_for_timeout(900)
        await card.scroll_into_view_if_needed()
        fb = await pg.locator("iframe.yt-guest").bounding_box()
        vp = pg.viewport_size
        r["player_px"] = [round(fb["width"]), round(fb["height"])]
        r["player_fully_visible"] = fb["y"] >= 0 and fb["y"] + fb["height"] <= vp["height"] and fb["x"] >= 0 and fb["x"] + fb["width"] <= vp["width"]
        r["record_spinning"] = await pg.locator(".rc-disc.is-spinning").count() == 1
        await pg.screenshot(path=str(OUT / f"{tag}_record_card_playing.jpg"), quality=55, type="jpeg")
        await card.screenshot(path=str(OUT / f"{tag}_card_only_playing.jpg"), quality=70, type="jpeg")
        if iid == "SONGhp":  # 65 s to 72 s clip: it finishes and the player slides back
            for _ in range(60):
                if await card.get_attribute("data-phase") == "ended":
                    break
                await pg.wait_for_timeout(250)
            await pg.wait_for_timeout(900)
            r["after_clip_end"] = await card.get_attribute("data-phase")
        else:
            await pg.click("[data-testid=guest-song-pause]")
            await pg.wait_for_timeout(900)
            r["after_pause"] = await card.get_attribute("data-phase")
        r["slid_back"] = (await pg.locator(".rc-video").bounding_box())["height"] < 2
    except Exception as e:
        r["error"] = repr(e)[:200]
        await pg.screenshot(path=str(OUT / f"{tag}_error.jpg"), quality=40, type="jpeg")
    await ctx.close()
    print(json.dumps(r, ensure_ascii=False), flush=True)
    return r


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE, args=["--autoplay-policy=document-user-activation-required"])
        res = [await one(b, iid, kind, sel, w) for iid, kind, sel in RUNS for w in (390, 1280)]
        await b.close()
    (OUT / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


asyncio.run(main())
