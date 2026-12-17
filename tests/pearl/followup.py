# Follow-up checks: --cobalt outside pearl (studio/guest), pill-ink hover periwinkle, colour-dot/host-initial cream, low contrast spans
import asyncio, json
from playwright.async_api import async_playwright
B = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
T = json.load(open("/tmp/tickets.json"))

async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(); ctx = await br.new_context(viewport={"width": 390, "height": 844}); page = await ctx.new_page()
        for path in ["/studio", "/i/7aeI9V8", "/"]:
            await page.goto(B + path, wait_until="networkidle"); await page.wait_for_timeout(800)
            print(path, await page.evaluate("""()=>{const d=document.createElement('div');d.style.cssText='background:var(--cobalt);border:2px solid var(--cobalt);color:var(--cobalt)';document.body.appendChild(d);const s=getComputedStyle(d);const r=[getComputedStyle(document.body).getPropertyValue('--cobalt')||'(empty)',s.backgroundColor,s.borderTopColor,s.color];d.remove();return r}"""))
        await page.goto(B + "/studio", wait_until="networkidle")
        inp = page.locator("input.ink-input").first; await inp.focus()
        print("studio input focus border:", await inp.evaluate("e=>getComputedStyle(e).borderColor"))
        await page.goto(B + "/make/house_party/hp-red-line-art", wait_until="networkidle")
        await page.fill('[data-testid="field-party-name"]', "TEST_Pearl"); await page.wait_for_timeout(2500)
        print("colour-dots:", await page.evaluate("Array.from(document.querySelectorAll('.colour-dot')).map(e=>[e.getAttribute('style'),getComputedStyle(e).backgroundColor,e.closest('[aria-label],[title]')?.getAttribute('aria-label')||e.parentElement.textContent.trim().slice(0,20)])"))
        print("spans top/middle parents:", await page.evaluate("Array.from(document.querySelectorAll('span')).filter(s=>s.textContent.trim()==='top').map(s=>{const a=[];let c=s;for(let i=0;i<4&&c;i++){a.push(c.tagName+'.'+c.className+' bg='+getComputedStyle(c).backgroundColor);c=c.parentElement}return a})"))
        print("placeholder:", await page.evaluate("getComputedStyle(document.querySelector('[data-testid=field-party-name]'),'::placeholder').color"))
        nxt = page.locator('[data-testid="style-next-button"]'); await nxt.hover(); await page.wait_for_timeout(400)
        print("style-next hover:", await nxt.evaluate("e=>[e.disabled,getComputedStyle(e).backgroundColor]"))
        await page.screenshot(path="/app/test_reports/shots/pearl/phone_editor_style_hover.jpg", quality=40)
        # signed in host-initial
        await page.goto(B + "/sign-in", wait_until="networkidle"); await page.wait_for_function("window.Clerk && window.Clerk.loaded", timeout=30000)
        await page.evaluate("async (t)=>{const si=await window.Clerk.client.signIn.create({strategy:'ticket',ticket:t});await window.Clerk.setActive({session:si.createdSessionId});}", T["a"][2])
        await page.goto(B + "/parties", wait_until="networkidle"); await page.wait_for_timeout(1500)
        print("host-initial:", await page.evaluate("(()=>{const e=document.querySelector('[data-testid=host-menu-initial]');const s=getComputedStyle(e);return [s.backgroundColor,s.color,s.borderColor,s.borderWidth]})()"))
        await ctx.close(); await br.close()
asyncio.run(main())
