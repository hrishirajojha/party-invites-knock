"""Iteration 28: Indian wedding full flow per look x width (maker -> invite -> 2 guests -> host list/CSV), contrast per line.

Run one: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/test_indian_wedding_contrast.py iw-palace-scroll 390 hi
(3rd arg 'hi' = Hindi names आशा & रवि, else 'en' = Asha & Ravi). Writes /app/test_reports/shots/iter28/<look>_<w>/result.json.
Never prints secrets. Never approves/unapproves or publishes.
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

LOOK, W, LANG = sys.argv[1], int(sys.argv[2]), (sys.argv[3] if len(sys.argv) > 3 else "en")
H = 844 if W == 390 else 800
import os
OUT = Path(f"/app/test_reports/shots/{os.environ.get('ITER', 'iter28')}/{LOOK}_{W}")
OUT.mkdir(parents=True, exist_ok=True)
R = {"look": LOOK, "width": W, "lang": LANG, "steps": {}, "contrast": {}}
TAG = f"{LOOK.split('-')[1]}{W}"
NA, NB = ("आशा", "रवि") if LANG == "hi" else ("Asha", "Ravi")
EV = {"mehendi": (f"TEST_Rose Courtyard {TAG}, 4 Mall Road", "TEST Civil Lines, Jaipur", "green or yellow", "this-saturday", 20),
      "wedding": (f"TEST_Palace Lawn {TAG}, 9 Fort Road", "TEST Amer, Jaipur", "festive, no white", "next-saturday", 19)}
WORKAROUND = "--workaround" in sys.argv  # iter30: off by default (blocker fixed)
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
      return { kind, text: e.textContent, color: getComputedStyle(e).color, font: getComputedStyle(e).fontFamily,
               r: [b.left - fr.left, b.top - fr.top, b.width, b.height] }; }) }; }"""


async def measure_live(pg, frame_sel, name):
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
        c = ratio(lum(crop.reshape(-1, 3)), lum(np.array(parse_rgb(ln["color"]))))
        res.append({"kind": ln["kind"], "text": ln["text"][:40], "font": ln["font"][:40], "p5": round(float(np.percentile(c, 5)), 2),
                    "min": round(float(c.min()), 2), "median": round(float(np.median(c)), 2),
                    "pass": bool(np.percentile(c, 5) >= NEED.get(ln["kind"], 4.5))})
    R["contrast"][name] = res
    for x in res:
        print(f"   contrast {name} {x['kind']:5} '{x['text']}' font={x['font']} p5={x['p5']} min={x['min']} med={x['median']} need {NEED.get(x['kind'])} -> {'PASS' if x['pass'] else 'FAIL'}", flush=True)
    return info


