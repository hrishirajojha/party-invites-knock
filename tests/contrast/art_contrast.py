"""Text on the artwork: party name 7:1, tagline and details 4.5:1, each against what is directly behind it.

Surfaces: editor preview (style step and details step), guest invite (before and after "I'm in"), downloaded image.
Run: python3 /app/tests/contrast/art_contrast.py [look ids...]
Test invites are upserted with ids CT0..CTn and the title "TEST contrast"; nothing is deleted.
"""
import asyncio
import io
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.async_api import async_playwright

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/tests/contrast")
from dotenv import load_dotenv  # noqa: E402

load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

from guest_contrast import BASE, open_invite  # noqa: E402
from render import format_when, layout_json  # noqa: E402
from textstyle import apply_style, at_start, resolve_move, resolve_style, saved_ok  # noqa: E402

PRESETS = ["hp-megaphone-collage", "hp-retro-editorial", "hp-red-line-art", "hp-disco-burgundy", "hp-mint-champagne"]
GENERATED = {"cx-ed058526e7ea494f8fd8d6002a5f0f39": "dark", "cx-3812c83ce0124464b350cb4b281b8f12": "light",
             "cx-6a94de3ab94145068a675aa4869b4d79": "busy"}
LOOKS = sys.argv[1:] or PRESETS + list(GENERATED)
SIZES = [(390, 844), (1280, 800)]
NEED = {"title": 7.0, "line": 4.5, "meta": 4.5}
FIELDS = {"title": "House Party", "line": "Come hungry, stay late", "when": "2027-02-13T19:00", "where": "Jolly Gunj", "area": "Whitefield",
          "place": None, "dress_code": "", "bring": [], "plus_ones_max": None}
OUT = Path("/app/tests/contrast/shots")  # not under public/: writing there reloads the dev page

GRAB = r"""
() => {
  const frames = [...document.querySelectorAll('.inv-move')].filter((f) => f.getBoundingClientRect().width > 0);
  const f = frames.sort((a, b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width)[0];
  if (!f) return null;
  const fr = f.getBoundingClientRect(), k = 1080 / fr.width;
  const r = (e) => { const b = e.getBoundingClientRect(); return [(b.left - fr.left) * k, (b.top - fr.top) * k, b.width * k, b.height * k]; };
  const rgb = (c) => c.match(/[\d.]+/g).slice(0, 3).map(Number);
  return {
    lines: [...f.querySelectorAll('.inv-text')].map((e) => {
      // the glyphs, not the full-width centring box: measure the text's own extent
      const range = document.createRange(); range.selectNodeContents(e); const g = range.getBoundingClientRect();
      return { text: e.textContent, kind: [...e.classList].find((c) => c.startsWith('inv-') && c !== 'inv-text').slice(4),
        rect: [(g.left - fr.left) * k, (g.top - fr.top) * k, g.width * k, g.height * k], color: rgb(getComputedStyle(e).color) };
    }),
    plates: [...f.querySelectorAll('.inv-plate, .inv-area')].map((e) => ({ rect: r(e), color: getComputedStyle(e).backgroundColor }))
      .filter((p) => !/rgba\(0, 0, 0, 0\)|transparent/.test(p.color)).map((p) => ({ rect: p.rect, color: rgb(p.color) })),
  };
}
"""


def _lin(c):
    c = np.asarray(c, dtype=float) / 255
    return np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) @ np.array([0.2126, 0.7152, 0.0722])


def measure(art: np.ndarray, lines: list, plates: list) -> list:
    """Worst contrast of each line against the 5th and 95th percentile of what is behind its glyphs."""
    H, W = art.shape[:2]
    out = []
    for ln in lines:
        x, y, w, h = ln["rect"]
        y0, y1 = y + 0.15 * h, y + 0.85 * h  # the glyph band, not the line's spacing above and below
        xs, ys = slice(max(0, int(x)), min(W, int(np.ceil(x + w)))), slice(max(0, int(y0)), min(H, int(np.ceil(y1))))
        patch = art[ys, xs].astype(float).copy()
        if patch.size == 0:
            out.append({**ln, "ratio": None, "note": "outside the artwork"})
            continue
        gy, gx = np.mgrid[ys, xs]
        for p in plates:
            px, py, pw, ph = p["rect"]
            inside = (gx >= px) & (gx < px + pw) & (gy >= py) & (gy < py + ph)
            patch[inside] = p["color"]
        L = np.sort(_lin(patch.reshape(-1, 3)))
        lo, hi = L[int(0.05 * (len(L) - 1))], L[int(0.95 * (len(L) - 1))]
        fg = float(_lin(ln["color"]))
        ratio = min((max(fg, b) + 0.05) / (min(fg, b) + 0.05) for b in (lo, hi))
        out.append({"text": ln["text"][:40], "kind": ln["kind"], "ratio": round(float(ratio), 2), "need": NEED.get(ln["kind"], 4.5)})
    return out


