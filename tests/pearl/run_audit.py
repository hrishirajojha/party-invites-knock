# Pearl background UI audit across maker screens at 390x844 and 1280x800 (run: python tests/pearl/run_audit.py)
import asyncio, json, os, sys
from playwright.async_api import async_playwright

B = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
AUDIT = open(os.path.join(os.path.dirname(__file__), "audit.js")).read()
T = json.load(open("/tmp/tickets.json"))
PARTY = sys.argv[1] if len(sys.argv) > 1 else "merNLo9"
SIZES = [("phone", 390, 844), ("laptop", 1280, 800)]
SHOTS = "/app/test_reports/shots/pearl"
os.makedirs(SHOTS, exist_ok=True)
results = {}


async def audit(page, name, size):
    await page.wait_for_timeout(1200)
    r = await page.evaluate(AUDIT)
    # scroll test: ::before must stay fixed
    y0 = await page.evaluate("window.scrollY")
    await page.mouse.wheel(0, 600); await page.wait_for_timeout(300)
    r["scrolled"] = (await page.evaluate("window.scrollY")) - y0
    r["beforePosAfterScroll"] = await page.evaluate("getComputedStyle(document.body,'::before').position")
    await page.evaluate("window.scrollTo(0,0)")
    await page.screenshot(path=f"{SHOTS}/{size}_{name}.jpg", quality=40, full_page=False)
    results[f"{size}:{name}"] = r
    print(f"== {size}:{name} class={r['bodyClass']!r} pos={r['beforePos']} anim={r['beforeAnim']} scrolled={r['scrolled']}")
    print("   bg:", r["beforeBg"][:220])
    print("   cream:", r["cream"][:8]); print("   transparent:", r["transparent"][:10])
    print("   solid:", json.dumps(r["solidChecks"])[:700])
    for lc in r["lowContrast"][:15]: print("   LOW:", lc)


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for size, w, h in SIZES:
            ctx = await br.new_context(viewport={"width": w, "height": h}, user_agent="Mozilla/5.0 (X11; Linux x86_64) Chrome/124 Safari/537.36")
            page = await ctx.new_page()
            bgreq = []
            page.on("response", lambda resp: bgreq.append((resp.url.split("/api/")[1][:60], resp.status, resp.headers.get("content-length"))) if "/api/bg/" in resp.url else None)
            page.on("pageerror", lambda e: print("PAGEERROR", e))
            for name, path in [("home", "/"), ("picklook", "/make/house_party"), ("signin", "/sign-in"), ("guest", "/i/7aeI9V8"), ("studio", "/studio")]:
                await page.goto(B + path, wait_until="networkidle"); await audit(page, name, size)
            # editor style step -> details step
            await page.goto(B + "/make/house_party/hp-red-line-art", wait_until="networkidle")
            await page.fill('[data-testid="field-party-name"]', "TEST_Pearl"); await page.wait_for_timeout(2500)
            await audit(page, "editor_style", size)
            await page.click('[data-testid="style-next-button"]'); await page.wait_for_timeout(800)
            await audit(page, "editor_details", size)
            inp = page.locator("input.ink-input:visible, textarea:visible").nth(1)
            await inp.focus(); await page.wait_for_timeout(300)
            print("   focus border:", await inp.evaluate("e=>[getComputedStyle(e).borderColor,getComputedStyle(e).boxShadow,getComputedStyle(e).outlineColor]"))
            hov = page.locator(".pill-ink:visible").first
            if await hov.count():
                await hov.hover(); await page.wait_for_timeout(300)
                print("   pill-ink hover bg:", await hov.evaluate("e=>[e.textContent.trim().slice(0,30),getComputedStyle(e).backgroundColor,getComputedStyle(e).color]"))
            # signed in
            await page.goto(B + "/sign-in", wait_until="networkidle")
            await page.wait_for_function("window.Clerk && window.Clerk.loaded", timeout=30000)
            btn = await page.evaluate("(()=>{const b=document.querySelector('.cl-formButtonPrimary');return b?[getComputedStyle(b).backgroundColor,getComputedStyle(b).backgroundImage.slice(0,120)]:null})()")
            print("   clerk continue:", btn)
            tk = T["a"][0 if size == "phone" else 1]
            await page.evaluate("async (t)=>{const si=await window.Clerk.client.signIn.create({strategy:'ticket',ticket:t});await window.Clerk.setActive({session:si.createdSessionId});}", tk)
            await page.wait_for_timeout(1500)
            await page.goto(B + "/parties", wait_until="networkidle"); await page.wait_for_timeout(1500); await audit(page, "parties", size)
            await page.goto(B + f"/parties/{PARTY}/out", wait_until="networkidle"); await page.wait_for_timeout(1500); await audit(page, "party_out", size)
            await page.goto(B + f"/parties/{PARTY}", wait_until="networkidle"); await page.wait_for_timeout(1500); await audit(page, "party_manage", size)
            print("BG REQUESTS", size, sorted(set(bgreq)))
            await ctx.close()
        await br.close()
    json.dump(results, open("/tmp/pearl_results.json", "w"), indent=1)

asyncio.run(main())
