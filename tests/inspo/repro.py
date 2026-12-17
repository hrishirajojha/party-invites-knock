import asyncio
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/pw-browsers/chromium_headless_shell-1255/chrome-headless-shell-linux-arm64/chrome-headless-shell'); pg = await b.new_page(viewport={"width": 390, "height": 844})
        pg.on("response", lambda r: "/api/" in r.url and print(r.status, r.request.method, r.url[len(URL):][:90]))
        await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
        await pg.click("[data-testid=look-tab-inspiration]")
        await pg.set_input_files("[data-testid=inspo-file-input]", ["ref0.jpg", "ref1.jpg", "ref2.jpg"])
        await pg.click("[data-testid=inspo-analyze]")
        await pg.wait_for_timeout(30000)
        print((await pg.inner_text("[data-testid=inspo-panel]"))[:600])
        await b.close()
asyncio.run(main())