def download_lines(t: dict, style: dict) -> tuple[list, list]:
    """The downloaded image's own layout (the same maths render_tall draws with)."""
    st = apply_style(t, style)
    content = {"title": FIELDS["title"], "line": FIELDS["line"], "when": format_when(FIELDS["when"]), "where": "address unlocks when you RSVP"}
    lines, plates = [], []
    hexrgb = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)]  # noqa: E731
    for i, a in enumerate(layout_json(st, 0, content)):
        k = 1080
        bx, by, bw, bh = (v * k for v in a["box"])
        if a.get("plate"):
            plates.append({"rect": [bx, by, bw, bh], "color": hexrgb(a["plate"])})
        if st.get("plate") and (st.get("move") or not st.get("plate_fit")):
            plates.append({"rect": [bx, by, bw, bh], "color": hexrgb(st["plate"])})
        elif st.get("plate"):
            pw = a["widest"] * k + 0.14 * bw
            px = bx if st["align"] == "left" else bx + bw - pw if st["align"] == "right" else bx + (bw - pw) / 2
            plates.append({"rect": [px, a["top"] * k - 0.05 * bw, pw, a["total"] * k + 0.1 * bw], "color": hexrgb(st["plate"])})
        y = a["top"] * k
        align = "center" if st.get("spaces") and not st.get("move") else st.get("align", "center")
        for ln in a["lines"]:
            y += ln.get("pre", 0) * k
            w = ln["w"] * k
            left = bx + a["pad_x"] * k
            x = left if align == "left" else left + a["iw"] * k - w if align == "right" else left + (a["iw"] * k - w) / 2
            lines.append({"text": ln["text"], "kind": ln["kind"], "rect": [x, y, w, ln["step"] * k], "color": hexrgb(ln["color"])})
            y += ln["step"] * k + (a["gap"] * k if ln.get("gap_after") else 0)
    return lines, plates


async def editor(page, look, w):
    bodies = []
    page.on("pageerror", lambda e: print("PAGEERR", str(e)[:300]))
    page.on("request", lambda r: bodies.append(r.post_data) if r.url.endswith("/api/layout") and r.method == "POST" else None)
    await page.goto(f"{BASE}/make/house_party/{look}", wait_until="domcontentloaded", timeout=60000)
    await page.get_by_test_id("style-pairing-0").wait_for(timeout=60000)  # the artwork has been read
    await page.wait_for_timeout(800)
    await page.get_by_test_id("field-party-name").fill(FIELDS["title"])
    await page.wait_for_timeout(2000)
    res = {}
    nm = lambda: page.get_by_test_id("field-party-name").input_value()  # noqa: E731
    await page.get_by_test_id("editor-preview").click()
    await page.wait_for_timeout(1500)
    res["editor style step"] = await page.evaluate(GRAB)
    await page.get_by_test_id("editor-preview-full").screenshot(path=str(OUT / f"{look}-{w}-editor-style.jpg"), type="jpeg", quality=70)
    await page.get_by_test_id("editor-preview-full").get_by_role("button", name="Close").click()
    await page.wait_for_timeout(600)
    if not await nm():  # the name must survive opening the preview
        print("NAME LOST after closing the preview")
        await page.get_by_test_id("field-party-name").fill(FIELDS["title"])
    if await page.get_by_test_id("style-next-button").is_disabled():
        print("DISABLED", repr(await page.get_by_test_id("field-party-name").input_value()), await page.evaluate("document.querySelector('.style-step')?.innerText.slice(-120)"))
    await page.get_by_test_id("style-next-button").click()
    await page.get_by_test_id("field-one-line").fill(FIELDS["line"])
    await page.get_by_test_id("when-quick-this-saturday").click()
    await page.get_by_test_id("field-where").fill(FIELDS["where"])
    await page.get_by_test_id("field-where-area").fill(FIELDS["area"])
    await page.wait_for_timeout(2500)
    await page.get_by_test_id("editor-preview").click()
    await page.wait_for_timeout(1500)
    res["editor details step"] = await page.evaluate(GRAB)
    await page.get_by_test_id("editor-preview-full").screenshot(path=str(OUT / f"{look}-{w}-editor-details.jpg"), type="jpeg", quality=70)
    payload = json.loads(bodies[-1])["style"] if bodies else None
    return res, payload


