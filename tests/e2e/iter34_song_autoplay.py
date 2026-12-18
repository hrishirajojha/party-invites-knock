"""The song starts from the opening tap: all seven openings, 390 and 1280 in Chrome, plus iPhone emulation (Chromium with the
iPhone 13 profile and the strictest autoplay rule; not real Safari).

Run: python3 /app/tests/e2e/iter34_song_autoplay.py [chrome|iphone] [width]
"""
import asyncio, glob, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
EXE = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1]
MODE, W = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 390
RUNS = [("SONGhp", "doorbell", "guest-doorbell"), ("SONGxm", "bow", "guest-opening-tap"), ("SONGny", "cork", "guest-opening-tap"),
        ("SONGbd", "cake", "guest-cake"), ("SONGiw", "tassel", "guest-opening-tap"), ("SONGus", "seal", "guest-opening-tap"),
        ("SONGod", "blanket", "guest-opening-tap")]
OUT = Path(f"/app/test_reports/shots/iter34/{MODE}_{W}"); OUT.mkdir(parents=True, exist_ok=True)
RES = []


async def attr(pg, a):
    return await pg.get_attribute("[data-testid=guest-now-playing]", a)


async def one(b, iid, name, sel):
    r = {"opening": name, "invite": iid}
    if MODE == "iphone":
        ctx = await b.new_context(**b._pw.devices["iPhone 13"])
    else:
        ctx = await b.new_context(viewport={"width": W, "height": 844 if W == 390 else 800})
    pg = await ctx.new_page()
    try:
        await pg.goto(f"{URL}/i/{iid}", wait_until="networkidle")
        await pg.locator(f"[data-testid={sel}]").wait_for(timeout=25000)
        fr = pg.locator("iframe.yt-guest")
        r["iframe_before_tap"] = await fr.count() == 1
        r["allow"] = await fr.get_attribute("allow")
        src = await fr.get_attribute("src")
        r["cued_start"] = "start=65" in src
        for _ in range(60):
            if await attr(pg, "data-phase") == "ready":
                break
            await pg.wait_for_timeout(250)
        r["ready_before_tap"] = await attr(pg, "data-phase") == "ready"
        r["mode_before_tap"] = await attr(pg, "data-mode")
        await pg.wait_for_timeout(800)
        if MODE == "iphone":
            await pg.tap(f"[data-testid={sel}]", force=True)
        else:
            await pg.click(f"[data-testid={sel}]", force=True)
        await pg.wait_for_timeout(250)
        r["mode_after_tap"] = await attr(pg, "data-mode")
        bb = await fr.bounding_box()
        vp = pg.viewport_size
        r["mini_video_px"] = [round(bb["width"]), round(bb["height"])]
        r["mini_fully_visible"] = bb["x"] >= 0 and bb["y"] >= 0 and bb["x"] + bb["width"] <= vp["width"] + 0.5 and bb["y"] + bb["height"] <= vp["height"] + 0.5
        ph = None
        for _ in range(28):
            ph = await attr(pg, "data-phase")
            if ph in ("playing", "tap", "video", "blocked"):
                break
            await pg.wait_for_timeout(250)
        if ph not in ("playing", "tap", "video", "blocked"):
            await pg.wait_for_timeout(2600)
            ph = await attr(pg, "data-phase")
        r["result"] = "starts by itself" if ph == "playing" else "shows tap to play" if ph == "tap" else ph
        r["started_at_s"] = await fr.get_attribute("data-at")
        await pg.wait_for_timeout(2500)
        await pg.screenshot(path=str(OUT / f"{name}_after_tap.jpg"), quality=40, type="jpeg")
        if ph == "tap":
            pulse = await pg.locator("[data-testid=guest-song-tap].np-pulse").count()
            r["tap_to_play_pulses"] = pulse == 1 and (await pg.inner_text("[data-testid=guest-song-tap]")).strip() == "tap to play"
        r["mode_after_open"] = await attr(pg, "data-mode")
        if iid == "SONGhp" and ph == "playing":  # this invite's clip is 65 s to 72 s
            for _ in range(60):
                if await attr(pg, "data-phase") == "ended":
                    break
                await pg.wait_for_timeout(250)
            await pg.wait_for_timeout(1200)
            r["clip_end_phase"] = await attr(pg, "data-phase")
            r["stopped_at_s"] = await pg.evaluate("() => { try { return YT.get ? null : null } catch { return null } }")
            r["docked_after_end"] = await attr(pg, "data-mode") == "docked"
        else:
            await pg.locator("[data-testid=guest-song-slot]").scroll_into_view_if_needed()
            await pg.wait_for_timeout(900)
            r["docked_on_scroll"] = await attr(pg, "data-mode") == "docked"
        s = await pg.locator("[data-testid=guest-song-slot]").bounding_box()
        c = await pg.locator("[data-testid=guest-now-playing]").bounding_box()
        r["docked_over_slot"] = bool(s and c and abs(s["y"] - c["y"]) < 3 and abs(s["x"] - c["x"]) < 3)
        await pg.locator("[data-testid=guest-song-slot]").scroll_into_view_if_needed()
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=str(OUT / f"{name}_docked.jpg"), quality=40, type="jpeg")
    except Exception as e:
        r["error"] = repr(e)[:200]
    finally:
        await ctx.close()
    print(json.dumps(r), flush=True)
    RES.append(r)


async def main():
    async with async_playwright() as p:
        policy = "user-gesture-required" if MODE == "iphone" else "document-user-activation-required"
        b = await p.chromium.launch(executable_path=EXE, args=[f"--autoplay-policy={policy}"])
        b._pw = p
        for iid, name, sel in RUNS:
            await one(b, iid, name, sel)
        await b.close()
    (OUT / "results.json").write_text(json.dumps(RES, indent=1))


asyncio.run(main())
