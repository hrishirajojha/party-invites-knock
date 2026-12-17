# Creates TEST_ link and typed Jollygunj invites for Host A (UI guest tests); ids -> /tmp/place_ui_ids.json. `--delete` removes them by id.
import json, sys, os
import requests
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, os.path.dirname(__file__))
import test_exact_place as t

if __name__ == "__main__":
    if "--delete" in sys.argv:
        E = dotenv_values("/app/backend/.env"); db = MongoClient(E["MONGO_URL"])[E["DB_NAME"]]
        for i in json.load(open("/tmp/place_ui_ids.json")).values():
            print(i, db.invites.delete_one({"id": i}).deleted_count, db.rsvps.delete_many({"invite_id": i}).deleted_count)
        sys.exit()
    u = t.bapi("/users?email_address=asha%2Bclerk_test%40example.com", None, "GET")[0]
    s = t.bapi("/sessions", {"user_id": u["id"]})
    tok = t.bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
    a = t.create(tok, {"where": "Jollygunj", "area": "Whitefield", "place": {"link": t.LINK, "name": "Jollygunj", "lat": 12.9789, "lng": 77.7301}}, keep=False)
    b = t.create(tok, {"where": "Jolly gunj", "area": "Whitefield"}, keep=False)
    ids = {"link": a.json()["id"], "typed": b.json()["id"]}
    json.dump(ids, open("/tmp/place_ui_ids.json", "w")); print(ids)
