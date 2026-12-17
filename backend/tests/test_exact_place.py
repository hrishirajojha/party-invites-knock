# Exact place (Jollygunj bug): /api/maps/open, /api/maps/share, invite place validation, guest payload place/address_line
import json
import os
import urllib.parse
import urllib.request

import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
ENV = dotenv_values("/app/backend/.env")
SK = os.environ.get("CLERK_SECRET_KEY") or ENV.get("CLERK_SECRET_KEY")
LOOK = "hp-megaphone-collage"
LINK = "https://www.google.com/maps/place/Jollygunj/@12.97,77.73,17z/data=!3d12.9789!4d77.7301"
SEARCH_TYPED = "https://www.google.com/maps/search/?api=1&query=Jolly%20gunj%2C%20Whitefield"
CREATED = []


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


@pytest.fixture(scope="module")
def tok():
    u = bapi("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]
    s = bapi("/sessions", {"user_id": u["id"]})
    return bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 1200})["jwt"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    db = MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]]
    for i in CREATED:
        db.invites.delete_one({"id": i})
        db.rsvps.delete_many({"invite_id": i})
    with open("/tmp/exact_place_ids.json", "w") as f:
        json.dump(CREATED, f)


def create(tok, fields, keep=True):
    meta = requests.get(f"{API}/looks/{LOOK}/style", headers=UA, timeout=60).json()
    pos = meta["positions"][0]
    base = {"title": "TEST_Exact Place", "when": "2027-03-01T20:00"}
    base.update(fields)
    r = requests.post(f"{API}/invites", headers={**UA, "Authorization": f"Bearer {tok}"}, timeout=60, json={
        "template_id": LOOK, "style": {"position": pos["key"], "pairing": 0, "colour": pos["colours"][0]["hex"]}, "fields": base})
    if r.status_code == 200 and keep:
        CREATED.append(r.json()["id"])
    return r


def rsvp_in_then_get(iid):
    r = requests.post(f"{API}/invites/{iid}/rsvp", headers=UA, json={"name": "TEST_Guest", "answer": "in"}, timeout=60)
    assert r.status_code == 200, r.text
    g = requests.get(f"{API}/invites/{iid}", headers={**UA, "X-Guest-Token": r.json()["guest_token"]}, timeout=60)
    assert g.status_code == 200
    return r.json(), g.json()


# ----- /api/maps/open -----
class TestOpen:
    def test_typed_with_area(self):
        r = requests.get(f"{API}/maps/open", params={"where": "Jolly gunj", "area": "Whitefield"}, headers=UA, timeout=30)
        assert r.status_code == 200
        assert r.json()["url"] == SEARCH_TYPED

    def test_area_already_in_text_not_doubled(self):
        r = requests.get(f"{API}/maps/open", params={"where": "Jolly gunj, Whitefield", "area": "Whitefield"}, headers=UA, timeout=30)
        assert r.json()["url"] == SEARCH_TYPED

    def test_coords_place_id(self):
        r = requests.get(f"{API}/maps/open", params={"lat": 12.9789, "lng": 77.7301, "place_id": "ChIJabc"}, headers=UA, timeout=30)
        assert r.status_code == 200
        assert r.json()["url"] == "https://www.google.com/maps/search/?api=1&query=12.9789,77.7301&query_place_id=ChIJabc"

    def test_link_unchanged(self):
        r = requests.get(f"{API}/maps/open", params={"link": LINK, "where": "x"}, headers=UA, timeout=30)
        assert r.status_code == 200 and r.json()["url"] == LINK

    @pytest.mark.parametrize("bad", ["https://evil.com/maps/x", "http://www.google.com/maps/place/x", "https://www.google.com/search?q=x"])
    def test_bad_link_400(self, bad):
        r = requests.get(f"{API}/maps/open", params={"link": bad}, headers=UA, timeout=30)
        assert r.status_code == 400


