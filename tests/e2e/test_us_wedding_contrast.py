"""Iteration 29: US wedding full flow per look x width (maker -> invite -> 3 guests -> host list/CSV), contrast per line.

Run one: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/test_us_wedding_contrast.py us-oxblood-seal 390
Writes /app/test_reports/shots/iter29/<look>_<w>/result.json. Never prints secrets. Never approves/unapproves or publishes.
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

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, sign_in  # noqa: E402
import test_indian_wedding_contrast as iw  # noqa: E402  (reuse the contrast measuring code)
from bd_helpers import api  # noqa: E402

LOOK, W = sys.argv[1], int(sys.argv[2])
H = 844 if W == 390 else 800
import os
OUT = Path(f"/app/test_reports/shots/{os.environ.get('ITER', 'iter29')}/{LOOK}_{W}")
OUT.mkdir(parents=True, exist_ok=True)
iw.OUT = OUT
R = iw.R
R.update({"look": LOOK, "width": W, "lang": "en"})
TAG = f"{LOOK.split('-')[1]}{W}"
WANT_LOOKS = {"Oxblood seal", "Stained glass", "Golden sun", "Rococo romance", "Coastal navy", "Night sky", "Lace and lilies"}
step = iw.step


async def guest(b, inv_id, gname, answer, meal_i, plus, song, measure):
    ctx = await b.new_context(viewport={"width": W, "height": H})
    pg = await ctx.new_page()
    info = None
    try:
        await pg.goto(f"{URL}/i/{inv_id}", wait_until="networkidle")
        tap = pg.locator("[data-testid=guest-opening-tap]")
        await tap.wait_for(timeout=25000)
        await pg.wait_for_timeout(1500)
        ini = await pg.locator("[data-testid=guest-seal-initials]").all_inner_texts() if await pg.locator("[data-testid=guest-seal-initials]").count() else []
        eff = await pg.evaluate("() => document.querySelector('[data-testid=guest-opening]')?.className || ''")
        await pg.screenshot(path=str(OUT / f"{gname}_opening.jpg"), quality=40, type="jpeg")
        step(f"{gname}_seal_initials_EJ", any("E&J" in t.replace("\n", "") for t in ini), f"{ini} cls={eff[:80]}")
        await tap.click(timeout=10000)
        await pg.wait_for_timeout(800)
        await pg.screenshot(path=str(OUT / f"{gname}_opening_mid.jpg"), quality=40, type="jpeg")
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
        await pg.wait_for_timeout(2500)
        step(f"{gname}_invite_opens", True)
        if measure:
            await pg.screenshot(path=str(OUT / "guest_hero.jpg"), quality=40, type="jpeg")
            info = await iw.measure_live(pg, "[data-testid=guest-hero] .art-frame", "guest_invite")
            reg = pg.locator("[data-testid=guest-registry] a")
            hot = pg.locator("[data-testid=guest-hotel] a")
            rh = await reg.get_attribute("href") if await reg.count() else None
            hh = await hot.get_attribute("href") if await hot.count() else None
            step(f"{gname}_registry_hotel_links", rh == "https://example.com/TEST_registry" and hh == "https://example.com/TEST_hotel", f"{rh} | {hh}")
            body = await pg.inner_text("body")
            step(f"{gname}_no_bring_list", "what to bring" not in body.lower() and not await pg.locator("[data-testid^=guest-bring-item-]").count(), "")
        lock = (await pg.inner_text("[data-testid=guest-lock-note]")).strip() if await pg.locator("[data-testid=guest-lock-note]").count() else ""
        step(f"{gname}_lock_note_attending", "you're attending" in lock, lock)
        await pg.locator("[data-testid=rsvp-name]").scroll_into_view_if_needed()
        answers = await pg.locator("[data-testid^=rsvp-answer-]").evaluate_all("els => els.map(e => e.dataset.testid.replace('rsvp-answer-','') + ':' + e.innerText.trim())")
        step(f"{gname}_two_answers_only", answers == ["in:attending", "out:not attending"], str(answers))
        ph = await pg.get_attribute("[data-testid=rsvp-note]", "placeholder")
        step(f"{gname}_note_placeholder", ph == "a note to the couple (optional)", str(ph))
        await pg.fill("[data-testid=rsvp-name]", gname)
        await pg.click(f"[data-testid=rsvp-answer-{answer}]")
        await pg.wait_for_timeout(300)
        if answer == "in":
            meals = await pg.locator("[data-testid^=rsvp-meal-]").all_inner_texts()
            dis = await pg.locator("[data-testid=rsvp-submit]").is_disabled()
            step(f"{gname}_meal_required", dis and meals == ["chicken", "fish", "vegetarian"], f"meals={meals} submit_disabled_before_meal={dis}")
            await pg.click(f"[data-testid=rsvp-meal-{meal_i}]")
            step(f"{gname}_submit_enabled_after_meal", not await pg.locator("[data-testid=rsvp-submit]").is_disabled())
            lbl = (await pg.inner_text("[data-testid=rsvp-plus-ones-label]")).strip() if await pg.locator("[data-testid=rsvp-plus-ones-label]").count() else ""
            if plus:
                for _ in range(3):
                    if not await pg.locator("[data-testid=rsvp-plus-plus]").is_disabled():
                        await pg.click("[data-testid=rsvp-plus-plus]")
                cnt = (await pg.inner_text("[data-testid=rsvp-plus-count]")).strip()
                step(f"{gname}_plus_capped_at_1", cnt == "+1" and await pg.locator("[data-testid=rsvp-plus-plus]").is_disabled(), f"{lbl} count={cnt}")
            if song:
                await pg.fill("[data-testid=rsvp-song-request]", song)
        else:
            step(f"{gname}_out_hides_meal", not await pg.locator("[data-testid^=rsvp-meal-]").count(), "")
        await pg.fill("[data-testid=rsvp-note]", "TEST so happy for you")
        await pg.screenshot(path=str(OUT / f"{gname}_rsvp_form.jpg"), quality=40, type="jpeg")
        await pg.click("[data-testid=rsvp-submit]")
        await pg.locator("[data-testid=rsvp-confirmation]").wait_for(timeout=20000)
        step(f"{gname}_rsvp_saved", True, (await pg.inner_text("[data-testid=rsvp-confirmation]")).replace("\n", " ")[:100])
        if answer == "in":
            await pg.wait_for_timeout(800)
            nm = await pg.locator("[data-testid=guest-place-name]").all_inner_texts()
            step(f"{gname}_exact_place_unlocked", any(f"TEST_Rosewood Hall {TAG}" in t for t in nm), str(nm))
    finally:
        await ctx.close()
    return info


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        ctx = await b.new_context(viewport={"width": W, "height": H}, accept_downloads=True)
        pg = await ctx.new_page()
        pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:160]))

        async def on_resp(r):
            if r.status >= 400 and "/api/invites" in r.url and r.request.method == "POST":
                body = await r.text()
                R["create_error"] = {"status": r.status, "response": body[:600]}
                print("CREATE ERR", r.status, body[:600])
        pg.on("response", on_resp)
        try:
            await sign_in(pg)
            await pg.goto(f"{URL}/make/us_wedding", wait_until="networkidle")
            await pg.locator("[data-testid^=look-tile-]").first.wait_for(timeout=20000)
            await pg.wait_for_timeout(1200)
            tiles = await pg.locator("[data-testid^=look-tile-]").evaluate_all(
                "els => els.map(e => [e.dataset.testid.replace('look-tile-',''), (e.getAttribute('aria-label')||e.innerText||'').trim()])")
            names = " | ".join(t[1].replace("\n", " ") for t in tiles)
            step("seven_us_looks", len(tiles) == 7 and all(n.lower() in names.lower() for n in WANT_LOOKS), f"{[t[0] for t in tiles]} :: {names[:300]}")
            await pg.screenshot(path=str(OUT / "look_grid.jpg"), quality=40, type="jpeg")
            await pg.goto(f"{URL}/make/us_wedding/{LOOK}", wait_until="networkidle")
            await pg.locator("[data-testid=field-name-a]").wait_for(timeout=20000)
            await pg.wait_for_timeout(1500)
            d0 = await pg.locator("[data-testid=style-next-button]").is_disabled()
            await pg.fill("[data-testid=field-name-a]", "Emma")
            await pg.wait_for_timeout(600)
            d1 = await pg.locator("[data-testid=style-next-button]").is_disabled()
            await pg.fill("[data-testid=field-name-b]", "James")
            await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
            step("next_needs_both_names", d0 and d1, f"empty={d0} one_name={d1}")
            await pg.wait_for_timeout(1500)
            pills = await pg.locator("[data-testid^=style-pairing-]:not([data-testid=style-pairing-hindi-note])").evaluate_all(
                "els => els.map(e => (e.getAttribute('aria-label')||'').replace('Font pairing: ',''))")
            step("six_us_pairings", sorted(pills) == sorted(["Timeless", "Editorial", "Calligraphy", "Modern serif", "Romantic", "Coastal"]), str(pills))
            ttl = await pg.evaluate("""() => [...document.querySelectorAll('[data-testid=editor-preview] .inv-title')].map(e => e.textContent.trim()).join(' ')""")
            step("preview_heading_Emma_James", re.sub(r"\s+", " ", ttl or "").strip() == "Emma & James", str(ttl))
            await pg.screenshot(path=str(OUT / "style_step.jpg"), quality=40, type="jpeg")
            await pg.click("[data-testid=style-next-button]")
            await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
            n_sw = await pg.locator("[data-testid^=field-event-switch-]").count()
            n_bring = await pg.locator("[data-testid=field-bring-input]").count()
            step("no_events_no_bring", n_sw == 0 and n_bring == 0, f"switches={n_sw} bring_input={n_bring}")
            await pg.fill("[data-testid=field-one-line]", "together with their families")
            await pg.click("[data-testid=when-quick-next-saturday]")
            if await pg.locator("[data-testid=when-quick-time-17]").count():
                await pg.click("[data-testid=when-quick-time-17]")
            await pg.wait_for_timeout(300)  # type right after the time (regression of the stale closure)
            await pg.fill("[data-testid=field-where]", f"TEST_Rosewood Hall {TAG}, 12 Elm St")
            await pg.keyboard.press("Tab")
            await pg.wait_for_timeout(1500)
            if await pg.locator("[data-testid=field-where-area]").count():
                await pg.fill("[data-testid=field-where-area]", "TEST Napa, CA")
            await pg.fill("[data-testid=field-dress-code]", "black tie optional")
            wv = await pg.input_value("[data-testid=field-where]")
            step("where_keeps_text_after_time", wv.startswith("TEST_Rosewood"), wv)
            await pg.fill("[data-testid=field-registry]", "https://example.com/TEST_registry")
            await pg.fill("[data-testid=field-hotel]", "www.example.com/TEST_hotel")
            await pg.wait_for_timeout(400)
            dis = await pg.locator("[data-testid=create-invite-button]").is_disabled()
            hint = (await pg.inner_text("[data-testid=editor-create-hint]")).strip() if await pg.locator("[data-testid=editor-create-hint]").count() else ""
            step("bad_hotel_link_blocks", dis and hint == "links need to start with https://", f"disabled={dis} hint='{hint}'")
            await pg.fill("[data-testid=field-hotel]", "http://example.com/TEST_hotel")
            await pg.wait_for_timeout(300)
            dis_h = await pg.locator("[data-testid=create-invite-button]").is_disabled()
            hint_h = (await pg.inner_text("[data-testid=editor-create-hint]")).strip() if await pg.locator("[data-testid=editor-create-hint]").count() else ""
            step("http_link_blocked", dis_h and hint_h == "links need to start with https://", f"disabled={dis_h} hint='{hint_h}'")
            await pg.fill("[data-testid=field-hotel]", "https://example.com/TEST_hotel")
            meal_in = pg.locator("[data-testid=field-carry-input]")
            step("meal_input_present", await meal_in.count() == 1, "")
            for m in ("chicken", "fish", "vegetarian"):
                await meal_in.fill(m)
                await meal_in.press("Enter")
            chips = [(await pg.locator(f"[data-testid=field-bring-item-meal-{i}]").inner_text()).strip() if await pg.locator(f"[data-testid=field-bring-item-meal-{i}]").count() else None for i in range(3)]
            step("meal_chips", chips == ["chicken", "fish", "vegetarian"], str(chips))
            await pg.click("[data-testid=plus-limit-1]")
            await pg.wait_for_timeout(800)
            step("create_enabled", not await pg.locator("[data-testid=create-invite-button]").is_disabled())
            await pg.wait_for_timeout(2500)
            await pg.screenshot(path=str(OUT / "maker.jpg"), quality=40, type="jpeg")
            await iw.measure_live(pg, "[data-testid=editor-preview] .art-frame", "maker_preview")
            await pg.click("[data-testid=create-invite-button]")
            await pg.wait_for_url("**/parties/*/out", timeout=30000)
            await pg.locator("[data-testid=share-link]").wait_for(timeout=15000)
            inv_id = pg.url.split("/parties/")[1].split("/")[0]
            R["invite_id"] = inv_id
            step("invite_created", "create_error" not in R, inv_id)
            s, pub = api("GET", f"/api/invites/{inv_id}")
            step("api_public_fields", pub.get("registry_url") == "https://example.com/TEST_registry" and pub.get("hotel_url") == "https://example.com/TEST_hotel"
                 and pub.get("meals") == ["chicken", "fish", "vegetarian"] and pub.get("plus_ones_max") == 1 and "Elm St" not in json.dumps(pub),
                 json.dumps({k: pub.get(k) for k in ("title", "registry_url", "hotel_url", "meals", "plus_ones_max", "where", "area", "when_label")})[:400])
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

            # backend RSVP rules
            s1, d1 = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_Maybe", "answer": "maybe", "plus_ones": 0})
            s2, d2 = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_NoMeal", "answer": "in", "plus_ones": 0})
            s3, d3 = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_BadMeal", "answer": "in", "meal": "steak", "plus_ones": 0})
            step("api_rejects_maybe_and_no_meal", s1 == 400 and s2 == 400 and s3 == 400, f"maybe={s1} {str(d1)[:80]} | nomeal={s2} {str(d2)[:80]} | badmeal={s3}")

            g1, g2, g3 = f"TEST_G1{TAG}", f"TEST_G2{TAG}", f"TEST_G3{TAG}"
            info = await guest(b, inv_id, g1, "in", 1, 1, "September", True)
            if info:
                iw.measure_download(img, info)
            await guest(b, inv_id, g2, "in", 2, 0, "", False)
            await guest(b, inv_id, g3, "out", None, 0, "", False)

            await pg.goto(f"{URL}/parties/{inv_id}", wait_until="networkidle")
            await pg.locator("[data-testid=host-meal-counts]").wait_for(timeout=20000)
            mc = (await pg.inner_text("[data-testid=host-meal-counts]")).replace("\n", " ")
            fish = (await pg.inner_text("[data-testid=host-meal-fish]")).strip() if await pg.locator("[data-testid=host-meal-fish]").count() else ""
            veg = (await pg.inner_text("[data-testid=host-meal-vegetarian]")).strip() if await pg.locator("[data-testid=host-meal-vegetarian]").count() else ""
            step("host_meal_counts", fish == "fish: 1" and veg == "vegetarian: 1" and not await pg.locator("[data-testid=host-meal-chicken]").count(), f"{mc} || {fish} | {veg}")
            R["host_meal_counts_text"] = mc
            rows = await pg.locator("[data-testid^=host-guest-]:not([data-testid^=host-guest-group])").all_inner_texts()
            lo = [r.lower().replace("\n", " ") for r in rows]
            ok = any(g1.lower() in r and "meal: fish" in r and "song: september" in r for r in lo) and any(g2.lower() in r and "meal: vegetarian" in r for r in lo) and any(g3.lower() in r for r in lo)
            step("host_rows_meal_song", ok, " || ".join(lo)[:400])
            gap = await pg.evaluate("""() => { const c = document.querySelector('[data-testid=host-meal-counts]'); const t = document.querySelector('.h-group-title');
                if (!c || !t) return null; return t.getBoundingClientRect().top - c.getBoundingClientRect().bottom; }""")
            step("fix3_gap_counts_to_group_title", gap is not None and gap >= 16, f"gap={gap}px")
            await pg.locator("[data-testid=host-meal-counts]").scroll_into_view_if_needed()
            await pg.screenshot(path=str(OUT / "host_guest_list.jpg"), quality=40, type="jpeg")
            async with pg.expect_download(timeout=30000) as d:
                await pg.click("[data-testid=host-export-csv]")
            path = await (await d.value).path()
            crow = list(csv.DictReader(io.StringIO(Path(path).read_text(encoding="utf-8-sig"))))
            got = {r["name"]: (r.get("answer"), r.get("meal"), r.get("song request"), r.get("plus ones")) for r in crow}
            step("csv_meal_song", crow and "meal" in crow[0] and "song request" in crow[0] and got.get(g1) == ("I'm in", "fish", "September", "1")
                 and got.get(g2, ("",) * 3)[1] == "vegetarian" and g3 in got, json.dumps(got)[:300])
        except Exception as e:  # noqa: BLE001
            step("exception", False, repr(e)[:300])
            await pg.screenshot(path=str(OUT / "error.jpg"), quality=40, type="jpeg")
        finally:
            (OUT / "result.json").write_text(json.dumps(R, indent=1, ensure_ascii=False))
            await ctx.close()
            await b.close()


if __name__ == "__main__":
    asyncio.run(main())
