"""Indian wedding details: main venue + five events, two venues (Haldi and Mehendi at home, the rest at a hall), at 390.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter41_wedding_venues.py
"""
import asyncio, json, sys
from datetime import date, timedelta
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0, "/app/tests/e2e")
from contrast_checks import check_buttons, check_inside

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip

URL = tip.URL
W, H = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (390, 844)
OUT = Path(f"/app/test_reports/shots/iter41/{W}x{H}"); OUT.mkdir(parents=True, exist_ok=True)
RES = {}
KEYS = ["haldi", "mehendi", "sangeet", "wedding", "reception"]
TIMES = {"haldi": "10", "mehendi": "4", "sangeet": "7", "wedding": "10", "reception": "7"}
HALL, HALL_AREA = "TEST Grand Palace Hall, 80 MG Road", "TEST Indiranagar"
HOME, HOME_AREA = "TEST Sharma home, 12 Lake Road", "TEST Jayanagar"
D0 = date.today() + timedelta(days=20)


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:300]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:300]}", flush=True)


def ev(k):
    return f"[data-testid=field-event-{k}]"


async def place_text(pg, k):
    return (await pg.inner_text(f"[data-testid=field-event-place-text-{k}]")).strip()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        ctx = await b.new_context(viewport={"width": W, "height": H})
        pg = await ctx.new_page()
        await tip.sign_in(pg)
        await pg.goto(f"{URL}/make/indian_wedding/iw-maroon-durbar", wait_until="networkidle")
        await pg.fill("[data-testid=field-name-a]", "Asha")
        await pg.fill("[data-testid=field-name-b]", "Ravi")
        await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
        await pg.click("[data-testid=style-next-button]")
        await pg.locator("[data-testid=field-events]").wait_for(timeout=10000)
        labels = await pg.evaluate("() => [...document.querySelectorAll('.editor-fields .mono-label, .editor-fields .field-label')].map(e => e.textContent.trim())")
        step("main_venue_above_events", "main venue" in labels and labels.index("main venue") < labels.index("the events"), labels[:12])
        step("no_bring_list", await pg.locator("text=what to bring").count() == 0 and await pg.locator("text=guests can claim one item each").count() == 0)
        await pg.fill("[data-testid=field-one-line]", "together with their families")
        main = pg.locator("[data-testid=field-where]").first
        await main.fill(HALL); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(600)
        await pg.locator("[data-testid=field-where-area]").first.fill(HALL_AREA)
        # Haldi: main venue by default, then changed to home
        await pg.click("[data-testid=field-event-switch-haldi]")
        t = await place_text(pg, "haldi")
        step("haldi_uses_main_venue", HALL in t and HALL_AREA in t, t)
        step("dress_collapsed", await pg.locator("[data-testid=field-event-dress-toggle-haldi]").count() == 1 and await pg.locator("[data-testid=field-event-dress-haldi]").count() == 0)
        await pg.locator(f"{ev('haldi')} [data-testid=when-day-{D0.isoformat()}]").click()
        await pg.click("[data-testid=field-event-change-haldi]")
        await pg.locator(f"{ev('haldi')} [data-testid=field-where]").fill(HOME); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(600)
        await pg.locator(f"{ev('haldi')} [data-testid=field-where-area]").fill(HOME_AREA)
        await pg.click("[data-testid=field-event-done-haldi]")
        t = await place_text(pg, "haldi")
        step("haldi_changed_to_home", HOME in t and HOME_AREA in t, t)
        await pg.click("[data-testid=field-event-dress-toggle-haldi]")
        await pg.fill("[data-testid=field-event-dress-haldi]", "yellow, comfortable")
        # Mehendi offers "same as Haldi" first
        await pg.click("[data-testid=field-event-switch-mehendi]")
        same = pg.locator("[data-testid=field-event-same-mehendi]")
        step("mehendi_offers_same_as_haldi", await same.count() == 1 and (await same.inner_text()).strip() == "same as Haldi" and await same.get_attribute("aria-pressed") == "true"
             and HOME in await place_text(pg, "mehendi"), await place_text(pg, "mehendi"))
        # Sangeet: offered Mehendi's place first; host picks the main venue
        await pg.click("[data-testid=field-event-switch-sangeet]")
        await pg.click("[data-testid=field-event-main-sangeet]")
        step("sangeet_main_venue", HALL in await place_text(pg, "sangeet"), await place_text(pg, "sangeet"))
        for k in ("wedding", "reception"):
            await pg.click(f"[data-testid=field-event-switch-{k}]")
            step(f"{k}_main_venue", HALL in await place_text(pg, k) and await pg.locator(f"[data-testid=field-event-same-{k}]").count() == 0, await place_text(pg, k))
        for i, k in enumerate(KEYS):
            d = (D0 + timedelta(days=i)).isoformat()
            on = await pg.locator(f"{ev(k)} [data-testid=when-day-{d}]").get_attribute("class")
            tm = (await pg.inner_text(f"{ev(k)} [data-testid=when-time-shown]")).strip()
            step(f"{k}_date_time_prefilled", "is-on" in (on or "") and tm.startswith(TIMES[k]), f"{d} {on} time {tm}")
        # the host can change a time
        await pg.locator(f"{ev('reception')} [data-testid=when-quick-time-20]").click() if await pg.locator(f"{ev('reception')} [data-testid=when-quick-time-20]").count() else None
        await check_buttons(pg, step, "details_visible")
        await check_inside(pg, step, "details")
        await pg.locator("[data-testid=field-events]").scroll_into_view_if_needed()
        await check_buttons(pg, step, "details_events")
        await pg.screenshot(path=str(OUT / "details_full.jpg"), quality=70, type="jpeg", full_page=True)
        for k in KEYS:
            await pg.locator(ev(k)).screenshot(path=str(OUT / f"details_{k}.jpg"), quality=75, type="jpeg")
        await pg.locator("[data-testid=create-invite-button]").scroll_into_view_if_needed()
        step("create_enabled", not await pg.locator("[data-testid=create-invite-button]").is_disabled())
        await pg.click("[data-testid=create-invite-button]")
        await pg.wait_for_url("**/parties/*/out", timeout=60000)
        inv = pg.url.split("/parties/")[1].split("/")[0]
        step("invite_created", True, inv)
        # guest: before RSVP only areas; after RSVP to Haldi, Mehendi, Wedding the exact place for those only
        g = await b.new_context(viewport={"width": W, "height": H})
        gp = await g.new_page()
        await gp.goto(f"{URL}/i/{inv}", wait_until="networkidle")
        tap = gp.locator("[data-testid=guest-opening-tap]")
        await tap.wait_for(timeout=25000); await tap.click(timeout=10000)
        await gp.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
        await gp.wait_for_timeout(2500)
        before = {k: await gp.inner_text(f"[data-testid=guest-event-{k}]") for k in KEYS}
        step("guest_before_rsvp_areas_only", all("TEST Sharma" not in v and "Grand Palace" not in v for v in before.values())
             and HOME_AREA in before["haldi"] and HALL_AREA in before["sangeet"], before)
        await gp.locator("[data-testid=guest-events]").screenshot(path=str(OUT / "guest_events_before.jpg"), quality=75, type="jpeg")
        await gp.screenshot(path=str(OUT / "guest_page_full_before.jpg"), quality=65, type="jpeg", full_page=True)
        await gp.locator("[data-testid=rsvp-name]").scroll_into_view_if_needed()
        await gp.fill("[data-testid=rsvp-name]", "TEST_Meera")
        for k in ("haldi", "mehendi", "wedding"):
            await gp.click(f"[data-testid=rsvp-event-{k}]")
        await gp.click("[data-testid=rsvp-side-bride]")
        await gp.screenshot(path=str(OUT / "guest_rsvp_filled.jpg"), quality=70, type="jpeg")
        await check_buttons(gp, step, "guest_rsvp_filled")
        await gp.click("[data-testid=rsvp-submit]")
        await gp.locator("[data-testid=rsvp-confirmation]").wait_for(timeout=20000)
        await gp.wait_for_timeout(1500)
        after = {k: await gp.inner_text(f"[data-testid=guest-event-{k}]") for k in KEYS}
        ok = HOME in after["haldi"] and HOME in after["mehendi"] and HALL in after["wedding"] and "Grand Palace" not in after["sangeet"] and "Grand Palace" not in after["reception"]
        step("guest_after_rsvp_own_places", ok, after)
        await check_buttons(gp, step, "guest_confirmed")
        await check_inside(gp, step, "guest_confirmed")
        await gp.screenshot(path=str(OUT / "guest_page_full_after.jpg"), quality=65, type="jpeg", full_page=True)
        await b.close()
    (OUT / "result.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False))
    fails = [k for k, v in RES.items() if not v["pass"]]
    print("SUMMARY", f"{len(RES) - len(fails)}/{len(RES)} pass; fails={fails}")


asyncio.run(main())
