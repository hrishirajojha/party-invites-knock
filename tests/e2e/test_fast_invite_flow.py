"""Iteration 25: fast inspiration round + early fields + instant 'is out' page.

Run (one paid generation round): cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/test_fast_invite_flow.py
Needs CLERK_SECRET_KEY and STUDIO_PASSCODE in the environment. Never prints them.
"""
import asyncio
import json
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

import sys
sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, images, browser_path, studio_token, sign_in, RAW  # noqa: E402

SHOTS = Path("/app/test_reports/shots/iter25")
SHOTS.mkdir(parents=True, exist_ok=True)
R = {}


def log(k, v):
    R[k] = v
    print(f"{k}: {v}", flush=True)


SPIN_PROBE = """() => Array.from(document.querySelectorAll('.spin')).filter(s => s.getClientRects().length)
  .map(s => (s.parentElement && s.parentElement.innerText || '').trim()).filter(t => !t).length"""


async def main():
    files = images()
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        await ctx.add_init_script(f"localStorage.setItem('kk_studio_token', {json.dumps(studio_token())})")
        pg = await ctx.new_page()
        pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:200]))
        try:
            await sign_in(pg)
            await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
            await pg.evaluate("sessionStorage.removeItem('kk_inspo'); sessionStorage.removeItem('kk_early_fields')")
            await pg.click("[data-testid=look-tab-inspiration]")
            await pg.set_input_files("[data-testid=inspo-file-input]", files)
            await pg.locator("[data-testid=inspo-ref-2]").wait_for(timeout=10000)
            t0 = time.monotonic()
            await pg.click("[data-testid=inspo-analyze]")
            await pg.wait_for_timeout(300)
            log("analyze_button_text", (await pg.inner_text("[data-testid=inspo-analyze]")).strip())
            await pg.locator("[data-testid=inspo-brief]").wait_for(timeout=120000)
            log("brief_after_s", round(time.monotonic() - t0, 1))
            await pg.screenshot(path=str(SHOTS / "brief.jpg"), quality=40, type="jpeg")

            # ---- generation round ----
            t0 = time.monotonic()
            await pg.click("[data-testid=inspo-generate]")
            stages, ready_at, typed, wordless_since, max_wordless = [], {}, False, None, 0.0
            ph_info = None
            while time.monotonic() - t0 < 180:
                now = round(time.monotonic() - t0, 1)
                st = await pg.locator("[data-testid=inspo-stage]").all_inner_texts()
                if st and (not stages or stages[-1][1] != st[0]):
                    stages.append((now, st[0]))
                phs = pg.locator("[data-testid^=inspo-placeholder-]")
                n_ph = await phs.count()
                if n_ph and ph_info is None:
                    ph_info = await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid^=inspo-placeholder-]')).map(e => {
                        const r = e.getBoundingClientRect(), cs = getComputedStyle(e), af = getComputedStyle(e, '::after');
                        return {id: e.dataset.testid, w: Math.round(r.width), h: Math.round(r.height), bg: cs.backgroundColor,
                                anim: af.animationName, text: e.innerText.trim()}; })""")
                    log("placeholders", ph_info)
                    await pg.screenshot(path=str(SHOTS / "placeholders.jpg"), quality=40, type="jpeg")
                ph_words = await phs.all_inner_texts()
                for tid in await pg.eval_on_selector_all('a.look-tile[data-testid^="inspo-look-"]', "els => els.map(e => e.dataset.testid)"):
                    if tid not in ready_at:
                        ready_at[tid] = now
                        print(f"  option {tid} ready at {now}s (placeholders still: {n_ph}, words {ph_words})", flush=True)
                        if len(ready_at) == 1:
                            await pg.screenshot(path=str(SHOTS / "first_ready.jpg"), quality=40, type="jpeg")
                if not typed and await pg.locator("[data-testid=inspo-early-title]").count():
                    await pg.fill("[data-testid=inspo-early-title]", "TEST_Rooftop Riot")
                    await pg.fill("[data-testid=inspo-early-line]", "TEST bring your loudest laugh")
                    typed = True
                    log("early_typed_at_s", now)
                wl = await pg.evaluate(SPIN_PROBE)
                if wl:
                    wordless_since = wordless_since or time.monotonic()
                    max_wordless = max(max_wordless, time.monotonic() - wordless_since)
                else:
                    wordless_since = None
                if not await pg.locator("[data-testid=inspo-making]").count() and now > 2:
                    break
                await pg.wait_for_timeout(500)
            log("round_done_s", round(time.monotonic() - t0, 1))
            log("stages", stages)
            log("ready_at", ready_at)
            log("max_wordless_spinner_s", round(max_wordless, 1))
            log("failed_line", await pg.locator("[data-testid=inspo-failed-line]").all_inner_texts())
            panel = await pg.inner_text("[data-testid=inspo-panel]")
            log("raw_error_in_panel", bool(RAW.search(panel)))
            await pg.screenshot(path=str(SHOTS / "round_done.jpg"), quality=40, type="jpeg")
            log("early_after_round", [await pg.input_value("[data-testid=inspo-early-title]"), await pg.input_value("[data-testid=inspo-early-line]")])

            if not ready_at:
                log("RESULT", "no option ready")
                return
            # ---- editor with early fields ----
            first = list(ready_at)[0]
            await pg.click(f'a.look-tile[data-testid="{first}"]')
            await pg.locator("[data-testid=field-party-name]").wait_for(timeout=20000)
            log("editor_title", await pg.input_value("[data-testid=field-party-name]"))
            await pg.screenshot(path=str(SHOTS / "editor_style.jpg"), quality=40, type="jpeg")
            await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
            await pg.click("[data-testid=style-next-button]")
            await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
            log("editor_line", await pg.input_value("[data-testid=field-one-line]"))
            await pg.click("[data-testid=when-quick-next-saturday]")
            if await pg.locator("[data-testid=when-quick-time-20]").count():
                await pg.click("[data-testid=when-quick-time-20]")
            await pg.fill("[data-testid=field-where]", "TEST Asha's rooftop")
            await pg.keyboard.press("Tab")
            await pg.wait_for_timeout(800)
            hint = await pg.locator("[data-testid=editor-create-hint]").all_inner_texts() if await pg.locator("[data-testid=editor-create-hint]").count() else []
            log("create_hint", hint)
            await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
            t0 = time.monotonic()
            await pg.click("[data-testid=create-invite-button]")
            await pg.wait_for_url("**/parties/*/out", timeout=30000)
            await pg.locator("[data-testid=share-link]").wait_for(timeout=15000)
            log("out_page_s", round(time.monotonic() - t0, 2))
            inv_id = pg.url.split("/parties/")[1].split("/")[0]
            log("invite_id", inv_id)
            dl = pg.locator("[data-testid=share-download-image]")
            log("download_initial", [(await dl.inner_text()).strip(), await dl.get_attribute("data-preparing"), await dl.evaluate("e => e.tagName")])
            await pg.screenshot(path=str(SHOTS / "out_page.jpg"), quality=40, type="jpeg")
            # copy + whatsapp immediately
            await ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=URL)
            await pg.click("[data-testid=share-copy-link]") if await pg.locator("[data-testid=share-copy-link]").count() else None
            await pg.wait_for_timeout(500)
            toasts = await pg.locator("[data-sonner-toast]").all_inner_texts()
            log("copy_toast", toasts)
            log("whatsapp_href", (await pg.get_attribute("[data-testid=share-whatsapp]", "href") or "")[:120] if await pg.locator("[data-testid=share-whatsapp]").count() else None)
            t1 = time.monotonic()
            while time.monotonic() - t1 < 90:
                if await dl.evaluate("e => e.tagName") == "A":
                    break
                await pg.wait_for_timeout(500)
            log("download_ready_after_s", round(time.monotonic() - t1 + (t1 - t0), 1))
            href = await dl.get_attribute("href")
            log("download_text_ready", (await dl.inner_text()).strip())
            req = urllib.request.Request(href, headers={"User-Agent": "Mozilla/5.0 kk-e2e"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read()
                log("download_fetch", [resp.status, resp.headers.get("Content-Type"), len(body)])
            out_text = await pg.inner_text("body")
            log("raw_error_on_out", bool(RAW.search(out_text)))
            await pg.screenshot(path=str(SHOTS / "out_ready.jpg"), quality=40, type="jpeg")

            # ---- preset not prefilled ----
            await pg.evaluate("sessionStorage.setItem('kk_early_fields', JSON.stringify({title:'TEST_should not show', line:'TEST nope'}))")
            await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
            await pg.click("[data-testid=look-tile-hp-disco-burgundy]")
            await pg.locator("[data-testid=field-party-name]").wait_for(timeout=20000)
            log("preset_title", await pg.input_value("[data-testid=field-party-name]"))
            await pg.evaluate("sessionStorage.removeItem('kk_early_fields')")
        finally:
            Path("/app/test_reports/shots/iter25/result.json").write_text(json.dumps(R, indent=1))
            await ctx.close()
            await b.close()


if __name__ == "__main__":
    asyncio.run(main())
