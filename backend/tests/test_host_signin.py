# Host sign-in (Clerk) regression: owned invites, my parties, isolation, legacy claim, reply emails, unsubscribe
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
LOOK = "hp-megaphone-collage"
ENV = dotenv_values("/app/backend/.env")
SK = os.environ.get("CLERK_SECRET_KEY") or ENV.get("CLERK_SECRET_KEY")
CREATED = []
S = {}


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


def token_for(email):
    u = bapi("/users?email_address=" + urllib.parse.quote(email), None, "GET")[0]
    s = bapi("/sessions", {"user_id": u["id"]})
    return u["id"], bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 900})["jwt"]


def H(tok=None, **extra):
    h = dict(UA)
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    h.update(extra)
    return h


def body(title):
    meta = requests.get(f"{BASE_URL}/api/looks/{LOOK}/style", headers=UA, timeout=60).json()
    pos = meta["positions"][0]
    return {"template_id": LOOK, "style": {"position": pos["key"], "pairing": 0, "colour": pos["colours"][0]["hex"]},
            "fields": {"title": title, "when": "2027-03-01T20:00", "where": "TEST 1 Road", "bring": ["ice"]}}


def backend_log_lines():
    out = subprocess.run("cat /var/log/supervisor/backend.err.log | grep -c 'email/send'", shell=True, capture_output=True, text=True).stdout
    return int(out.strip() or 0)


@pytest.fixture(scope="module")
def db():
    c = MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]]
    yield c
    for i in CREATED:
        c.rsvps.delete_many({"invite_id": i})
        c.invites.delete_one({"id": i})


@pytest.fixture(scope="module")
def toks():
    a_id, a = token_for("asha+clerk_test@example.com")
    b_id, b = token_for("ravi+clerk_test@example.com")
    return {"a": a, "b": b, "a_id": a_id, "b_id": b_id}


# --- auth on create / me ---
def test_create_without_token_401():
    r = requests.post(f"{BASE_URL}/api/invites", json=body("TEST_noauth"), headers=UA, timeout=60)
    assert r.status_code == 401


def test_me(toks):
    r = requests.post(f"{BASE_URL}/api/me", headers=H(toks["a"]), timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) == {"name", "email", "notify"}
    assert d["email"] == "asha+clerk_test@example.com"
    assert requests.post(f"{BASE_URL}/api/me", headers=UA, timeout=30).status_code == 401


def test_create_owned_and_listed(toks, db):
    r = requests.post(f"{BASE_URL}/api/invites", json=body("TEST_HostA party"), headers=H(toks["a"]), timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["id"])
    S.update(id=d["id"], key=d["manage_token"])
    assert db.invites.find_one({"id": d["id"]})["owner_id"] == toks["a_id"]
    lst = requests.get(f"{BASE_URL}/api/my/parties", headers=H(toks["a"]), timeout=60).json()
    assert lst[0]["id"] == d["id"]  # newest first
    assert lst[0]["counts"] == {"in": 0, "maybe": 0, "out": 0}
    assert lst[0]["thumb"] == f"/api/s/{d['id']}/preview.jpg"
    stamps = [p["created_at"] for p in lst]
    assert stamps == sorted(stamps, reverse=True)
    ids_b = [p["id"] for p in requests.get(f"{BASE_URL}/api/my/parties", headers=H(toks["b"]), timeout=60).json()]
    assert d["id"] not in ids_b
    th = requests.get(BASE_URL + lst[0]["thumb"], headers=UA, timeout=60)
    assert th.status_code == 200 and th.headers["content-type"].startswith("image/")


def test_my_parties_requires_auth():
    assert requests.get(f"{BASE_URL}/api/my/parties", headers=UA, timeout=30).status_code == 401


# --- isolation ---
@pytest.mark.parametrize("path", ["", "/guests.csv"])
def test_manage_isolation(toks, path):
    url = f"{BASE_URL}/api/manage/{S['id']}{path}"
    assert requests.get(url, headers=UA, timeout=30).status_code == 404
    assert requests.get(url, headers=H(toks["b"]), timeout=30).status_code == 404
    assert requests.get(url, headers=H("garbage.token.x"), timeout=30).status_code == 404
    assert requests.get(url, headers=H(toks["a"]), timeout=30).status_code == 200
    assert requests.get(url, headers=H(**{"X-Manage-Token": S["key"]}), timeout=30).status_code == 200


