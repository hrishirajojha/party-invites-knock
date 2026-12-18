"""Iteration 47: "what to bring" chips at 390px — Enter/comma/paste/blur/+/×, hint, none chip, typed text kept on create.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter47_bring_chips.py
Creates TEST_ invites (ids printed, deleted from Mongo at the end). Never publishes. Never prints secrets.
"""
import asyncio
import json
import os
import sys
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, sign_in  # noqa: E402

LOOK = "hp-megaphone-collage"
OUT = Path("/app/test_reports/shots/iter47")
OUT.mkdir(parents=True, exist_ok=True)
R, CREATED = {}, []
B = "[data-testid=field-bring-input]"


def step(k, ok, info=""):
    R[k] = {"pass": bool(ok), "info": info}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {info}", flush=True)


async def chips(pg, prefix="field-bring-item-"):
    return [t.strip() for t in await pg.locator(f"[data-testid^={prefix}]").all_inner_texts()]


async def paste(pg, sel, text):
    await pg.locator(sel).evaluate("""(el, t) => { el.focus(); const dt = new DataTransfer(); dt.setData('text/plain', t);
        el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }""", text)
    await pg.wait_for_timeout(200)


def api(path):
    with urllib.request.urlopen(urllib.request.Request(f"{URL}/api{path}", headers={"User-Agent": "kk-e2e"}), timeout=30) as r:
        return json.load(r)


async def to_details(pg, occasion=None, look=LOOK, title="TEST_Bring Party"):
    occasion = occasion or "house_party"
    if look is None:
        await pg.goto(f"{URL}/make/{occasion}", wait_until="networkidle")
        t = pg.locator("[data-testid^=look-tile-]").first
        await t.wait_for(timeout=20000)
        await t.click()
    else:
        await pg.goto(f"{URL}/make/{occasion}/{look}", wait_until="networkidle")
    if occasion in ("us_wedding", "indian_wedding"):
        await pg.locator("[data-testid=field-name-a]").wait_for(timeout=20000)
        await pg.fill("[data-testid=field-name-a]", "TEST_Emma")
        await pg.fill("[data-testid=field-name-b]", "James")
    else:
        await pg.locator("[data-testid=field-party-name]").wait_for(timeout=20000)
        await pg.fill("[data-testid=field-party-name]", title)
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)


async def fill_basics(pg):
    await pg.click("[data-testid=when-quick-next-saturday]")
    if await pg.locator("[data-testid=when-quick-time-20]").count():
        await pg.click("[data-testid=when-quick-time-20]")
    await pg.fill("[data-testid=field-where]", "TEST_ 9 Chip Lane")
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(1200)
    if await pg.locator("[data-testid=field-where-area]").count():
        await pg.fill("[data-testid=field-where-area]", "TEST Area")


async def created_id(pg):
    await pg.wait_for_url("**/parties/*/out", timeout=30000)
    i = pg.url.split("/parties/")[1].split("/")[0]
    CREATED.append(i)
    return i


