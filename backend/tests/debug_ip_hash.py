# Debug helper: shows the ip_hash the backend stores per analyze call (checks the per-visitor caps key is stable).
import os
import pymongo
import requests
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
db = pymongo.MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ids = []
try:
    for hdr in ({}, {}, {}, {"X-Forwarded-For": "9.9.9.9"}, {"X-Forwarded-For": "8.8.8.8, 7.7.7.7"}):
        s = requests.Session()
        r = s.post(f"{API}/inspo/analyze", files=[("files", ("a.jpg", open("/tmp/hp2.jpg", "rb"), "image/jpeg"))], headers=hdr, timeout=120)
        sid = r.json()["session_id"]
        ids.append(sid)
        print(hdr, db.inspo_sessions.find_one({"id": sid})["ip_hash"][:12])
finally:
    for sid in ids:
        db.templates.delete_many({"session_id": sid, "kind": "custom"})
        db.inspo_sessions.delete_one({"id": sid})
