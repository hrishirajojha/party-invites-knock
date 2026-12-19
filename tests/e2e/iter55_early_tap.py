"""Slow 4G + 4x CPU, all seven openings at 390px and 1280px (Chromium):
- nothing light between the loading screen and the door (the loading screen never fades over an empty page)
- the door's first frame is already at its final size and position, with the whole closed scene drawn
- the hint shows as soon as the door does; a tap before the open picture is in is accepted (sound starts, shimmer),
  and the opening begins the moment the pictures are in. Records the Indian wedding at 390px.
Run: GUEST_BASE=http://localhost:5055 python3 /app/tests/e2e/iter55_early_tap.py
"""
import asyncio, glob, json, os, shutil, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip
from iter52_song_on_tap import INVITES

TMP = Path("/tmp/iter55"); shutil.rmtree(TMP, ignore_errors=True); TMP.mkdir()
OUT = Path("/app/test_reports/shots/iter55"); OUT.mkdir(parents=True, exist_ok=True)
BASE = os.environ.get("GUEST_BASE", tip.URL)
FF = "/root/.venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-aarch64-v9.0.2"
SAMPLER = r"""
(() => {
  window.__f = []; window.__sound = []; window.__uncovered = [];
  document.addEventListener('pointerdown', () => { if (!window.__tap) window.__tap = performance.now(); }, true);
  const t0 = () => Math.round(performance.now());
  const ps = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function (...a) { window.__sound.push(t0()); return ps.apply(this, a); };
  const pm = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function (...a) { window.__sound.push(t0()); return pm.apply(this, a); };
  const r = (e) => { if (!e) return null; const b = e.getBoundingClientRect(); return [Math.round(b.top), Math.round(b.left), Math.round(b.width), Math.round(b.height)]; };
  const tick = () => {
    const boot = document.getElementById('boot');
    const bootOp = boot ? +getComputedStyle(boot).opacity : 0;
    const st = document.querySelector('[data-stage]');
    // the loading screen is see-through while there is no opening behind it (or the invite page)
    if (bootOp < 1 && !st && !document.querySelector('.guest-open, [data-testid=guest-open-plain]') && document.readyState !== 'loading')
      window.__uncovered.push([t0(), bootOp, getComputedStyle(document.body).backgroundColor]);
    if (st) {
      const hint = document.querySelector('[data-testid=guest-opening-hint]');
      window.__f.push([t0(), bootOp, st.dataset.stage, !!st.dataset.pending, r(document.querySelector('.door-inner')),
        hint ? getComputedStyle(hint).opacity : null]);
    }
    const yt = document.querySelector('.yt-float');
    if (yt && +getComputedStyle(yt).opacity > 0 && yt.dataset.phase === 'loading') (window.__ytBlack = window.__ytBlack || []).push(t0());
    if (!document.querySelector('.guest-open') || performance.now() - (window.__openAt ||= performance.now()) < 1500) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})();
"""
RES, TIMES = {}, {}


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:300]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:300]}", flush=True)


async def tap(pg):
    for sel in ("[data-testid=guest-doorbell]", "[data-testid=guest-opening-tap]", "[data-testid=guest-cake]", "[data-testid=guest-open-plain]"):
        el = pg.locator(sel)
        if await el.count():
            b = await el.first.bounding_box()
            await pg.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
            return sel


def light_frames(video, until_s):
    """mean brightness of each frame up to the tap; returns the brightest before the door and the door's top strip"""
    from PIL import Image, ImageStat
    d = TMP / "frames"; shutil.rmtree(d, ignore_errors=True); d.mkdir()
    subprocess.run([FF, "-loglevel", "error", "-i", video, "-t", str(until_s), "-vf", "fps=25", str(d / "f%04d.png")], check=True)
    out = []
    for p in sorted(d.glob("*.png")):
        im = Image.open(p).convert("L")
        out.append((p.name, round(ImageStat.Stat(im).mean[0]), round(ImageStat.Stat(im.crop((0, 0, im.width, 60))).mean[0])))
    return out


