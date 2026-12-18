"""Iteration 31: "use my inspiration" with wedding references that contain people (Indian + US wedding), signed-in host.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter31_inspo_people.py <indian|us> <width> <host-email> [--fail]
--fail first simulates analyze failures (502 with the server's detail, then 500 with no detail) and checks the calm text,
the 3 images still listed, and no new session in the db. Saves both option artworks to /app/test_reports/inspo/.
"""
import asyncio, json, os, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from pymongo import MongoClient
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip  # sign_in, browser_path, clerk, URL

KIND, W, HOST = sys.argv[1], int(sys.argv[2]), sys.argv[3]
FAIL = "--fail" in sys.argv
H = 844 if W == 390 else 800
OCC = "indian_wedding" if KIND == "indian" else "us_wedding"
REFS = [f"/app/tests/refs/{'iw' if KIND == 'indian' else 'us'}{i}.jpg" for i in (1, 2, 3)]
OUT = Path("/app/test_reports/inspo"); OUT.mkdir(parents=True, exist_ok=True)
SHOTS = Path(f"/app/test_reports/shots/iter32/{KIND}_{W}"); SHOTS.mkdir(parents=True, exist_ok=True)
SOFT = "Something went wrong on our side. Your pictures are saved, try again in a minute."
PEOPLE = re.compile(r"\b(people|person|guests?|dancers?|dancing|bride\w*|groom\w*|couple|man|men|woman|women|girls?|boys?|child\w*|kids?|"
                    r"faces?|figures?|hands?|musicians?|drummer\w*|players?|crowd|family|portraits?|lady|ladies|gentlem\w*)\b", re.I)
PAIRS = {"indian": ["Royal", "Classic", "Flowing script", "Regal serif", "Folk", "Modern"],
         "us": ["Timeless", "Editorial", "Calligraphy", "Modern serif", "Romantic", "Coastal"]}
R = {"kind": KIND, "width": W, "host": HOST.split("+")[0], "steps": {}}
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
tip.HOST_EMAIL = HOST


PARTY = re.compile(r"\b(party|parties|rooftop riot|loudest laugh|come hungry)\b", re.I)
BRIDE, GROOM = ("Asha", "Ravi") if KIND == "indian" else ("Emma", "James")


async def no_party_words(pg, where):
    txt = await pg.evaluate("() => document.body.innerText + ' ' + [...document.querySelectorAll('input,textarea')].map(e => e.placeholder + ' ' + (e.getAttribute('aria-label')||'')).join(' ')")
    bad = sorted(set(m.group(0).lower() for m in PARTY.finditer(txt)))
    step(f"no_party_words_{where}", not bad, bad)


async def name_boxes(pg, a, b, where):
    la = await pg.evaluate(f"() => document.querySelector('label[for={a}]')?.textContent")
    lb = await pg.evaluate(f"() => document.querySelector('label[for={b}]')?.textContent")
    pa = await pg.get_attribute(f"#{a}", "placeholder"); pb = await pg.get_attribute(f"#{b}", "placeholder")
    step(f"name_boxes_{where}", la == "bride's name" and lb == "groom's name" and (pa, pb) == ("Asha", "Ravi"), f"{la}={pa} | {lb}={pb}")


def step(k, ok, info=""):
    R["steps"][k] = {"pass": bool(ok), "info": str(info)[:400]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:400]}", flush=True)


def analyses_24h():
    since = datetime.now(timezone.utc) - timedelta(days=1)
    return db.inspo_sessions.count_documents({"created_at": {"$gte": since}, "cap_reset": {"$ne": True}})


async def refs_listed(pg):
    return await pg.locator("[data-testid^=inspo-ref-]:not([data-testid*=remove])").count()


async def fail_path(pg):
    before = analyses_24h()
    for status, body in ((502, {"detail": SOFT}), (500, {})):
        def make(st, bd):
            async def handler(route):
                if route.request.method == "POST":
                    await route.fulfill(status=st, content_type="application/json", body=json.dumps(bd))
                else:
                    await route.continue_()
            return handler
        handler = make(status, body)
        await pg.route(re.compile(r".*/api/inspo/analyze$"), handler)
        await pg.click("[data-testid=inspo-analyze]")
        await pg.locator("[data-testid=inspo-analyze-error]").wait_for(timeout=15000)
        t = await pg.inner_text("[data-testid=inspo-analyze-error]")
        step(f"fail_{status}_calm_text", SOFT in t and "That didn't work" not in t, t.replace("\n", " "))
        step(f"fail_{status}_three_images_kept", await refs_listed(pg) == 3, await refs_listed(pg))
        step(f"fail_{status}_analyze_still_enabled", not await pg.locator("[data-testid=inspo-analyze]").is_disabled())
        await pg.unroute(re.compile(r".*/api/inspo/analyze$"))
    await pg.screenshot(path=str(SHOTS / "fail.jpg"), quality=40, type="jpeg")
    step("fail_no_session_created", analyses_24h() == before, f"before={before} after={analyses_24h()}")