async def unit_checks(pg):
    await to_details(pg)
    f = pg.locator("[data-testid=bring-field]")
    await f.scroll_into_view_if_needed()
    hint = pg.locator("[data-testid=bring-enter-hint]")
    css = await hint.evaluate("e => ({t: e.textContent, ff: getComputedStyle(e).fontFamily, fs: getComputedStyle(e).fontSize, c: getComputedStyle(e).color, prev: e.previousElementSibling.tagName, next: e.nextElementSibling.dataset.testid})")
    step("hint_under_label_dm_mono", css["t"] == "press enter after each item" and "DM Mono" in css["ff"] and css["prev"] == "LABEL", json.dumps(css))
    order = await f.evaluate("""f => { const r = (s) => f.querySelector(s).getBoundingClientRect().top;
        return { none: r('[data-testid=bring-none-chip]'), input: r('[data-testid=field-bring-input]'), chips: r('[data-testid=bring-chips]') }; }""")
    step("none_chip_above_input", order["none"] < order["input"], json.dumps(order))
    await pg.click(B)
    await pg.keyboard.type("ice")
    await pg.keyboard.press("Enter")
    step("enter_adds_chip_and_clears", await chips(pg) == ["ice"] and await pg.input_value(B) == "", f"{await chips(pg)}")
    await pg.keyboard.type("chips,")
    step("comma_adds_chip_and_clears", await chips(pg) == ["ice", "chips"] and await pg.input_value(B) == "", f"{await chips(pg)} box='{await pg.input_value(B)}'")
    await pg.keyboard.type("a,b")
    step("a_comma_b_leaves_b", await chips(pg) == ["ice", "chips", "a"] and await pg.input_value(B) == "b", f"{await chips(pg)} box='{await pg.input_value(B)}'")
    await pg.keyboard.press("Backspace")
    await paste(pg, B, "ice, chips, speaker")
    step("paste_adds_skip_dupes", await chips(pg) == ["ice", "chips", "a", "speaker"] and await pg.input_value(B) == "", f"{await chips(pg)}")
    await paste(pg, B, "ICE, Cups, Plates")
    step("paste_dupes_case_insensitive", await chips(pg) == ["ice", "chips", "a", "speaker", "Cups", "Plates"], f"{await chips(pg)}")
    # paste with no comma: plain text in box (native paste); simulate by keyboard insert
    pos = await f.evaluate("""f => ({ row: f.querySelector('.inline-row').getBoundingClientRect().bottom, chips: f.querySelector('[data-testid=bring-chips]').getBoundingClientRect().top })""")
    step("chips_below_input_row", pos["chips"] >= pos["row"], json.dumps(pos))
    await pg.click("[data-testid=field-bring-remove-2]")  # 'a'
    step("x_removes_chip", await chips(pg) == ["ice", "chips", "speaker", "Cups", "Plates"], f"{await chips(pg)}")
    await pg.fill(B, "cooler")
    await pg.click("[data-testid=field-bring-add]")
    step("plus_button_adds", (await chips(pg))[-1] == "cooler" and await pg.input_value(B) == "", f"{await chips(pg)}")
    await pg.fill(B, "napkins")
    await pg.locator("h1.headline").click()
    await pg.wait_for_timeout(100)
    step("blur_adds_chip", (await chips(pg))[-1] == "napkins" and await pg.input_value(B) == "", f"{await chips(pg)}")
    await pg.screenshot(path=str(OUT / "chips_390.jpg"), quality=40, type="jpeg")
    # x while text is typed: blur commits first, then remove — both should hold
    await pg.fill(B, "glow sticks")
    await pg.click("[data-testid=field-bring-remove-0]")
    c = await chips(pg)
    step("x_while_typing_keeps_typed", "glow sticks" in c and "ice" not in c, f"{c}")
    # none chip
    none = pg.locator("[data-testid=bring-none-chip]")
    await none.click()
    step("none_chip_clears_and_on", await none.get_attribute("aria-pressed") == "true" and await chips(pg) == [], f"pressed={await none.get_attribute('aria-pressed')} {await chips(pg)}")
    hint2 = await f.locator(".field-hint").inner_text()
    await pg.screenshot(path=str(OUT / "none_on_390.jpg"), quality=40, type="jpeg")
    await pg.click(B)
    await pg.keyboard.type("glue")
    await pg.keyboard.press("Enter")
    step("typing_turns_none_off", await none.get_attribute("aria-pressed") == "false" and await chips(pg) == ["glue"], f"pressed={await none.get_attribute('aria-pressed')} {await chips(pg)} hint_when_on='{hint2}'")
    await none.click()
    await pg.click(B)
    await pg.keyboard.type("x,")
    step("comma_turns_none_off", await none.get_attribute("aria-pressed") == "false" and await chips(pg) == ["x"], f"{await chips(pg)}")
    # none chip tapped while text is in the box
    await pg.fill(B, "pending")
    await none.click()
    step("none_tap_with_text_in_box", await none.get_attribute("aria-pressed") == "true" and await chips(pg) == [] and await pg.input_value(B) == "",
         f"pressed={await none.get_attribute('aria-pressed')} {await chips(pg)} box='{await pg.input_value(B)}'")
    await none.click()  # off
    # change text style keeps typed text
    await pg.fill(B, "balloons")
    await pg.locator("[data-testid=edit-style-button]").evaluate("e => e.click()")  # no blur: exercises drafts ref
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator(B).wait_for(timeout=10000)
    step("edit_style_keeps_typed_text", "balloons" in await chips(pg), f"{await chips(pg)}")
    # max 15
    await pg.click(B)
    for n in range(20):
        await pg.keyboard.type(f"i{n},")
    step("max_15_items", len(await chips(pg)) == 15, f"{len(await chips(pg))}")


async def signed_out_create(pg):
    await to_details(pg)
    await fill_basics(pg)
    await pg.fill(B, "speaker")
    await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
    await pg.click("[data-testid=create-invite-button]")
    await pg.wait_for_url("**/sign-in**", timeout=15000)
    d = await pg.evaluate(f"sessionStorage.getItem('kk_draft_{LOOK}')")
    bring = json.loads(d)["fields"]["bring"] if d else None
    step("signed_out_redirect_draft_has_speaker", bring == ["speaker"], f"url={pg.url[-70:]} draft.bring={bring}")


