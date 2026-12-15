"""Restore helper: compare current templates with /tmp/templates_backup.json and PATCH back prompt/text_areas/approved."""
import json
import os

import requests

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
tok = requests.post(f"{BASE}/api/studio/login", json={"passcode": "studio-1012027"}, timeout=30).json()["token"]
h = {"X-Studio-Token": tok}
backup = {t["id"]: t for t in json.load(open("/tmp/templates_backup.json"))}
cur = {t["id"]: t for t in requests.get(f"{BASE}/api/studio/templates", headers=h, timeout=30).json()}
for tid, b in backup.items():
    c = cur[tid]
    diff = {k: b[k] for k in ("prompt", "text_areas", "approved") if c[k] != b[k]}
    if diff:
        r = requests.patch(f"{BASE}/api/studio/templates/{tid}", json=diff, headers=h, timeout=30)
        print("restored", tid, list(diff), r.status_code)
    else:
        print("ok", tid)
