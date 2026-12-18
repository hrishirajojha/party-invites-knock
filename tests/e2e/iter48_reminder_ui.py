"""Iteration 48 UI: bring reminder block (Google link, .ics, optional email) at 390px.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter48_reminder_ui.py
"""
import asyncio
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, browser_path, clerk  # noqa: E402

OUT = Path("/app/test_reports/shots/iter48")
OUT.mkdir(parents=True, exist_ok=True)
WHEN = "2027-03-14T21:00"
fails = []


def step(name, ok, info=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {info}")
    ok or fails.append(name)


def make():
    uid = clerk("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]["id"]
    sess = clerk("/sessions", {"user_id": uid})
    jwt = clerk(f"/sessions/{sess['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
    body = {"template_id": "hp-megaphone-collage", "fields": {"title": "TEST_Reminder UI", "when": WHEN, "where": "TEST 9 Lane", "bring": ["ice", "chips"]}}
    req = urllib.request.Request(f"{URL}/api/invites", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "kk-e2e", "Authorization": "Bearer " + jwt})
    return json.load(urllib.request.urlopen(req, timeout=60))["id"]


async def open_invite(pg, iid):
    await pg.goto(f"{URL}/i/{iid}", wait_until="networkidle")
    await pg.wait_for_timeout(2500)
    opener = pg.locator("[data-testid=guest-doorbell], [data-testid=guest-open-button], [data-testid=guest-opening-tap]").first
    if await opener.count():
        await opener.click(timeout=15000, force=True)
    await pg.locator("[data-testid=guest-invite]").wait_for(timeout=30000)
    await pg.wait_for_timeout(1500)


async def rsvp(pg, answer, claim_sel=None):
    await pg.fill("[data-testid=rsvp-name]", "TEST_Guest")
    await pg.click(f"[data-testid=rsvp-answer-{answer}]")
    await pg.wait_for_timeout(400)
    if claim_sel:
        await pg.click(claim_sel)
    await pg.click("[data-testid=rsvp-submit]")
    await pg.locator("[data-testid=rsvp-confirmation], [data-testid*=confirm]").first.wait_for(timeout=20000)
    await pg.wait_for_timeout(800)


async def main_flow(b, iid):
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True, timezone_id="America/New_York")
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    try:
        await open_invite(pg, iid)
        claims = pg.locator("[data-testid^=rsvp-claim-]")
        await pg.fill("[data-testid=rsvp-name]", "TEST_Guest")
        await pg.click("[data-testid=rsvp-answer-in]")
        await pg.wait_for_timeout(400)
        ice = pg.locator("[data-testid=rsvp-claim-0]")
        await ice.click()
        await pg.click("[data-testid=rsvp-submit]")
        blk = pg.locator("[data-testid=bring-reminder]")
        await blk.wait_for(timeout=20000)
        txt = await pg.locator("[data-testid=rsvp-confirmation]").first.inner_text()
        step("confirm_bringing_ice", "you're bringing ice." in txt, repr(txt[:120]))
        g = pg.locator("[data-testid=calendar-google]")
        step("google_label", "add to Google Calendar" in await g.inner_text())
        step("ics_label", "Apple / Outlook (.ics)" in await pg.locator("[data-testid=calendar-ics]").inner_text())
        href = await g.get_attribute("href")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
        print("google href:", href[:300])
        step("google_base", href.startswith("https://calendar.google.com/calendar/render"))
        step("google_action", q.get("action") == ["TEMPLATE"])
        step("google_text", q.get("text") == ["TEST_Reminder UI"], q.get("text"))
        step("google_dates", q.get("dates") == ["20270314T210000/20270315T000000"], q.get("dates"))
        det = q.get("details", [""])[0]
        step("google_details", "You're bringing: ice" in det and f"/i/{iid}" in det, repr(det))
        step("google_location_exact", "TEST 9 Lane" in q.get("location", [""])[0], q.get("location"))
        await blk.scroll_into_view_if_needed()
        await pg.screenshot(path=str(OUT / "reminder_block.jpg"), quality=40, type="jpeg")
        async with pg.expect_download(timeout=10000) as d:
            await pg.click("[data-testid=calendar-ics]")
        dl = await d.value
        p = await dl.path()
        ics = Path(p).read_text()
        step("ics_filename", dl.suggested_filename == "party.ics", dl.suggested_filename)
        step("ics_dtstart", "DTSTART:20270314T210000" in ics)
        step("ics_summary", "SUMMARY:TEST_Reminder UI" in ics)
        step("ics_location", "LOCATION:" in ics and "TEST 9 Lane" in ics)
        step("ics_desc", "DESCRIPTION:You're bringing: ice" in ics)
        step("ics_valarm", "BEGIN:VALARM" in ics and "TRIGGER:-P1D" in ics)
        print("ICS:\n" + ics)
        # email box
        lbl = await pg.locator("label[for=reminder-email]").inner_text()
        step("email_label", lbl.strip() == "want an email reminder the day before?", lbl)
        step("save_disabled_empty", await pg.locator("[data-testid=reminder-email-save]").is_disabled())
        await pg.fill("[data-testid=reminder-email-input]", "bad@x")
        await pg.click("[data-testid=reminder-email-save]")
        await pg.wait_for_timeout(1500)
        err = pg.locator("[data-testid=reminder-email-error]")
        step("invalid_email_error", await err.count() > 0, (await err.inner_text()) if await err.count() else "none (maybe native validation)")
        await pg.fill("[data-testid=reminder-email-input]", "notanemail")
        await pg.click("[data-testid=reminder-email-save]")
        await pg.wait_for_timeout(1500)
        valmsg = await pg.eval_on_selector("[data-testid=reminder-email-input]", "e => e.validationMessage")
        print("native validationMessage for 'notanemail':", valmsg, "| app error count:", await err.count())
        await pg.screenshot(path=str(OUT / "email_invalid.jpg"), quality=40, type="jpeg")
        await pg.fill("[data-testid=reminder-email-input]", "delivered@resend.dev")
        await pg.click("[data-testid=reminder-email-save]")
        saved = pg.locator("[data-testid=reminder-email-saved]")
        await saved.wait_for(timeout=10000)
        st = await saved.inner_text()
        step("saved_text", "we'll email delivered@resend.dev the day before." in st, st)
        db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        doc = db.rsvps.find_one({"invite_id": iid})
        step("db_tz", doc.get("reminder_tz") == "America/New_York", doc.get("reminder_tz"))
        await pg.screenshot(path=str(OUT / "email_saved.jpg"), quality=40, type="jpeg")
        await pg.reload(wait_until="networkidle")
        await pg.wait_for_timeout(2500)
        opener = pg.locator("[data-testid=guest-doorbell], [data-testid=guest-open-button], [data-testid=guest-opening-tap]").first
        if await opener.count() and await opener.is_visible():
            await opener.click(timeout=15000, force=True)
        await saved.wait_for(timeout=30000)
        step("persists_after_reload", "delivered@resend.dev" in await saved.inner_text())
        await pg.click("[data-testid=reminder-email-cancel]")
        await pg.locator("[data-testid=reminder-email-input]").wait_for(timeout=10000)
        step("cancel_shows_box", await saved.count() == 0 and await pg.locator("[data-testid=reminder-email-input]").input_value() == "")
        step("db_cleared", db.rsvps.find_one({"invite_id": iid}).get("reminder_email") is None)
        # resave immediately after cancel (20s throttle?)
        await pg.fill("[data-testid=reminder-email-input]", "delivered@resend.dev")
        await pg.click("[data-testid=reminder-email-save]")
        await pg.wait_for_timeout(2000)
        e2 = await err.inner_text() if await err.count() else ""
        print("resave right after cancel ->", "saved" if await saved.count() else f"error: {e2}")
        await pg.screenshot(path=str(OUT / "resave_after_cancel.jpg"), quality=40, type="jpeg")
        step("no_page_errors", not errs, errs[:3])
    finally:
        await ctx.close()


async def other_flow(b, iid, answer, claim_none):
    ctx = await b.new_context(viewport={"width": 390, "height": 844})
    pg = await ctx.new_page()
    try:
        await open_invite(pg, iid)
        await pg.fill("[data-testid=rsvp-name]", "TEST_Guest")
        await pg.click(f"[data-testid=rsvp-answer-{answer}]")
        await pg.wait_for_timeout(400)
        if claim_none:
            await pg.click("[data-testid=rsvp-claim-none]")
        await pg.click("[data-testid=rsvp-submit]")
        await pg.locator("[data-testid=rsvp-confirmation]").first.wait_for(timeout=20000)
        await pg.wait_for_timeout(800)
        n = await pg.locator("[data-testid=bring-reminder]").count()
        step(f"no_block_{answer}{'_none' if claim_none else ''}", n == 0, n)
    except Exception as e:
        step(f"no_block_{answer} crashed", False, str(e)[:200])
    finally:
        await ctx.close()


async def main():
    ids = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        try:
            iid = make(); ids.append(iid)
            try:
                await main_flow(b, iid)
            except Exception as e:
                step("main_flow crashed", False, str(e)[:300])
            for ans, none in (("maybe", False), ("out", False), ("in", True)):
                await other_flow(b, iid, ans, none)
        finally:
            await b.close()
            db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            for i in ids:
                db.rsvps.delete_many({"invite_id": i})
                db.invites.delete_one({"id": i})
            print("cleaned", ids, "fails", fails)


asyncio.run(main())