async def maker_names(pg):
    await name_boxes(pg, "f-name-a", "f-name-b", "style_step")
    got = (await pg.input_value("[data-testid=field-name-a]"), await pg.input_value("[data-testid=field-name-b]"))
    step("early_names_carried_in", got == (BRIDE, GROOM), got)
    await pg.fill("[data-testid=field-name-b]", "")
    await pg.wait_for_timeout(500)
    step("both_names_required", await pg.locator("[data-testid=style-next-button]").is_disabled())
    await pg.fill("[data-testid=field-name-b]", GROOM)
    await pg.locator("[data-testid=wedding-name-boxes]").first.screenshot(path=str(SHOTS / "names_style_step.jpg"), quality=60, type="jpeg")
    await no_party_words(pg, "style_step")


async def details_names(pg):
    await name_boxes(pg, "d-name-a", "d-name-b", "details_step")
    got = (await pg.input_value("[data-testid=details-name-a]"), await pg.input_value("[data-testid=details-name-b]"))
    step("details_names_filled", got == (BRIDE, GROOM), got)
    ph = await pg.get_attribute("[data-testid=field-one-line]", "placeholder")
    step("details_tagline_example", ph == "together with their families", ph)
    await pg.locator("[data-testid=wedding-name-boxes]").first.screenshot(path=str(SHOTS / "names_details_step.jpg"), quality=60, type="jpeg")


async def fill_indian(pg):
    await maker_names(pg)
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.wait_for_timeout(1200)
    await check_pairs(pg)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
    await details_names(pg)
    await pg.fill("[data-testid=field-one-line]", "together with their families")
    n_sw = await pg.locator("[data-testid^=field-event-switch-]").count()
    step("event_switches_present", n_sw == 5, n_sw)
    await pg.click("[data-testid=field-event-switch-wedding]")
    sec = pg.locator("[data-testid=field-event-wedding]")
    await sec.locator("[data-testid=when-quick-next-saturday]").click()
    if await sec.locator("[data-testid=when-quick-time-19]").count():
        await sec.locator("[data-testid=when-quick-time-19]").click()
    await pg.wait_for_timeout(400)
    await sec.locator("[data-testid=field-where]").fill(f"TEST_Palace Lawn i31{W}, 9 Fort Road")
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(1200)
    if await sec.locator("[data-testid=field-where-area]").count():
        await sec.locator("[data-testid=field-where-area]").fill("TEST Amer, Jaipur")
    await sec.locator("[data-testid=field-event-dress-wedding]").fill("festive")
    step("wedding_row_filled", (await sec.locator("[data-testid=field-where]").input_value()).startswith("TEST_Palace"))


async def fill_us(pg):
    await maker_names(pg)
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.wait_for_timeout(1200)
    await check_pairs(pg)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)
    await details_names(pg)
    await pg.fill("[data-testid=field-one-line]", "together with their families")
    await pg.click("[data-testid=when-quick-next-saturday]")
    if await pg.locator("[data-testid=when-quick-time-17]").count():
        await pg.click("[data-testid=when-quick-time-17]")
    await pg.wait_for_timeout(400)
    await pg.fill("[data-testid=field-where]", f"TEST_Rosewood Hall i31{W}, 12 Elm St")
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(1200)
    if await pg.locator("[data-testid=field-where-area]").count():
        await pg.fill("[data-testid=field-where-area]", "TEST Napa, CA")
    have = {k: await pg.locator(f"[data-testid={k}]").count() for k in ("field-registry", "field-hotel", "field-carry-input")}
    step("registry_hotel_meal_fields", all(have.values()), have)
    await pg.fill("[data-testid=field-registry]", "https://example.com/TEST_registry")
    await pg.fill("[data-testid=field-hotel]", "https://example.com/TEST_hotel")
    for m in ("chicken", "fish", "vegetarian"):
        await pg.fill("[data-testid=field-carry-input]", m)
        await pg.press("[data-testid=field-carry-input]", "Enter")


