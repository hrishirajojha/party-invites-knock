"""Iteration 26: outdoor party full flow per look x width, with contrast measured behind each text line.

Run one: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/test_outdoor_rides_contrast.py op-poolside-ticket 390
Writes /app/test_reports/shots/iter26/<look>_<w>/result.json. Never prints secrets. Never approves/unapproves or publishes.
"""
import asyncio
import csv
import io
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, sign_in  # noqa: E402

LOOK, W = sys.argv[1], int(sys.argv[2])
H = 844 if W == 390 else 800
import os
OUT = Path(f"/app/test_reports/shots/{os.environ.get('ITER', 'iter26')}/{LOOK}_{W}")
OUT.mkdir(parents=True, exist_ok=True)
R = {"look": LOOK, "width": W, "steps": {}, "contrast": {}}
TAG = f"{LOOK.split('-')[1]}{W}"
EXACT = f"TEST_Lakeside Lawn {TAG}, 12 Lake Road"
AREA = "TEST Lakeside, Pune"
CARRY = ["sunscreen", "a blanket", "water bottle"]
NEED = {"title": 7.0, "line": 4.5, "meta": 4.5}


def step(k, ok, info=""):
    R["steps"][k] = {"pass": bool(ok), "info": info}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {info}", flush=True)


def lum(rgb):
    c = np.asarray(rgb, dtype=float) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def ratio(la, lb):
    hi, lo = np.maximum(la, lb), np.minimum(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def parse_rgb(s):
    if s.startswith("#"):
        s = s.lstrip("#")
        return [int(s[i:i + 2], 16) for i in (0, 2, 4)]
    return [int(float(x)) for x in re.findall(r"[\d.]+", s)[:3]]


LINES_JS = """(frame) => { const fr = frame.getBoundingClientRect();
  return { frame: [fr.left, fr.top, fr.width, fr.height],
    lines: [...frame.querySelectorAll('.inv-text')].filter(e => e.textContent.trim()).map(e => {
      const rg = document.createRange(); rg.selectNodeContents(e); const b = rg.getBoundingClientRect();
      const kind = [...e.classList].find(c => c.startsWith('inv-') && c !== 'inv-text').slice(4);
      return { kind, text: e.textContent, color: getComputedStyle(e).color, op: getComputedStyle(e).opacity,
               r: [b.left - fr.left, b.top - fr.top, b.width, b.height] }; }) }; }"""


async def measure_live(pg, frame_sel, name):
    """Hide the text (keep layout), screenshot the frame, compare text colour with the pixels behind each line."""
    frame = pg.locator(frame_sel).first
    await frame.scroll_into_view_if_needed()
    await pg.wait_for_timeout(1500)
    info = await frame.evaluate(LINES_JS)
    await frame.screenshot(path=str(OUT / f"{name}_text.png"))
    await pg.add_style_tag(content=".inv-text{color:transparent!important;text-shadow:none!important} #kk-hide{}")
    await pg.wait_for_timeout(300)
    await frame.screenshot(path=str(OUT / f"{name}_bare.png"))
    await pg.evaluate("document.querySelectorAll('style').forEach(s => s.textContent.includes('#kk-hide') && s.remove())")
    bare = np.asarray(Image.open(OUT / f"{name}_bare.png").convert("RGB"))
    res = []
    for ln in info["lines"]:
        x, y, w, h = [int(round(v)) for v in ln["r"]]
        crop = bare[max(0, y):max(0, y) + max(1, h), max(0, x):max(0, x) + max(1, w)]
        tl = lum(np.array(parse_rgb(ln["color"])))
        c = ratio(lum(crop.reshape(-1, 3)), tl)
        res.append({"kind": ln["kind"], "text": ln["text"][:40], "color": ln["color"], "p5": round(float(np.percentile(c, 5)), 2),
                    "min": round(float(c.min()), 2), "median": round(float(np.median(c)), 2),
                    "pass": bool(np.percentile(c, 5) >= NEED.get(ln["kind"], 4.5))})
    R["contrast"][name] = res
    for x in res:
        print(f"   contrast {name} {x['kind']:5} '{x['text']}' p5={x['p5']} min={x['min']} med={x['median']} need {NEED.get(x['kind'])} -> {'PASS' if x['pass'] else 'FAIL'}", flush=True)
    return info


def measure_download(img_bytes, info, name="download"):
    """Downloaded 1080x1920 image: line boxes scaled from the guest page frame; glyph pixels masked out by colour and dilated."""
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    arr = np.asarray(im)
    fx, fy = im.width / info["frame"][2], im.height / info["frame"][3]
    res = []
    for ln in info["lines"]:
        x, y, w, h = ln["r"]
        box = (int(x * fx), int(y * fy), int((x + w) * fx), int((y + h) * fy))
        crop = arr[box[1]:box[3], box[0]:box[2]]
        tl = lum(np.array(parse_rgb(ln["color"])))
        c = ratio(lum(crop.reshape(-1, 3).astype(float)), tl).reshape(crop.shape[:2])
        text = Image.fromarray(((c < 2.0) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
        bgmask = np.asarray(text) == 0
        bg = c[bgmask]
        frac = 1 - bgmask.mean()
        if bg.size < 50:
            res.append({"kind": ln["kind"], "text": ln["text"][:40], "error": "no background pixels found", "pass": False})
            continue
        p5 = float(np.percentile(bg, 5))
        res.append({"kind": ln["kind"], "text": ln["text"][:40], "p5": round(p5, 2), "median": round(float(np.median(bg)), 2),
                    "text_frac": round(float(frac), 2), "pass": bool(p5 >= NEED.get(ln["kind"], 4.5))})
        Image.fromarray(crop).save(OUT / f"dl_{len(res)}_{ln['kind']}.png")
    R["contrast"][name] = res
    for x in res:
        print(f"   contrast {name} {x['kind']:5} '{x['text']}' {x} -> {'PASS' if x['pass'] else 'FAIL'}", flush=True)


async def guest(b, inv_id, gname, ride, measure):
    ctx = await b.new_context(viewport={"width": W, "height": H})
    pg = await ctx.new_page()
    try:
        await pg.goto(f"{URL}/i/{inv_id}", wait_until="networkidle")
        await pg.locator("[data-testid=guest-open-button], [data-testid=guest-opening-tap]").first.click(timeout=25000)
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=20000)
        await pg.wait_for_timeout(2500)
        if measure:
            await pg.screenshot(path=str(OUT / "guest_hero.jpg"), quality=40, type="jpeg")
            info = await measure_live(pg, "[data-testid=guest-hero] .art-frame", "guest_invite")
        body = await pg.inner_text("body")
        locked = await pg.locator("[data-testid=guest-where-locked]").count()
        area = (await pg.inner_text("[data-testid=guest-where-area]")).strip() if await pg.locator("[data-testid=guest-where-area]").count() else ""
        step(f"{gname}_area_shown_exact_hidden", locked and area == AREA and "12 Lake Road" not in body, f"area='{area}' exact_in_body={'12 Lake Road' in body}")
        carry = await pg.locator("[data-testid=guest-carry] li").all_inner_texts() if await pg.locator("[data-testid=guest-carry]").count() else []
        step(f"{gname}_carry_list", carry == CARRY, str(carry))
        await pg.locator("[data-testid=rsvp-name]").scroll_into_view_if_needed()
        await pg.fill("[data-testid=rsvp-name]", gname)
        await pg.click("[data-testid=rsvp-answer-in]")
        label = (await pg.inner_text("[data-testid=rsvp-plus-ones-label]")).strip() if await pg.locator("[data-testid=rsvp-plus-ones-label]").count() else ""
        await pg.click("[data-testid=rsvp-plus-plus]")
        await pg.click("[data-testid=rsvp-plus-plus]")
        capped = await pg.locator("[data-testid=rsvp-plus-plus]").is_disabled()  # limit is 2: no third tap
        count = (await pg.inner_text("[data-testid=rsvp-plus-count]")).strip()
        step(f"{gname}_plus_ones_capped", count == "+2" and "up to 2" in label and capped, f"label='{label}' count={count} plus_disabled={capped}")
        if gname.endswith("2"):
            await pg.click("[data-testid=rsvp-plus-minus]")
            await pg.click("[data-testid=rsvp-plus-minus]")
        await pg.click(f"[data-testid=guest-ride-{ride}]")
        pressed = await pg.get_attribute(f"[data-testid=guest-ride-{ride}]", "aria-pressed")
        step(f"{gname}_ride_{ride}_selected", pressed == "true", f"aria-pressed={pressed}")
        await pg.screenshot(path=str(OUT / f"{gname}_rsvp_form.jpg"), quality=40, type="jpeg")
        await pg.click("[data-testid=rsvp-submit]")
        await pg.locator("[data-testid=rsvp-confirmation]").wait_for(timeout=20000)
        await pg.wait_for_timeout(800)
        exact = (await pg.inner_text("[data-testid=guest-place-name]")).strip() if await pg.locator("[data-testid=guest-place-name]").count() else ""
        step(f"{gname}_exact_place_after_in", "12 Lake Road" in exact, f"place='{exact}'")
        await pg.screenshot(path=str(OUT / f"{gname}_after.jpg"), quality=40, type="jpeg")
        return info if measure else None
    finally:
        await ctx.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        ctx = await b.new_context(viewport={"width": W, "height": H}, accept_downloads=True)
        pg = await ctx.new_page()
        pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:160]))
        try:
            await sign_in(pg)
            await pg.goto(f"{URL}/", wait_until="networkidle")
            await pg.click("[data-testid=occasion-card-outdoor_party]")
            await pg.wait_for_url("**/make/outdoor_party", timeout=15000)
            tile = pg.locator(f"[data-testid=look-tile-{LOOK}]")
            await tile.wait_for(timeout=20000)
            step("look_in_pick_a_look", True, LOOK)
            await tile.click()
            await pg.locator("[data-testid=field-party-name]").wait_for(timeout=20000)
            await pg.fill("[data-testid=field-party-name]", f"TEST_Sun Day {TAG}")
            await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
            await pg.click("[data-testid=style-next-button]")
            await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
            await pg.fill("[data-testid=field-one-line]", "bring your sunniest smile")
            await pg.click("[data-testid=when-quick-next-saturday]")
            if await pg.locator("[data-testid=when-quick-time-20]").count():
                await pg.click("[data-testid=when-quick-time-20]")
            await pg.fill("[data-testid=field-where]", EXACT)
            await pg.keyboard.press("Tab")
            await pg.wait_for_timeout(1500)
            await pg.fill("[data-testid=field-where-area]", AREA)
            for item in CARRY:
                await pg.fill("[data-testid=field-carry-input]", item)
                await pg.click("[data-testid=field-carry-add]")
            await pg.click("[data-testid=plus-limit-2]")
            step("maker_fields_filled", await pg.input_value("[data-testid=field-where-area]") == AREA,
                 f"where='{await pg.input_value('[data-testid=field-where]')}'")
            await pg.wait_for_timeout(2500)  # server layout for the preview
            await pg.screenshot(path=str(OUT / "maker.jpg"), quality=40, type="jpeg")
            await measure_live(pg, "[data-testid=editor-preview] .art-frame", "maker_preview")
            await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
            await pg.click("[data-testid=create-invite-button]")
            await pg.wait_for_url("**/parties/*/out", timeout=30000)
            await pg.locator("[data-testid=share-link]").wait_for(timeout=15000)
            inv_id = pg.url.split("/parties/")[1].split("/")[0]
            R["invite_id"] = inv_id
            step("invite_sent_link_shown", True, inv_id + " " + (await pg.inner_text("[data-testid=share-link]")).strip()[:80])
            # the public API must not leak the exact place before "I'm in"
            with urllib.request.urlopen(urllib.request.Request(f"{URL}/api/invites/{inv_id}", headers={"User-Agent": "kk-e2e"}), timeout=30) as r:
                pub = json.load(r)
            step("api_hides_exact_place", pub["where"] is None and pub["place"] is None and pub["area"] == AREA and "12 Lake Road" not in json.dumps(pub)
                 and pub["carry"] == CARRY and pub["plus_ones_max"] == 2, f"where={pub['where']} area={pub['area']} carry={pub['carry']}")
            dl = pg.locator("[data-testid=share-download-image]")
            t0 = time.monotonic()
            while time.monotonic() - t0 < 90 and await dl.evaluate("e => e.tagName") != "A":
                await pg.wait_for_timeout(500)
            href = await dl.get_attribute("href")
            with urllib.request.urlopen(urllib.request.Request(href, headers={"User-Agent": "kk-e2e"}), timeout=90) as r:
                img = r.read()
                ctype = r.headers.get("Content-Type")
            (OUT / "download.jpg").write_bytes(img)
            step("download_image", ctype.startswith("image/") and len(img) > 10000, f"{ctype} {len(img)}B")

            info = await guest(b, inv_id, f"TEST_Guest{TAG}1", "need", True)
            measure_download(img, info)
            await guest(b, inv_id, f"TEST_Guest{TAG}2", "offer", False)

            await pg.goto(f"{URL}/parties/{inv_id}", wait_until="networkidle")
            await pg.locator("[data-testid=host-rides]").wait_for(timeout=20000)
            rides = await pg.inner_text("[data-testid=host-rides]")
            ok = f"need a ride: TEST_Guest{TAG}1" in rides and f"can offer a ride: TEST_Guest{TAG}2" in rides
            step("host_ride_lists", ok, rides.replace("\n", " | "))
            notes = await pg.locator("[data-testid^=host-ride-]:not([data-testid=host-rides])").all_inner_texts()
            step("host_ride_note_per_row", sorted(notes) == ["can offer a ride", "needs a ride"], str(notes))
            top = await pg.evaluate("""() => { const r = document.querySelector('[data-testid=host-rides]').getBoundingClientRect().top;
                const g = document.querySelector('[data-testid^=host-guest-group-]').getBoundingClientRect().top; return [r, g]; }""")
            step("ride_lists_above_guest_rows", top[0] < top[1], str(top))
            await pg.locator("[data-testid=host-rides]").scroll_into_view_if_needed()
            await pg.screenshot(path=str(OUT / "host_guest_list.jpg"), quality=40, type="jpeg")
            async with pg.expect_download(timeout=30000) as d:
                await pg.click("[data-testid=host-export-csv]")
            path = await (await d.value).path()
            rows = list(csv.DictReader(io.StringIO(Path(path).read_text(encoding="utf-8-sig"))))
            got = {r["name"]: r.get("ride") for r in rows}
            step("csv_ride_column", "ride" in (rows[0].keys() if rows else []) and got.get(f"TEST_Guest{TAG}1") == "needs a ride"
                 and got.get(f"TEST_Guest{TAG}2") == "can offer a ride", str(got))
        except Exception as e:  # noqa: BLE001
            step("exception", False, repr(e)[:300])
            await pg.screenshot(path=str(OUT / "error.jpg"), quality=40, type="jpeg")
        finally:
            (OUT / "result.json").write_text(json.dumps(R, indent=1))
            await ctx.close()
            await b.close()


if __name__ == "__main__":
    asyncio.run(main())
