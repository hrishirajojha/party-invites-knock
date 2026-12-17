import asyncio, json, sys
from playwright.async_api import async_playwright

LOOK = "cx-be98bfbc435d448588db689f31bfb48d"
URL = f"https://party-invites-knock--8az0eb0z.preview.emergentagent.com/make/house_party/{LOOK}"
OUT = "/app/frontend/public/review"
SIG = """() => { const f = document.querySelector('[data-testid=editor-preview] .inv-move'); const fr = f.getBoundingClientRect();
  const r = (e) => { const b = e.getBoundingClientRect(); return [Math.round(b.left - fr.left), Math.round(b.top - fr.top), Math.round(b.width), Math.round(b.height)]; };
  return { text: [...f.querySelectorAll('.inv-text')].map((e) => [e.textContent, ...r(e), getComputedStyle(e).color, getComputedStyle(e).fontSize]),
           plates: [...f.querySelectorAll('.inv-plate')].map((e) => [...r(e), getComputedStyle(e).backgroundColor]),
           hint: document.querySelector('[data-testid=style-panel-hint]')?.textContent || null,
           colours: [...document.querySelectorAll('[data-testid^=style-colour-]')].map((e) => e.getAttribute('aria-label')) }; }"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, record_video_dir="/app/tests/drag/drag", record_video_size={"width": 390, "height": 844})
        page = await ctx.new_page()
        await page.goto(URL)
        await page.get_by_test_id("field-party-name").fill("House Party", timeout=20000)
        await page.wait_for_timeout(2500)
        # keep the preview and the sliders on screen together
        await page.get_by_test_id("style-slider-y").scroll_into_view_if_needed()
        await page.evaluate("window.scrollBy(0, 120)")
        await page.wait_for_timeout(500)
        jumps, samples = [], []

        async def drag(testid, frm, to, steps=50, stops=()):
            box = await page.get_by_test_id(testid).bounding_box()
            px = lambda v: box["x"] + 22 + (box["width"] - 44) * v / 100
            cy = box["y"] + box["height"] / 2
            await page.mouse.move(px(frm), cy)
            await page.mouse.down()
            for i in range(steps + 1):
                v = frm + (to - frm) * i / steps
                await page.mouse.move(px(v), cy)
                await page.wait_for_timeout(35)
            before = await page.evaluate(SIG)
            await page.mouse.up()
            await page.wait_for_timeout(600)
            after = await page.evaluate(SIG)
            jumps.append({"slider": testid, "to": to, "same": before == after})
            if before != after:
                print("JUMP", testid, to, json.dumps(before)[:600], json.dumps(after)[:600])
            samples.append({"slider": testid, "to": to, **after})

        # top to bottom in a few holds, then left to right
        for frm, to in ((44, 0), (0, 25), (25, 44), (44, 70), (70, 100)):
            await drag("style-slider-y", frm, to)
        await drag("style-slider-y", 100, 44)
        for frm, to in ((56, 0), (0, 100), (100, 56)):
            await drag("style-slider-x", frm, to)
        await page.wait_for_timeout(800)
        await ctx.close()
        print(json.dumps({"jumps": jumps}))
        for s in samples:
            print(s["slider"], s["to"], "plates", s["plates"], "hint", s["hint"], "colours", s["colours"][:3], "first", s["text"][0][1:3] if s["text"] else None)

        # stills: full-size preview at the three places
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        page = await ctx.new_page()
        await page.goto(URL)
        await page.get_by_test_id("field-party-name").fill("House Party", timeout=20000)
        await page.wait_for_timeout(2500)
        for name, y in (("sky", 0), ("navy-panel", 44), ("mirror-tiles", 100)):
            box = await page.get_by_test_id("style-slider-y").bounding_box()
            cy = box["y"] + box["height"] / 2
            await page.get_by_test_id("style-slider-y").scroll_into_view_if_needed()
            box = await page.get_by_test_id("style-slider-y").bounding_box()
            cy = box["y"] + box["height"] / 2
            await page.mouse.move(box["x"] + 22 + (box["width"] - 44) * 0.44, cy)
            await page.mouse.down()
            await page.mouse.move(box["x"] + 22 + (box["width"] - 44) * y / 100, cy, steps=8)
            await page.mouse.up()
            await page.wait_for_timeout(700)
            if name == "navy-panel":  # move off the designed start so the text snaps into the navy panel alone
                bx = await page.get_by_test_id("style-slider-y").bounding_box()
                await page.mouse.move(bx["x"] + 22 + (bx["width"] - 44) * 0.44, bx["y"] + bx["height"] / 2)
                await page.mouse.down()
                await page.mouse.move(bx["x"] + 22 + (bx["width"] - 44) * float(sys.argv[1] if len(sys.argv) > 1 else 0.6), bx["y"] + bx["height"] / 2, steps=8)
                await page.mouse.up()
                await page.wait_for_timeout(700)
            sig = await page.evaluate(SIG)
            print(name, "plates", sig["plates"], "hint", sig["hint"], "colours", sig["colours"])
            await page.get_by_test_id("editor-preview").click()
            await page.wait_for_timeout(1500)
            await page.get_by_test_id("editor-preview-full").screenshot(path=f"/app/tests/drag/still-{name}.jpg", quality=80, type="jpeg")
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(700)
        await ctx.close()
        await b.close()

asyncio.run(main())
