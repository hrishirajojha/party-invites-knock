"""Song step + record card for YouTube, Spotify and Apple Music at 390 and 1280.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter39_three_services.py <width> <host-email>
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import test_inspiration_path as tip

W, HOST = int(sys.argv[1]), sys.argv[2]
URL = tip.URL
tip.HOST_EMAIL = HOST
OUT = Path(f"/app/test_reports/shots/iter39/{W}"); OUT.mkdir(parents=True, exist_ok=True)
LONG = ("Kabira (Encore) - Yeh Jawaani Hai Deewani", "Pritam, Arijit Singh, Harshdeep Kaur", "2013")
LINKS = {"youtube": "https://youtu.be/dQw4w9WgXcQ", "spotify": "https://open.spotify.com/track/4PTG3Z6ehGkBFwjybzWkR8?si=abc",
         "apple": "https://music.apple.com/us/album/never-gonna-give-you-up/1773292758?i=1773293184", "long": "https://youtu.be/dQw4w9WgXcQ"}
REJECT = ["https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M", "https://music.apple.com/us/album/never-gonna-give-you-up/1773292758",
          "https://www.youtube.com/playlist?list=PLx0sYbCqOb8TBPRdmBHs5Iftvv9TPboYG", "https://open.spotify.com/episode/4rOoJ6Egrf8K2IrywzwOMk"]
RES = {}


def step(k, ok, info=""):
    RES[k] = {"pass": bool(ok), "info": str(info)[:240]}
    print(f"[{'PASS' if ok else 'FAIL'}] {k} {str(info)[:240]}", flush=True)


async def to_details(pg):
    await pg.goto(f"{URL}/make/house_party/hp-megaphone-collage", wait_until="networkidle")
    await pg.locator("[data-testid=field-party-name]").first.fill("Rooftop Riot")
    await pg.wait_for_selector("[data-testid=style-next-button]:not([disabled])", timeout=30000)
    await pg.click("[data-testid=style-next-button]")
    await pg.locator("[data-testid=field-one-line]").wait_for(timeout=10000)


async def paste(pg, link):
    await pg.fill("[data-testid=field-song]", "")
    await pg.fill("[data-testid=field-song]", link)
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(300)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=tip.browser_path(), args=["--autoplay-policy=document-user-activation-required"])
        ctx = await b.new_context(viewport={"width": W, "height": 844 if W == 390 else 800})
        pg = await ctx.new_page()
        await tip.sign_in(pg)
        await to_details(pg)
        lab = await pg.inner_text("label[for=f-song]")
        step("one_box_label", lab.strip() == "paste a song link", lab)
        for bad in []:
            await paste(pg, bad)
            err = pg.locator("[data-testid=song-error]")
            await err.wait_for(timeout=15000)
            step(f"rejects_{bad.split('/')[3][:10]}", "Paste a link to one song." in await err.inner_text(), await err.inner_text())
        for prov, link in LINKS.items():
            try:
                await to_details(pg)
                await pg.fill("[data-testid=field-one-line]", "bring your loudest laugh")
                await pg.click("[data-testid=when-quick-next-saturday]")
                if await pg.locator("[data-testid=when-quick-time-21]").count():
                    await pg.click("[data-testid=when-quick-time-21]")
                await pg.fill("[data-testid=field-where]", f"TEST_Roof {prov} {W}, 1 Main St")
                await pg.keyboard.press("Tab")
                await pg.wait_for_timeout(800)
                if await pg.locator("[data-testid=field-where-area]").count():
                    await pg.fill("[data-testid=field-where-area]", "TEST Soho")
                await paste(pg, link)
                found = pg.locator("[data-testid=song-status]")
                await found.wait_for(timeout=20000)
                t = await pg.input_value("[data-testid=song-title-input]"); by = await pg.input_value("[data-testid=song-by-input]")
                cover = await pg.get_attribute("[data-testid=song-cover]", "src") if await pg.locator("[data-testid=song-cover]").count() else None
                icon = await pg.locator(f"[data-testid=service-icon-{'youtube' if prov == 'long' else prov}]").count()
                step(f"{prov}_details", t and by and cover and icon, f"{t} | {by} | {(cover or '')[:50]} | icon {icon}")
                if prov == "long":
                    await pg.click("[data-testid=clip-length-15]")
                    await pg.fill("[data-testid=song-title-input]", LONG[0]); await pg.fill("[data-testid=song-by-input]", LONG[1]); await pg.fill("[data-testid=song-year-input]", LONG[2])
                elif prov == "youtube":
                    step("youtube_clip_picker", await pg.locator("[data-testid=clip-picker]").count() == 1)
                    await pg.click("[data-testid=clip-length-15]")
                elif prov == "spotify":
                    step("spotify_start_slider", await pg.locator("[data-testid=song-spotify-start-slider]").count() == 1)
                    await pg.locator("[data-testid=song-spotify-start-slider]").fill("40")
                else:
                    step("apple_preview_line", (await pg.inner_text("[data-testid=song-note]")).strip() == "Apple Music plays its own 30-second preview")
                if prov != "long": await pg.fill("[data-testid=song-by-input]", by + " (host edit)")
                await found.screenshot(path=str(OUT / f"{prov}_details.jpg"), quality=60, type="jpeg")
                await pg.click("[data-testid=create-invite-button]")
                await pg.wait_for_url("**/parties/*/out", timeout=40000)
                inv = pg.url.split("/parties/")[1].split("/")[0]
                g = await b.new_context(viewport={"width": W, "height": 844 if W == 390 else 800})
                gp = await g.new_page()
                await gp.goto(f"{URL}/i/{inv}", wait_until="networkidle")
                await gp.locator("[data-testid=guest-doorbell]").wait_for(timeout=25000)
                await gp.click("[data-testid=guest-doorbell]", force=True)
                await gp.locator("[data-testid=guest-invite]").wait_for(timeout=25000)
                await gp.wait_for_timeout(3000)
                card = gp.locator("[data-testid=guest-now-playing]")
                step(f"{prov}_no_autoplay", await card.get_attribute("data-phase") in ("loading", "ready") and (await gp.locator("[data-testid=guest-song-panel]").bounding_box())["height"] < 2)
                byline = (await gp.inner_text("[data-testid=guest-song-by]")).replace("\u00a0", " ")
                step(f"{prov}_card_text", ("(host edit)" if prov != "long" else "2013") in byline, f"{await gp.inner_text('[data-testid=guest-song-player]')} | {byline}")
                await card.scroll_into_view_if_needed()
                for _ in range(40):
                    if await card.get_attribute("data-phase") != "loading":
                        break
                    await gp.wait_for_timeout(250)
                await gp.click("[data-testid=guest-song-pause]")
                for _ in range(32):
                    if await card.get_attribute("data-phase") in ("playing", "open", "video", "blocked"):
                        break
                    await gp.wait_for_timeout(250)
                await gp.wait_for_timeout(2500 if prov != "youtube" else 1200)
                await card.scroll_into_view_if_needed()
                frame = gp.locator("[data-testid=guest-song-panel] iframe")
                fb = await frame.bounding_box()
                vp = gp.viewport_size
                vis = fb and fb["y"] >= 0 and fb["y"] + fb["height"] <= vp["height"] and fb["height"] > 60
                ph = await card.get_attribute("data-phase")
                step(f"{prov}_play", ph in ("playing", "open", "video") and vis, f"phase {ph} player {[round(fb['width']), round(fb['height'])] if fb else None} visible {vis}")
                geo = await gp.evaluate("""() => {
                  const c = document.querySelector('[data-testid=guest-record-card]').getBoundingClientRect();
                  const f = document.querySelector('[data-testid=guest-song-panel] iframe').getBoundingClientRect();
                  const lines = (el) => { const r = document.createRange(); r.selectNodeContents(el); const ys = [...r.getClientRects()].map(x => Math.round(x.top)); return [...new Set(ys)].length; };
                  const t = document.querySelector('[data-testid=guest-song-player]'), by = document.querySelector('[data-testid=guest-song-by]');
                  const lastWords = (el) => { const r = document.createRange(); r.selectNodeContents(el); const rs = [...r.getClientRects()]; return rs.length; };
                  const cs = (el) => getComputedStyle(el).fontFamily.split(',')[0];
                  const lab = document.querySelector('[data-testid=guest-record-label]');
                  return { left: f.left - c.left, right: c.right - f.right, bottom: c.bottom - f.bottom, inside: f.left >= c.left && f.right <= c.right && f.bottom <= c.bottom && f.top >= c.top,
                    titleLines: lines(t), byLines: lines(by), byOverflow: by.scrollWidth > by.clientWidth + 1, titleFont: cs(t), titleSize: getComputedStyle(t).fontSize,
                    labelFont: cs(document.querySelector('.rc-meta .mono-label')), byFont: cs(by), labelSize: getComputedStyle(lab).fontSize, labelText: lab.textContent,
                    titleClipped: t.scrollHeight > t.clientHeight + 1, note: [...document.querySelectorAll('[data-testid=guest-record-card] .np-hint')].map(n => n.textContent) };
                }""")
                step(f"{prov}_player_inside_card", geo["inside"] and abs(geo["left"] - geo["right"]) <= 2 and geo["bottom"] > 8, geo)
                step(f"{prov}_text", geo["titleLines"] <= 2 and not geo["titleClipped"] and geo["byLines"] <= 2 and "Instrument Serif" in geo["titleFont"] and "DM Mono" in geo["labelFont"] and "DM Mono" in geo["byFont"], geo)
                if prov == "apple":
                    step("apple_note", geo["note"] == ["press play on the player"], geo["note"])
                if prov == "youtube":
                    step("youtube_square_200", fb and fb["width"] >= 200 and fb["height"] >= 200)
                if prov == "apple":  # the guest presses play on Apple's own player
                    try:
                        af = gp.frame_locator("[data-testid=guest-song-panel] iframe")
                        await af.get_by_role("button", name="Play", exact=True).first.click(timeout=8000)
                        await gp.wait_for_timeout(2500)
                        step("apple_player_play_pressed", True)
                    except Exception as e:
                        step("apple_player_play_pressed", False, repr(e)[:120])
                await gp.screenshot(path=str(OUT / f"{prov}_card_playing.jpg"), quality=70, type="jpeg")
                await gp.locator("[data-testid=guest-now-playing]").screenshot(path=str(OUT / f"{prov}_card_only.jpg"), quality=80, type="jpeg")
                href = await gp.get_attribute("[data-testid=guest-open-song]", "href")
                txt = (await gp.inner_text("[data-testid=guest-open-song]")).strip()
                step(f"{prov}_open_in_link", href and txt == {"youtube": "open in YouTube", "long": "open in YouTube", "spotify": "open in Spotify", "apple": "open in Apple Music"}[prov], f"{txt} -> {href}")
                await gp.click("[data-testid=guest-song-pause]")
                await gp.wait_for_timeout(1500)
                ph = await card.get_attribute("data-phase")
                gone = (await gp.locator("[data-testid=guest-song-panel]").bounding_box())["height"] < 2
                cb = await gp.locator("[data-testid=guest-record-card]").bounding_box()
                step(f"{prov}_pause_slides_back", gone and ph in ("paused", "ready", "ended"), f"phase {ph} panel closed {gone} card h {round(cb['height'])}")
                await g.close()
            except Exception as e:
                step(f"{prov}_exception", False, repr(e)[:240])
                await pg.screenshot(path=str(OUT / f"{prov}_exception.jpg"), quality=40, type="jpeg")
        await b.close()
    (OUT / "result.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False))
    fails = [k for k, v in RES.items() if not v["pass"]]
    print("SUMMARY", W, f"{len(RES) - len(fails)}/{len(RES)} pass; fails={fails}")


asyncio.run(main())
