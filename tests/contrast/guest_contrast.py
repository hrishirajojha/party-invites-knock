"""Guest invite contrast check: every piece of text against what is directly behind it must reach 4.5:1.

Run: python3 /app/tests/contrast/guest_contrast.py [invite ids...]
Writes screenshots to /app/frontend/public/review/contrast/ and exits non-zero on any failure.
RSVPs made by the check use the name "Contrast check" and are left in place (nothing is deleted). Runs at 390px and 1280px.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BASE = os.environ.get("APP_URL") or next(
    ln.split("=", 1)[1].strip() for ln in open("/app/frontend/.env") if ln.startswith("REACT_APP_BACKEND_URL="))
INVITES = sys.argv[1:] or ["7aeI9V8", "K5Sxpn9", "x702f2v"]  # dark, in between, light details sections
STATES = ["before", "name typed", "I'm in", "maybe", "can't"]
OUT = Path("/app/tests/contrast/guest-shots")  # not under public/: writing there reloads the dev page
NAME = "Contrast check"

MEASURE = r"""
() => {
  const parse = (c) => {
    if (!c) return null;
    let m = c.match(/^rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(/[\s,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
    m = c.match(/^color\(srgb\s+([^)]+)\)/);
    if (m) { const p = m[1].split(/[\s\/]+/).filter(Boolean).map(Number); return [p[0] * 255, p[1] * 255, p[2] * 255, p.length > 3 ? p[3] : 1]; }
    return null;
  };
  const over = (top, under) => { const a = top[3]; return [0, 1, 2].map((i) => top[i] * a + under[i] * (1 - a)).concat(1); };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  // the solid colour directly behind an element: its own fill or its ancestors' fills, stacked
  const behind = (el) => {
    const stack = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const bg = parse(getComputedStyle(n).backgroundColor);
      if (bg && bg[3] > 0) { stack.push(bg); if (bg[3] >= 1) break; }
    }
    let col = [255, 255, 255, 1];
    for (let i = stack.length - 1; i >= 0; i -= 1) col = over(stack[i], col);
    return col;
  };
  const opacity = (el) => { let o = 1; for (let n = el; n && n.nodeType === 1; n = n.parentElement) o *= Number(getComputedStyle(n).opacity); return o; };
  const visible = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none"; };
  const root = document.querySelector('[data-testid="guest-details-section"]');
  if (!root) return { error: "no details section" };
  const label = (el) => (el.getAttribute("data-testid") || el.className || el.tagName).toString().slice(0, 40);
  const out = [];
  const check = (el, text, fgCss, what) => {
    const bg = behind(el);
    const fg = parse(fgCss);
    if (!fg) return;
    const shown = over([fg[0], fg[1], fg[2], fg[3] * opacity(el)], bg);
    out.push({ what, el: label(el), text: text.trim().slice(0, 50), ratio: Math.round(ratio(shown, bg) * 100) / 100,
      fg: fgCss, bg: `rgb(${bg.slice(0, 3).map(Math.round).join(", ")})` });
  };
  root.querySelectorAll("*").forEach((el) => {
    if (!visible(el) || el.closest("iframe, .song-frame-holder")) return;
    if (el.matches("input, textarea")) {
      if (el.value) check(el, el.value, getComputedStyle(el).color, "typed text");
      else if (el.placeholder) check(el, el.placeholder, getComputedStyle(el, "::placeholder").color, "placeholder");
      return;
    }
    const own = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).map((n) => n.textContent).join(" ");
    if (own) check(el, own, getComputedStyle(el).color, el.matches("button:disabled") || el.closest("button:disabled") ? "disabled button" : "text");
  });
  return { items: out };
}
"""


async def open_invite(page, iid):
    await page.goto(f"{BASE}/i/{iid}", wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(3000)
    for tid in ("guest-doorbell", "guest-closed-card-tap"):
        if await page.get_by_test_id(tid).count():
            await page.get_by_test_id(tid).first.click()
            await page.wait_for_timeout(2400)
            break
    await page.get_by_test_id("guest-details-section").wait_for(timeout=15000)


async def reach(page, state):
    if state == "before":
        return
    await page.get_by_test_id("rsvp-name").fill(NAME)
    if state == "name typed":
        return
    answer = {"I'm in": "in", "maybe": "maybe", "can't": "out"}[state]
    await page.get_by_test_id(f"rsvp-answer-{answer}").click()
    await page.wait_for_timeout(300)
    await page.get_by_test_id("rsvp-submit").click()
    await page.get_by_test_id("rsvp-confirmation").wait_for(timeout=15000)
    await page.wait_for_timeout(800)


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    failures, total = [], 0
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        # one page per state: answered once at 390px, then the same page is widened to 1280px (one reply per state)
        for iid in INVITES:
            for state in STATES:
                ctx = await browser.new_context(viewport={"width": 390, "height": 844})
                page = await ctx.new_page()
                try:
                    await open_invite(page, iid)
                    await reach(page, state)
                    for vw, vh in ((390, 844), (1280, 800)):
                        await page.set_viewport_size({"width": vw, "height": vh})
                        await page.wait_for_timeout(900)
                        res = await page.evaluate(MEASURE)
                        items = res.get("items", [])
                        total += len(items)
                        bad = [i for i in items if i["ratio"] < 4.5]
                        failures += [{"invite": iid, "state": state, "width": vw, **b} for b in bad]
                        print(f"{iid:8} {vw:4} {state:11} {len(items):3} pieces, {len(bad)} under 4.5:1"
                              + (f", lowest {min(i['ratio'] for i in items)}" if items else ""))
                        await page.get_by_test_id("guest-details-section").scroll_into_view_if_needed()
                        await page.screenshot(path=str(OUT / f"{iid}-{vw}-{state.replace(chr(39), '').replace(' ', '-')}.png"), full_page=True)
                except Exception as exc:
                    failures.append({"invite": iid, "state": state, "error": str(exc)[:200]})
                    print(iid, state, "ERROR", str(exc)[:200])
                await ctx.close()
        await browser.close()
    print(f"\n{total} text pieces measured, {len(failures)} failures")
    for f in failures:
        print(json.dumps(f))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
