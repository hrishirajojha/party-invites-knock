# helper: mint Clerk sign-in tickets for Host A/B and an owner-less legacy TEST_ invite (UI testing)
import json, sys, urllib.parse, urllib.request, os, requests
from dotenv import dotenv_values
from pymongo import MongoClient
ENV = dotenv_values("/app/backend/.env")
SK = os.environ.get("CLERK_SECRET_KEY") or ENV["CLERK_SECRET_KEY"]
def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None, method=method,
        headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))
out = {}
for k, e in (("a", "asha+clerk_test@example.com"), ("b", "ravi+clerk_test@example.com")):
    u = bapi("/users?email_address=" + urllib.parse.quote(e), None, "GET")[0]
    out[k] = [bapi("/sign_in_tokens", {"user_id": u["id"], "expires_in_seconds": 1800})["token"] for _ in range(4)]
    out[k + "_id"] = u["id"]
if "legacy" in sys.argv:
    s = bapi("/sessions", {"user_id": out["b_id"]}); tok = bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 300})["jwt"]
    B = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
    UA = {"User-Agent": "Mozilla/5.0 Chrome/120"}
    meta = requests.get(f"{B}/api/looks/hp-megaphone-collage/style", headers=UA).json(); pos = meta["positions"][0]
    r = requests.post(f"{B}/api/invites", headers={**UA, "Authorization": "Bearer " + tok}, json={"template_id": "hp-megaphone-collage",
        "style": {"position": pos["key"], "pairing": 0, "colour": pos["colours"][0]["hex"]},
        "fields": {"title": "TEST_Legacy UI", "when": "2027-04-01T20:00", "where": "TEST 9 Lane"}}).json()
    MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]].invites.update_one({"id": r["id"]}, {"$unset": {"owner_id": ""}})
    out["legacy"] = r
json.dump(out, open("/tmp/tickets.json", "w"))
print("ok", out.get("legacy", {}).get("id"))
