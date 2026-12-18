"""Iteration 28: Indian wedding backend checks (create validation, per-event privacy, RSVP rules, host counts, CSV).

Run: cd /app/backend && set -a && . ./.env && set +a && python3 -m pytest /app/tests/e2e/test_indian_wedding_backend.py -v -p no:cacheprovider
Creates one TEST_ invite (never published, nothing deleted).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from bd_helpers import api, host_token  # noqa: E402

STYLE = {"pairing": 0, "colour": "#5A1E2A", "panel": False, "panel_colour": None, "snap": "saved", "x": 50, "y": 56.7}
EVENTS = [{"key": "mehendi", "when": "2026-12-19T20:00", "where": "TEST_Rose Courtyard API, 4 Mall Road", "area": "TEST Civil Lines, Jaipur", "place": None, "dress": "green"},
          {"key": "wedding", "when": "2026-12-26T19:00", "where": "TEST_Palace Lawn API, 9 Fort Road", "area": "TEST Amer, Jaipur", "place": None, "dress": "festive"}]


def fields(**kw):
    f = {"title": "TEST_आशा & रवि", "line": "with blessings", "when": EVENTS[1]["when"], "where": EVENTS[1]["where"], "area": EVENTS[1]["area"],
         "place": None, "dress_code": "", "bring": [], "carry": [], "plus_ones_max": 2, "turning": None, "show_age": True, "gifts": "",
         "events": EVENTS, "registry_url": None, "hotel_url": None, "meals": []}
    f.update(kw)
    return f


@pytest.fixture(scope="module")
def auth():
    return {"Authorization": "Bearer " + host_token()}


@pytest.fixture(scope="module")
def inv_id(auth):
    s, d = api("POST", "/api/invites", {"template_id": "iw-palace-scroll", "style": STYLE, "fields": fields()}, auth)
    assert s == 200, d
    return d["id"]


# create: the payload the maker actually sends today (registry/hotel as "") -> blocker
def test_create_with_empty_registry_hotel_like_ui(auth):
    s, d = api("POST", "/api/invites", {"template_id": "iw-palace-scroll", "style": STYLE, "fields": fields(registry_url="", hotel_url="")}, auth)
    # iter30: the maker now sends null for empty links; the server stays strict (https or null) and answers 422 for ""
    assert s == 422 and "registry_url" in str(d), f"{s} {str(d)[:200]}"


def test_create_requires_auth():
    s, _ = api("POST", "/api/invites", {"template_id": "iw-palace-scroll", "style": STYLE, "fields": fields()})
    assert s == 401


def test_public_hides_every_exact_place(inv_id):
    s, d = api("GET", f"/api/invites/{inv_id}")
    assert s == 200
    assert [e["key"] for e in d["events"]] == ["mehendi", "wedding"]
    assert all(e["where"] in (None, "") and e["area"] for e in d["events"])
    assert "Fort Road" not in str(d) and "Mall Road" not in str(d)


def test_rsvp_without_side_rejected(inv_id):
    s, d = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_NoSide", "answer": "in", "events": {"wedding": True}, "plus_ones": 0})
    assert s == 400, f"accepted without side: {s} {str(d)[:200]}"
    assert d.get("detail") == "Please choose the bride's or the groom's side", d
    s2, d2 = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_BadSide", "answer": "in", "events": {"wedding": True}, "side": "aunt", "plus_ones": 0})
    assert s2 in (400, 422), f"bad side accepted: {s2}"


def test_rsvp_over_plus_limit_rejected(inv_id):
    s, _ = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_Over", "answer": "in", "events": {"wedding": True}, "side": "bride", "plus_ones": 3})
    assert s == 400


def test_rsvp_unlocks_only_yes_events(inv_id):
    s, d = api("POST", f"/api/invites/{inv_id}/rsvp", {"name": "TEST_GuestAPI", "answer": "out", "events": {"wedding": True, "mehendi": False, "haldi": True},
                                                       "side": "groom", "plus_ones": 1})
    assert s == 200, d
    ev = {e["key"]: e for e in d["events"]}
    assert "Fort Road" in (ev["wedding"]["where"] or "") and not ev["mehendi"]["where"]
    assert d["me"]["answer"] == "in" and d["me"]["events"] == {"mehendi": False, "wedding": True}  # unknown key dropped


def test_host_counts_and_csv(inv_id, auth):
    s, d = api("GET", f"/api/manage/{inv_id}", None, auth)
    assert s == 200
    c = d["counts"]
    assert c["events"]["wedding"] >= 2 and c["sides"]["groom"] >= 2
    s, raw = api("GET", f"/api/manage/{inv_id}/guests.csv", None, auth)
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else str(raw)
    head = text.splitlines()[0]
    assert "side" in head and "events" in head and "TEST_GuestAPI" in text
