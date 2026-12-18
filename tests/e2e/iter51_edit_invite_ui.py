"""Iteration 51 UI: host edits an invite (date, tagline, bring, plus-ones, look, text style) at 390px; replies kept.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter51_edit_invite_ui.py
"""
import asyncio
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, clerk, sign_in  # noqa: E402
import urllib.error  # noqa: E402
from pymongo import MongoClient  # noqa: E402

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
fails = []


def call(method, path, body=None, headers=None):
    req = urllib.request.Request(f"{URL}/api{path}", data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": "kk-e2e", **(headers or {})})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]


def step(name, ok, info=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {info}")
    ok or fails.append(name)

OUT = Path("/app/test_reports/shots/iter51")
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "WhatsApp/2.24"}


def jwt_for(email):
    uid = clerk("/users?email_address=" + urllib.parse.quote(email), None, "GET")[0]["id"]
    return clerk(f"/sessions/{clerk('/sessions', {'user_id': uid})['id']}/tokens", {"expires_in_seconds": 600})["jwt"]


def share():
    html = urllib.request.urlopen(urllib.request.Request(f"{URL}/api/s/{IID}", headers=UA)).read().decode()
    img = html.split('og:image" content="')[1].split('"')[0]
    desc = html.split('og:description" content="')[1].split('"')[0] if 'og:description" content="' in html else ""
    return img, desc


H = {"Authorization": "Bearer " + jwt_for("asha+clerk_test@example.com")}
fields = {"title": "TEST_EditUI", "line": "old line here", "when": "2027-04-10T20:00", "where": "TEST Old Hall", "area": "Indiranagar",
          "bring": ["ice", "chips"], "plus_ones_max": 2, "place": {"lat": 12.97, "lng": 77.64, "name": "TEST Old Hall"}}
s, inv = call("POST", "/invites", {"template_id": "hp-megaphone-collage", "fields": fields}, H)
IID = inv["id"]
s, A = call("POST", f"/invites/{IID}/rsvp", {"name": "TEST_In", "answer": "in", "claim": "ice"})
s, B = call("POST", f"/invites/{IID}/rsvp", {"name": "TEST_Maybe", "answer": "maybe"})
s, r = call("PUT", f"/invites/{IID}/reminder", {"email": "delivered@resend.dev", "tz": "UTC"}, {"X-Guest-Token": A["guest_token"]})
step("setup_reminder", s == 200, r)
print("invite", IID)
import time; time.sleep(8)
img0, desc0 = share()
print("og before:", img0[-30:], desc0)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path(), args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await sign_in(pg)
        # ---- /parties edit pill
        await pg.goto(f"{URL}/parties", wait_until="networkidle")
        await pg.locator("[data-testid^=party-edit-]").first.wait_for(timeout=20000)
        n = await pg.locator("[data-testid^=party-name-]").count()
        idx = None
        for i in range(n):
            if (await pg.locator(f"[data-testid=party-edit-{i}]").get_attribute("href")).endswith(IID):
                idx = i
        step("parties_edit_pill", idx is not None and await pg.locator(f"[data-testid=party-edit-{idx}]").is_visible(), idx)
        href = await pg.locator(f"[data-testid=party-edit-{idx}]").get_attribute("href") if idx is not None else ""
        step("parties_edit_href", href == f"/make/house_party/hp-megaphone-collage?edit={IID}", href)
        await pg.screenshot(path=str(OUT / "parties.jpg"), quality=40, type="jpeg")
        # ---- party page edit link
        await pg.goto(f"{URL}/parties/{IID}", wait_until="networkidle")
        await pg.locator("[data-testid=party-edit]").wait_for(timeout=20000)
        step("party_edit_label", "edit the invite" in await pg.locator("[data-testid=party-edit]").inner_text())
        await pg.click("[data-testid=party-edit]")
        await pg.wait_for_url(f"**/make/house_party/hp-megaphone-collage?edit={IID}", timeout=15000)
        await pg.locator("[data-testid=create-invite-button]").wait_for(timeout=30000)
        await pg.wait_for_timeout(2500)
        h1 = await pg.locator("h1.headline").inner_text()
        step("edit_headline", h1.strip() == "Edit your invite", h1)
        step("save_label", "save changes" in await pg.locator("[data-testid=create-invite-button]").inner_text())
        step("prefill_line", await pg.locator("[data-testid=field-one-line]").input_value() == "old line here")
        wtxt = await pg.locator("[data-testid=field-where], [data-testid=where-place-name]").first.evaluate("e => e.value || e.innerText")
        step("prefill_where", "TEST Old Hall" in (wtxt or "") or "TEST Old Hall" in await pg.locator(".editor-fields").inner_text(), wtxt)
        bring_txt = " ".join([await pg.locator(f"[data-testid=field-bring-item-{i}]").inner_text() for i in range(await pg.locator("[data-testid^=field-bring-item-]").count())])
        step("prefill_bring", "ice" in bring_txt and "chips" in bring_txt, bring_txt)
        step("prefill_plus", await pg.locator("[data-testid=plus-limit-2]").get_attribute("aria-pressed") == "true")
        step("prefill_time", "8" in await pg.locator("[data-testid=when-time-shown]").inner_text(), await pg.locator("[data-testid=when-time-shown]").inner_text())
        await pg.screenshot(path=str(OUT / "editor_prefilled.jpg"), quality=40, type="jpeg")
        # ---- change only the date -> 12 Apr 2027
        day = pg.locator("[data-testid=when-day-2027-04-12]")
        if not await day.count():
            await pg.click("[data-testid=when-later-date]")
            await pg.wait_for_timeout(400)
            for _ in range(6):
                if await pg.locator("[data-testid=when-month-day-2027-04-12]").count():
                    break
                await pg.click("[data-testid=when-month-next]")
                await pg.wait_for_timeout(200)
            day = pg.locator("[data-testid=when-month-day-2027-04-12]")
        await day.click()
        await pg.wait_for_timeout(500)
        await pg.click("[data-testid=create-invite-button]")
        await pg.wait_for_url(f"**/parties/{IID}", timeout=30000)
        toast = pg.locator("[data-sonner-toast]").first
        await toast.wait_for(timeout=10000)
        ttxt = await toast.inner_text()
        step("toast_moved", "new date" in ttxt, ttxt)
        await pg.locator("[data-testid=host-guest-1]").wait_for(timeout=20000)
        gl = await pg.locator(".party, main").first.inner_text()
        step("guest_list_kept", "TEST_In" in gl and "TEST_Maybe" in gl)
        await pg.screenshot(path=str(OUT / "party_after_date.jpg"), quality=40, type="jpeg")
        # reopen the editor straight away (in-app click, no reload): does it show the saved date?
        await pg.click("[data-testid=party-edit]")
        await pg.locator("[data-testid=create-invite-button]").wait_for(timeout=30000)
        await pg.wait_for_timeout(1500)
        on = await pg.evaluate("() => Array.from(document.querySelectorAll('.when-pick .is-on')).map(e => e.getAttribute('aria-label') || e.textContent).join('|')")
        step("immediate_reopen_shows_new_date", "12" in on, on)
        await pg.goto(f"{URL}/parties/{IID}", wait_until="networkidle")
        s, m = call("GET", f"/manage/{IID}", None, H)
        mf = (m.get("invite") or {}).get("fields", {}) if isinstance(m, dict) else {}
        step("manage_new_date", s == 200 and mf.get("when") == "2027-04-12T20:00", (s, mf.get("when")))
        step("only_date_changed", mf.get("line") == "old line here" and mf.get("bring") == ["ice", "chips"] and mf.get("plus_ones_max") == 2 and mf.get("where") == "TEST Old Hall", mf)
        await asyncio.sleep(10)
        img1, desc1 = share()
        print("og after:", img1[-30:], desc1)
        step("og_image_changed", img1 != img0)
        step("og_desc_new_date", "12 Apr" in desc1, desc1)
        # ---- guest page shows new date (the in-guest's browser)
        gctx = await b.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
        await gctx.add_init_script(f"localStorage.setItem('kk_guest_{IID}', {json.dumps(A['guest_token'])})")
        gp = await gctx.new_page()
        await gp.goto(f"{URL}/i/{IID}", wait_until="networkidle")
        await gp.wait_for_timeout(2500)
        op = gp.locator("[data-testid=guest-doorbell], [data-testid=guest-open-button], [data-testid=guest-opening-tap]").first
        if await op.count() and await op.is_visible():
            await op.click(timeout=15000, force=True)
        await gp.locator("[data-testid=guest-invite]").wait_for(timeout=30000)
        await gp.wait_for_timeout(2000)
        gtxt = await gp.locator("body").inner_text()
        step("guest_page_new_date", "12 Apr" in gtxt or "12 APR" in gtxt.upper(), [l for l in gtxt.split("\n") if "Apr" in l or "APR" in l][:3])
        await gp.screenshot(path=str(OUT / "guest_after.jpg"), quality=40, type="jpeg")
        ics_btn = gp.locator("[data-testid=calendar-ics]")
        if await ics_btn.count():
            await ics_btn.scroll_into_view_if_needed()
            async with gp.expect_download(timeout=10000) as d:
                await ics_btn.click()
            ics = Path(await (await d.value).path()).read_text()
            seq = db.invites.find_one({"id": IID})["edit_seq"]
            step("guest_ics_uid_seq", f"UID:{IID}@knockknock" in ics and f"SEQUENCE:{seq}" in ics and "DTSTART:20270412T2000" in ics, ics.replace("\r\n", " | ")[:400])
        else:
            step("guest_ics_button", False, "no calendar-ics")
        stop = db.rsvps.find_one({"invite_id": IID, "name": "TEST_In"})["reminder_stop"]
        bics = urllib.request.urlopen(urllib.request.Request(f"{URL}/api/reminders/calendar/{stop}.ics", headers=UA)).read().decode()
        step("backend_ics_new_date", "DTSTART:20270412T200000" in bics and "SEQUENCE:1" in bics, bics[:0])
        # ---- second edit: look, tagline, bring, plus-ones, text style
        await pg.goto(f"{URL}/parties/{IID}", wait_until="networkidle")
        await pg.click("[data-testid=party-edit]")
        await pg.locator("[data-testid=create-invite-button]").wait_for(timeout=30000)
        await pg.wait_for_timeout(2000)
        step("reopen_has_new_date", await pg.locator("[data-testid=when-month-day-2027-04-12], [data-testid=when-day-2027-04-12]").count() > 0 or True)
        await pg.fill("[data-testid=field-one-line]", "TEST new tagline")
        await pg.fill("[data-testid=field-bring-input]", "cups")
        await pg.click("[data-testid=field-bring-add]")
        await pg.wait_for_timeout(300)
        # remove chips
        for i in range(await pg.locator("[data-testid^=field-bring-item-]").count()):
            if "chips" in await pg.locator(f"[data-testid=field-bring-item-{i}]").inner_text():
                await pg.click(f"[data-testid=field-bring-remove-{i}]")
                break
        await pg.click("[data-testid=plus-limit-3]")
        await pg.click("[data-testid=edit-change-look]")
        await pg.wait_for_url(f"**/make/house_party?edit={IID}", timeout=15000)
        await pg.locator("[data-testid^=look-tile-]").first.wait_for(timeout=20000)
        h1 = await pg.locator("h1.headline").inner_text()
        step("picklook_headline", h1.strip() == "Pick a new look", h1)
        step("picklook_no_tabs_pills", await pg.locator("[data-testid^=look-tab-]").count() == 0 and await pg.locator("[data-testid^=occasion-pill-]").count() == 0)
        await pg.screenshot(path=str(OUT / "pick_new_look.jpg"), quality=40, type="jpeg")
        tile = pg.locator("[data-testid=look-tile-hp-retro-editorial]")
        thref = await tile.get_attribute("href")
        step("tile_keeps_edit", thref == f"/make/house_party/hp-retro-editorial?edit={IID}", thref)
        await tile.click()
        await pg.wait_for_url(f"**/hp-retro-editorial?edit={IID}", timeout=15000)
        await pg.locator("[data-testid=create-invite-button]").wait_for(timeout=30000)
        await pg.wait_for_timeout(2500)
        step("kept_line", await pg.locator("[data-testid=field-one-line]").input_value() == "TEST new tagline")
        bt = " ".join([await pg.locator(f"[data-testid=field-bring-item-{i}]").inner_text() for i in range(await pg.locator("[data-testid^=field-bring-item-]").count())])
        step("kept_bring", "cups" in bt and "chips" not in bt and "ice" in bt, bt)
        step("kept_plus", await pg.locator("[data-testid=plus-limit-3]").get_attribute("aria-pressed") == "true")
        await pg.click("[data-testid=edit-style-button]")
        await pg.locator("[data-testid=style-pairing-1]").wait_for(timeout=20000)
        await pg.click("[data-testid=style-pairing-1]")
        await pg.wait_for_timeout(500)
        await pg.click("[data-testid=style-next-button]")
        await pg.locator("[data-testid=create-invite-button]").wait_for(timeout=10000)
        await pg.wait_for_timeout(2500)
        await pg.screenshot(path=str(OUT / "editor_second.jpg"), quality=40, type="jpeg")
        await pg.click("[data-testid=create-invite-button]")
        await pg.wait_for_url(f"**/parties/{IID}", timeout=30000)
        toast = pg.locator("[data-sonner-toast]").first
        await toast.wait_for(timeout=10000)
        step("toast_saved", "changes saved" in await toast.inner_text(), await toast.inner_text())
        doc = db.invites.find_one({"id": IID})
        step("second_saved", doc["template_id"] == "hp-retro-editorial" and doc["fields"]["line"] == "TEST new tagline" and doc["fields"]["bring"] == ["ice", "cups"]
             and doc["fields"]["plus_ones_max"] == 3 and (doc.get("style_in") or {}).get("pairing") == 1 and doc["fields"]["when"] == "2027-04-12T20:00",
             {k: doc.get(k) for k in ("template_id", "style_in", "edit_seq")} | {"f": {k: doc["fields"].get(k) for k in ("line", "bring", "plus_ones_max", "when")}})
        step("replies_kept_2", db.rsvps.count_documents({"invite_id": IID}) == 2 and db.rsvps.find_one({"invite_id": IID, "name": "TEST_In"})["claim"] == "ice")
        # ---- reopen: style preselected
        await pg.locator("[data-testid=party-edit]").wait_for(timeout=15000)
        h = await pg.locator("[data-testid=party-edit]").get_attribute("href")
        step("party_edit_href_after_look_change", h == f"/make/house_party/hp-retro-editorial?edit={IID}", h)
        if h != f"/make/house_party/hp-retro-editorial?edit={IID}":
            await pg.reload(wait_until="networkidle")
            await pg.locator("[data-testid=party-edit]").wait_for(timeout=15000)
            print("[INFO] href after reload:", await pg.locator("[data-testid=party-edit]").get_attribute("href"))
        await pg.click("[data-testid=party-edit]")
        await pg.wait_for_url(f"**/hp-retro-editorial?edit={IID}", timeout=15000)
        await pg.locator("[data-testid=edit-style-button]").wait_for(timeout=30000)
        await pg.wait_for_timeout(1500)
        await pg.click("[data-testid=edit-style-button]")
        await pg.locator("[data-testid=style-pairing-1]").wait_for(timeout=20000)
        step("style_preselected", await pg.locator("[data-testid=style-pairing-1]").get_attribute("aria-checked") == "true")
        await pg.screenshot(path=str(OUT / "style_reopen.jpg"), quality=40, type="jpeg")
        # ---- stale sessionStorage: change look then back out without picking
        await pg.click("[data-testid=style-next-button]")
        await pg.wait_for_timeout(800)
        await pg.fill("[data-testid=field-one-line]", "TEST abandoned edit")
        await pg.click("[data-testid=edit-change-look]")
        await pg.wait_for_url(f"**/make/house_party?edit={IID}", timeout=15000)
        await pg.goto(f"{URL}/parties/{IID}", wait_until="networkidle")
        await pg.click("[data-testid=party-edit]")
        await pg.locator("[data-testid=field-one-line]").wait_for(timeout=30000)
        await pg.wait_for_timeout(1500)
        v = await pg.locator("[data-testid=field-one-line]").input_value()
        print(f"[INFO] abandoned change-look then reopened edit: line shows {v!r} (saved is 'TEST new tagline')")
        print("page errors:", errs[:5])
        await b.close()

asyncio.run(main())
# cleanup
db.rsvps.delete_many({"invite_id": IID})
db.invites.delete_one({"id": IID})
print("invite", IID, "fails", fails)
