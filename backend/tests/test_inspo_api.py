# "My own inspiration" (house party) API tests: pin links, analyze/instant look, caps, security, invite with custom look.
# Never triggers a real (costly) generation: caps are tested by editing the test's own sessions in Mongo first.
import os
import sys
from datetime import datetime, timedelta, timezone

import pymongo
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = pymongo.MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ART = "/tmp/hp.jpg"   # real preset art downloaded from /api/art/hp-red-line-art
ART2 = "/tmp/hp2.jpg"
SESSIONS, INVITES = [], []   # ids created here; deleted by id at teardown
PIN_SHORT, PIN_SHORT_ID = "https://pin.it/1I8EjfvXA", "597571444322585367"
PIN_FULL = "https://www.pinterest.ca/pin/1970-geometric-party-retro-style-brown-invitation-template-download-on-pngtree--3377768467953835/"
PIN_VIDEO = "https://uk.pinterest.com/pin/21st-birthday-invitation-black-and-gold-dried-pampas-cheers-to-21-years-video-invite--890586895050660269/"


def analyze(files=(ART,), pins=""):
    fs = [("files", (os.path.basename(f), open(f, "rb"), "image/jpeg")) for f in files]
    r = requests.post(f"{API}/inspo/analyze", data={"pins": pins}, files=fs or None, timeout=120)
    if r.status_code == 200:
        SESSIONS.append(r.json()["session_id"])
    return r


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for sid in SESSIONS:
        db.templates.delete_many({"session_id": sid, "kind": "custom"})
        db.inspo_sessions.delete_one({"id": sid})
    for iid in INVITES:
        db.rsvps.delete_many({"invite_id": iid})
        db.invites.delete_one({"id": iid})


@pytest.fixture(scope="module")
def sess():
    r = analyze()
    assert r.status_code == 200, r.text
    return r.json()


