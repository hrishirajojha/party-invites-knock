# Makes a TEST_ copy of the user's cocktail look (+ TEST_ session) and creates an invite at x=50,y=100 through the API.
# Usage: python cx_copy_invite.py create | cleanup <invite_ids...>
import asyncio, hashlib, json, os, sys
import requests
from dotenv import dotenv_values
from motor.motor_asyncio import AsyncIOMotorClient

SRC, COPY, SESS, TOKEN = "cx-792cb541a434445aaa3ddcca3ecac8e5", "cx-TEST-slidercopy", "TEST_slider_session", "TEST_slider_token_123"
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
c = dotenv_values(os.path.join(os.path.dirname(__file__), "..", ".env"))
db = AsyncIOMotorClient(c["MONGO_URL"])[c["DB_NAME"]]


async def create():
    t = await db.templates.find_one({"id": SRC}, {"_id": 0})
    t.update(id=COPY, session_id=SESS, name="TEST_ copy of Option 2")
    t.pop("style_meta", None); t.pop("style_meta_key", None)
    await db.templates.replace_one({"id": COPY}, t, upsert=True)
    await db.inspo_sessions.replace_one({"id": SESS}, {"id": SESS, "token_hash": hashlib.sha256(TOKEN.encode()).hexdigest(), "ref_count": 0}, upsert=True)
    out = {}
    for name, y in (("bottom", 100), ("top", 0)):
        await db.inspo_sessions.update_one({"id": SESS}, {"$unset": {"invite_id": 1}})
        s = requests.post(f"{BASE}/api/looks/{COPY}/spot", json={"x": 50, "y": y}, timeout=90).json()
        panel = s["panel_needed"] or not s["colours"]
        col = (s["panel_colours"] if panel else s["colours"])[0]["hex"]
        r = requests.post(f"{BASE}/api/invites", timeout=90, json={
            "template_id": COPY, "inspo_token": TOKEN, "style": {"pairing": 0, "colour": col, "panel": panel, "x": 50, "y": y},
            "fields": {"title": f"TEST_ Cocktail {name}", "line": "", "when": "2027-02-14T21:00", "where": "TEST_ flat 4", "dress_code": "", "bring": []}})
        print(name, r.status_code, r.text[:200], "box", s["box"])
        out[name] = r.json().get("id")
    print(json.dumps(out))


async def cleanup(ids):
    for i in ids:
        print("invite", i, (await db.invites.delete_one({"id": i})).deleted_count, "rsvps", (await db.rsvps.delete_many({"invite_id": i})).deleted_count)
    print("template", (await db.templates.delete_one({"id": COPY})).deleted_count, "session", (await db.inspo_sessions.delete_one({"id": SESS})).deleted_count)


if __name__ == "__main__":
    asyncio.run(create() if sys.argv[1] == "create" else cleanup(sys.argv[2:]))
