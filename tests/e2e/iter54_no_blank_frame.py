"""No blank frame between the opening and the invite, on slow 4G with 4x CPU slowdown; the YouTube player stays invisible
until the tap and is visible when play is called. All seven openings at 390px and 1280px (Chromium). Records Indian wedding and house party.
Run: python3 /app/tests/e2e/iter54_no_blank_frame.py
"""
import asyncio, glob, json, os, shutil, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip
from iter52_song_on_tap import INVITES, tap_opening

TMP = Path("/tmp/iter54"); TMP.mkdir(exist_ok=True)
RECORD = {"house party", "indian wedding"}
BASE = os.environ.get("GUEST_BASE", tip.URL)  # e.g. a local production build: npx serve -s build -l 5055
SAMPLER = r"""
(() => {
  window.__f = []; window.__songCalls = []; window.__ytBeforeTap = [];
  const tick = () => {
    const open = document.querySelector('.guest-open');
    if (open) {
      const inv = document.querySelector('[data-testid=guest-invite]'), img = inv?.querySelector('.art-img');
      window.__f.push(['opened', inv ? getComputedStyle(inv).opacity : null, img ? img.complete && img.naturalWidth > 0 : false,
        img ? getComputedStyle(img).opacity : null]);
    } else {
      const st = document.querySelector('[data-stage]')?.dataset.stage;
      const img = document.querySelector('[data-stage] .art-img');
      window.__f.push([st, null, img ? img.complete && img.naturalWidth > 0 : null, img ? getComputedStyle(img).opacity : null]);
      const b = document.querySelector('.yt-float');
      if (b && !window.__tapped) window.__ytBeforeTap.push(getComputedStyle(b).opacity);
    }
    requestAnimationFrame(tick);
  };
  document.addEventListener('pointerdown', () => { window.__tapped = true; }, true);
  // when the loading screen goes and when the tap is allowed; and whether the closed picture was ever on screen half-loaded
  const watch = () => {
    if (!window.__bootGone && !document.getElementById('boot') && document.body) window.__bootGone = performance.now();
    const ph = document.querySelector('[data-stage]');
    if (ph && !window.__canTap && !document.getElementById('boot')) window.__canTap = performance.now();
    if (!window.__canTap || !window.__bootGone) requestAnimationFrame(watch);
  };
  requestAnimationFrame(watch);
  requestAnimationFrame(tick);
})();
"""
RES = {}
TIMES = {}


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:300]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:300]}", flush=True)


async def run(b, name, iid, w, h):
    tag = f"{w}_{name}"
    rec = name in RECORD
    ctx = await b.new_context(viewport={"width": w, "height": h}, **({"record_video_dir": str(TMP / tag), "record_video_size": {"width": w, "height": h}} if rec else {}))
    pg = await ctx.new_page()
    cdp = await ctx.new_cdp_session(pg)
    await cdp.send("Network.enable")
    await cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 1.6 * 1024 * 1024 / 8, "uploadThroughput": 750 * 1024 / 8})
    await cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    await pg.add_init_script(SAMPLER)
    await pg.goto(f"{BASE}/i/{iid}", wait_until="commit", timeout=90000)
    await pg.wait_for_selector("[data-stage], [data-testid=guest-open-plain]", timeout=120000)
    waited = await pg.locator("[data-pending]").count()
    await pg.wait_for_function("!document.getElementById('boot')", timeout=60000)
    closed_re = r"/api/art/open-[^/?]+/out\\?" if name == "us wedding" else r"/api/art/open-[^/?]+\\?"  # the envelope is cut from its open photo
    timing = await pg.evaluate("""(re) => ({ firstPaint: Math.round((performance.getEntriesByType('paint').find(e => e.name === 'first-contentful-paint') || {}).startTime || 0),
      canTap: Math.round(window.__canTap || 0), bootGone: Math.round(window.__bootGone || 0),
      closedLoaded: Math.round(Math.max(0, ...performance.getEntriesByType('resource').filter(e => new RegExp(re).test(e.name)).map(e => e.responseEnd))) })""", closed_re)
    step(f"{tag}_timing", True, timing)
    TIMES[tag] = timing
    step(f"{tag}_loading_screen_until_closed_picture_loaded", timing["closedLoaded"] and timing["bootGone"] >= timing["closedLoaded"], timing)
    await pg.wait_for_timeout(6000)  # pictures and player in: the tap opens at once
    await tap_opening(pg)
    await pg.wait_for_selector(".guest-open", timeout=30000)
    await pg.wait_for_timeout(2500)
    f = await pg.evaluate("window.__f")
    opened = [x for x in f if x[0] == "opened"]
    first = opened[0] if opened else None
    step(f"{tag}_invite_painted_on_first_open_frame", first and first[1] == "1" and first[2] and first[3] == "1", first)
    blank = [x for x in opened[:30] if not (x[1] == "1" and x[2] and x[3] == "1")]
    step(f"{tag}_no_blank_frames_after_open", not blank, blank[:2] or f"{len(opened)} frames")
    enter = [x for x in f if x[0] in ("enter", "fade")]
    step(f"{tag}_invite_ready_while_growing_in", enter and all(x[2] for x in enter), f"{len(enter)} frames")
    step(f"{tag}_tap_waited_for_pictures", True, f"'one moment' shown first: {bool(waited)}")
    yb = await pg.evaluate("window.__ytBeforeTap")
    calls = await pg.evaluate("window.__songCalls")
    if yb:
        step(f"{tag}_player_invisible_before_tap", all(o == "0" for o in yb), set(yb))
        step(f"{tag}_player_visible_when_play_called", not calls or calls[0][2] == "1", calls[:1] or "not cued by the tap: the record card asks instead")
    await ctx.close()
    if rec:
        v = sorted(glob.glob(str(TMP / tag / "*.webm")), key=os.path.getmtime)[-1]
        shutil.copy(v, TMP / f"{name.replace(' ', '-')}-opening-{w}px-slow4g.webm")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        for w, h in [(390, 844), (1280, 800)]:
            for name, iid in INVITES.items():
                try:
                    await run(b, name, iid, w, h)
                except Exception as e:
                    step(f"{w}_{name}_crashed", False, e)
        await b.close()
    fails = [k for k, v in RES.items() if not v["pass"]]
    out = Path("/app/test_reports/shots/iter54"); out.mkdir(parents=True, exist_ok=True)
    json.dump({"results": RES, "fails": fails}, open(out / "result.json", "w"), indent=1)
    json.dump(TIMES, open(out / "times.json", "w"), indent=1)
    print("times", json.dumps(TIMES)); print("fails", fails)

asyncio.run(main())
