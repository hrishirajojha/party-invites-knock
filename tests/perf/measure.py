"""Times each step of making an invite, for a preset and for "my own inspiration", through the real UI at 390px.

cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/perf/measure.py <label> [preset|inspo|both]
Writes /app/tests/perf/<label>.json. Signed in as Host A, with the studio token so no daily cap gets in the way.
"""
import asyncio
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, "/app/tests/e2e")
from test_inspiration_path import URL, browser_path, images, sign_in, studio_token  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

OUT = Path(__file__).parent
LOG = Path("/var/log/supervisor/backend.err.log")
PRESET = "hp-disco-burgundy"


def since(t0):
    return round(time.monotonic() - t0, 2)


async def details_and_create(pg, r):
    await pg.fill("[data-testid=field-party-name]", "Timing test party")
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid^=when-quick-]:not([data-testid*=time])").first.click()
    await pg.click("[data-testid=when-quick-time-20]")
    await pg.fill("[data-testid=field-where]", "12 Lavelle Road, Bengaluru")
    await pg.keyboard.press("Escape")
    await pg.locator("[data-testid=create-invite-button]").wait_for()
    t = time.monotonic()
    await pg.click("[data-testid=create-invite-button]")
    await pg.wait_for_url(re.compile(r"/parties/\w+/out"), timeout=60000)
    await pg.locator("[data-testid=share-link]").wait_for(timeout=60000)
    r["make_invite_to_is_out_usable_s"] = since(t)
    iid = re.search(r"/parties/(\w+)/out", pg.url).group(1)
    dl = pg.locator("[data-testid=share-download-image]")
    await pg.wait_for_function("""() => { const a = document.querySelector('[data-testid=share-download-image]');
        return a && a.getAttribute('aria-disabled') !== 'true' && !a.dataset.preparing; }""", timeout=120000, polling=250)
    r["make_invite_to_download_ready_s"] = since(t)
    t2 = time.monotonic()
    resp = await pg.request.get(await dl.get_attribute("href"))
    r["download_image_fetch_s"] = since(t2)
    r["download_image_bytes"] = len(await resp.body())
    r["invite_id"] = iid


async def preset(pg):
    r = {"flow": "preset", "look": PRESET}
    await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
    t = time.monotonic()
    await pg.click(f"[data-testid=look-tile-{PRESET}]")
    await pg.locator("[data-testid=style-step] [data-testid^=style-pairing-]").first.wait_for(timeout=60000)
    await pg.wait_for_load_state("networkidle")
    r["style_step_loading_s"] = since(t)
    await details_and_create(pg, r)
    return r


def log_lines(t_start):
    out = []
    for line in LOG.read_text(errors="ignore").splitlines()[-4000:]:
        m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+) - inspo - \w+ - (.*)", line)
        if m:
            ts = time.mktime(time.strptime(m.group(1)[:19], "%Y-%m-%d %H:%M:%S")) + int(m.group(1)[20:]) / 1000
            if ts >= t_start:
                out.append((round(ts - t_start, 1), m.group(2)[:150]))
    return out


async def inspo(pg):
    r = {"flow": "my own inspiration"}
    wall0 = time.time()
    await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
    await pg.evaluate("sessionStorage.removeItem('kk_inspo')")
    await pg.click("[data-testid=look-tab-inspiration]")
    await pg.set_input_files("[data-testid=inspo-file-input]", images())
    t = time.monotonic()
    await pg.click("[data-testid=inspo-analyze]")
    await pg.locator("[data-testid=inspo-brief]").wait_for(timeout=180000)
    r["reading_images_and_brief_s"] = since(t)
    t = time.monotonic()
    wall_gen = time.time()
    await pg.click("[data-testid=inspo-generate]")
    tiles = 'a.look-tile[data-testid^="inspo-look-"]'
    await pg.wait_for_function(f"""() => document.querySelectorAll('{tiles}').length >= 1
        || !!document.querySelector('[data-testid=inspo-failed-line]')""", timeout=400000, polling=250)
    r["first_option_on_screen_s"] = since(t)
    await pg.wait_for_function(f"""() => !document.querySelector('[data-testid=inspo-making]') && !document.querySelector('.look-tile .making')""",
                               timeout=400000, polling=250)
    r["both_options_done_s"] = since(t)
    r["options_ready"] = await pg.locator(tiles).count()
    r["backend_log"] = log_lines(wall_gen - 1)
    if not r["options_ready"]:
        return r
    t = time.monotonic()
    await pg.locator(tiles).first.click()
    await pg.locator("[data-testid=style-step] [data-testid^=style-pairing-]").first.wait_for(timeout=180000)
    await pg.wait_for_load_state("networkidle")
    r["style_step_loading_s"] = since(t)
    await details_and_create(pg, r)
    r["total_wall_s"] = round(time.time() - wall0, 1)
    return r


async def main(label, which):
    res = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        await ctx.add_init_script(f"localStorage.setItem('kk_studio_token', {json.dumps(studio_token())})")
        pg = await ctx.new_page()
        await sign_in(pg)
        for flow in ([preset, inspo] if which == "both" else [preset] if which == "preset" else [inspo]):
            try:
                res.append(await flow(pg))
            except Exception as exc:
                res.append({"flow": flow.__name__, "error": str(exc)[:300]})
            print(json.dumps(res[-1], indent=1)[:3000])
        await b.close()
    (OUT / f"{label}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "both"))
