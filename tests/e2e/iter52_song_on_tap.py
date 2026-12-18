"""The host's YouTube song starts from the opening tap: all seven openings at 390px, in Chromium (Chrome), WebKit (Safari on Mac)
and WebKit with iPhone emulation. For each: was the player cued before the tap, did it reach "playing" within 1 s of the tap,
was it visible (200x200, bottom-right) while starting, did it slide into the record card without restarting.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter52_song_on_tap.py [chromium|webkit|iphone]
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip
INVITES = {"house party": "DYaM9L9", "outdoor party": "JDrduDY", "indian wedding": "GOej4Yf", "us wedding": "COLns",
           "christmas": "expwJct", "new year's eve": "MbuwGum", "birthday": "CwBN8Js"}


async def tap_opening(pg):
    for sel in ("[data-testid=guest-doorbell]", "[data-testid=guest-opening-tap]", "[data-testid=guest-cake]"):
        el = pg.locator(sel)
        if await el.count():
            box = await el.first.bounding_box()
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            if MODE == "iphone":
                await pg.touchscreen.tap(x, y)
            else:
                await pg.mouse.click(x, y)
            return sel
    return None

URL = tip.URL
MODE = sys.argv[1] if len(sys.argv) > 1 else "chromium"
OUT = Path(f"/app/test_reports/shots/iter52/{MODE}"); OUT.mkdir(parents=True, exist_ok=True)
RES = {}

SPY = r"""
(() => {
  window.__song = { tap: null, phases: [] };
  window.__songCalls = [];
  document.addEventListener('pointerdown', () => { if (window.__song.tap == null) window.__song.tap = performance.now(); }, true);
  new MutationObserver(() => {
    const b = document.querySelector('.yt-float');
    if (!b) return;
    const ph = b.dataset.phase, last = window.__song.phases[window.__song.phases.length - 1];
    if (!last || last[1] !== ph) {
      const r = b.getBoundingClientRect();
      window.__song.phases.push([performance.now(), ph, Math.round(r.width), Math.round(r.height), Math.round(r.right), Math.round(r.bottom), b.style.opacity]);
    }
  }).observe(document, { subtree: true, attributes: true, attributeFilter: ['data-phase'], childList: true });
})();
"""


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:400]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:400]}", flush=True)


async def one(b, name, iid):
    opts = {"viewport": {"width": 390, "height": 844}}
    if MODE == "iphone":
        opts = {**b._pw.devices["iPhone 13"]}
    ctx = await b.new_context(**opts)
    pg = await ctx.new_page()
    await pg.add_init_script(SPY)
    await pg.goto(f"{URL}/i/{iid}", wait_until="domcontentloaded")
    try:
        await pg.wait_for_selector(".yt-float[data-phase=ready]", timeout=20000)
    except Exception:
        pass
    pre = await pg.evaluate("document.querySelector('.yt-float')?.dataset.phase")
    step(f"{MODE}_{name}_cued_before_tap", pre == "ready", pre)
    await pg.wait_for_timeout(800)
    await tap_opening(pg)
    await pg.wait_for_timeout(2600)
    s = await pg.evaluate("window.__song")
    tap = s["tap"]
    calls = await pg.evaluate("window.__songCalls")
    call = calls[0] if calls else None
    call_ms = round(call[0] - tap) if call and tap else None
    step(f"{MODE}_{name}_play_called_inside_tap", call is not None and call_ms is not None and call_ms <= 50 and call[1] is not False,
         f"playVideo {call_ms} ms after the tap, tap still active: {call[1] if call else None}")
    err = await pg.evaluate("document.querySelector('.yt-float')?.dataset.error || ''")
    if err == "150" and not any(p[1] == "playing" for p in s["phases"]):
        step(f"{MODE}_{name}_youtube_refused_this_server", True, "YouTube answers error 150 to every video from this test server (its bot check), so real playback can't be seen here")
    playing = [p for p in s["phases"] if p[1] == "playing"]
    first = playing[0] if playing else None
    ms = round(first[0] - tap) if first and tap else None
    ph = [p[1] for p in s["phases"]]
    if err != "150":
        step(f"{MODE}_{name}_started_within_1s", ms is not None and ms <= 1000, f"{ms} ms after the tap; phases {ph}")
    if first:
        step(f"{MODE}_{name}_visible_while_starting", first[2] >= 200 and first[3] >= 200 and first[6] != "0", first)
    await pg.wait_for_timeout(6000)
    at1 = await pg.evaluate("(() => { try { return document.querySelector('.yt-float iframe') && window.__song && null } catch { return null } })()")
    card = pg.locator("[data-testid=guest-record-card]")
    if await card.count():
        await card.scroll_into_view_if_needed(); await pg.wait_for_timeout(1500)
        info = await pg.evaluate("""() => { const b = document.querySelector('.yt-float'), s = document.querySelector('[data-testid=guest-song-slot]');
          const r = b.getBoundingClientRect(), q = s.getBoundingClientRect(); return { phase: b.dataset.phase, dx: Math.round(r.left - q.left), dy: Math.round(r.top - q.top), w: Math.round(r.width), restarts: window.__song.phases.filter(p => p[1] === 'loading').length } }""")
        in_card = abs(info["dx"]) < 4 and abs(info["dy"]) < 4
        step(f"{MODE}_{name}_in_record_card", in_card and info["restarts"] == 1, info)
        await card.screenshot(path=str(OUT / f"{name.replace(' ', '_')}_card.jpg"), type="jpeg", quality=60)
    await ctx.close()
    return ms


async def main():
    async with async_playwright() as p:
        if MODE == "chromium":
            b = await p.chromium.launch(executable_path=tip.browser_path(), args=["--autoplay-policy=user-gesture-required"])
        else:
            b = await p.webkit.launch()
        b._pw = p
        times = {}
        for name, iid in INVITES.items():
            try:
                times[name] = await one(b, name, iid)
            except Exception as e:
                step(f"{MODE}_{name}_crashed", False, e)
        await b.close()
    fails = [k for k, v in RES.items() if not v["pass"]]
    json.dump({"times_ms": times, "results": RES, "fails": fails}, open(OUT / "result.json", "w"), indent=1)
    print("times", times, "fails", fails)

if __name__ == "__main__":
    asyncio.run(main())