def measure_download(img_bytes, info, name="download"):
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    arr = np.asarray(im)
    fx, fy = im.width / info["frame"][2], im.height / info["frame"][3]
    res = []
    for ln in info["lines"]:
        x, y, w, h = ln["r"]
        box = (int(x * fx), int(y * fy), int((x + w) * fx), int((y + h) * fy))
        crop = arr[box[1]:box[3], box[0]:box[2]]
        c = ratio(lum(crop.reshape(-1, 3).astype(float)), lum(np.array(parse_rgb(ln["color"])))).reshape(crop.shape[:2])
        bgmask = np.asarray(Image.fromarray(((c < 2.0) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) == 0
        bg = c[bgmask]
        if bg.size < 50:
            res.append({"kind": ln["kind"], "text": ln["text"][:40], "error": "no background pixels found", "pass": False})
            continue
        p5 = float(np.percentile(bg, 5))
        res.append({"kind": ln["kind"], "text": ln["text"][:40], "p5": round(p5, 2), "median": round(float(np.median(bg)), 2),
                    "text_frac": round(float(1 - bgmask.mean()), 2), "pass": bool(p5 >= NEED.get(ln["kind"], 4.5))})
        Image.fromarray(crop).save(OUT / f"dl_{len(res)}_{ln['kind']}.png")
    R["contrast"][name] = res
    for x in res:
        print(f"   contrast {name} {x['kind']:5} '{x['text']}' {x} -> {'PASS' if x['pass'] else 'FAIL'}", flush=True)


async def guest(b, inv_id, gname, events, side, plus, measure):
    ctx = await b.new_context(viewport={"width": W, "height": H})
    pg = await ctx.new_page()
    info = None
    try:
        await pg.goto(f"{URL}/i/{inv_id}", wait_until="networkidle")
        tap = pg.locator("[data-testid=guest-opening-tap]")
        await tap.wait_for(timeout=25000)
        eff = await pg.evaluate("() => document.querySelector('[data-testid=guest-opening]')?.className || ''")
        await pg.screenshot(path=str(OUT / f"{gname}_opening.jpg"), quality=40, type="jpeg")
        step(f"{gname}_opening_doors", "fx-doors" in eff or "door" in eff, eff[:120])
        await tap.click(timeout=10000)
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
        await pg.wait_for_timeout(2500)
        if measure:
            await pg.screenshot(path=str(OUT / "guest_hero.jpg"), quality=40, type="jpeg")
            info = await measure_live(pg, "[data-testid=guest-hero] .art-frame", "guest_invite")
        body = await pg.inner_text("body")
        for k, (exact, area, dress, _, _) in EV.items():
            loc = pg.locator(f"[data-testid=guest-event-{k}]")
            t = (await loc.inner_text()).replace("\n", " ") if await loc.count() else ""
            step(f"{gname}_event_row_{k}", area in t and "unlocks" in t and dress in t and exact.split(",")[0] not in body, t[:160])
        await pg.locator("[data-testid=rsvp-name]").scroll_into_view_if_needed()
        ph = await pg.get_attribute("[data-testid=rsvp-note]", "placeholder")
        step(f"{gname}_note_placeholder", ph == "a note to the couple (optional)", str(ph))
        await pg.fill("[data-testid=rsvp-name]", gname)
        for k in events:
            await pg.click(f"[data-testid=rsvp-event-{k}]")
        sub_dis = await pg.locator("[data-testid=rsvp-submit]").is_disabled()
        step(f"{gname}_side_required", sub_dis, f"submit disabled before side={sub_dis}")
        await pg.click(f"[data-testid=rsvp-side-{side}]")
        for _ in range(plus):
            await pg.click("[data-testid=rsvp-plus-plus]")
        if plus:
            for _ in range(2):  # try past the limit of 2
                if not await pg.locator("[data-testid=rsvp-plus-plus]").is_disabled():
                    await pg.click("[data-testid=rsvp-plus-plus]")
            capped = await pg.locator("[data-testid=rsvp-plus-plus]").is_disabled()
            cnt = (await pg.inner_text("[data-testid=rsvp-plus-count]")).strip()
            step(f"{gname}_plus_capped_at_2", capped and cnt == "+2", f"count={cnt} disabled={capped}")
            for _ in range(2 - plus):
                await pg.click("[data-testid=rsvp-plus-minus]")
        await pg.fill("[data-testid=rsvp-note]", "TEST so happy for you")
        await pg.screenshot(path=str(OUT / f"{gname}_rsvp_form.jpg"), quality=40, type="jpeg")
        await pg.click("[data-testid=rsvp-submit]")
        await pg.locator("[data-testid=rsvp-confirmation]").wait_for(timeout=20000)
        await pg.wait_for_timeout(1000)
        for k, (exact, *_rest) in EV.items():
            t = await pg.inner_text(f"[data-testid=guest-event-{k}]")
            shown = exact.split(",")[0] in t
            step(f"{gname}_exact_{k}_{'shown' if k in events else 'hidden'}", shown == (k in events), t.replace("\n", " ")[:140])
        await pg.screenshot(path=str(OUT / f"{gname}_after.jpg"), quality=40, type="jpeg")
    finally:
        await ctx.close()
    return info


async def fill_event(pg, k):
    exact, area, dress, day, hour = EV[k]
    sec = pg.locator(f"[data-testid=field-event-{k}]")
    await sec.locator(f"[data-testid=when-quick-{day}]").click()
    if await sec.locator(f"[data-testid=when-quick-time-{hour}]").count():
        await sec.locator(f"[data-testid=when-quick-time-{hour}]").click()
    await pg.wait_for_timeout(400)  # the time ruler animates; typing the place during it loses the place (stale events closure)
    await sec.locator("[data-testid=field-where]").fill(exact)
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(1200)
    if await sec.locator("[data-testid=field-where-area]").count():
        await sec.locator("[data-testid=field-where-area]").fill(area)
    await sec.locator(f"[data-testid=field-event-dress-{k}]").fill(dress)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        ctx = await b.new_context(viewport={"width": W, "height": H}, accept_downloads=True)
        pg = await ctx.new_page()
        pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:160]))

        async def on_resp(r):
            if r.status == 422 and "/api/invites" in r.url:
                body = await r.text()
                R["create_422"] = {"response": body[:600], "request": (r.request.post_data or "")[:1500]}
                print("422 BODY:", body[:600], "\nREQ:", (r.request.post_data or "")[:1500])
        pg.on("response", on_resp)

        async def patch_create(route):
            # WORKAROUND for the 422 blocker: the wedding branch sends registry_url/hotel_url as "" (backend wants https or null)
            req = route.request
            if req.method == "POST" and WORKAROUND:
                d = json.loads(req.post_data or "{}")
                f = d.get("fields", {})
                for k in ("registry_url", "hotel_url"):
                    if f.get(k) == "":
                        f[k] = None
                R["workaround_applied"] = True
                return await route.continue_(post_data=json.dumps(d))
            await route.continue_()
        await pg.route(re.compile(r".*/api/invites$"), patch_create)
        try:
            await sign_in(pg)
            await pg.goto(f"{URL}/make/indian_wedding/{LOOK}", wait_until="networkidle")
            await pg.wait_for_timeout(2000)
            step("maker_direct_url_no_redirect", f"/make/indian_wedding/{LOOK}" in pg.url, pg.url)
            await pg.locator("[data-testid=field-name-a]").wait_for(timeout=20000)
            await pg.fill("[data-testid=field-name-a]", NA)
            await pg.wait_for_timeout(500)
            one_name_next = not await pg.locator("[data-testid=style-next-button]").is_disabled()
            R["one_name_next_enabled"] = one_name_next
            print("   info: next enabled with only the first name =", one_name_next)
            await pg.fill("[data-testid=field-name-b]", NB)
            await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
            await pg.wait_for_timeout(1500)
            pills = await pg.locator("[data-testid^=style-pairing-]:not([data-testid=style-pairing-hindi-note])").evaluate_all(
                "els => els.map(e => (e.getAttribute('aria-label')||'').replace('Font pairing: ',''))")
            step("six_indian_pairings", sorted(pills) == sorted(["Royal", "Classic", "Flowing script", "Regal serif", "Folk", "Modern"]), str(pills))
            if await pg.locator("[data-testid=style-pairing-hindi-note]").count():
                print("   hindi note:", (await pg.inner_text("[data-testid=style-pairing-hindi-note]"))[:140])
            ttl = await pg.evaluate("""() => { const e = document.querySelector('[data-testid=editor-preview] .inv-title') ||
                [...document.querySelectorAll('[data-testid=editor-preview] .inv-text')][0];
                return e ? [e.textContent, getComputedStyle(e).fontFamily] : null; }""")
            step("preview_heading_A_and_B", ttl and ttl[0].strip().replace("\n", " ") in (f"{NA} & {NB}",) or (ttl and NA in ttl[0] and NB in ttl[0] and "&" in ttl[0]), str(ttl))
            if LANG == "hi":
                ok = ttl and re.search(r"[\u0900-\u097F]", ttl[0]) and any(f in ttl[1] for f in ("Devanagari", "Hind", "Yatra", "Martel", "Tiro", "Rozha", "Kalam", "Poppins", "Mukta", "Laila", "Eczar", "Amita"))
                step("hindi_devanagari_font", ok, str(ttl))
            await pg.screenshot(path=str(OUT / "style_step.jpg"), quality=40, type="jpeg")
            await pg.click("[data-testid=style-next-button]")
            await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
            await pg.fill("[data-testid=field-one-line]", "with the blessings of our families")
            dis0 = await pg.locator("[data-testid=create-invite-button]").is_disabled()
            for k in EV:
                await pg.click(f"[data-testid=field-event-switch-{k}]")
            sw = await pg.locator("[data-testid^=field-event-switch-]").evaluate_all("els => els.map(e => e.dataset.testid.split('-').pop() + ':' + e.getAttribute('aria-checked'))")
            step("five_event_switches", len(sw) == 5, str(sw))
            dis1 = await pg.locator("[data-testid=create-invite-button]").is_disabled()
            await fill_event(pg, "mehendi")
            dis2 = await pg.locator("[data-testid=create-invite-button]").is_disabled()
            await fill_event(pg, "wedding")
            await pg.click("[data-testid=plus-limit-2]")
            await pg.wait_for_timeout(800)
            dis3 = await pg.locator("[data-testid=create-invite-button]").is_disabled()
            ids = await pg.evaluate("""() => ({ dup: document.querySelectorAll('#f-where').length,
                m: document.querySelector('#f-where-mehendi')?.getAttribute('aria-label'), w: document.querySelector('#f-where-wedding')?.getAttribute('aria-label'),
                mv: document.querySelector('#f-where-mehendi')?.value, wv: document.querySelector('#f-where-wedding')?.value,
                allIds: [...document.querySelectorAll('[id]')].map(e => e.id).filter((v, i, a) => a.indexOf(v) !== i) })""")
            step("fix2_where_ids_labels", ids["dup"] == 0 and ids["m"] == "Mehendi place" and ids["w"] == "Wedding place" and not ids["allIds"]
                 and (ids["mv"] or "").startswith("TEST_Rose") and (ids["wv"] or "").startswith("TEST_Palace"), json.dumps(ids, ensure_ascii=False))
            step("create_gate", dis0 and dis1 and dis2 and not dis3, f"no-events={dis0} switched-empty={dis1} mehendi-only-filled={dis2} all-filled={dis3}")
            await pg.wait_for_timeout(2500)
            await pg.screenshot(path=str(OUT / "maker.jpg"), quality=40, type="jpeg")
            await measure_live(pg, "[data-testid=editor-preview] .art-frame", "maker_preview")
            await pg.click("[data-testid=create-invite-button]")
            await pg.wait_for_url("**/parties/*/out", timeout=30000)
            await pg.locator("[data-testid=share-link]").wait_for(timeout=15000)
            inv_id = pg.url.split("/parties/")[1].split("/")[0]
            R["invite_id"] = inv_id
            step("invite_created", True, inv_id)
            with urllib.request.urlopen(urllib.request.Request(f"{URL}/api/invites/{inv_id}", headers={"User-Agent": "kk-e2e"}), timeout=30) as r:
                pub = json.load(r)
            evs = {e["key"]: e for e in pub.get("events") or []}
            leak = any(EV[k][0].split(",")[0] in json.dumps(pub) for k in EV)
            step("api_events_hide_exact", set(evs) == set(EV) and not leak and all(evs[k].get("where") in (None, "") and evs[k].get("area") == EV[k][1] for k in EV)
                 and pub.get("plus_ones_max") == 2, json.dumps({k: {x: v.get(x) for x in ("where", "area", "dress", "when_label")} for k, v in evs.items()}, ensure_ascii=False)[:300])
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

            g1, g2 = f"TEST_GuestA{TAG}", f"TEST_GuestB{TAG}"
            info = await guest(b, inv_id, g1, ["wedding"], "bride", 1, True)
            if info:
                measure_download(img, info)
            await guest(b, inv_id, g2, ["mehendi", "wedding"], "groom", 0, False)

            await pg.goto(f"{URL}/parties/{inv_id}", wait_until="networkidle")
            await pg.locator("[data-testid=host-wedding-counts]").wait_for(timeout=20000)
            m = (await pg.inner_text("[data-testid=host-event-count-mehendi]")).strip()
            wd = (await pg.inner_text("[data-testid=host-event-count-wedding]")).strip()
            sd = (await pg.inner_text("[data-testid=host-side-counts]")).strip()
            step("host_event_counts", "Mehendi: 1 coming" in m and "Wedding: 3 coming" in wd, f"{m} | {wd}")
            step("host_side_counts", "bride's side: 2" in sd and "groom's side: 1" in sd, sd)
            rows = await pg.locator("[data-testid^=host-guest-]:not([data-testid^=host-guest-group])").all_inner_texts()
            rt = " || ".join(r.replace("\n", " ") for r in rows)
            lo = [r.lower() for r in rows]
            ok = any(g1.lower() in r and "bride's side" in r and "wedding" in r and "mehendi" not in r for r in lo) and \
                any(g2.lower() in r and "groom's side" in r and "mehendi, wedding" in r for r in lo)
            step("host_rows_side_events", ok, rt[:300])
            gap = await pg.evaluate("""() => { const c = document.querySelector('[data-testid=host-wedding-counts]'); const t = document.querySelector('.h-group-title');
                if (!c || !t) return null; return t.getBoundingClientRect().top - c.getBoundingClientRect().bottom; }""")
            step("fix3_gap_counts_to_group_title", gap is not None and gap >= 16, f"gap={gap}px")
            await pg.locator("[data-testid=host-wedding-counts]").scroll_into_view_if_needed()
            await pg.screenshot(path=str(OUT / "host_guest_list.jpg"), quality=40, type="jpeg")
            async with pg.expect_download(timeout=30000) as d:
                await pg.click("[data-testid=host-export-csv]")
            path = await (await d.value).path()
            crow = list(csv.DictReader(io.StringIO(Path(path).read_text(encoding="utf-8-sig"))))
            got = {r["name"]: (r.get("side"), r.get("events")) for r in crow}
            step("csv_side_events", crow and "side" in crow[0] and "events" in crow[0] and g1 in got and g2 in got, json.dumps(got)[:300])
        except Exception as e:  # noqa: BLE001
            step("exception", False, repr(e)[:300])
            await pg.screenshot(path=str(OUT / "error.jpg"), quality=40, type="jpeg")
        finally:
            (OUT / "result.json").write_text(json.dumps(R, indent=1, ensure_ascii=False))
            await ctx.close()
            await b.close()


if __name__ == "__main__":
    asyncio.run(main())
