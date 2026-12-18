# Bring list: "nothing, just yourselves" (bring_none) forces bring=[], guest payload exposes bring_none, claims rejected
import json
import os
import sys
import urllib.parse

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(__file__))
from clerk_helper import bapi  # noqa: E402

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
LOOK = "hp-megaphone-collage"
UA = {"User-Agent": "Mozilla/5.0 kk-test"}
CREATED = []


@pytest.fixture(scope="module")
def auth():
    uid = bapi("/users?" + urllib.parse.urlencode({"email_address": "asha+clerk_test@example.com"}), method="GET")[0]["id"]
    sess = bapi("/sessions", {"user_id": uid})
    jwt = bapi(f"/sessions/{sess['id']}/tokens", {"expires_in_seconds": 900})["jwt"]
    return {**UA, "Authorization": "Bearer " + jwt}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    load_dotenv("/app/backend/.env")
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    yield
    for i in CREATED:
        db.rsvps.delete_many({"invite_id": i})
        db.invites.delete_one({"id": i})


def make(auth, **fields):
    body = {"template_id": LOOK, "fields": {"title": "TEST_Bring", "when": "2027-03-14T21:00",
                                                            "where": "TEST 1 Road", **fields}}
    r = requests.post(f"{BASE_URL}/api/invites", json=body, headers=auth, timeout=60)
    assert r.status_code == 200, r.text
    CREATED.append(r.json()["id"])
    return r.json()["id"]


def guest(i):
    r = requests.get(f"{BASE_URL}/api/invites/{i}", headers=UA, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def test_create_requires_auth():
    r = requests.post(f"{BASE_URL}/api/invites", json={"template_id": LOOK, "fields": {"title": "TEST_x", "when": "2027-01-01T10:00", "where": "TEST"}},
                      headers=UA, timeout=60)
    assert r.status_code in (401, 403), r.status_code


def test_bring_list_normal(auth):
    g = guest(make(auth, bring=["speaker", "Ice", "ice", " chips "]))
    assert [b["item"] for b in g["bring"]] == ["speaker", "Ice", "chips"]
    assert g["bring_none"] is False


def test_bring_none_forces_empty(auth):
    i = make(auth, bring=["ice", "cups"], bring_none=True)
    g = guest(i)
    assert g["bring"] == [] and g["bring_none"] is True
    # claiming anything is rejected
    r = requests.post(f"{BASE_URL}/api/invites/{i}/rsvp", json={"name": "TEST_G", "answer": "in", "claim": "ice"}, headers=UA, timeout=60)
    assert r.status_code == 400, r.text
    r = requests.post(f"{BASE_URL}/api/invites/{i}/rsvp", json={"name": "TEST_G", "answer": "in"}, headers=UA, timeout=60)
    assert r.status_code == 200, r.text


def test_bring_none_default_false_when_missing(auth):
    g = guest(make(auth))
    assert g["bring"] == [] and g["bring_none"] is False
