"""Birthday occasion backend checks. Run: python3 -m pytest -q /app/tests/e2e/test_birthday_backend.py
Phase is controlled by BD_PHASE=closed (no birthday opening approved) or open (cake + bd-candle-glow approved temporarily)."""
import os
import sys

import pytest

sys.path.insert(0, "/app/tests/e2e")
from bd_helpers import CAKE, LOOK, api, host_token, studio_token  # noqa: E402

PHASE = os.environ.get("BD_PHASE", "closed")
FIELDS = {"title": "TEST_Riya", "line": "cake at eight", "when": "2027-03-06T20:00", "where": "12 Lake Road", "area": "Lake Road",
          "turning": 25, "show_age": True, "gifts": "no gifts please"}


@pytest.fixture(scope="module")
def auth():
    return {"Authorization": "Bearer " + host_token()}


@pytest.fixture(scope="module")
def stok():
    return {"X-Studio-Token": studio_token()}


# studio: six birthday looks + test cake with 5 flames, new three not approved
def test_studio_birthday_section(stok):
    s, docs = api("GET", "/api/studio/templates", headers=stok)
    assert s == 200
    ids = {d["id"]: d for d in docs if d.get("occasion") == "birthday"}
    for i in ("bd-candle-glow", "bd-balloon-bunch", "bd-party-hat-collage", "bd-kids-pop", "bd-evening-glam", "bd-soft-pastel"):
        assert i in ids and ids[i]["kind"] == "template"
    for i in ("bd-kids-pop", "bd-evening-glam", "bd-soft-pastel"):
        assert ids[i]["approved"] is False
    assert len(ids[CAKE]["flames"]) == 5


# house/outdoor: no bd-* looks
def test_no_bd_looks_in_house_outdoor():
    for occ in ("house_party", "outdoor_party"):
        s, t = api("GET", f"/api/templates?occasion={occ}")
        assert s == 200 and not [x for x in t if x["id"].startswith("bd-")]


def test_studio_requires_token():
    assert api("GET", "/api/studio/templates")[0] == 401


@pytest.mark.parametrize("age", [0, 121])
def test_turning_out_of_range(auth, age):
    s, _ = api("POST", "/api/invites", {"template_id": LOOK, "fields": FIELDS | {"turning": age}}, auth)
    assert s == 422


def test_create_requires_auth():
    assert api("POST", "/api/invites", {"template_id": LOOK, "fields": FIELDS})[0] == 401


@pytest.mark.skipif(PHASE != "closed", reason="closed phase only")
def test_birthday_rejected_when_closed(auth):
    s, body = api("POST", "/api/invites", {"template_id": LOOK, "fields": FIELDS}, auth)
    assert s == 400, body
    assert "isn't" in str(body)  # either "That look isn't available" or "This occasion isn't open yet"
    print("closed rejection:", s, body)


@pytest.mark.skipif(PHASE != "closed", reason="closed phase only")
def test_public_openings_empty_when_closed():
    assert api("GET", "/api/openings?occasion=birthday") == (200, [])


# non-birthday occasion: turning/gifts cleared
def test_house_party_clears_birthday_fields(auth):
    s, house = api("GET", "/api/templates?occasion=house_party")
    s, inv = api("POST", "/api/invites", {"template_id": house[0]["id"], "fields": FIELDS | {"title": "TEST_House"}}, auth)
    assert s == 200, inv
    iid = inv.get("id") or inv.get("invite", {}).get("id")
    s, pub = api("GET", f"/api/invites/{iid}")
    assert s == 200
    assert pub.get("turning") in (None,) and not pub.get("gifts")
    assert pub["title"] == "TEST_House"
    print("house invite", iid)


@pytest.mark.skipif(PHASE != "open", reason="open phase only")
def test_birthday_create_open(auth):
    s, inv = api("POST", "/api/invites", {"template_id": LOOK, "fields": FIELDS}, auth)
    assert s == 200, inv
    iid = inv.get("id") or inv.get("invite", {}).get("id")
    s, pub = api("GET", f"/api/invites/{iid}")
    assert pub["title"] == "TEST_Riya turns 25" and pub["gifts"] == "no gifts please" and pub["turning"] == 25
    s, pub2 = api("POST", "/api/invites", {"template_id": LOOK, "fields": FIELDS | {"show_age": False}}, auth)
    iid2 = pub2.get("id") or pub2.get("invite", {}).get("id")
    assert api("GET", f"/api/invites/{iid2}")[1]["title"] == "TEST_Riya"
    s, ops = api("GET", "/api/openings?occasion=birthday")
    assert s == 200 and ops and ops[0]["id"] == CAKE and len(ops[0]["flames"]) == 5
    print("bd invites", iid, iid2, "opening keys", list(ops[0].keys()))


@pytest.mark.skipif(PHASE != "open", reason="open phase only")
def test_unapproved_new_look_rejected(auth):
    s, body = api("POST", "/api/invites", {"template_id": "bd-kids-pop", "fields": FIELDS}, auth)
    assert s == 400
