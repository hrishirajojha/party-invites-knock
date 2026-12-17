import asyncio, time, subprocess, glob, os, shutil
from playwright.async_api import async_playwright
import imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
OUT = "/app/tests/door"
async def rec(p, w, h):
    d = f"{OUT}/vid-{w}"; shutil.rmtree(d, ignore_errors=True)
    b = await p.chromium.launch()
    ctx = await b.new_context(viewport={"width": w, "height": h}, record_video_dir=d, record_video_size={"width": w, "height": h})
    t0 = time.monotonic()
    pg = await ctx.new_page()
    await pg.goto(f"{URL}/i/merNLo9", wait_until="networkidle")
    await pg.locator("[data-testid=guest-door-front]").wait_for(timeout=20000)
    await pg.wait_for_timeout(1500)
    t_tap = await pg.evaluate("performance.now()")
    tap = time.monotonic() - t0
    await pg.click("[data-testid=guest-doorbell]")
    marks = await pg.evaluate("""() => new Promise(res => { const t = performance.now(); const m = {};
      const el = document.querySelector('[data-testid=guest-door]');
      const obs = new MutationObserver(() => { m[el.dataset.stage] = Math.round(performance.now() - t); });
      obs.observe(el, { attributes: true }); setTimeout(() => res(m), 1900); })""")
    await pg.wait_for_timeout(2200)
    print(w, "stage times after tap (ms):", marks, "invite shown:", await pg.locator("[data-testid=guest-door]").count() == 0)
    await ctx.close(); await b.close()
    webm = glob.glob(f"{d}/*.webm")[0]
    mp4 = f"{OUT}/door-{w}.mp4"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", webm, "-itsoffset", f"{tap:.3f}", "-i", "/app/tests/doorbell_src.mp3",
                    "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-c:a", "aac", "-b:a", "160k",
                    "-af", "apad", "-shortest", mp4], check=True)
    print(mp4, os.path.getsize(mp4), "tap at", round(tap, 2), "s")
async def main():
    async with async_playwright() as p:
        for w, h in ((390, 844), (1280, 800)):
            await rec(p, w, h)
asyncio.run(main())
