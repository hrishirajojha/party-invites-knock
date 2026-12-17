import asyncio, glob, json, os, shutil, sys
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
EXE = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1]
async def run(p, name, rec):
    dev = p.devices[name]
    # iPhone: the strictest rule (sound only straight from a tap); Android: Chrome's own default
    policy = "user-gesture-required" if "iPhone" in name else "document-user-activation-required"
    b = await p.chromium.launch(executable_path=EXE, args=[f"--autoplay-policy={policy}"])
    opts = dict(dev)
    if rec:
        d = f"/app/tests/song/rec-{name.replace(' ', '_')}"; shutil.rmtree(d, ignore_errors=True)
        opts.update(record_video_dir=d, record_video_size=dev["viewport"])
    ctx = await b.new_context(**opts)
    pg = await ctx.new_page()
    out = {"device": name}
    await pg.goto(f"{URL}/i/SONGtst", wait_until="networkidle")
    await pg.locator("[data-testid=guest-doorbell]").wait_for(timeout=20000)
    await pg.wait_for_timeout(1200)
    await pg.tap("[data-testid=guest-doorbell]")
    np = pg.locator("[data-testid=guest-now-playing]")
    await np.wait_for(timeout=15000)
    await np.scroll_into_view_if_needed()
    for _ in range(40):
        ph = await np.get_attribute("data-phase")
        if ph in ("playing", "tap", "blocked"): break
        await pg.wait_for_timeout(250)
    out["after_door"] = ph
    if ph == "tap":
        out["needed_extra_tap"] = True
        await pg.tap("[data-testid=guest-song-tap]")
        for _ in range(24):
            ph = await np.get_attribute("data-phase")
            if ph in ("playing", "video"): break
            await pg.wait_for_timeout(250)
        if ph == "video":  # the strictest phones: the guest taps YouTube's own play button
            out["needed_tap_on_video"] = True
            bb = await pg.locator("iframe.yt-guest").bounding_box()
            await pg.touchscreen.tap(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2)
            for _ in range(40):
                ph = await np.get_attribute("data-phase")
                if ph == "playing": break
                await pg.wait_for_timeout(250)
    out["phase"] = ph
    out["started_at_s"] = await pg.locator("iframe.yt-guest").get_attribute("data-at")
    box = await pg.locator("iframe.yt-guest").bounding_box()
    out["player_px"] = [round(box["width"]), round(box["height"])]
    await pg.wait_for_timeout(2500)
    await pg.screenshot(path=f"/app/tests/song/{name.replace(' ', '_')}.jpg", quality=60, type="jpeg")
    if rec:
        await pg.wait_for_timeout(28000)
        out["phase_at_end"] = await np.get_attribute("data-phase")
        out["play_again_shown"] = await pg.locator("[data-testid=guest-song-again]").count() == 1
    await ctx.close(); await b.close()
    return out
async def main():
    async with async_playwright() as p:
        for name in ("iPhone 13", "Pixel 7"):
            print(json.dumps(await run(p, name, True)))
asyncio.run(main())
