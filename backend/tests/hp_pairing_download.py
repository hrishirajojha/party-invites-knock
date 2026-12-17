# helper: create TEST_ invites (Asha) for each house pairing and fetch the downloaded image for visual parity checks
import json, os, sys, urllib.parse, urllib.request, requests
from dotenv import dotenv_values
ENV = dotenv_values("/app/backend/.env")
SK = os.environ.get("CLERK_SECRET_KEY") or ENV["CLERK_SECRET_KEY"]
B = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
UA = {"User-Agent": "Mozilla/5.0 Chrome/120"}


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


look = sys.argv[1]
names = sys.argv[2].split(",")
title = sys.argv[3]
u = bapi("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]
s = bapi("/sessions", {"user_id": u["id"]})
tok = bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
meta = requests.get(f"{B}/api/looks/{look}/style", headers=UA, timeout=60).json()
start = meta["slider"]["start"]
spot = requests.post(f"{B}/api/looks/{look}/spot", headers=UA, json={"x": start["x"], "y": start["y"]}, timeout=60).json()
created = []
for name in names:
    i = [p["name"] for p in meta["pairings"]].index(name)
    style = {"pairing": i, "colour": spot["colours"][0]["hex"] if spot.get("colours") else None, "panel": bool(spot.get("panel_needed")), "x": start["x"], "y": start["y"]}
    r = requests.post(f"{B}/api/invites", headers={**UA, "Authorization": "Bearer " + tok}, timeout=60,
                      json={"template_id": look, "style": style, "fields": {"title": title, "when": "2027-02-14T21:00", "where": "TEST 9 Lane"}})
    print(name, r.status_code, r.text[:150] if r.status_code != 200 else "")
    if r.status_code != 200:
        continue
    iid = r.json()["id"]
    created.append(iid)
    img = requests.get(f"{B}/api/invites/{iid}/image.jpg", headers=UA, timeout=120)
    path = f"/app/test_reports/shots/dl_{look[:6]}_{name.replace(' ', '_')}.jpg"
    open(path, "wb").write(img.content)
    print(" image", img.status_code, img.headers.get("content-type"), len(img.content), path)
json.dump(created, open(f"/tmp/created_{look[:6]}.json", "w"))
print("created", created)
