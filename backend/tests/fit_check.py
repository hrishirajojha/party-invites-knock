import asyncio, io, json, os, sys
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
from motor.motor_asyncio import AsyncIOMotorClient
from PIL import Image, ImageDraw
from storage import get_object
from textstyle import compute_style_meta, apply_style, resolve_style
from render import layout_area, _PilMeasure, render_tall

LINE = "bring your loudest laugh, your best dance shoes and one story nobody has ever heard before"
LINE = (LINE + "!!!!!")[:90]
NAMES = {"6": "Disco!", "21": "Rooftop Riot Birthday", "40": "Priya and Sam’s Big Rooftop Summer Party", "hindi": "प्रिया की छत पार्टी"}
LOOKS = ["hp-megaphone-collage", "hp-retro-editorial", "hp-scrapbook-note", "hp-red-line-art", "hp-disco-burgundy", "hp-mint-champagne"]
CONTENT = {"line": LINE, "when": "Sat 14 Feb · 9 pm", "where": "address unlocks when you RSVP"}


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    m = _PilMeasure(draw)
    problems, out = [], {}
    looks = sys.argv[1:] or LOOKS
    for lid in looks:
        t = await db.templates.find_one({"id": lid}, {"_id": 0})
        art, _ = get_object(t["image_path"])
        meta = compute_style_meta(art, t)
        pos = next(p for p in meta["positions"] if p["key"] == meta["default_position"])
        for pi in range(len(meta["pairings"])):
            cols = pos["colours"] or pos.get("panel_colours")
            st = resolve_style(meta, {"position": pos["key"], "pairing": pi, "colour": cols[0]["hex"], "panel": pos.get("panel_needed", False)})
            tt = apply_style(t, st)
            v = tt["variants"][0]
            for nk, name in NAMES.items():
                c = {**CONTENT, "title": name}
                areas = tt["text_areas"]
                for i, a in enumerate(areas):
                    box = (a["x"] / 100 * 1080, a["y"] / 100 * 1920, a["w"] / 100 * 1080, a["h"] / 100 * 1920)
                    L = layout_area(m, v, c, i, len(areas), box, 1080, 1920)
                    ax, ay, aw, ah = L["box"]
                    key = f"{lid}|{pi}|{nk}|{i}"
                    out[key] = [ln for b in L["laid"] for ln in b["lines"]]
                    if L["widest"] > L["iw"] + 1:
                        problems.append(f"{key} too wide {L['widest']:.0f}>{L['iw']:.0f}")
                    if ay < 0 or ay + ah > 1920:
                        problems.append(f"{key} off page")
                    grown = ah > box[3] + 1
                    if grown:
                        out[key + "|grown"] = round(ah / 1920 * 100, 1)
                    sizes = [b["size"] / 1080 for b in L["laid"]]
                    out[key + "|sizes"] = [round(s, 4) for s in sizes]
        if lid == looks[0] or True:
            st = resolve_style(meta, {"position": pos["key"], "pairing": 0, "colour": (pos["colours"] or pos["panel_colours"])[0]["hex"], "panel": pos.get("panel_needed", False)})
            img = render_tall(art, apply_style(t, st), 0, {**CONTENT, "title": NAMES["40"]})
            open(f"/tmp/fit_{lid}.jpg", "wb").write(img)
    json.dump(out, open("/tmp/fit_expected.json", "w"), ensure_ascii=False, indent=0)
    print("combos:", len([k for k in out if k.count("|") == 3]), "grown:", len([k for k in out if k.endswith("|grown")]))
    print("problems:", problems or "none")

asyncio.run(main())
