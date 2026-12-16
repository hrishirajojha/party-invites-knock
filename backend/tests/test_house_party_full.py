# House party full-flow API regression (iteration 7): create, guest address gating, RSVP/claims, host, CSV, tall image QR, songs
import csv
import io
import os

import cv2
import numpy as np
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
LOOK = "hp-megaphone-collage"
SPOTIFY = "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"
APPLE = "https://music.apple.com/us/album/1989/1440935467?i=1440935808"
CREATED = []
S = {}


def decode_qr(data: bytes) -> str:
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    det = cv2.QRCodeDetector()
    val, _, _ = det.detectAndDecode(im)
    if not val:
        h = im.shape[0]
        val, _, _ = det.detectAndDecode(cv2.resize(im[h // 2:], None, fx=2, fy=2))
    return val


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    load_dotenv("/app/backend/.env")
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    yield
    for i in CREATED:
        db.rsvps.delete_many({"invite_id": i})
        db.invites.delete_one({"id": i})


def rsvp(name, answer, token=None, **kw):
    h = {"x-guest-token": token} if token else {}
    return requests.post(f"{BASE_URL}/api/invites/{S['id']}/rsvp", json={"name": name, "answer": answer, **kw}, headers=h, timeout=60)


# --- creation ---
def test_create_invite_with_spotify():
    meta = requests.get(f"{BASE_URL}/api/looks/{LOOK}/style", timeout=60).json()
    pos = meta["positions"][0]
    style = {"position": pos["key"], "pairing": 0, "colour": pos["colours"][0]["hex"]}
    body = {"template_id": LOOK, "style": style, "song_url": SPOTIFY,
            "fields": {"title": "TEST_API Party", "line": "TEST line", "when": "2027-02-14T21:00",
                       "where": "TEST 7 Hidden Road", "dress_code": "gold", "bring": ["ice", "cups"]}}
    r = requests.post(f"{BASE_URL}/api/invites", json=body, timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["id"])
    S.update(id=d["id"], key=d["manage_token"])
    assert isinstance(d["manage_token"], str) and len(d["manage_token"]) > 20


def test_bad_song_rejected():
    r = requests.post(f"{BASE_URL}/api/song/check", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}, timeout=30)
    assert r.status_code == 400
    assert "spotify" in r.json()["detail"].lower()


def test_apple_song_check():
    r = requests.post(f"{BASE_URL}/api/song/check", json={"url": APPLE}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json().get("provider", "").lower().startswith("apple")


def test_non_house_party_look_rejected():
    r = requests.post(f"{BASE_URL}/api/invites", json={"template_id": "nope-look", "fields": {
        "title": "TEST_x", "when": "2027-01-01T10:00", "where": "TEST"}}, timeout=30)
    assert r.status_code == 400


# --- guest + address gating ---
def test_guest_address_hidden_before_rsvp():
    d = requests.get(f"{BASE_URL}/api/invites/{S['id']}", timeout=30).json()
    assert d["where"] is None
    assert d["song"]["title"] == "Never Gonna Give You Up"
    assert [b["item"] for b in d["bring"]] == ["ice", "cups"]


def test_rsvp_in_claim_shows_address():
    r = rsvp("TEST_Ann", "in", plus_ones=2, claim="ice", note="TEST_ hi")
    assert r.status_code == 200, r.text
    d = r.json()
    S["ann"] = d["guest_token"]
    assert d["where"] == "TEST 7 Hidden Road"
    assert d["me"]["claim"] == "ice" and d["me"]["plus_ones"] == 2
    g = requests.get(f"{BASE_URL}/api/invites/{S['id']}", headers={"x-guest-token": S["ann"]}, timeout=30).json()
    assert g["where"] == "TEST 7 Hidden Road"
    assert {"name": "TEST_Ann", "note": "TEST_ hi"} in g["notes"]
    anon = requests.get(f"{BASE_URL}/api/invites/{S['id']}", timeout=30).json()
    assert anon["where"] is None


def test_taken_item_conflict():
    r = rsvp("TEST_Bob", "in", claim="ice")
    assert r.status_code == 409
    assert "claimed" in r.json()["detail"]


def test_claim_not_on_list_400():
    r = rsvp("TEST_Bob", "in", claim="TEST_unicorn")
    assert r.status_code == 400


def test_maybe_hides_address_and_ignores_claim():
    r = rsvp("TEST_Bob", "maybe", claim="cups", plus_ones=1)
    assert r.status_code == 200, r.text
    d = r.json()
    S["bob"] = d["guest_token"]
    assert d["where"] is None and d["me"]["claim"] is None


def test_switch_to_out_releases_claim_and_plus_ones():
    r = rsvp("TEST_Ann", "out", token=S["ann"], plus_ones=2, claim="ice")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["me"]["claim"] is None and d["me"]["plus_ones"] == 0 and d["where"] is None
    assert all(b["claimed_by"] is None for b in d["bring"])


# --- host ---
def test_manage_wrong_token_404():
    r = requests.get(f"{BASE_URL}/api/manage/{S['id']}", headers={"x-manage-token": "bad"}, timeout=30)
    assert r.status_code in (401, 403, 404)


def test_manage_counts_and_csv():
    rsvp("TEST_Ann", "in", token=S["ann"], plus_ones=1, claim="cups")
    h = {"x-manage-token": S["key"]}
    m = requests.get(f"{BASE_URL}/api/manage/{S['id']}", headers=h, timeout=30).json()
    assert m["counts"] == {"in": 1, "maybe": 1, "out": 0, "heads": 2}
    assert {b["item"]: b["claimed_by"] for b in m["bring"]} == {"ice": None, "cups": "TEST_Ann"}
    c = requests.get(f"{BASE_URL}/api/manage/{S['id']}/guests.csv", headers=h, timeout=30)
    assert c.status_code == 200 and "text/csv" in c.headers["content-type"]
    rows = list(csv.reader(io.StringIO(c.text)))
    assert rows[0] == ["name", "answer", "plus ones", "bringing", "note", "answered at"]
    assert sorted(r[:4] for r in rows[1:]) == [["TEST_Ann", "I'm in", "1", "cups"], ["TEST_Bob", "maybe", "1", ""]]  # maybe keeps plus-ones; heads only count "in"


# --- share: tall image + short link ---
def test_tall_image_qr_and_short_link():
    r = requests.get(f"{BASE_URL}/api/invites/{S['id']}/image.jpg?qr=1", timeout=120)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert decode_qr(r.content) == f"{BASE_URL}/api/s/{S['id']}"
    r0 = requests.get(f"{BASE_URL}/api/invites/{S['id']}/image.jpg?qr=0", timeout=120)
    assert decode_qr(r0.content) == ""
    s = requests.get(f"{BASE_URL}/api/s/{S['id']}", timeout=30)
    assert f"/i/{S['id']}" in s.text and "og:image" in s.text
