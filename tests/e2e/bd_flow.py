"""Birthday host flow (signed in) then guest checks at 390 and 1280. Needs bd-candle-glow + the test cake approved.
Run: python3 bd_flow.py   (writes artifacts/bd/flow.json)"""
import asyncio
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, "/app/tests/e2e")
from bd_helpers import URL  # noqa: E402
from test_inspiration_path import browser_path, sign_in  # noqa: E402

OUT = Path("/app/tests/e2e/artifacts/bd"); OUT.mkdir(parents=True, exist_ok=True)
R = {}
GIFTS = "no gifts please"
TAG = str(int(time.time()))[-5:]


def step(k, ok, info=""):
    R[k] = {"ok": bool(ok), "info": info}; print(("PASS " if ok else "FAIL ") + k, info, flush=True)


async def preview_text(pg):
    await pg.wait_for_timeout(2500)
    return (await pg.inner_text("[data-testid=editor-preview]")).replace("\n", " ")


async def host(b):
    ctx = await b.new_context(viewport={"width": 1280, "height": 800}); pg = await ctx.new_page()
    pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:160]))
    await sign_in(pg)
    await pg.goto(URL + "/", wait_until="networkidle")
    card = pg.locator("[data-testid=occasion-card-birthday]")
    await card.wait_for(timeout=15000); await pg.wait_for_timeout(1000)
    step("home_birthday_card_is_link", await card.evaluate("e => e.tagName") == "A")
    await card.click(); await pg.wait_for_url("**/make/birthday", timeout=15000)
    await pg.wait_for_timeout(2000)
    tiles = await pg.evaluate("() => [...document.querySelectorAll('[data-testid^=look-tile-]')].map(e => e.dataset.testid)")
    step("birthday_picklook_only_candle_glow", tiles == ["look-tile-bd-candle-glow"], str(tiles))
    await pg.screenshot(path=str(OUT / "bd_picklook.jpg"), quality=40, type="jpeg")
    await pg.click("[data-testid=look-tile-bd-candle-glow]")
    name = pg.locator("[data-testid=field-party-name]"); await name.wait_for(timeout=20000)
    label = await pg.evaluate("""() => { const i = document.querySelector('[data-testid=field-party-name]');
        const l = i.id && document.querySelector(`label[for="${i.id}"]`); return (l ? l.innerText : i.closest('label, .field, div').innerText) }""")
    ph = await name.get_attribute("placeholder")
    step("style_label_whose_birthday", "whose birthday" in label.lower() and ph == "Riya", f"label='{label.strip()[:60]}' placeholder='{ph}'")
    await name.fill("Riya")
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid=field-turning]").wait_for(timeout=15000)
    body = await pg.inner_text("body")
    step("details_turning_optional_label", "turning (optional)" in body)
    step("details_name_field_shows_riya", (await pg.input_value("[data-testid=field-party-name]")) == "Riya" if await pg.locator("[data-testid=field-party-name]").count() else True)
    await pg.fill("[data-testid=field-one-line]", "cake at eight, dancing after")
    await pg.fill("[data-testid=field-turning]", "25")
    sw = pg.locator("[data-testid=field-show-age]"); await sw.wait_for(timeout=5000)
    step("show_age_switch_default_on", await sw.get_attribute("aria-checked") == "true")
    t_on = await preview_text(pg)
    step("preview_heading_on", "Riya turns 25" in t_on, t_on[:120])
    await sw.click()
    t_off = await preview_text(pg)
    step("preview_heading_off", "Riya" in t_off and "turns 25" not in t_off, t_off[:120])
    await pg.screenshot(path=str(OUT / "maker_switch_off.jpg"), quality=40, type="jpeg")
    await sw.click()
    step("show_age_switch_back_on", await sw.get_attribute("aria-checked") == "true")
    for k in ("none", "no gifts please", "gifts welcome", "own"):
        step(f"gifts_pill_{k}", await pg.locator(f"[data-testid='field-gifts-{k}']").count() == 1)
    await pg.click("[data-testid='field-gifts-own']")
    gt = pg.locator("[data-testid=field-gifts-text]"); await gt.wait_for(timeout=5000)
    await gt.fill("your presence is enough")
    step("gifts_own_text_input", await gt.input_value() == "your presence is enough")
    await pg.click("[data-testid='field-gifts-gifts welcome']")
    step("gifts_own_text_hidden_after_pill", await gt.count() == 0)
    await pg.click(f"[data-testid='field-gifts-{GIFTS}']")
    step("gifts_pill_pressed", await pg.get_attribute(f"[data-testid='field-gifts-{GIFTS}']", "aria-pressed") == "true")
    await pg.click("[data-testid=when-quick-next-saturday]")
    if await pg.locator("[data-testid=when-quick-time-20]").count():
        await pg.click("[data-testid=when-quick-time-20]")
    await pg.fill("[data-testid=field-where]", "12 Lake Road, Pune"); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(1200)
    if await pg.locator("[data-testid=field-where-area]").count():
        await pg.fill("[data-testid=field-where-area]", "Lake Road")
    if await pg.locator("[data-testid=plus-limit-2]").count():
        await pg.click("[data-testid=plus-limit-2]")
    for item in ("candles", "balloons"):
        await pg.fill("[data-testid=field-bring-input]", item); await pg.click("[data-testid=field-bring-add]")
    await pg.wait_for_timeout(2500)
    await pg.screenshot(path=str(OUT / "maker_filled.jpg"), quality=40, type="jpeg")
    await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
    await pg.click("[data-testid=create-invite-button]")
    await pg.wait_for_url("**/parties/*/out", timeout=30000)
    inv_id = pg.url.split("/parties/")[1].split("/")[0]
    step("invite_created", True, inv_id); R["invite_id"] = inv_id
    dl = pg.locator("[data-testid=share-download-image]")
    t0 = time.monotonic()
    while time.monotonic() - t0 < 90 and await dl.evaluate("e => e.tagName") != "A":
        await pg.wait_for_timeout(500)
    href, fname = await dl.get_attribute("href"), await dl.get_attribute("download")
    with urllib.request.urlopen(urllib.request.Request(href, headers={"User-Agent": "kk-e2e"}), timeout=90) as r:
        img = r.read(); (OUT / "bd_download.jpg").write_bytes(img)
    step("download_image", len(img) > 10000, f"{len(img)}B download='{fname}'")
    with urllib.request.urlopen(urllib.request.Request(f"{URL}/api/s/{inv_id}", headers={"User-Agent": "facebookexternalhit/1.1"}), timeout=30) as r:
        html = r.read().decode()
    titles = re.findall(r"<title>(.*?)</title>|og:title\" content=\"(.*?)\"", html)
    step("share_page_title", "Riya turns 25" in html, str(titles)[:200])
    with urllib.request.urlopen(urllib.request.Request(f"{URL}/api/invites/{inv_id}", headers={"User-Agent": "kk-e2e"}), timeout=30) as r:
        pub = json.load(r)
    step("api_payload", pub["title"] == "Riya turns 25" and pub["gifts"] == GIFTS and pub["opening"] and pub["opening"].get("cake"),
         f"title={pub['title']} gifts={pub['gifts']} turning={pub.get('turning')} bring={pub.get('bring')}")
    await ctx.close()
    return inv_id