# ----- pin links -----
class TestPins:
    def test_short_link(self):
        r = requests.post(f"{API}/inspo/pin", json={"url": PIN_SHORT}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json() == {"pin_id": PIN_SHORT_ID, "image_url": f"/api/inspo/pin/{PIN_SHORT_ID}.jpg"}
        img = requests.get(f"{API}/inspo/pin/{PIN_SHORT_ID}.jpg", timeout=30)
        assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and len(img.content) > 1000

    def test_full_link(self):
        r = requests.post(f"{API}/inspo/pin", json={"url": PIN_FULL}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["pin_id"] == "3377768467953835"

    @pytest.mark.parametrize("url,code", [
        (PIN_VIDEO, "video"),
        ("https://example.com/pin/123456789", "not_pinterest"),
        ("https://www.instagram.com/p/C1abcdEFG/", "instagram"),
        ("https://www.pinterest.com/tholbjorn/party/", "board"),
        ("https://pinterest.com.evil.io/pin/123456789/", "not_pinterest"),
    ])
    def test_rejected(self, url, code):
        r = requests.post(f"{API}/inspo/pin", json={"url": url}, timeout=60)
        assert r.status_code == 422, r.text
        assert r.json()["code"] == code and r.json()["detail"]

    def test_pin_image_bad_id_404(self):
        assert requests.get(f"{API}/inspo/pin/abc.jpg", timeout=30).status_code == 404
        assert requests.get(f"{API}/inspo/pin/111111111111.jpg", timeout=30).status_code == 404


# ----- fresh fetch (bypasses cache; network to Pinterest, no DB writes) -----
def test_fetch_pin_image_fresh():
    sys.path.insert(0, "/app/backend")
    from inspo import PinError, fetch_pin_image, resolve_pin_id
    assert resolve_pin_id(PIN_SHORT) == PIN_SHORT_ID
    url, data = fetch_pin_image("3377768467953835")
    assert url.startswith("https://i.pinimg.com/") and data[:2] == b"\xff\xd8"
    with pytest.raises(PinError) as e:
        fetch_pin_image("890586895050660269")
    assert e.value.code == "video"


# ----- analyze + instant look -----
class TestAnalyze:
    def test_session_shape(self, sess):
        assert len(sess["palette"]) == 5 and all(c.startswith("#") and len(c) == 7 for c in sess["palette"])
        st = sess["style"]
        assert st["medium"] in {"collage", "watercolour", "photo", "line art", "illustration", "print"}
        assert st["note"] and st["mood"] and isinstance(st["motifs"], list)
        assert sess["rounds_used"] == 0 and sess["rounds_left"] == 2 and sess["generating"] is False
        assert len(sess["looks"]) == 1
        look = sess["looks"][0]
        assert look["id"].startswith("cx-") and look["status"] == "ready" and look["source"] == "instant"
        assert look["name"].endswith(", in your colours")
        art = requests.get(f"{API}/art/{look['id']}", timeout=30)
        assert art.status_code == 200 and art.headers["content-type"].startswith("image/")
        assert requests.get(f"{API}/looks/{look['id']}", timeout=30).status_code == 200

    def test_get_session_token(self, sess):
        sid = sess["session_id"]
        assert requests.get(f"{API}/inspo/{sid}", headers={"X-Inspo-Token": sess["token"]}, timeout=30).status_code == 200
        assert requests.get(f"{API}/inspo/{sid}", headers={"X-Inspo-Token": "wrong"}, timeout=30).status_code == 404
        assert requests.get(f"{API}/inspo/{sid}", timeout=30).status_code == 404

    def test_generate_wrong_token_404(self, sess):
        r = requests.post(f"{API}/inspo/{sess['session_id']}/generate", headers={"X-Inspo-Token": "wrong"}, timeout=30)
        assert r.status_code == 404

    def test_no_sources_400(self):
        assert requests.post(f"{API}/inspo/analyze", data={"pins": ""}, timeout=30).status_code == 400

    def test_too_many_sources_400(self):
        r = analyze(files=(ART, ART2), pins=f"{PIN_SHORT_ID},3377768467953835")
        assert r.status_code == 400 and "3" in r.json()["detail"]

    def test_unknown_pin_400(self):
        r = analyze(files=(), pins="123456789012")
        assert r.status_code == 400

    def test_non_image_400(self):
        r = requests.post(f"{API}/inspo/analyze", files=[("files", ("x.jpg", b"not an image", "image/jpeg"))], timeout=30)
        assert r.status_code == 400


# ----- cx looks never listed publicly or in studio -----
class TestHidden:
    def test_not_in_templates(self, sess):
        r = requests.get(f"{API}/templates", params={"occasion": "house_party"}, timeout=30)
        assert r.status_code == 200
        ids = [t["id"] for t in r.json()]
        assert len(ids) == 8 and not any(i.startswith("cx-") for i in ids)

    def test_not_in_studio(self, sess):
        tok = requests.post(f"{API}/studio/login", json={"passcode": "studio-1012027"}, timeout=30)
        if tok.status_code != 200:
            pytest.skip("studio login failed")
        r = requests.get(f"{API}/studio/templates", headers={"X-Studio-Token": tok.json()["token"]}, timeout=30)
        assert r.status_code == 200
        body = r.json()
        items = body if isinstance(body, list) else body.get("templates", [])
        assert items and not any(str(t.get("id", "")).startswith("cx-") for t in items)


# ----- invite with a custom look -----
FIELDS = {"title": "TEST_Inspo API", "line": "", "when": "2027-03-01T20:00", "where": "TEST_1 api road", "dress_code": "", "bring": []}


class TestInviteCustom:
    def test_without_or_wrong_token_400(self, sess):
        lid = sess["looks"][0]["id"]
        for tok in (None, "wrong"):
            r = requests.post(f"{API}/invites", json={"template_id": lid, "variant": 0, "fields": FIELDS, "inspo_token": tok}, timeout=30)
            assert r.status_code == 400, r.text

    def test_create_with_pin_session_deletes_pin(self):
        # make sure the pin is cached, then analyze with it + an upload
        assert requests.post(f"{API}/inspo/pin", json={"url": PIN_SHORT}, timeout=60).status_code == 200
        r = analyze(files=(ART,), pins=PIN_SHORT_ID)
        assert r.status_code == 200, r.text
        s = r.json()
        lid = s["looks"][0]["id"]
        inv = requests.post(f"{API}/invites", json={"template_id": lid, "variant": 0, "fields": FIELDS, "inspo_token": s["token"]}, timeout=30)
        assert inv.status_code == 200, inv.text
        iid = inv.json()["id"]
        INVITES.append(iid)
        g = requests.get(f"{API}/invites/{iid}", timeout=30)
        assert g.status_code == 200 and g.json()["template"]["id"] == lid and "/inspo/" not in g.text
        share = requests.get(f"{API}/s/{iid}", timeout=30)
        assert share.status_code == 200 and "inspo" not in share.text and "pinimg" not in share.text
        assert requests.get(f"{API}/inspo/pin/{PIN_SHORT_ID}.jpg", timeout=30).status_code == 404
        assert db.inspo_sessions.find_one({"id": s["session_id"]})["pin_ids"] == []
        # generate after invite is made -> 400
        gen = requests.post(f"{API}/inspo/{s['session_id']}/generate", headers={"X-Inspo-Token": s["token"]}, timeout=30)
        assert gen.status_code == 400
        # re-adding the pin restores the cache file
        assert requests.post(f"{API}/inspo/pin", json={"url": PIN_SHORT}, timeout=60).status_code == 200
        assert requests.get(f"{API}/inspo/pin/{PIN_SHORT_ID}.jpg", timeout=30).status_code == 200


# ----- caps (no real generation) -----
class TestCaps:
    def test_round_cap(self, sess):
        sid = sess["session_id"]
        db.inspo_sessions.update_one({"id": sid}, {"$set": {"rounds": 2}})
        r = requests.post(f"{API}/inspo/{sid}/generate", headers={"X-Inspo-Token": sess["token"]}, timeout=30)
        assert r.status_code == 429 and "both rounds" in r.json()["detail"]
        g = requests.get(f"{API}/inspo/{sid}", headers={"X-Inspo-Token": sess["token"]}, timeout=30).json()
        assert g["rounds_left"] == 0

    def test_daily_cap(self, sess):
        mine = []
        for _ in range(3):
            r = analyze()
            assert r.status_code == 200, r.text
            mine.append(r.json()["session_id"])
        r = analyze()
        assert r.status_code == 200, r.text
        new = r.json()
        assert len(new["looks"]) == 1 and new["looks"][0]["status"] == "ready"  # instant look has no cap
        ip_hash = db.inspo_sessions.find_one({"id": new["session_id"]})["ip_hash"]
        hashes = {d["ip_hash"][:10] for d in db.inspo_sessions.find({"id": {"$in": mine}})}
        print("new hash", ip_hash[:10], "mine", hashes)
        db.inspo_sessions.update_many({"id": {"$in": mine}}, {"$set": {"ip_hash": ip_hash, "first_generated_at": datetime.now(timezone.utc)}})
        used = db.inspo_sessions.count_documents({"ip_hash": ip_hash, "first_generated_at": {"$gte": datetime.now(timezone.utc) - timedelta(days=1)}})
        assert used >= 3, f"precondition failed, used={used}"  # don't spend a real generation if setup is wrong
        g = requests.post(f"{API}/inspo/{new['session_id']}/generate", headers={"X-Inspo-Token": new["token"]}, timeout=30)
        assert g.status_code == 429, g.text
        assert "made new artwork for 3 invites today" in g.json()["detail"]
        assert db.templates.count_documents({"session_id": new["session_id"], "status": "generating"}) == 0
