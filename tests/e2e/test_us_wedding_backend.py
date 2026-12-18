"""Iteration 29: US wedding backend checks (links, meals, RSVP rules, meal counts, CSV).

Run: cd /app/backend && set -a && . ./.env && set +a && python3 -m pytest /app/tests/e2e/test_us_wedding_backend.py -v -p no:cacheprovider
Creates TEST_ invites (never published, nothing deleted).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from bd_helpers import api, host_token  # noqa: E402

LOOK = "us-coastal-navy"
STYLE_IW = {"pairing": 0, "colour": "#5A1E2A", "panel": False, "panel_colour": None, "snap": "saved", "x": 50, "y": 56.7}
STYLE = {"pairing": 0, "colour": "#1E2A4A", "panel": False, "panel_colour": None, "snap": "saved", "x": 50, "y": 50}


def fields(**kw):
    f = {"title": "TEST_Emma & James", "line": "together with their families", "when": "2027-06-12T17:00", "where": "TEST_Rosewood API, 12 Elm St",
         "area": "TEST Napa, CA", "place": None, "dress_code": "black tie", "bring": [], "carry": [], "plus_ones_max": 1, "turning": None,
         "show_age": True, "gifts": "", "events": [], "registry_url": "https://example.com/TEST_reg", "hotel_url": "https://example.com/TEST_hotel",
         "meals": ["chicken", "fish", "vegetarian"]}
    f.update(kw)
    return f


@pytest.fixture(scope="module")
def auth():
    return {"Authorization": "Bearer " + host_token()}


@pytest.fixture(scope="module")
def inv_id(auth):
    s, d = api("POST", "/api/invites", {"template_id": LOOK, "style": STYLE, "fields": fields()}, auth)
    assert s == 200, d
    return d["id"]


# create + public payload
def test_public_payload(inv_id):
    s, d = api("GET", f"/api/invites/{inv_id}")
    assert s == 200
    assert d["registry_url"] == "https://example.com/TEST_reg" and d["hotel_url"] == "https://example.com/TEST_hotel"
    assert d["meals"] == ["chicken", "fish", "vegetarian"] and d["plus_ones_max"] == 1
    assert "Elm St" not in str(d)


def test_bad_link_rejected(auth):
    s, _ = api("POST", "/api/invites", {"template_id": LOOK, "style": STYLE, "fields": fields(hotel_url="www.example.com")}, auth)
    assert s == 422


def test_http_link_rejected(auth):
    # spec: links need to start with https://
    s, _ = api("POST", "/api/invites", {"template_id": LOOK, "style": STYLE, "fields": fields(hotel_url="http://example.com/TEST")}, auth)
    assert s in (400, 422), f"http:// link accepted ({s})"


def test_empty_string_link_like_old_ui(auth):
    s, d = api("POST", "/api/invites", {"template_id": LOOK, "style": STYLE, "fields": fields(registry_url="", hotel_url="")}, auth)
    # iter30: the maker now sends null for empty links; the server stays strict (https or null) and answers 422 for ""
    assert s == 422 and "registry_url" in str(d), f"{s} {str(d)[:200]}"


def test_indian_wedding_drops_us_fields(auth):
    ev = [{"key": "wedding", "when": "2027-01-10T19:00", "where": "TEST_Palace API", "area": "TEST Jaipur", "place": None, "dress": ""}]
    s, d = api("POST", "/api/invites", {"template_id": "iw-palace-scroll", "style": STYLE_IW,
                                         "fields": fields(title="TEST_Asha & Ravi", events=ev, registry_url=None, hotel_url=None)}, auth)
    assert s == 200, d
    s, p = api("GET", f"/api/invites/{d['id']}")
    assert p.get("meals") in ([], None) and not p.get("registry_url")


# RSVP rules
def test_rsvp_maybe_rejected(inv_id):
    s, _ = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_Maybe", "answer": "maybe", "plus_ones": 0})
    assert s == 400


def test_rsvp_in_without_meal_rejected(inv_id):
    s, _ = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_NoMeal", "answer": "in", "plus_ones": 0})
    assert s == 400


def test_rsvp_unknown_meal_rejected(inv_id):
    s, _ = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_Steak", "answer": "in", "meal": "steak", "plus_ones": 0})
    assert s == 400


def test_rsvp_over_plus_rejected(inv_id):
    s, _ = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_Over", "answer": "in", "meal": "fish", "plus_ones": 2})
    assert s == 400


def test_rsvp_ok_and_counts_csv(inv_id, auth):
    s, d = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_G1api", "answer": "in", "meal": "fish", "plus_ones": 1, "song_request": "September"})
    assert s == 200, d
    assert d["me"]["meal"] == "fish" and d["me"]["song_request"] == "September"
    s, _ = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_G3api", "answer": "out", "meal": "fish", "plus_ones": 0, "song_request": "x"})
    assert s == 200
    s, m = api("GET", f"/api/manage/{inv_id}", None, auth)
    assert s == 200
    c = m["counts"]
    assert c["in"] == 1 and c["out"] == 1 and c["meals"] == {"fish": 1}
    s, raw = api("GET", f"/api/manage/{inv_id}/guests.csv", None, auth)
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else str(raw)
    head = text.splitlines()[0]
    assert "meal" in head and "song request" in head and "September" in text


def test_rsvp_owner_only_manage(inv_id):
    s, _ = api("GET", f"/api/manage/{inv_id}")
    assert s in (401, 403, 404)
