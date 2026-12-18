"""Print current birthday state: studio birthday templates/openings and public openings."""
import json
import sys
sys.path.insert(0, "/app/tests/e2e")
from bd_helpers import api, studio_token  # noqa: E402

tok = studio_token()
s, docs = api("GET", "/api/studio/templates", headers={"X-Studio-Token": tok})
for d in docs:
    if d.get("occasion") == "birthday" or d["id"].startswith("bd-"):
        print(d["id"], d.get("kind"), d.get("occasion"), "approved=", d.get("approved"), "flames=", len(d.get("flames") or []), d.get("name"))
print("approved birthday-ish:", [d["id"] for d in docs if d.get("approved") and (d.get("occasion") == "birthday")])
print("public openings birthday:", api("GET", "/api/openings?occasion=birthday"))
for occ in ("house_party", "outdoor_party", "birthday"):
    s, t = api("GET", f"/api/templates?occasion={occ}")
    print(occ, s, [x["id"] for x in t] if isinstance(t, list) else t)
