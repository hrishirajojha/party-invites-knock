import asyncio, glob
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
EXE = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))[-1]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE); pg = await b.new_page()
        pg.on("console", lambda m: m.type in ("error", "warning") and print("console", m.text[:200]))
        pg.on("response", lambda r: "/api/" in r.url and print(r.status, r.url[len(URL):]))
        await pg.goto(f"{URL}/make/seasonal_party", wait_until="networkidle"); await pg.wait_for_timeout(1500)
        print(await pg.locator(".kind-pills").count())
        await b.close()
asyncio.run(main())