async def signed_in(pg):
    await sign_in(pg)
    # 1: typed, no Enter/+ -> tap make my invite
    await to_details(pg)
    await fill_basics(pg)
    await pg.click(B)
    await pg.keyboard.type("ice")
    await pg.keyboard.press("Enter")
    await pg.fill(B, "speaker")
    await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
    await pg.click("[data-testid=create-invite-button]")
    i = await created_id(pg)
    g = api(f"/invites/{i}")
    step("core_typed_speaker_saved_on_create", [b["item"] for b in g["bring"]] == ["ice", "speaker"], f"{i} bring={g['bring']}")
    # 1b: same but create clicked via JS (no blur) -> drafts ref path
    await to_details(pg)
    await fill_basics(pg)
    await pg.fill(B, "cooler")
    await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
    await pg.locator("[data-testid=create-invite-button]").evaluate("e => e.click()")
    i = await created_id(pg)
    g = api(f"/invites/{i}")
    step("no_blur_create_uses_drafts", [b["item"] for b in g["bring"]] == ["cooler"], f"{i} bring={g['bring']}")
    # 2: none chip on
    await to_details(pg)
    await fill_basics(pg)
    await pg.click("[data-testid=bring-none-chip]")
    await pg.wait_for_selector("[data-testid=create-invite-button]:not([disabled])", timeout=10000)
    await pg.click("[data-testid=create-invite-button]")
    i = await created_id(pg)
    g = api(f"/invites/{i}")
    step("none_invite_api", g["bring"] == [] and g["bring_none"] is True, f"{i} bring={g['bring']} none={g['bring_none']}")
    return i


async def guest_none(b, i):
    ctx = await b.new_context(viewport={"width": 390, "height": 844})
    pg = await ctx.new_page()
    try:
        await pg.goto(f"{URL}/i/{i}", wait_until="networkidle")
        await pg.locator("[data-testid=guest-open-button], [data-testid=guest-opening-tap]").first.click(timeout=25000)
        await pg.locator("[data-testid=guest-invite]").wait_for(timeout=20000)
        row = pg.locator("[data-testid=guest-bring-none]")
        await row.wait_for(timeout=10000)
        txt = (await row.inner_text()).strip()
        step("guest_shows_just_bring_yourselves", "what to bring" in txt and "just bring yourselves" in txt, txt.replace("\n", " | "))
        await row.scroll_into_view_if_needed()
        await pg.screenshot(path=str(OUT / "guest_none_390.jpg"), quality=40, type="jpeg")
        await pg.fill("[data-testid=rsvp-name]", "TEST_Guest")
        await pg.click("[data-testid=rsvp-answer-in]")
        await pg.wait_for_timeout(500)
        n = await pg.locator("[data-testid=rsvp-claim-none], [data-testid^=rsvp-claim-]").count()
        step("rsvp_in_no_claim_picker", n == 0, f"claim elements={n}")
    finally:
        await ctx.close()


async def regressions(pg):
    for occ, prefix in (("outdoor_party", "field-bring-item-carry-"), ("us_wedding", "field-bring-item-meal-")):
        await to_details(pg, occasion=occ, look=None)
        inp = "[data-testid=field-carry-input]"
        await pg.locator(inp).scroll_into_view_if_needed()
        await pg.click(inp)
        await pg.keyboard.type("one")
        await pg.keyboard.press("Enter")
        await pg.keyboard.type("two,")
        await pg.fill(inp, "three")
        await pg.click("[data-testid=field-carry-add]")
        await pg.fill(inp, "four")
        await pg.locator("h1.headline").click()
        await pg.wait_for_timeout(100)
        c = await chips(pg, prefix)
        has_none = await pg.locator("[data-testid=bring-none-chip]").count()
        has_bring = await pg.locator("[data-testid=bring-field]").count()
        step(f"{occ}_list_enter_comma_plus_blur", c == ["one", "two", "three", "four"] and has_none == 0 and has_bring == 0,
             f"{c} none_chip={has_none} bring_field={has_bring}")
        await pg.screenshot(path=str(OUT / f"{occ}_list_390.jpg"), quality=40, type="jpeg")
    await to_details(pg, occasion="indian_wedding", look=None)
    n = await pg.locator("[data-testid=bring-field], [data-testid=field-bring-input], [data-testid=bring-none-chip]").count()
    step("indian_wedding_no_bring_list", n == 0, f"bring elements={n}")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        pg = await ctx.new_page()
        pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:160]))
        try:
            for name, fn in (("unit", unit_checks), ("signed_out", signed_out_create)):
                try:
                    await fn(pg)
                except Exception as e:
                    step(f"{name}_crashed", False, str(e)[:300])
                    await pg.screenshot(path=str(OUT / f"{name}_crash.jpg"), quality=40, type="jpeg")
            await ctx.close()
            ctx = await b.new_context(viewport={"width": 390, "height": 844})
            pg = await ctx.new_page()
            try:
                i = await signed_in(pg)
                await guest_none(b, i)
            except Exception as e:
                step("signed_in_crashed", False, str(e)[:300])
                await pg.screenshot(path=str(OUT / "signed_in_crash.jpg"), quality=40, type="jpeg")
            try:
                await regressions(pg)
            except Exception as e:
                step("regressions_crashed", False, str(e)[:300])
                await pg.screenshot(path=str(OUT / "regress_crash.jpg"), quality=40, type="jpeg")
        finally:
            await b.close()
            db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            for i in CREATED:
                db.rsvps.delete_many({"invite_id": i})
                db.invites.delete_one({"id": i})
            print("cleaned", CREATED)
            fails = [k for k, v in R.items() if not v["pass"]]
            print(f"TOTAL {len(R)} FAIL {len(fails)} {fails}")
            (OUT / "result.json").write_text(json.dumps(R, indent=1))


asyncio.run(main())
