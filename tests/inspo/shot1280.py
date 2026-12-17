import asyncio, glob
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1])
        for w, h, n in ((1280, 800, "inspo-1280.jpg"), (390, 844, "inspo-390.jpg")):
            pg = await b.new_page(viewport={"width": w, "height": h})
            await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
            await pg.click("[data-testid=look-tab-inspiration]")
            await pg.set_input_files("[data-testid=inspo-file-input]", [f"/app/tests/e2e/artifacts/ref{i}.jpg" for i in range(3)])
            await pg.wait_for_timeout(800)
            await pg.locator("[data-testid=inspo-upload-button]").scroll_into_view_if_needed()
            await pg.mouse.wheel(0, -120); await pg.wait_for_timeout(400)
            await pg.screenshot(path=n, quality=75, type="jpeg")
            for sel in ("inspo-upload-button", "inspo-limit-hint"):
                print(w, sel, await pg.evaluate(f"(()=>{{const e=document.querySelector('[data-testid={sel}]'),c=getComputedStyle(e);return c.color+' on '+c.backgroundColor+' '+c.borderStyle+' op '+c.opacity}})()"))
            await pg.close()
        await b.close()
asyncio.run(main())