# ----- /api/maps/share -----
class TestShare:
    def test_full_link_parsed(self):
        r = requests.get(f"{API}/maps/share", params={"url": LINK}, headers=UA, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["name"] == "Jollygunj" and d["lat"] == 12.9789 and d["lng"] == 77.7301 and d["link"] == LINK

    @pytest.mark.parametrize("url", ["https://maps.app.goo.gl/abcdEFGH123", "https://goo.gl/maps/abcdEFGH123",
                                     "https://www.google.com/maps?q=12.9,77.7"])
    def test_accepted_hosts(self, url):
        r = requests.get(f"{API}/maps/share", params={"url": url}, headers=UA, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["link"] == url

    @pytest.mark.parametrize("url", ["https://evil.com/maps/place/x", "https://google.com.evil.com/maps/x",
                                     "https://goo.gl/abcdef", "javascript:alert(1)//maps"])
    def test_rejected_hosts(self, url):
        r = requests.get(f"{API}/maps/share", params={"url": url}, headers=UA, timeout=30)
        assert r.status_code in (400, 422), r.text


# ----- invite create + guest payload -----
class TestInvitePlace:
    def test_bad_place_link_422(self, tok):
        assert create(tok, {"where": "Jollygunj", "place": {"link": "https://evil.com/x"}}).status_code == 422

    def test_place_no_coords_no_link_422(self, tok):
        assert create(tok, {"where": "Jollygunj", "place": {"name": "x"}}).status_code == 422

    def test_link_invite_before_after(self, tok):
        r = create(tok, {"where": "Jollygunj", "area": "Whitefield",
                         "place": {"link": LINK, "name": "Jollygunj", "lat": 12.9789, "lng": 77.7301}})
        assert r.status_code == 200, r.text
        iid = r.json()["id"]
        pre = requests.get(f"{API}/invites/{iid}", headers=UA, timeout=60).json()
        assert pre["where"] is None and pre["place"] is None and pre["address_line"] is None
        assert pre["area"] == "Whitefield"
        assert LINK not in json.dumps(pre) and "12.9789" not in json.dumps(pre)
        post, g = rsvp_in_then_get(iid)
        for d in (post, g):
            assert d["where"] == "Jollygunj"
            assert d["address_line"] == "Whitefield"
            assert d["place"]["url"] == LINK

    def test_typed_invite_after(self, tok):
        r = create(tok, {"where": "Jolly gunj", "area": "Whitefield"})
        assert r.status_code == 200, r.text
        iid = r.json()["id"]
        pre = requests.get(f"{API}/invites/{iid}", headers=UA, timeout=60).json()
        assert pre["where"] is None and pre["place"] is None and pre["address_line"] is None and pre["area"] == "Whitefield"
        _, g = rsvp_in_then_get(iid)
        assert g["where"] == "Jolly gunj" and g["address_line"] == "Whitefield"
        assert g["place"]["url"] == SEARCH_TYPED

    def test_picked_place_full_address(self, tok):
        r = create(tok, {"where": "Jollygunj", "area": "Whitefield",
                         "place": {"name": "Jollygunj", "address": "ITPL Main Rd, Whitefield, Bengaluru, Karnataka 560066, India",
                                   "lat": 12.9789, "lng": 77.7301, "place_id": "ChIJTEST"}})
        assert r.status_code == 200, r.text
        _, g = rsvp_in_then_get(r.json()["id"])
        assert g["where"] == "Jollygunj"
        assert g["address_line"] == "ITPL Main Rd, Whitefield, Bengaluru, Karnataka 560066"
        assert g["place"]["url"] == "https://www.google.com/maps/search/?api=1&query=12.9789,77.7301&query_place_id=ChIJTEST"


# ----- customer case: legacy invites with place null (read only) -----
class TestCustomerCase:
    @pytest.mark.parametrize("iid", ["uGxj2eg", "NGYBq1Q"])
    def test_legacy_loads(self, iid):
        r = requests.get(f"{API}/invites/{iid}", headers=UA, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["where"] is None and d["place"] is None and d["area"] == "Whitefield"