# --- legacy claim ---
def test_claim(toks, db):
    r = requests.post(f"{BASE_URL}/api/invites", json=body("TEST_legacy"), headers=H(toks["a"]), timeout=60)
    lid, key = r.json()["id"], r.json()["manage_token"]
    CREATED.append(lid)
    db.invites.update_one({"id": lid}, {"$unset": {"owner_id": ""}})
    assert requests.post(f"{BASE_URL}/api/my/claim/{lid}", headers=H(toks["b"], **{"X-Manage-Token": "wrong"}), timeout=30).status_code == 404
    assert requests.post(f"{BASE_URL}/api/my/claim/{lid}", headers=H(**{"X-Manage-Token": key}), timeout=30).status_code == 401
    r = requests.post(f"{BASE_URL}/api/my/claim/{lid}", headers=H(toks["b"], **{"X-Manage-Token": key}), timeout=30)
    assert r.status_code == 200 and db.invites.find_one({"id": lid})["owner_id"] == toks["b_id"]
    assert requests.post(f"{BASE_URL}/api/my/claim/{lid}", headers=H(toks["a"], **{"X-Manage-Token": key}), timeout=30).status_code == 409
    assert requests.post(f"{BASE_URL}/api/my/claim/{lid}", headers=H(toks["b"], **{"X-Manage-Token": key}), timeout=30).status_code == 200
    assert lid in [p["id"] for p in requests.get(f"{BASE_URL}/api/my/parties", headers=H(toks["b"]), timeout=30).json()]
    assert requests.get(f"{BASE_URL}/api/manage/{lid}", headers=H(toks["b"]), timeout=30).status_code == 200


# --- reply emails ---
def test_rsvp_email_once_a_day(db, toks):
    before = backend_log_lines()
    r = requests.post(f"{BASE_URL}/api/invites/{S['id']}/rsvp", json={"name": "TEST_Guest One", "answer": "in", "plus_ones": 1, "claim": "ice", "note": "TEST note"}, headers=UA, timeout=60)
    assert r.status_code == 200, r.text
    time.sleep(6)
    inv = db.invites.find_one({"id": S["id"]})
    assert inv.get("last_notified_at"), "last_notified_at not set"
    assert backend_log_lines() == before + 1
    r = requests.post(f"{BASE_URL}/api/invites/{S['id']}/rsvp", json={"name": "TEST_Guest Two", "answer": "maybe"}, headers=UA, timeout=60)
    assert r.status_code == 200
    time.sleep(5)
    assert backend_log_lines() == before + 1  # second reply within 24h sends nothing
    lst = requests.get(f"{BASE_URL}/api/my/parties", headers=H(toks["a"]), timeout=60).json()
    row = next(p for p in lst if p["id"] == S["id"])
    assert row["counts"] == {"in": 1, "maybe": 1, "out": 0}
    csv = requests.get(f"{BASE_URL}/api/manage/{S['id']}/guests.csv", headers=H(toks["a"]), timeout=30).text
    assert "TEST_Guest One" in csv and "ice" in csv


def test_unsubscribe(db, toks):
    host = db.hosts.find_one({"user_id": toks["a_id"]})
    tok = host["unsub_token"]
    assert "didn" in requests.get(f"{BASE_URL}/api/unsubscribe/bogus", headers=UA, timeout=30).text
    try:
        r = requests.get(f"{BASE_URL}/api/unsubscribe/{tok}", headers=UA, timeout=30)
        assert r.status_code == 200 and "Done" in r.text
        assert db.hosts.find_one({"user_id": toks["a_id"]})["notify"] is False
        # make the invite eligible again, then RSVP: nothing should be sent
        db.invites.update_one({"id": S["id"]}, {"$set": {"last_notified_at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()}})
        before = backend_log_lines()
        requests.post(f"{BASE_URL}/api/invites/{S['id']}/rsvp", json={"name": "TEST_Guest Three", "answer": "out"}, headers=UA, timeout=60)
        time.sleep(5)
        assert backend_log_lines() == before
    finally:
        db.hosts.update_one({"user_id": toks["a_id"]}, {"$set": {"notify": True}})  # restore Host A


def test_email_template_safe():
    import sys
    sys.path.insert(0, "/app/backend")
    from hosts import _reply_email
    from email_guard import _assert_safe_email
    subj, html = _reply_email("House Party", 3, "https://x.preview.emergentagent.com/parties/abc", "https://x.preview.emergentagent.com/api/unsubscribe/t")
    assert subj == "3 new replies for House Party"
    _assert_safe_email(subj, html)
    assert "<form" not in html and "<input" not in html and "knock knock" in html
    assert all(u.startswith("https://") for u in re.findall(r'href="([^"]+)"', html))
