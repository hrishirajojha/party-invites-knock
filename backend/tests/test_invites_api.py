# Stage 2: invite maker, guest RSVP, share, host (manage) API regression tests
import os
import io
import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
CREATED = []  # invite ids created here, cleaned up in mongo by id afterwards (no delete route)
ADDRESS = "TEST_flat 9, 42 secret lane"


def _template_id():
    r = requests.get(f"{API}/templates", params={"occasion": "house_party"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 8  # hp-scrapbook-note unapproved since iteration 3
    return data[0]["id"]


@pytest.fixture(scope="module")
def invite():
    body = {"template_id": _template_id(), "variant": 1, "song_url": "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC",
            "fields": {"title": "TEST_Rooftop Riot", "line": "bring your loudest laugh", "when": "2027-01-15T20:00",
                       "where": ADDRESS, "dress_code": "all black", "bring": ["ice", "chips", "speaker"]}}
    r = requests.post(f"{API}/invites", json=body, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["id"]) == 7 and d["manage_token"]
    CREATED.append(d["id"])
    with open("/tmp/t1_created_invites", "a") as f:
        f.write(d["id"] + "\n")
    return d


# ----- maker -----
class TestMaker:
    def test_song_check_valid_spotify(self):
        r = requests.post(f"{API}/song/check", json={"url": "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"}, timeout=30)
        assert r.status_code == 200
        assert r.json()["embed_url"] == "https://open.spotify.com/embed/track/4uLU6hMCjMI75M1A2tKUQC"

    def test_song_check_youtube_rejected(self):
        r = requests.post(f"{API}/song/check", json={"url": "https://youtube.com/watch?v=x"}, timeout=30)
        assert r.status_code == 400
        assert "spotify" in r.json()["detail"].lower()

    def test_create_with_bad_song_rejected(self):
        body = {"template_id": _template_id(), "fields": {"title": "TEST_x", "when": "2027-01-01T20:00", "where": "x"},
                "song_url": "https://youtube.com/watch?v=x"}
        r = requests.post(f"{API}/invites", json=body, timeout=30)
        assert r.status_code == 400

    def test_create_unknown_template_rejected(self):
        body = {"template_id": "nope", "fields": {"title": "TEST_x", "when": "2027-01-01T20:00", "where": "x"}}
        assert requests.post(f"{API}/invites", json=body, timeout=30).status_code == 400

    def test_write_line_llm(self):
        r = requests.post(f"{API}/write-line", json={"title": "Rooftop Riot", "when": "2027-01-15T20:00"}, timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("sweet", "funny", "dramatic"):
            assert isinstance(d[k], str) and len(d[k]) > 3


# ----- guest / rsvp / address lock -----
class TestGuest:
    def test_no_token_where_null(self, invite):
        d = requests.get(f"{API}/invites/{invite['id']}", timeout=30).json()
        assert d["where"] is None
        assert ADDRESS not in str(d)
        assert d["song"]["provider"] == "spotify"
        assert [b["item"] for b in d["bring"]] == ["ice", "chips", "speaker"]

    def test_maybe_still_locked_then_in_unlocks(self, invite):
        r = requests.post(f"{API}/invites/{invite['id']}/rsvp", json={"name": "TEST_Maya K", "answer": "maybe"}, timeout=30)
        assert r.status_code == 200
        d = r.json()
        tok = d["guest_token"]
        assert d["where"] is None and ADDRESS not in str(d)
        r = requests.post(f"{API}/invites/{invite['id']}/rsvp", headers={"X-Guest-Token": tok},
                          json={"name": "TEST_Maya K", "answer": "in", "plus_ones": 2, "claim": "ice", "note": "can't wait"}, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["guest_token"] == tok
        assert d["where"] == ADDRESS
        assert d["me"]["claim"] == "ice" and d["me"]["plus_ones"] == 2
        g = requests.get(f"{API}/invites/{invite['id']}", headers={"X-Guest-Token": tok}, timeout=30).json()
        assert g["where"] == ADDRESS
        assert {"name": "TEST_Maya", "note": "can't wait"} in g["notes"]

    def test_second_guest_cannot_claim_taken(self, invite):
        r = requests.post(f"{API}/invites/{invite['id']}/rsvp", json={"name": "TEST_Bob", "answer": "in", "claim": "ice"}, timeout=30)
        assert r.status_code == 409
        d = requests.get(f"{API}/invites/{invite['id']}", timeout=30).json()
        assert d["bring"][0]["claimed_by"] == "TEST_Maya"
        assert d["where"] is None

    def test_claim_not_on_list(self, invite):
        r = requests.post(f"{API}/invites/{invite['id']}/rsvp", json={"name": "TEST_C", "answer": "in", "claim": "cake"}, timeout=30)
        assert r.status_code == 400

    def test_invalid_rsvp_answer(self, invite):
        r = requests.post(f"{API}/invites/{invite['id']}/rsvp", json={"name": "TEST_C", "answer": "yes"}, timeout=30)
        assert r.status_code == 422

    def test_unknown_invite_404(self):
        assert requests.get(f"{API}/invites/zzzzzzz", timeout=30).status_code == 404


# ----- share + images -----
class TestShare:
    def test_share_page_meta(self, invite):
        r = requests.get(f"{API}/s/{invite['id']}", timeout=30, allow_redirects=False)
        assert r.status_code == 200
        assert 'property="og:title" content="TEST_Rooftop Riot"' in r.text
        assert f"/api/s/{invite['id']}/preview.jpg" in r.text
        assert f"/i/{invite['id']}" in r.text
        assert ADDRESS not in r.text

    def test_og_image_1200x630(self, invite):
        r = requests.get(f"{API}/s/{invite['id']}/preview.jpg", timeout=120)
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
        assert Image.open(io.BytesIO(r.content)).size == (1200, 630)

    def test_tall_image_1080x1920(self, invite):
        r = requests.get(f"{API}/invites/{invite['id']}/image.jpg", timeout=120)
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
        assert "attachment" in r.headers.get("content-disposition", "")
        assert Image.open(io.BytesIO(r.content)).size == (1080, 1920)


# ----- host -----
class TestHost:
    def test_manage_requires_token(self, invite):
        assert requests.get(f"{API}/manage/{invite['id']}", timeout=30).status_code == 404
        assert requests.get(f"{API}/manage/{invite['id']}", headers={"X-Manage-Token": "wrong"}, timeout=30).status_code == 404
        assert requests.get(f"{API}/manage/{invite['id']}/guests.csv", timeout=30).status_code == 404

    def test_manage_shows_rsvp(self, invite):
        h = {"X-Manage-Token": invite["manage_token"]}
        d = requests.get(f"{API}/manage/{invite['id']}", headers=h, timeout=30).json()
        assert d["counts"]["in"] == 1 and d["counts"]["heads"] == 3
        g = d["guests"][0]
        assert g["name"] == "TEST_Maya K" and g["claim"] == "ice" and g["note"] == "can't wait"
        assert "guest_token_hash" not in g
        assert d["invite"]["fields"]["where"] == ADDRESS
        assert "manage_token_hash" not in d["invite"]
        csv = requests.get(f"{API}/manage/{invite['id']}/guests.csv", headers=h, timeout=30)
        assert csv.status_code == 200 and "TEST_Maya K" in csv.text and "ice" in csv.text


# ----- studio gate -----
class TestStudioGate:
    def test_studio_templates_needs_token(self):
        assert requests.get(f"{API}/studio/templates", timeout=30).status_code == 401