async def check_pairs(pg):
    pills = await pg.locator("[data-testid^=style-pairing-]:not([data-testid=style-pairing-hindi-note])").evaluate_all(
        "els => els.map(e => (e.getAttribute('aria-label')||'').replace('Font pairing: ',''))")
    step(f"{KIND}_pairings", sorted(pills) == sorted(PAIRS[KIND]), pills)
    ttl = await pg.evaluate("""() => { const e = document.querySelector('[data-testid=editor-preview] .inv-title') ||
        [...document.querySelectorAll('[data-testid=editor-preview] .inv-text')][0]; return e ? e.textContent : null; }""")
    ttl = await pg.evaluate("() => document.querySelector('[data-testid=editor-preview]')?.innerText")
    step("preview_two_names", ttl and f"{BRIDE}" in ttl and f"& {GROOM}" in ttl.replace("\n", " "), (ttl or "")[:80])
    await pg.screenshot(path=str(SHOTS / "style_step.jpg"), quality=40, type="jpeg")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path())
        ctx = await b.new_context(viewport={"width": W, "height": H})
        pg = await ctx.new_page()
        pg.on("console", lambda m: m.type == "error" and print("CONSOLE ERR:", m.text[:160]))
        caught = {}

        async def on_resp(r):
            if "/api/inspo/analyze" in r.url and r.request.method == "POST":
                caught["analyze_status"] = r.status
                try:
                    caught["analyze"] = await r.json()
                except Exception:
                    caught["analyze_body"] = (await r.text())[:300]
            elif re.search(r"/api/inspo/[0-9a-f]{32}$", r.url) and r.status == 200:
                try:
                    caught["session"] = await r.json()
                except Exception:
                    pass
            elif "/api/invites" in r.url and r.request.method == "POST":
                caught["create_status"] = r.status
        pg.on("response", on_resp)
        try:
            await tip.sign_in(pg)
            await pg.goto(f"{URL}/make/{OCC}", wait_until="networkidle")
            await pg.evaluate("sessionStorage.removeItem('kk_inspo')")
            await pg.reload(wait_until="networkidle")
            await pg.click("[data-testid=look-tab-inspiration]")
            step("not_owner_mode", await pg.locator("[data-testid=inspo-owner-badge]").count() == 0)
            await pg.set_input_files("[data-testid=inspo-file-input]", REFS)
            await pg.locator("[data-testid=inspo-ref-2]").wait_for(timeout=15000)
            step("three_added", (await pg.inner_text("[data-testid=inspo-upload-title]")) == "3 of 3 added")
            if FAIL:
                await fail_path(pg)
            n0 = analyses_24h()
            t0 = time.monotonic()
            await pg.click("[data-testid=inspo-analyze]")
            await pg.locator("[data-testid=inspo-brief], [data-testid=inspo-analyze-error], [data-testid=inspo-cap-message]").first.wait_for(timeout=150000)
            step("analyze_ok_no_422", caught.get("analyze_status") == 200, f"status={caught.get('analyze_status')} {caught.get('analyze_body', '')} in {time.monotonic() - t0:.1f}s")
            if caught.get("analyze_status") != 200:
                await pg.screenshot(path=str(SHOTS / "analyze_fail.jpg"), quality=40, type="jpeg")
                return
            step("one_session_created", analyses_24h() == n0 + 1, f"{n0}->{analyses_24h()}")
            brief = caught["analyze"]["brief"]
            R["brief"] = brief
            print("BRIEF:", json.dumps(brief)[:700])
            step("brief_has_people_true", brief.get("has_people") is True, brief.get("has_people"))
            note = pg.locator("[data-testid=inspo-people-note]")
            step("people_note_shown", await note.count() == 1 and "left them out" in await note.inner_text(),
                 await note.inner_text() if await note.count() else "missing")
            chips = await pg.locator("[data-testid^=inspo-chip-]").all_inner_texts()
            bad = [c for c in chips if PEOPLE.search(c)]
            step("chips_no_people_words", not bad, f"chips={chips} bad={bad}")
            style = await pg.inner_text("[data-testid=inspo-style-note]")
            step("style_note_no_people", not PEOPLE.search(style), style)
            await pg.screenshot(path=str(SHOTS / "brief.jpg"), quality=40, type="jpeg")
            if "--singular" in sys.argv:  # probe: switch off plural/mass keep chips (garlands, flowers, foliage, trees) the QA counts as repeated
                keep_chips = pg.locator("[data-testid^=inspo-chip-keep-]")
                texts = await keep_chips.all_inner_texts()
                off = [i for i, t in enumerate(texts) if re.search(r"(s|foliage|greenery)$", t.strip())]
                if len(off) == len(texts):
                    off = off[1:]
                for i in off:
                    await pg.click(f"[data-testid=inspo-chip-keep-{i}]")
                R["keep_used"] = [t for i, t in enumerate(texts) if i not in off]
                print("KEEP USED:", R["keep_used"])
            await pg.click("[data-testid=inspo-generate]")
            done = """() => !document.querySelector('[data-testid=inspo-making]') && (document.querySelectorAll('a.look-tile[data-testid^="inspo-look-"]').length >= 2
                || !!document.querySelector('[data-testid=inspo-failed-line]') || !!document.querySelector('[data-testid=inspo-cap-message]'))"""
            await pg.locator("[data-testid=inspo-early-fields]").wait_for(timeout=20000)
            await name_boxes(pg, "early-title", "early-title-b", "while_you_wait")
            tag_ph = await pg.get_attribute("#early-line", "placeholder")
            step("early_tagline_example", tag_ph == "together with their families", tag_ph)
            await pg.fill("[data-testid=inspo-early-title]", BRIDE)
            await pg.fill("[data-testid=inspo-early-title-b]", GROOM)
            await pg.fill("[data-testid=early-line]" if await pg.locator("[data-testid=early-line]").count() else "#early-line", "together with their families")
            await pg.locator("[data-testid=inspo-early-fields]").scroll_into_view_if_needed()
            await pg.locator("[data-testid=inspo-early-fields]").screenshot(path=str(SHOTS / "names_while_you_wait.jpg"), quality=60, type="jpeg")
            await pg.wait_for_timeout(3000)
            await pg.wait_for_function(done, timeout=400000, polling=2000)
            for _ in range(2):
                if await pg.locator('a.look-tile[data-testid^="inspo-look-"]').count() >= 2 or not await pg.locator("[data-testid=inspo-retry-failed]").count():
                    break
                R.setdefault("retries", 0); R["retries"] += 1
                await pg.click("[data-testid=inspo-retry-failed]")
                await pg.wait_for_timeout(3000)
                await pg.wait_for_function(done, timeout=400000, polling=2000)
            gen_s = time.monotonic() - t0
            if await pg.locator("[data-testid=inspo-cap-message]").count():
                step("no_cap_message", False, await pg.inner_text("[data-testid=inspo-cap-message]"))
            tiles = pg.locator('a.look-tile[data-testid^="inspo-look-"]')
            ready = await tiles.count()
            step("both_options_ready", ready == 2, f"{ready} ready after {gen_s:.0f}s retries={R.get('retries', 0)}")
            await pg.screenshot(path=str(SHOTS / "options.jpg"), quality=40, type="jpeg")
            if ready:
                await pg.locator('a.look-tile[data-testid^="inspo-look-"]').first.scroll_into_view_if_needed()
                await pg.wait_for_timeout(1500)
                await pg.locator(".look-grid").screenshot(path=str(SHOTS / "both_options.jpg"), quality=60, type="jpeg")
            chips = await pg.locator("[data-testid^=inspo-chip-]").all_inner_texts()
            step("no_fire_pills", not [c for c in chips if re.search(r"\bfire|flame", c, re.I)], chips)
            await no_party_words(pg, "inspiration")
            step("generate_shown_when_none_failed", await pg.locator("[data-testid=inspo-generate]").count() == 1)
            sid = caught["analyze"]["session_id"]
            looks = [d for d in db.templates.find({"session_id": sid, "kind": "custom"}, {"_id": 0, "id": 1, "status": 1, "image_version": 1, "name": 1, "order": 1}).sort("order", 1)]
            R["looks"] = []
            for letter, lk in zip("AB", [l for l in looks if l["status"] == "ready"]):
                url = f"{URL}/api/art/{lk['id']}?v={lk.get('image_version')}"
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "kk-e2e"}), timeout=120) as r:
                    data, ct = r.read(), r.headers.get("Content-Type")
                path = OUT / f"{KIND}-{W}-option-{letter}.jpg"
                path.write_bytes(data)
                R["looks"].append({"letter": letter, "id": lk["id"], "name": lk.get("name"), "path": str(path), "bytes": len(data), "ctype": ct})
                step(f"option_{letter}_saved", ct and ct.startswith("image/") and len(data) > 10000, f"{path} {ct} {len(data)}B {lk.get('name')}")
            R["all_looks_status"] = [l["status"] for l in looks]
            # failed looks: only "try again", never "make my look"
            async def fake_failed(route):
                resp = await route.fetch(); body = await resp.json()
                for l in body.get("looks", []):
                    l["status"] = "failed"
                await route.fulfill(response=resp, json=body)
            sid_re = re.compile(r".*/api/inspo/[0-9a-f]{32}$")
            await pg.route(sid_re, fake_failed)
            await pg.reload(wait_until="networkidle")
            if await pg.locator("[data-testid=look-tab-inspiration]").count():
                await pg.click("[data-testid=look-tab-inspiration]")
            await pg.locator("[data-testid=inspo-failed-line]").wait_for(timeout=20000)
            step("failed_shows_only_try_again", await pg.locator("[data-testid=inspo-retry-failed]").count() == 1
                 and await pg.locator("[data-testid=inspo-generate]").count() == 0, await pg.inner_text("[data-testid=inspo-failed-line]"))
            await pg.screenshot(path=str(SHOTS / "failed_state.jpg"), quality=40, type="jpeg")
            await pg.unroute(sid_re)
            await pg.reload(wait_until="networkidle")
            if await pg.locator("[data-testid=look-tab-inspiration]").count():
                await pg.click("[data-testid=look-tab-inspiration]")
            tiles = pg.locator('a.look-tile[data-testid^="inspo-look-"]')
            await tiles.first.wait_for(timeout=20000)
            # pick option A and continue into the maker
            href = await tiles.first.get_attribute("href")
            await tiles.first.click()
            await pg.wait_for_url(f"**{href}", timeout=15000)
            await pg.locator("[data-testid=field-name-a]").wait_for(timeout=20000)
            step("maker_opened_from_option", OCC in pg.url, pg.url)
            if KIND == "indian":
                await fill_indian(pg)
            else:
                await fill_us(pg)
            await pg.wait_for_timeout(800)
            dis = await pg.locator("[data-testid=create-invite-button]").is_disabled()
            hint = await pg.inner_text("[data-testid=editor-create-hint]") if await pg.locator("[data-testid=editor-create-hint]").count() else ""
            step("create_enabled", not dis, hint)
            await pg.screenshot(path=str(SHOTS / "maker.jpg"), quality=40, type="jpeg")
            await no_party_words(pg, "details_step")
            await pg.click("[data-testid=create-invite-button]")
            await pg.wait_for_url("**/parties/*/out", timeout=40000)
            await pg.locator("[data-testid=share-link]").wait_for(timeout=15000)
            inv = pg.url.split("/parties/")[1].split("/")[0]
            R["invite_id"] = inv
            step("make_my_invite_ok", caught.get("create_status") in (200, 201), f"invite={inv} status={caught.get('create_status')}")
            await pg.screenshot(path=str(SHOTS / "out.jpg"), quality=40, type="jpeg")
            with urllib.request.urlopen(urllib.request.Request(f"{URL}/api/invites/{inv}", headers={"User-Agent": "kk-e2e"}), timeout=30) as r:
                pub = json.load(r)
            R["invite_public"] = {k: pub.get(k) for k in ("title", "template_id", "events", "registry_url", "hotel_url", "meals")}
            step("invite_heading", pub.get("title") == f"{BRIDE} & {GROOM}", pub.get("title"))
            await pg.goto(f"{URL}/parties/{inv}", wait_until="networkidle")
            await pg.locator("h1.headline").wait_for(timeout=20000)
            h1 = await pg.inner_text("h1.headline")
            step("host_page_heading", h1.startswith(f"{BRIDE} & {GROOM}"), h1)
            await no_party_words(pg, "host_page")
            await pg.screenshot(path=str(SHOTS / "host_page.jpg"), quality=40, type="jpeg")
            await pg.goto(f"{URL}/i/{inv}", wait_until="networkidle")
            await pg.wait_for_timeout(2500)
            await no_party_words(pg, "guest_invite")
            step("invite_uses_custom_look", pub.get("template_id") == looks[0]["id"] or looks[0]["id"] in json.dumps(pub), pub.get("template_id"))
        except Exception as e:
            step("exception", False, repr(e)[:300])
            await pg.screenshot(path=str(SHOTS / "exception.jpg"), quality=40, type="jpeg")
        finally:
            (SHOTS / "result.json").write_text(json.dumps(R, indent=1, ensure_ascii=False, default=str))
            fails = [k for k, v in R["steps"].items() if not v["pass"]]
            print("SUMMARY", KIND, W, f"{len(R['steps']) - len(fails)}/{len(R['steps'])} pass; fails={fails}")
            await ctx.close(); await b.close()


URL = tip.URL
asyncio.run(main())
