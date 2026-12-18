# Outdoor party rides + carry list: RSVP ride validation, place privacy, CSV ride column (iteration 26)
import csv
import io
import os
import re
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, "/app/tests/e2e")
BASE_URL = re.search(r"REACT_APP_BACKEND_URL=(\S+)", Path("/app/frontend/.env").read_text()).group(1).rstrip("/")
INV = os.environ.get("KK_OUTDOOR_INVITE", "MtBA89J")  # made by test_outdoor_rides_contrast.py (poolside 390)
UA = {"User-Agent": "kk-pytest"}


@pytest.fixture(scope="module")
def host_headers():
    from test_inspiration_path import clerk, HOST_EMAIL  # needs CLERK_SECRET_KEY in env
    import urllib.parse
    if not os.environ.get("CLERK_SECRET_KEY"):
        pytest.skip("CLERK_SECRET_KEY not in env")
    uid = clerk("/users?email_address=" + urllib.parse.quote(HOST_EMAIL), None, "GET")[0]["id"]
    sess = clerk("/sessions", {"user_id": uid})
    jwt = clerk(f"/sessions/{sess['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
    return {**UA, "Authorization": f"Bearer {jwt}"}


def test_guest_payload_hides_place_and_has_carry():
    d = requests.get(f"{BASE_URL}/api/invites/{INV}", headers=UA, timeout=30).json()
    assert d["occasion"] == "outdoor_party"
    assert d["where"] is None and d["place"] is None and d["address_line"] is None
    assert d["area"] == "TEST Lakeside, Pune"
    assert d["carry"] == ["sunscreen", "a blanket", "water bottle"]


def test_bad_ride_value_rejected():
    r = requests.post(f"{BASE_URL}/api/invites/{INV}/rsvp", headers=UA, timeout=30,
                      json={"name": "TEST_badride", "answer": "in", "plus_ones": 0, "ride": "bike"})
    assert r.status_code == 422


def test_plus_ones_over_limit_rejected():
    r = requests.post(f"{BASE_URL}/api/invites/{INV}/rsvp", headers=UA, timeout=30,
                      json={"name": "TEST_toomany", "answer": "in", "plus_ones": 3, "ride": "need"})
    assert r.status_code == 400


def test_ride_dropped_when_out_and_csv(host_headers):
    r = requests.post(f"{BASE_URL}/api/invites/{INV}/rsvp", headers=UA, timeout=30,
                      json={"name": "TEST_Guest3 out", "answer": "in", "plus_ones": 0, "ride": "offer"})
    assert r.status_code == 200, r.text
    tok = r.json()["guest_token"]
    assert r.json()["me"]["ride"] == "offer" and r.json()["where"]
    r2 = requests.post(f"{BASE_URL}/api/invites/{INV}/rsvp", headers={**UA, "X-Guest-Token": tok}, timeout=30,
                       json={"name": "TEST_Guest3 out", "answer": "out", "plus_ones": 0, "ride": "offer"})
    assert r2.status_code == 200
    assert r2.json()["me"]["ride"] is None and r2.json()["where"] is None
    c = requests.get(f"{BASE_URL}/api/manage/{INV}/guests.csv", headers=host_headers, timeout=30)
    assert c.status_code == 200
    rows = {x["name"]: x for x in csv.DictReader(io.StringIO(c.content.decode("utf-8-sig")))}
    assert rows["TEST_Guest3 out"]["ride"] == ""
    assert rows["TEST_Guestpoolside3901"]["ride"] == "needs a ride"
    assert rows["TEST_Guestpoolside3902"]["ride"] == "can offer a ride"


def test_csv_needs_auth():
    assert requests.get(f"{BASE_URL}/api/manage/{INV}/guests.csv", headers=UA, timeout=30).status_code in (401, 403, 404)  # 404 by design: hides that the party exists