async def run(b, name, iid, w, h):
    tag = f"{w}_{name}"
    rec = name == "indian wedding" and w == 390
    ctx = await b.new_context(viewport={"width": w, "height": h}, **({"record_video_dir": str(TMP / tag), "record_video_size": {"width": w, "height": h}} if rec else {}))
    pg = await ctx.new_page()
    cdp = await ctx.new_cdp_session(pg)
    await cdp.send("Network.enable")
    await cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 1.6 * 1024 * 1024 / 8, "uploadThroughput": 750 * 1024 / 8})
    await cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    await pg.add_init_script(SAMPLER)
    await pg.goto(f"{BASE}/i/{iid}", wait_until="commit", timeout=90000)
    await pg.wait_for_selector("[data-stage]", timeout=120000)
    await pg.wait_for_function("!document.getElementById('boot')", timeout=60000)
    seen = await pg.evaluate("performance.now()")
    sel = await tap(pg)  # straight away: usually before the open picture is in
    tapped = await pg.evaluate("window.__tap")
    pend = await pg.evaluate("!!document.querySelector('[data-pending]')")
    shimmer = await pg.evaluate("(() => { const e = document.querySelector('.is-pending .pair-tap, .is-pending .door-bell, .is-pending .cake-light'); return e ? getComputedStyle(e).animationName : null; })()")
    await pg.wait_for_selector(".guest-open", timeout=60000)
    await pg.wait_for_timeout(1500)
    f = await pg.evaluate("window.__f")
    unc = await pg.evaluate("window.__uncovered")
    snd = await pg.evaluate("window.__sound")
    yb = await pg.evaluate("window.__ytBlack || []")
    step(f"{tag}_player_never_shown_before_cued", not yb, yb[:3] or "never on screen while loading")
    first = f[0] if f else None
    later = next((x for x in f if x[0] - first[0] > 600 and x[2] in ("closed", "lit")), f[-1]) if f else None
    step(f"{tag}_nothing_uncovered_before_door", not unc, unc[:3] or "loading screen stayed opaque until the door was on screen")
    step(f"{tag}_door_in_place_on_first_frame", first and first[4] == later[4], f"first {first[4] if first else None} later {later[4] if later else None}")
    step(f"{tag}_hint_shown_with_door", first and first[5] not in (None, "0"), f"hint opacity on first door frame: {first[5] if first else None}")
    step(f"{tag}_early_tap_accepted", sel and (pend or any(x[2] not in ('closed', 'lit') for x in f)), f"tap on {sel}; pending={pend} shimmer={shimmer}")
    if pend:
        step(f"{tag}_shimmer_while_waiting", shimmer in ("tap-shimmer", "cake-shimmer"), shimmer)
    step(f"{tag}_sound_on_tap", bool(snd) and min(abs(s - tapped) for s in snd) < 150, f"sound starts {[s - round(tapped) for s in snd][:3]} ms from tap")
    moved = next((x for x in f if x[2] not in ("closed", "lit")), None)
    TIMES[tag] = {"door_visible_s": round(seen / 1000, 1), "tapped_s": round(tapped / 1000, 1), "pending": pend,
                  "opening_began_s": round(moved[0] / 1000, 1) if moved else None, "sound_ms_after_tap": [round(s - tapped) for s in snd][:2]}
    step(f"{tag}_timing", True, TIMES[tag])
    await ctx.close()
    if rec:
        v = sorted(glob.glob(str(TMP / tag / "*.webm")), key=os.path.getmtime)[-1]
        dst = TMP / "indian-wedding-opening-390px-slow4g-early-tap.webm"; shutil.copy(v, dst)
        fr = light_frames(str(dst), tapped / 1000)
        # once the door is up, it is mid-brown; nothing in the run-up may be lighter than the door itself
        door = [m for _, m, _ in fr[-10:]]
        # the browser's own empty tab before the page's first byte arrives is not ours: start at the first page frame
        start = next(i for i, x in enumerate(fr) if x[1] < 200)
        bright = [x for x in fr[start:] if x[1] > max(door) + 25]
        step(f"{tag}_video_no_light_frame_before_door", not bright, bright[:3] or f"max {max(m for _, m, _ in fr)} door ~{min(door)}-{max(door)}")
        tops = [t for _, m, t in fr if m > 30]
        step(f"{tag}_video_no_black_strip_on_door", tops and min(tops) > 25, f"top-strip brightness on door frames {min(tops) if tops else None}-{max(tops) if tops else None}")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        only = os.environ.get("ONLY")
        for w, h in [(390, 844), (1280, 800)]:
            for name, iid in INVITES.items():
                if only and only != name:
                    continue
                try:
                    await run(b, name, iid, w, h)
                except Exception as e:
                    step(f"{w}_{name}_crashed", False, e)
        await b.close()
    fails = [k for k, v in RES.items() if not v["pass"]]
    json.dump({"results": RES, "fails": fails, "times": TIMES}, open(OUT / "result.json", "w"), indent=1)
    print("times", json.dumps(TIMES)); print("fails", fails)

asyncio.run(main())
