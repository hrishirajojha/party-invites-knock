"""Opening sounds: all seven openings at 390, Chromium (and WebKit / iPhone Safari emulation when it can run here).
Measures, from the guest's tap: when each recording is scheduled to start, its leading silence, the audio output
latency, and when the moving part starts on screen; plus 70% volume, the mute toggle (remembered) and no overlap with the song.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter46_opening_sounds.py [chromium|webkit]
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip

URL = tip.URL
ENGINE = sys.argv[1] if len(sys.argv) > 1 else "chromium"
OUT = Path(f"/app/test_reports/shots/iter46/{ENGINE}"); OUT.mkdir(parents=True, exist_ok=True)
INVITES = {"house party": "DYaM9L9", "outdoor party": "JDrduDY", "indian wedding": "GOej4Yf", "us wedding": "COLns",
           "christmas": "expwJct", "new year's eve": "MbuwGum", "birthday": "CwBN8Js"}
# when the moving part starts, ms after the tap (from the openings' own timings)
MOVES = {"house party": 0, "outdoor party": 0, "indian wedding": 0, "us wedding": 180, "christmas": 0, "new year's eve": 0, "birthday": 0}
RES = {}

SPY = r"""
(() => {
  window.__snd = { taps: [], starts: [], stops: 0, gains: [], stages: [] };
  const AC = window.AudioContext || window.webkitAudioContext;
  const cg = AC.prototype.createGain;
  AC.prototype.createGain = function () { const g = cg.call(this); window.__snd.gains.push(g); return g; };
  const st = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function (when = 0, offset = 0) {
    const ctx = this.context, d = this.buffer.getChannelData(0);
    let i = 0; while (i < d.length && Math.abs(d[i]) < 0.02) i++;
    const conn = this.__to;
    window.__snd.starts.push({ at: performance.now(), wait: Math.max(0, when - ctx.currentTime) * 1000, silence: Math.max(0, i / this.buffer.sampleRate - offset) * 1000, skipped: offset * 1000,
      latency: ((ctx.outputLatency || 0) + (ctx.baseLatency || 0)) * 1000, state: ctx.state, volume: conn ? conn.gain.value : null,
      master: window.__snd.gains[0] ? window.__snd.gains[0].gain.value : null, dur: this.buffer.duration * 1000 });
    return st.call(this, when, offset);
  };
  const cn = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (n, ...r) { if (this instanceof AudioBufferSourceNode) this.__to = n; return cn.call(this, n, ...r); };
  const sp = AudioBufferSourceNode.prototype.stop;
  AudioBufferSourceNode.prototype.stop = function (...a) { window.__snd.stops++; return sp.apply(this, a); };
  document.addEventListener('pointerdown', () => window.__snd.taps.push(performance.now()), true);
  new MutationObserver((ms) => ms.forEach((m) => { const s = m.target.getAttribute && (m.target.getAttribute('data-stage') || m.target.className); if (/is-(go|ring|blowing|tap)|data-stage/.test(String(s)) || m.attributeName === 'data-stage') window.__snd.stages.push([performance.now(), m.target.getAttribute('data-stage') || String(m.target.className).slice(0, 60)]); }))
    .observe(document, { subtree: true, attributes: true, attributeFilter: ['class', 'data-stage'] });
})();
"""


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:500]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:500]}", flush=True)


async def tap_opening(pg):
    for sel in ("[data-testid=guest-doorbell]", "[data-testid=guest-opening-tap]", "[data-testid=guest-cake]"):
        el = pg.locator(sel)
        if await el.count():
            await el.first.wait_for(timeout=15000)
            box = await el.first.bounding_box()
            await pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * (0.6 if "cake" in sel else 0.5))
            return sel
    return None


async def one(b, name, inv, mute=False):
    tag = f"{ENGINE}_{name.replace(' ', '_').replace(chr(39), '')}" + ("_muted" if mute else "")
    opts = {"viewport": {"width": 390, "height": 844}}
    if ENGINE == "webkit":
        opts.update({"user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1", "is_mobile": True, "has_touch": True, "device_scale_factor": 3})
    ctx = await b.new_context(**opts)
    await ctx.add_init_script(SPY)
    pg = await ctx.new_page()
    await pg.goto(f"{URL}/i/{inv}", wait_until="networkidle")
    await pg.wait_for_selector("[data-testid=guest-opening-sound-toggle]", timeout=25000)
    await pg.wait_for_timeout(2500)  # images and sound preload together
    if mute:
        await pg.click("[data-testid=guest-opening-sound-toggle]")
        await pg.reload(wait_until="networkidle"); await pg.wait_for_timeout(2500)
        step(f"{tag}_mute_remembered", await pg.get_attribute("[data-testid=guest-opening-sound-toggle]", "data-muted") == "1")
    sel = await tap_opening(pg)
    await pg.wait_for_timeout(2600)
    s = await pg.evaluate("window.__snd")
    if not s["starts"]:
        step(f"{tag}_sound_started", False, f"tap {sel}; no sound started")
        await ctx.close(); return
    st, tap = s["starts"][0], s["taps"][0]
    call = st["at"] - tap
    heard = call + st["wait"] + st["silence"] + st["latency"]
    late = heard - MOVES[name]
    step(f"{tag}_sound_on_time", late <= 60 and st["state"] in ("running", "suspended"), {"tap_to_start_call_ms": round(call), "scheduled_wait_ms": round(st["wait"]), "leading_silence_ms": round(st["silence"]),
         "output_latency_ms": round(st["latency"]), "quiet_lead_in_skipped_ms": round(st.get("skipped", 0)), "heard_after_tap_ms": round(heard), "moving_part_at_ms": MOVES[name], "late_by_ms": round(late), "ctx": st["state"], "length_ms": round(st["dur"])})
    step(f"{tag}_volume_70", abs((st["volume"] or 0) - 0.7) < 0.01, st["volume"])
    if mute:
        step(f"{tag}_muted_plays_silent", st["master"] == 0, st["master"])
        await pg.click("[data-testid=guest-opening-sound-toggle]") if await pg.locator("[data-testid=guest-opening-sound-toggle]").count() else None
    step(f"{tag}_one_sound_only", len(s["starts"]) == 1, len(s["starts"]))
    await pg.screenshot(path=str(OUT / f"{tag}.jpg"), quality=50, type="jpeg")
    await ctx.close()


async def song_overlap(b):
    ctx = await b.new_context(viewport={"width": 390, "height": 844}); await ctx.add_init_script(SPY)
    pg = await ctx.new_page()
    await pg.goto(f"{URL}/i/WZgokxj", wait_until="networkidle")
    await pg.wait_for_selector("[data-testid=guest-opening-sound-toggle]", timeout=25000); await pg.wait_for_timeout(2000)
    await tap_opening(pg)
    await pg.locator("[data-testid=guest-invite]").wait_for(timeout=20000)
    btn = pg.locator("[data-testid=guest-song-pause]")
    await btn.scroll_into_view_if_needed(); await btn.click(); await pg.wait_for_timeout(800)
    s = await pg.evaluate("window.__snd")
    st = s["starts"][0]
    ended_before = (st["at"] + st["wait"] + st["silence"] + st["dur"]) <= (await pg.evaluate("performance.now()")) - 800
    step(f"{ENGINE}_song_never_overlaps", s["stops"] >= 1 or ended_before, {"stops": s["stops"], "opening_sound_ended_before_song": ended_before})
    await ctx.close()


async def main():
    async with async_playwright() as p:
        b = await (p.webkit.launch() if ENGINE == "webkit" else p.chromium.launch(executable_path=tip.browser_path(), args=["--autoplay-policy=user-gesture-required"]))
        for name, inv in INVITES.items():
            try:
                await one(b, name, inv)
            except Exception as e:
                step(f"{ENGINE}_{name}_exception", False, repr(e)[:300])
        try:
            await one(b, "house party", INVITES["house party"], mute=True)
            await song_overlap(b)
        except Exception as e:
            step(f"{ENGINE}_mute_or_song_exception", False, repr(e)[:300])
        await b.close()
    (OUT / "result.json").write_text(json.dumps(RES, indent=1))
    fails = [k for k, v in RES.items() if not v["pass"]]
    print("SUMMARY", ENGINE, f"{len(RES) - len(fails)}/{len(RES)} pass; fails={fails}")


asyncio.run(main())