async def guest(page, iid, look, w):
    res = {}
    await open_invite(page, iid)
    await page.wait_for_timeout(1500)
    res["guest before I'm in"] = await page.evaluate(GRAB)
    await page.screenshot(path=str(OUT / f"{look}-{w}-guest-before.jpg"), type="jpeg", quality=70)
    await page.get_by_test_id("rsvp-name").fill("TEST contrast")
    await page.get_by_test_id("rsvp-answer-in").click()
    await page.get_by_test_id("rsvp-submit").click()
    await page.get_by_test_id("rsvp-confirmation").wait_for(timeout=15000)
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(1500)
    res["guest after I'm in"] = await page.evaluate(GRAB)
    await page.screenshot(path=str(OUT / f"{look}-{w}-guest-after.jpg"), type="jpeg", quality=70)
    return res


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    import server
    owner = (await db.invites.find_one({"id": "1M03a5B"}, {"owner_id": 1}))["owner_id"]
    rows, fails = [], []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for n, look in enumerate(LOOKS):
            t = await db.templates.find_one({"id": look}, {"_id": 0})
            art = np.asarray(Image.open(io.BytesIO(await server.load_art(t))).convert("RGB").resize((1080, 1920)))
            label = GENERATED.get(look, "preset")
            for w, h in SIZES:
                found = {}
                try:
                    ctx = await browser.new_context(viewport={"width": w, "height": h})
                    page = await ctx.new_page()
                    got, payload = await editor(page, look, w)
                    found.update(got)
                    await ctx.close()
                    if w == SIZES[0][0]:  # one invite per look, made from what the editor sent
                        t = await db.templates.find_one({"id": look}, {"_id": 0})
                        meta = t["style_meta"]
                        style = resolve_style(meta, {**payload, "position": "saved"}) if (
                            saved_ok(meta) and at_start(meta, payload)) else resolve_move(meta, payload)
                        iid = f"CT{n:05d}"
                        await db.invites.update_one({"id": iid}, {"$set": {
                            "id": iid, "occasion": "house_party", "template_id": look, "variant": 0,
                            "fields": FIELDS,
                            "song": None, "style": style, "created_at": "2026-12-17T00:00:00+00:00", "manage_token_hash": "test-contrast",
                            "owner_id": owner, "test": True}}, upsert=True)
                        dl, dp = download_lines(t, style)
                        for m in measure(art, dl, dp):
                            rows.append({"look": look, "kind_of_look": label, "surface": "downloaded image", "width": "-", **m})
                    ctx = await browser.new_context(viewport={"width": w, "height": h})
                    page = await ctx.new_page()
                    found.update(await guest(page, f"CT{n:05d}", look, w))
                    await ctx.close()
                except Exception as exc:
                    fails.append({"look": look, "width": w, "error": str(exc)[:300]})
                    print("ERROR", look, w, str(exc)[:300])
                for surface, g in found.items():
                    if not g:
                        fails.append({"look": look, "width": w, "surface": surface, "error": "no text found"})
                        continue
                    for m in measure(art, g["lines"], g["plates"]):
                        rows.append({"look": look, "kind_of_look": label, "surface": surface, "width": w, **m})
        await browser.close()
    bad = [r for r in rows if r["ratio"] is not None and r["ratio"] < r["need"]]
    print(f"{len(rows)} lines measured, {len(bad)} below their limit, {len(fails)} errors")
    for r in bad:
        print("FAIL", json.dumps(r, ensure_ascii=False))
    for f in fails:
        print("ERR", json.dumps(f))
    json.dump({"rows": rows, "fails": fails}, open(OUT / "report.json", "w"), indent=1, ensure_ascii=False)
    return 1 if bad or fails else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
