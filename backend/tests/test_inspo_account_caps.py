# Inspiration caps (Dec 2026): sign-in required to generate, per-account 5/day, global studio budget, owner (studio passcode) bypass.
# Makes exactly ONE real generate call (host B). Seeds 5 inspo_sessions for host A and deletes them by id at teardown;
# restores app daily_budget to 200. Writes a fresh analysed session (for the frontend tests) to /tmp/inspo_fe.json.
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone

import pymongo
import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))
from clerk_helper import bapi  # noqa: E402

load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = pymongo.MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ART = "/tmp/hp.jpg"
SESSIONS, SEEDED = [], []
ST = {}
ACCOUNT_MSG = "You've made new artwork for 5 invites today. Come back tomorrow, or pick a preset."
BUDGET_MSG = "We've made a lot of invites today. New artwork is back tomorrow, and presets are open now."


def jwt_for(email):
    import urllib.parse
    uid = bapi("/users?" + urllib.parse.urlencode({"email_address": email}), method="GET")[0]["id"]
    sess = bapi("/sessions", {"user_id": uid})
    return uid, bapi(f"/sessions/{sess['id']}/tokens", {"expires_in_seconds": 1200})["jwt"]


def analyze():
    r = requests.post(f"{API}/inspo/analyze", data={"pins": ""},
                      files=[("files", ("hp.jpg", open(ART, "rb"), "image/jpeg"))], timeout=180)
    assert r.status_code == 200, r.text
    d = r.json()
    SESSIONS.append(d["session_id"])
    return d


def gen(s, headers=None, timeout=60):
    body = {"keep": s["brief"]["keep"][:1], "decorations": [], "bring_back": []}
    return requests.post(f"{API}/inspo/{s['session_id']}/generate", json=body,
                         headers={"X-Inspo-Token": s["token"], **(headers or {})}, timeout=timeout)


@pytest.fixture(scope="module", autouse=True)
def setup():
    code = re.search(r"passcode:\s*`?([^`\s]+)`?", open("/app/memory/test_credentials.md").read(), re.I).group(1)
    r = requests.post(f"{API}/studio/login", json={"passcode": code}, timeout=30)
    assert r.status_code == 200
    ST["studio"] = r.json()["token"]
    open("/tmp/studio_token", "w").write(ST["studio"])
    ST["a_uid"], ST["a_jwt"] = jwt_for("asha+clerk_test@example.com")
    ST["b_uid"], ST["b_jwt"] = jwt_for("ravi+clerk_test@example.com")
    ST["s1"] = analyze()
    fe = analyze()  # untouched session kept for the frontend
    json.dump({"id": fe["session_id"], "token": fe["token"], "refCount": fe["ref_count"]}, open("/tmp/inspo_fe.json", "w"))
    yield
    requests.put(f"{API}/studio/inspo-settings", json={"daily_budget": 200}, headers={"X-Studio-Token": ST["studio"]}, timeout=30)
    for sid in SEEDED:
        db.inspo_sessions.delete_one({"id": sid})
    json.dump(SESSIONS, open("/tmp/inspo_caps_sessions.json", "w"))  # deleted by id after the round finishes / frontend run


def studio_h():
    return {"X-Studio-Token": ST["studio"]}


# ----- sign-in gate -----
def test_signed_out_generate_401():
    r = gen(ST["s1"])
    assert r.status_code == 401
    assert r.json() == {"detail": "sign in to make your own look", "code": "signin"}


def test_bad_bearer_is_signed_out():
    r = gen(ST["s1"], {"Authorization": "Bearer garbage"})
    assert r.status_code == 401 and r.json()["code"] == "signin"


# ----- owner -----
def test_owner_status():
    assert requests.get(f"{API}/inspo/owner", timeout=30).json() == {"owner": False}
    assert requests.get(f"{API}/inspo/owner", headers={"X-Studio-Token": "nope"}, timeout=30).json() == {"owner": False}
    assert requests.get(f"{API}/inspo/owner", headers=studio_h(), timeout=30).json() == {"owner": True}


def test_owner_rounds_left_99():
    s = ST["s1"]
    r = requests.get(f"{API}/inspo/{s['session_id']}", headers={"X-Inspo-Token": s["token"], **studio_h()}, timeout=30)
    assert r.status_code == 200 and r.json()["rounds_left"] == 99 and r.json()["owner"] is True
    r = requests.get(f"{API}/inspo/{s['session_id']}", headers={"X-Inspo-Token": s["token"]}, timeout=30)
    assert r.json()["rounds_left"] == 2 and r.json()["owner"] is False


# ----- settings -----
def test_settings_require_studio():
    assert requests.get(f"{API}/studio/inspo-settings", timeout=30).status_code == 401
    assert requests.put(f"{API}/studio/inspo-settings", json={"daily_budget": 5}, timeout=30).status_code == 401
    assert requests.put(f"{API}/studio/inspo-settings", json={"daily_budget": -1}, headers=studio_h(), timeout=30).status_code == 422
    r = requests.get(f"{API}/studio/inspo-settings", headers=studio_h(), timeout=30)
    d = r.json()
    assert r.status_code == 200 and isinstance(d["daily_budget"], int) and isinstance(d["used_today"], int)
    ST["used0"] = d["used_today"]
    print("settings", d)


# ----- per-account cap -----
def test_seed_and_account_cap_host_a():
    now = datetime.now(timezone.utc)
    for _ in range(5):
        sid = "TEST_" + uuid.uuid4().hex
        db.inspo_sessions.insert_one({"id": sid, "token_hash": "x", "ip_hash": "TEST_ip", "user_id": ST["a_uid"],
                                      "first_generated_at": now, "created_at": now, "owner": False, "rounds": 1,
                                      "generating": False, "invite_id": None, "ref_count": 1})
        SEEDED.append(sid)
    r = gen(ST["s1"], {"Authorization": f"Bearer {ST['a_jwt']}"})
    assert r.status_code == 429, r.text
    assert r.json() == {"detail": ACCOUNT_MSG, "code": "account"}
    used = requests.get(f"{API}/studio/inspo-settings", headers=studio_h(), timeout=30).json()["used_today"]
    assert used == ST["used0"] + 5


def test_budget_cap_host_b():
    used = requests.get(f"{API}/studio/inspo-settings", headers=studio_h(), timeout=30).json()["used_today"]
    r = requests.put(f"{API}/studio/inspo-settings", json={"daily_budget": used}, headers=studio_h(), timeout=30)
    assert r.status_code == 200 and r.json()["daily_budget"] == used
    r = gen(ST["s1"], {"Authorization": f"Bearer {ST['b_jwt']}"})
    assert r.status_code == 429, r.text
    assert r.json() == {"detail": BUDGET_MSG, "code": "budget"}
    r = requests.put(f"{API}/studio/inspo-settings", json={"daily_budget": 200}, headers=studio_h(), timeout=30)
    assert r.json()["daily_budget"] == 200


def test_host_b_same_connection_not_blocked():
    """The ONE real generate call."""
    r = gen(ST["s1"], {"Authorization": f"Bearer {ST['b_jwt']}"}, timeout=120)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["generating"] is True and d["rounds_used"] == 1 and d["rounds_left"] == 1
    doc = db.inspo_sessions.find_one({"id": ST["s1"]["session_id"]})
    assert doc["user_id"] == ST["b_uid"] and doc["owner"] is False and doc["first_generated_at"]
    # host A on the same (now generating) session is not a fresh round: 409, not counted again
    r2 = gen(ST["s1"], {"Authorization": f"Bearer {ST['a_jwt']}"})
    assert r2.status_code == 409
