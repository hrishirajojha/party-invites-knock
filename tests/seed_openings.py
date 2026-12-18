"""One-off: store the host's seven opening photos (and doorbell) as studio openings, approved, used as they are."""
import asyncio
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
import server  # noqa: E402
from server import db, store_jpeg, to_portrait_jpeg, find_flames, make_layers, put_object, APP_NAME, now_iso, pin_approvals  # noqa: E402
from openings import bbox, bell_box  # noqa: E402

D = Path("/tmp/op/knock knock openings")
A = lambda x, y, w, h: {"x": x, "y": y, "w": w, "h": h}  # noqa: E731
OPENINGS = [
    ("open-house-party-photo", "Red door (your pair)", "house_party", None, "door", "1 house party - closed.png", "1 house party - open.png", None, None),
    ("open-outdoor-blanket", "Picnic blanket", "outdoor_party", None, "blanket", "2 outdoor party - closed.png", "2 outdoor party - open.png",
     [A(20, 33, 60, 34), A(30, 40, 40, 20), A(2, 15, 94, 71)], 50),
    ("open-indian-doors", "Carved doors", "indian_wedding", None, "doors", "3 indian wedding - closed.png", "3 indian wedding - open.png",
     [A(10, 12, 80, 84), A(45, 52, 10, 18)], 50),
    ("open-us-envelope", "Wax seal envelope", "us_wedding", None, "envelope", None, "4 us wedding - open.png",
     [A(4, 15, 92, 19), A(39, 49, 22, 10)], 34),
    ("open-christmas-gift", "Gift box", "seasonal_party", "christmas", "gift", "5 christmas - closed.png", "5 christmas - open.png",
     [A(10, 36, 79, 15), A(18, 26, 64, 25)], None),
    ("open-nye-bottle", "Champagne bottle", "seasonal_party", "new_year", "cork", "6 new years eve - closed.png", "6 new years eve - open.png",
     [A(44, 20, 12, 7), A(42, 17, 16, 12)], None),
    ("open-birthday-cake", "Birthday cake (your pair)", "birthday", None, "cake", "7 birthday - closed.png", "7 birthday - open.png",
     [A(0, 0, 100, 100), A(20, 40, 60, 40)], None),
]
CORNERS = [{"x": 18, "y": 7}, {"x": 82, "y": 7}, {"x": 82, "y": 89}, {"x": 18, "y": 89}]
BELL = {"x": 93.5, "y": 46, "d": 5}


async def main():
    await db.templates.update_many({"kind": "opening", "id": {"$nin": [o[0] for o in OPENINGS]}}, {"$set": {"approved": False}})
    await db.templates.update_many({"id": {"$regex": "^open-birthday-cake-"}}, {"$set": {"retired": True, "approved": False}})
    for order, (tid, name, occ, group, effect, closed, opened, areas, line) in enumerate(OPENINGS):
        out_jpeg = to_portrait_jpeg((D / opened).read_bytes())
        out_path, out_version = await store_jpeg(tid, out_jpeg, "out-")
        # the envelope has only its open photo: the page folds its flap down to make the closed screen
        lit = to_portrait_jpeg((D / closed).read_bytes()) if closed else out_jpeg
        path, version = await store_jpeg(tid, lit)
        doc = {"id": tid, "name": name, "occasion": occ, "group": group, "effect": effect, "order": order, "kind": "opening",
               "prompt": "The host's own opening photos, used as they are.", "photo": True, "uploaded": True,
               "cake": effect == "cake", "align": "center", "variants": [], "approved": True, "status": "ready", "error": None,
               "image_path": path, "image_version": version, "out_path": out_path, "out_version": out_version,
               "line": line, "history": [], "updated_at": now_iso(), "retired": False}
        if effect == "door":
            doc.update(corners=CORNERS, bell=BELL, hinge="left", text_areas=[bbox(CORNERS), bell_box(BELL)])
            snd = (D / "1 house party - doorbell.mp3").read_bytes()
            sv = hashlib.sha1(snd).hexdigest()[:10]
            await asyncio.to_thread(put_object, f"{APP_NAME}/sound/{tid}/{sv}.mp3", snd, "audio/mpeg")
            doc.update(sound_path=f"{APP_NAME}/sound/{tid}/{sv}.mp3", sound_version=sv)
            doc.update(await make_layers(doc, CORNERS))
        else:
            doc["text_areas"] = areas[:2]
            if effect == "blanket":
                doc["open_area"] = areas[2]
        if effect == "cake":
            doc["flames"] = await asyncio.to_thread(find_flames, lit, out_jpeg)
        await db.templates.replace_one({"id": tid}, doc, upsert=True)
        print(tid, "ok", doc.get("flames", ""))
    await pin_approvals()

asyncio.run(main())