INIT = """(() => { window.__gum = 0; const md = navigator.mediaDevices;
  if (md && md.getUserMedia) { const o = md.getUserMedia.bind(md); md.getUserMedia = (c) => { window.__gum++; return o(c); }; } })();"""
TIMING = """() => { const t0 = performance.now(); const fl = [...document.querySelectorAll('[data-testid^=guest-cake-flame-]')];
  window.__fx = fl.map(f => ({ x: f.getBoundingClientRect().left, done: null, start: null }));
  const tick = () => { const now = performance.now() - t0; let open = false;
    fl.forEach((f, i) => { const o = parseFloat(getComputedStyle(f.querySelector('.cake-patch')).opacity);
      if (o > 0.01 && window.__fx[i].start == null) window.__fx[i].start = Math.round(now);
      if (o >= 0.99 && window.__fx[i].done == null) window.__fx[i].done = Math.round(now);
      if (window.__fx[i].done == null) open = true; });
    if (open && now < 3000) requestAnimationFrame(tick); };
  requestAnimationFrame(tick); }"""


async def guest(b, inv_id, w, h, how):
    ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=False)
    await ctx.add_init_script(INIT)
    pg = await ctx.new_page()
    await pg.goto(f"{URL}/i/{inv_id}", wait_until="networkidle")
    cake = pg.locator("[data-testid=guest-cake]"); await cake.wait_for(timeout=20000); await pg.wait_for_timeout(2500)
    k = f"guest_{w}_{how}"
    if how == "tap":
        box = await cake.bounding_box()
        hint = (await pg.inner_text("[data-testid=guest-cake-hint]")).strip()
        mic = (await pg.inner_text("[data-testid=guest-cake-mic]")).strip()
        step(f"{k}_fullscreen_lit", box["width"] >= w * 0.95 if w < 600 else box["height"] >= h * 0.9, f"box={box} viewport={w}x{h} stage={await cake.get_attribute('data-stage')}")
        step(f"{k}_hint_and_mic", hint == "tap the cake or swipe up to blow out the candles" and mic == "or blow into your phone", f"'{hint}' / '{mic}'")
        n = await pg.locator("[data-testid^=guest-cake-flame-]").count()
        step(f"{k}_flames_count", n == 5, str(n))
        await pg.screenshot(path=str(OUT / f"guest_{w}_lit.jpg"), quality=40, type="jpeg")
    gum = await pg.evaluate("window.__gum")
    step(f"{k}_no_mic_request_on_load", gum == 0, f"getUserMedia calls={gum}")
    perm = await pg.evaluate("navigator.permissions.query({name:'microphone'}).then(p => p.state).catch(e => 'err')")
    R[f"{k}_mic_permission_state"] = perm
    await pg.evaluate(TIMING)
    box = await cake.bounding_box(); cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.6
    if how == "tap":
        await pg.mouse.click(cx, cy)
    elif how == "swipe_down":
        await pg.mouse.move(cx, cy - 150); await pg.mouse.down(); await pg.mouse.move(cx, cy + 50, steps=6); await pg.mouse.up()
        await pg.wait_for_timeout(1500)
        st = await cake.get_attribute("data-stage")
        step(f"{k}_does_not_open", st == "lit", st); await ctx.close(); return
    else:
        await pg.mouse.move(cx, cy + 100); await pg.mouse.down(); await pg.mouse.move(cx, cy - 150, steps=8); await pg.mouse.up()
    await pg.wait_for_timeout(1300)
    fx = await pg.evaluate("window.__fx")
    order = [f["x"] for f in sorted(fx, key=lambda f: f["start"] if f["start"] is not None else 9e9)]
    starts = [f["start"] for f in fx]; dones = [f["done"] for f in fx]
    span = (max(dones) - min(starts)) if None not in dones and None not in starts else None
    step(f"{k}_flames_left_to_right", order == sorted(order), f"starts={starts} dones={dones}")
    step(f"{k}_flameout_under_500ms", span is not None and span < 500, f"first-start->last-out={span}ms (from input: {max(dones) if None not in dones else None}ms)")
    await pg.screenshot(path=str(OUT / f"guest_{w}_{how}_blown.jpg"), quality=40, type="jpeg")
    await pg.locator("[data-testid=guest-invite]").wait_for(timeout=10000); await pg.wait_for_timeout(2000)
    hero = (await pg.inner_text("[data-testid=guest-invite]"))
    step(f"{k}_invite_opens_heading", "Riya turns 25" in hero, hero[:80].replace("\n", " | "))
    if how != "tap":
        await ctx.close(); return
    await pg.screenshot(path=str(OUT / f"guest_{w}_invite.jpg"), quality=40, type="jpeg")
    g = pg.locator("[data-testid=guest-gifts]")
    gtxt = (await g.inner_text()).strip() if await g.count() else ""
    step(f"{k}_gifts_row", GIFTS in gtxt, gtxt.replace("\n", " | "))
    ph = await pg.get_attribute("[data-testid=rsvp-note]", "placeholder")
    step(f"{k}_note_placeholder", ph == "leave a birthday wish (optional)", ph)
    await pg.locator("[data-testid=rsvp-name]").scroll_into_view_if_needed()
    await pg.fill("[data-testid=rsvp-name]", f"TEST_Guest{TAG}{w}")
    await pg.click("[data-testid=rsvp-answer-in]")
    await pg.fill("[data-testid=rsvp-note]", "happy birthday Riya!")
    await pg.click("[data-testid=rsvp-submit]")
    await pg.locator("[data-testid=rsvp-confirmation]").wait_for(timeout=20000); await pg.wait_for_timeout(1500)
    notes = pg.locator("[data-testid=guest-notes]")
    ntxt = (await notes.inner_text()) if await notes.count() else ""
    step(f"{k}_wishes_wall", "birthday wishes" in ntxt.lower() and "happy birthday Riya!" in ntxt, ntxt[:120].replace("\n", " | "))
    await notes.scroll_into_view_if_needed() if await notes.count() else None
    await pg.screenshot(path=str(OUT / f"guest_{w}_wishes.jpg"), quality=40, type="jpeg")
    await ctx.close()


