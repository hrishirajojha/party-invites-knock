"""The YouTube player never covers the invite: it leaves the opening scene before the invite grows in, then docks in the record card.
All seven openings at 390px (Chromium, also with reduce motion). Run: python3 /app/tests/e2e/iter53_player_never_over_invite.py
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip
from iter52_song_on_tap import INVITES, tap_opening

SAMPLER = r"""
(() => {
  window.__ov = [];
  const tick = () => {
    const b = document.querySelector('.yt-float');
    const st = document.querySelector('[data-stage]')?.dataset.stage || (document.querySelector('.guest-open') ? 'opened' : '');
    if (b) {
      const r = b.getBoundingClientRect();
      const inv = st === 'opened' ? document.querySelector('[data-testid=guest-invite]')?.getBoundingClientRect() : null;
      window.__ov.push([performance.now(), st, Math.round(r.top), Math.round(r.bottom), innerHeight, getComputedStyle(b).opacity,
        inv ? Math.round(inv.bottom) : null]);
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})();
"""
RES = {}


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:300]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:300]}", flush=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        for rm in (False, True):
            for name, iid in INVITES.items():
                ctx = await b.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce" if rm else "no-preference")
                pg = await ctx.new_page()
                await pg.add_init_script(SAMPLER)
                await pg.goto(f"{tip.URL}/i/{iid}", wait_until="domcontentloaded")
                await pg.wait_for_selector(".yt-float[data-phase=ready]", timeout=20000)
                await pg.wait_for_timeout(600)
                await tap_opening(pg)
                await pg.wait_for_timeout(6500)
                ov = await pg.evaluate("window.__ov")
                tag = f"{'reduced_' if rm else ''}{name}"
                # once the invite grows in (enter / fade) or is open, the player must be off the screen or invisible
                bad = [s for s in ov if s[1] in ("enter", "fade", "opened") and s[5] != "0" and s[2] < s[4] and (s[6] is None or s[2] < s[6])]
                step(f"{tag}_never_over_invite", not bad, bad[:2] or f"{len(ov)} frames checked")
                was_corner = any(s[1] in ("closed", "lit") and s[3] <= s[4] for s in ov)
                step(f"{tag}_in_corner_before_tap", was_corner)
                await ctx.close()
        await b.close()
    fails = [k for k, v in RES.items() if not v["pass"]]
    Path("/app/test_reports/shots/iter53").mkdir(parents=True, exist_ok=True)
    json.dump({"results": RES, "fails": fails}, open("/app/test_reports/shots/iter53/result.json", "w"), indent=1)
    print("fails", fails)

asyncio.run(main())
