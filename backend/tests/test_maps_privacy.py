# Maps fallback (invalid key -> maps_off) + where/area/place privacy before/after RSVP
import os
import re
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADDRESS = "TEST_flat 7, 12th Main Rd, Indiranagar"
AREA = "Indiranagar, Bengaluru"
PLACE = {"lat": 12.971234, "lng": 77.641567, "place_id": "ChIJTESTplace123"}
CREATED = []


def _tid():
    r = requests.get(f"{API}/templates", params={"occasion": "house_party"}, timeout=30)
    assert r.status_code == 200
    ids = [t["id"] for t in r.json()]
    return "hp-megaphone-collage" if "hp-megaphone-collage" in ids else ids[0]


def _create(fields):
    r = requests.post(f"{API}/invites", json={"template_id": _tid(), "fields": fields}, timeout=30)
    if r.status_code == 200:
        CREATED.append(r.json()["id"])
        with open("/tmp/t1_created_invites", "a") as f:
            f.write(r.json()["id"] + "\n")
    return r


def _base(**kw):
    d = {"title": "TEST_Maps Party", "when": "2026-12-30T21:30", "where": ADDRESS}
    d.update(kw)
    return d


def _no_leak(text):
    assert "secret" not in text
    assert ADDRESS not in text and "12th Main" not in text
    assert "12.971234" not in text and "77.641567" not in text
    assert "ChIJTESTplace123" not in text
    assert "maps/search" not in text


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    for i in CREATED:
        db.invites.delete_one({"id": i})
        db.rsvps.delete_many({"invite_id": i})


@pytest.fixture(scope="module")
def placed():
    r = _create(_base(area=AREA, place=PLACE))
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.fixture(scope="module")
def manual():
    r = _create(_base(where="TEST_42 Secret Lane & Co, Koramangala"))
    assert r.status_code == 200, r.text
    return r.json()["id"]


# ----- maps endpoints off with invalid key -----
class TestMapsOff:
    @pytest.mark.parametrize("path,params", [("/maps/config", {}), ("/maps/suggest", {"q": "indiranagar"}),
                                             ("/maps/reverse", {"lat": 12.97, "lng": 77.64}),
                                             ("/maps/place/ChIJabc", {})])
    def test_maps_off_503(self, path, params):
        r = requests.get(f"{API}{path}", params=params, timeout=30)
        assert r.status_code == 503, r.text
        assert r.json()["detail"]["code"] == "maps_off"
        assert "AIza" not in r.text and "key" not in r.json()

    def test_reverse_out_of_range_422(self):
        assert requests.get(f"{API}/maps/reverse", params={"lat": 91, "lng": 0}, timeout=30).status_code == 422

    def test_suggest_short_q_422(self):
        assert requests.get(f"{API}/maps/suggest", params={"q": "ab"}, timeout=30).status_code == 422


# ----- privacy before RSVP -----
class TestPrivacy:
    def test_guest_no_token(self, placed):
        r = requests.get(f"{API}/invites/{placed}", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["where"] is None and d["place"] is None
        assert d["area"] == AREA
        _no_leak(r.text)

    def test_share_html_and_preview(self, placed):
        h = requests.get(f"{API}/s/{placed}", timeout=30)
        assert h.status_code == 200
        _no_leak(h.text)
        p = requests.get(f"{API}/s/{placed}/preview.jpg", timeout=60)
        assert p.status_code == 200 and p.headers["content-type"] == "image/jpeg"
        assert b"12th Main" not in p.content and b"12.971234" not in p.content

    def test_tall_image_no_meta_leak(self, placed):
        p = requests.get(f"{API}/invites/{placed}/image.jpg", timeout=60)
        assert p.status_code == 200
        assert b"12th Main" not in p.content


# ----- RSVP unlock / relock -----
class TestRsvp:
    def _rsvp(self, iid, answer, tok=None):
        h = {"X-Guest-Token": tok} if tok else {}
        r = requests.post(f"{API}/invites/{iid}/rsvp", json={"name": "TEST_Guest", "answer": answer}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        return r

    def test_maybe_out_in_maybe(self, placed):
        r = self._rsvp(placed, "maybe")
        tok = r.json()["guest_token"]
        assert r.json()["where"] is None and r.json()["place"] is None
        _no_leak(r.text.replace(tok, ""))
        r = self._rsvp(placed, "out", tok)
        assert r.json()["where"] is None and r.json()["place"] is None
        _no_leak(r.text.replace(tok, ""))
        r = self._rsvp(placed, "in", tok)
        d = r.json()
        assert d["where"] == ADDRESS
        assert d["place"]["lat"] == PLACE["lat"] and d["place"]["lng"] == PLACE["lng"]
        assert d["place"]["place_id"] == PLACE["place_id"]
        assert d["place"]["url"] == "https://www.google.com/maps/search/?api=1&query=12.971234,77.641567&query_place_id=ChIJTESTplace123"
        g = requests.get(f"{API}/invites/{placed}", headers={"X-Guest-Token": tok}, timeout=30).json()
        assert g["where"] == ADDRESS and g["place"]["url"] == d["place"]["url"]
        r = self._rsvp(placed, "maybe", tok)
        assert r.json()["where"] is None and r.json()["place"] is None
        _no_leak(r.text.replace(tok, ""))

    def test_manual_in_search_link(self, manual):
        d = self._rsvp(manual, "in").json()
        assert d["where"] == "TEST_42 Secret Lane & Co, Koramangala"
        assert d["area"] is None
        assert d["place"] == {"url": "https://www.google.com/maps/search/?api=1&query=TEST_42%20Secret%20Lane%20%26%20Co%2C%20Koramangala"}


# ----- validation -----
class TestValidation:
    def test_area_too_long(self):
        assert _create(_base(area="a" * 81)).status_code == 422

    def test_area_80_ok(self):
        assert _create(_base(area="a" * 80)).status_code == 200

    def test_lat_out_of_range(self):
        assert _create(_base(place={"lat": 95, "lng": 77})).status_code == 422

    def test_lng_out_of_range(self):
        assert _create(_base(place={"lat": 12, "lng": 181})).status_code == 422

    def test_place_id_too_long(self):
        assert _create(_base(place={"lat": 12, "lng": 77, "place_id": "x" * 301})).status_code == 422

    def test_no_area_no_place(self):
        assert _create(_base()).status_code == 200
