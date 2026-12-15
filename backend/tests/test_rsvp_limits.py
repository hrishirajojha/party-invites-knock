# Iteration 3: RSVP one-answer-per-guest, per-connection rate limit (429), claim only for "in", thumbs, scrapbook hidden
import os
import io
import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
LOG = "/tmp/t3_created_invites"


def _tid():
    r = requests.get(f"{API}/templates", params={"occasion": "house_party"}, timeout=30)
    assert r.status_code == 200
    return r.json()[0]["id"]


def make_invite(bring=("ice", "chips")):
    body = {"template_id": _tid(), "variant": 0,
            "fields": {"title": "TEST_Limits", "when": "2027-02-01T20:00", "where": "TEST_addr 1", "bring": list(bring)}}
    r = requests.post(f"{API}/invites", json=body, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    with open(LOG, "a") as f:
        f.write(d["id"] + "\n")
    return d


def rsvp(iid, body, token=None):
    h = {"X-Guest-Token": token} if token else {}
    return requests.post(f"{API}/invites/{iid}/rsvp", json=body, headers=h, timeout=30)


def manage(inv):
    r = requests.get(f"{API}/manage/{inv['id']}", headers={"X-Manage-Token": inv["manage_token"]}, timeout=30)
    assert r.status_code == 200
    return r.json()


# Fix 1a: same token updates the same row
class TestOneAnswerPerGuest:
    def test_token_updates_same_row(self):
        inv = make_invite()
        r1 = rsvp(inv["id"], {"name": "TEST_Ana", "answer": "in", "plus_ones": 1})
        assert r1.status_code == 200
        tok = r1.json()["guest_token"]
        r2 = rsvp(inv["id"], {"name": "TEST_Ana B", "answer": "maybe"}, tok)
        assert r2.status_code == 200
        assert r2.json()["guest_token"] == tok
        assert r2.json()["me"]["answer"] == "maybe"
        m = manage(inv)
        assert len(m["guests"]) == 1
        assert m["guests"][0]["name"] == "TEST_Ana B" and m["guests"][0]["answer"] == "maybe"
        # many updates with token are not rate limited
        for i in range(6):
            assert rsvp(inv["id"], {"name": f"TEST_Ana{i}", "answer": "in"}, tok).status_code == 200
        assert len(manage(inv)["guests"]) == 1


# Fix 1b: 6th new RSVP from same connection -> 429 (dedicated invite)
class TestRateLimit:
    def test_sixth_new_rsvp_429(self):
        inv = make_invite()
        codes = [rsvp(inv["id"], {"name": f"TEST_g{i}", "answer": "in"}).status_code for i in range(5)]
        assert codes == [200] * 5
        r = rsvp(inv["id"], {"name": "TEST_g6", "answer": "in"})
        assert r.status_code == 429
        assert "connection" in r.json()["detail"].lower()
        assert len(manage(inv)["guests"]) == 5
        # bogus token is treated as new -> still 429
        assert rsvp(inv["id"], {"name": "TEST_g7", "answer": "in"}, "bogus").status_code == 429
        # a different invite is unaffected
        other = make_invite()
        assert rsvp(other["id"], {"name": "TEST_o", "answer": "in"}).status_code == 200


# Fix 3: claims only for "in"
class TestClaimOnlyIn:
    def test_maybe_claim_is_null(self):
        inv = make_invite()
        r = rsvp(inv["id"], {"name": "TEST_M", "answer": "maybe", "claim": "ice"})
        assert r.status_code == 200
        assert r.json()["me"]["claim"] is None
        assert all(b["claimed_by"] is None for b in r.json()["bring"])

    @pytest.mark.parametrize("ans", ["maybe", "out"])
    def test_change_releases_claim(self, ans):
        inv = make_invite()
        r = rsvp(inv["id"], {"name": "TEST_In", "answer": "in", "claim": "ice"})
        assert r.status_code == 200 and r.json()["me"]["claim"] == "ice"
        tok = r.json()["guest_token"]
        # other guest blocked while held
        assert rsvp(inv["id"], {"name": "TEST_Other", "answer": "in", "claim": "ice"}).status_code == 409
        r2 = rsvp(inv["id"], {"name": "TEST_In", "answer": ans, "claim": "ice"}, tok)
        assert r2.status_code == 200 and r2.json()["me"]["claim"] is None
        m = manage(inv)
        assert [b for b in m["bring"] if b["item"] == "ice"][0]["claimed_by"] is None
        # now free for others
        r3 = rsvp(inv["id"], {"name": "TEST_Other", "answer": "in", "claim": "ice"})
        assert r3.status_code == 200 and r3.json()["me"]["claim"] == "ice"


# Fix 6/7: thumbs + scrapbook hidden
class TestArt:
    def test_thumb_400(self):
        t = requests.get(f"{API}/templates", params={"occasion": "house_party"}, timeout=30).json()
        r = requests.get(f"{BASE_URL}{t[0]['thumb_url']}", timeout=60)
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
        assert Image.open(io.BytesIO(r.content)).size[0] == 400
        full = requests.get(f"{BASE_URL}{t[0]['image_url']}", timeout=60)
        assert Image.open(io.BytesIO(full.content)).size[0] > 400

    def test_scrapbook_hidden(self):
        t = requests.get(f"{API}/templates", params={"occasion": "house_party"}, timeout=30).json()
        assert len(t) == 8
        assert "hp-scrapbook-note" not in [x["id"] for x in t]

    def test_cannot_create_with_unapproved(self):
        body = {"template_id": "hp-scrapbook-note", "fields": {"title": "TEST_x", "when": "2027-01-01T20:00", "where": "x"}}
        assert requests.post(f"{API}/invites", json=body, timeout=30).status_code == 400
