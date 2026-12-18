"""Adds the printed card tiles to the studio, awaiting approval. Run from /app/backend with its env: python3 /app/scripts/add_pattern_tiles.py <tiles folder>"""
import asyncio
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "/app/backend")
import server  # noqa: E402
from storage import APP_NAME, put_object  # noqa: E402

NAMES = {"indian_wedding": "Jaipur block print", "seasonal_party": "Bells and coupes damask", "birthday": "1950s party wallpaper",
         "house_party": "Deco disco", "outdoor_party": "Ditsy wildflowers", "us_wedding": "Dove and rose toile"}


async def main(folder: Path, only: list):
    for i, (occ, name) in enumerate(NAMES.items()):
        if occ not in only:
            continue
        data = (folder / f"{occ}.jpg").read_bytes()
        version = hashlib.sha256(data).hexdigest()[:12]
        path = f"{APP_NAME}/patterns/{occ}-{version}.jpg"
        put_object(path, data, "image/jpeg")
        await server.db.templates.update_one({"id": f"pat-{occ}"}, {"$set": {
            "id": f"pat-{occ}", "name": name, "occasion": occ, "kind": "pattern", "order": i, "prompt": f"printed card tile: {name}",
            "text_areas": [], "align": "center", "variants": [], "status": "ready", "error": None, "image_path": path, "image_version": version,
            "uploaded": True, "history": [], "updated_at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
        # a new picture keeps its approval; a brand-new tile starts unapproved
        await server.db.templates.update_one({"id": f"pat-{occ}", "approved": {"$exists": False}}, {"$set": {"approved": False}})
        print(occ, version)
    await server.pin_approvals()

asyncio.run(main(Path(sys.argv[1]), sys.argv[2].split(",") if len(sys.argv) > 2 else list(NAMES)))
