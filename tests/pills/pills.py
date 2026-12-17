import asyncio, json, os, urllib.request, urllib.parse
from playwright.async_api import async_playwright
URL = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
SK = os.environ["CLERK_SECRET_KEY"]
def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None, method=method,
        headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))
async def colours(pg, tid):
    el = pg.locator(f"[data-testid={tid}]")
    await el.wait_for(timeout=15000); await el.scroll_into_view_if_needed()
    print(tid, repr(await el.inner_text()), await el.evaluate("e=>getComputedStyle(e).color+' on '+getComputedStyle(e).backgroundColor"))
    box = await el.bounding_box()
    return box
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in ((390, 844), (1280, 800)):
            pg = await b.new_page(viewport={"width": w, "height": h})
            await pg.goto(f"{URL}/manage/PILLtst?key=pill-test-key-2026", wait_until="networkidle")
            await colours(pg, "legacy-sign-in-keep-party"); await pg.wait_for_timeout(800)
            await pg.screenshot(path=f"keep-party-{w}.jpg", quality=60, type="jpeg")
            user = bapi("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]
            ticket = bapi("/sign_in_tokens", {"user_id": user["id"], "expires_in_seconds": 600})["token"]
            await pg.goto(f"{URL}/sign-in", wait_until="networkidle")
            await pg.wait_for_function("window.Clerk && window.Clerk.loaded", timeout=20000)
            await pg.evaluate("""async (t) => { const si = await window.Clerk.client.signIn.create({strategy: "ticket", ticket: t});
                await window.Clerk.setActive({session: si.createdSessionId}); }""", ticket)
            await pg.goto(f"{URL}/parties", wait_until="networkidle"); await pg.wait_for_timeout(4000)
            await colours(pg, "parties-make-another"); await pg.wait_for_timeout(500)
            await pg.screenshot(path=f"make-another-{w}.jpg", quality=60, type="jpeg")
            await pg.goto(f"{URL}/parties/merNLo9/out", wait_until="networkidle"); await pg.wait_for_timeout(1500)
            tid = await pg.evaluate("(Array.from(document.querySelectorAll('a.pill-ink')).find(a=>/guest list/.test(a.textContent))||{}).dataset?.testid")
            await colours(pg, tid); await pg.wait_for_timeout(500)
            await pg.screenshot(path=f"guest-list-{w}.jpg", quality=60, type="jpeg")
            await pg.close()
        await b.close()
asyncio.run(main())