async def mic(b, inv_id, w, h):
    ctx = await b.new_context(viewport={"width": w, "height": h}); await ctx.add_init_script(INIT)
    pg = await ctx.new_page()
    await pg.goto(f"{URL}/i/{inv_id}", wait_until="networkidle")
    await pg.locator("[data-testid=guest-cake-mic]").wait_for(timeout=20000); await pg.wait_for_timeout(1500)
    step(f"mic_{w}_none_before_tap", await pg.evaluate("window.__gum") == 0)
    await pg.click("[data-testid=guest-cake-mic]"); await pg.wait_for_timeout(2500)
    gum = await pg.evaluate("window.__gum"); st = await pg.get_attribute("[data-testid=guest-cake]", "data-stage")
    m = pg.locator("[data-testid=guest-cake-mic]")
    txt = (await m.inner_text()).strip() if await m.count() else "(gone)"
    hint = (await pg.inner_text("[data-testid=guest-cake-hint]")).strip()
    step(f"mic_{w}_one_call_after_tap", gum == 1, f"calls={gum}")
    step(f"mic_{w}_denied_text_or_listening", txt == "no microphone, tap the cake instead" or hint == "blow now", f"mic='{txt}' hint='{hint}'")
    step(f"mic_{w}_tap_does_not_blow", st == "lit", st)
    await pg.screenshot(path=str(OUT / f"mic_{w}.jpg"), quality=40, type="jpeg")
    await ctx.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        try:
            inv_id = sys.argv[1] if len(sys.argv) > 1 else await host(b)
            for w, h in ((390, 844), (1280, 800)):
                for how in ("tap", "swipe_up", "swipe_down"):
                    try:
                        await guest(b, inv_id, w, h, how)
                    except Exception as e:  # noqa: BLE001
                        step(f"guest_{w}_{how}_exception", False, repr(e)[:300])
                await mic(b, inv_id, w, h)
        except Exception as e:  # noqa: BLE001
            step("exception", False, repr(e)[:400])
        finally:
            (OUT / "flow.json").write_text(json.dumps(R, indent=1)); await b.close()


asyncio.run(main())
