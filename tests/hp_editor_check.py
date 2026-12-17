# Playwright body (browser_automation): house party editor preview per pairing — fonts, sentence case, tracking, sizes, overflow
import json
B = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
CFG = globals().get("CFG", {"look": "cx-792cb541a434445aaa3ddcca3ecac8e5", "w": 1280, "h": 1000, "title": "Priya Rooftop", "line": "COME HUNGRY, STAY LATE", "shot": False})
MEASURE = """() => { const p = document.querySelector('[data-testid=editor-preview]'); const pr = p.getBoundingClientRect();
  return [...p.querySelectorAll('.inv-text')].map(e => { const s = getComputedStyle(e); const r = e.getBoundingClientRect();
   const rg = document.createRange(); rg.selectNodeContents(e); const tr = rg.getBoundingClientRect();
   return {kind: [...e.classList].find(c => c.startsWith('inv-') && c !== 'inv-text'), text: e.innerText, fam: s.fontFamily.split(',')[0].replace(/"/g,''),
     style: s.fontStyle, size: parseFloat(s.fontSize), ls: s.letterSpacing, tt: s.textTransform,
     out: tr.left < pr.left - 1 || tr.right > pr.right + 1 || tr.top < pr.top - 1 || tr.bottom > pr.bottom + 1,
     scrollOver: e.scrollWidth > e.clientWidth + 1}; }) }"""
await page.set_viewport_size({"width": CFG["w"], "height": CFG["h"]})
results = []
await page.goto(B + "/make/house_party/" + CFG["look"], wait_until="networkidle")
for i in range(6):
    try:
        if i > 0:
            await page.click('[data-testid="edit-style-button"]', force=True)
            await page.wait_for_selector('[data-testid="style-pairing-0"]', timeout=15000)
        await page.fill('[data-testid="field-party-name"]', CFG["title"])
        card = page.locator(f'[data-testid="style-pairing-{i}"]')
        label = (await card.inner_text()).split("\n")[-1]
        await card.click(force=True)
        await page.wait_for_timeout(700)
        await page.click('[data-testid="style-next-button"]', force=True)
        await page.wait_for_selector('[data-testid="field-one-line"]', timeout=15000)
        await page.fill('[data-testid="field-one-line"]', CFG["line"])
        if i == 0:
            q = page.locator('[data-testid^="when-quick-"]').first
            if await q.count():
                await q.click(force=True)
            await page.fill('[data-testid="field-where"]', "12 Lime Street")
        await page.wait_for_timeout(2500)
        m = await page.evaluate(MEASURE)
        bad = [x for x in m if x["fam"] in ("Archivo Narrow", "Oswald", "DM Sans")]
        t = [x for x in m if x["kind"] == "inv-title"]; ln = [x for x in m if x["kind"] == "inv-line"]; me = [x for x in m if x["kind"] == "inv-meta"]
        r = {"i": i, "label": label, "title": [(x["text"], x["fam"], x["size"]) for x in t], "line": [(x["text"], x["fam"], x["style"], x["size"]) for x in ln],
             "meta": [(x["text"], x["fam"], x["size"], x["ls"]) for x in me], "banned": bad, "out": [x["text"] for x in m if x["out"]]}
        if t and ln:
            r["line/title"] = round(ln[0]["size"] / t[0]["size"], 2)
        if me and ln:
            r["meta<line"] = me[0]["size"] < ln[0]["size"]
        print(json.dumps(r, ensure_ascii=False))
        if CFG.get("shot"):
            await page.screenshot(path=f"/app/test_reports/shots/it22_{CFG['look'][:6]}_{CFG['w']}_{i}.jpg", quality=40, full_page=False)
    except Exception as e:
        print("ERR pairing", i, e)
