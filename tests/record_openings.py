"""Records all seven openings at 390px, one after another, as a guest meets them (try-opening pages)."""
import asyncio
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent / "e2e"))
from test_inspiration_path import browser_path  # noqa: E402

URL = [l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")][0]
OUT = Path("/app/test_reports/openings")
RUNS = [("house_party", "", '[data-testid="guest-doorbell"]'), ("outdoor_party", "", '[data-testid="guest-opening-tap"]'),
        ("indian_wedding", "", '[data-testid="guest-opening-tap"]'), ("us_wedding", "", '[data-testid="guest-opening-tap"]'),
        ("seasonal_party", "?group=christmas", '[data-testid="guest-opening-tap"]'), ("seasonal_party", "?group=new_year", '[data-testid="guest-opening-tap"]'),
        ("birthday", "", '[data-testid="guest-cake"]')]


async def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, record_video_dir=str(OUT), record_video_size={"width": 390, "height": 844})
        await ctx.add_init_script("""window.__mic = 0; const g = navigator.mediaDevices && navigator.mediaDevices.getUserMedia;
          if (g) navigator.mediaDevices.getUserMedia = (...a) => { window.__mic++; return g.apply(navigator.mediaDevices, a); };""")
        pg = await ctx.new_page()
        for occ, q, sel in RUNS:
            await pg.goto(f"{URL}/try-opening/{occ}{q}")
            await pg.wait_for_selector(sel, timeout=30000)
            await pg.wait_for_timeout(1800)
            t0 = await pg.evaluate("performance.now()")
            await pg.click(sel, force=True)
            stage = '[data-stage]'
            await pg.wait_for_timeout(2300)
            mic = await pg.evaluate("window.__mic")
            print(occ + q, "stage:", await pg.locator(stage).first.get_attribute("data-stage"), "mic calls:", mic, flush=True)
            await pg.screenshot(path=str(OUT / f"{occ}{q.replace('?group=', '-')}-end.jpg"), quality=40, type="jpeg")
        await ctx.close()
        await b.close()
    webm = next(OUT.glob("*.webm"))
    subprocess.run(["/root/.venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-aarch64-v9.0.2", "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", str(OUT / "all-seven-openings-390.mp4")], check=False)
    print("video:", OUT / "all-seven-openings-390.mp4")

asyncio.run(main())
