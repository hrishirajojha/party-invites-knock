# "My own inspiration" (house party) API tests: pin links, analyze -> brief (no presets), chips validation, caps, refs security.
# Never triggers a real (costly) generation: every generate call here is expected to be rejected before a round starts.
import os
import sys
import uuid
from datetime import datetime, timezone

import pymongo
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = pymongo.MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ART = "/tmp/hp.jpg"   # real preset art (house party) used as an upload reference
SESSIONS, FAKE = [], []   # ids created here; deleted by id at teardown
PIN_SHORT_VIDEO = "https://pin.it/1I8EjfvXA"
PIN_VIDEO = "https://uk.pinterest.com/pin/21st-birthday-invitation-black-and-gold-dried-pampas-cheers-to-21-years-video-invite--890586895050660269/"
LANTERNS = ["895160863450428980", "1055599909600302", "895160863450472299"]


def analyze(files=(ART,), pins=""):
    fs = [("files", (os.path.basename(f), open(f, "rb"), "image/jpeg")) for f in files]
    r = requests.post(f"{API}/inspo/analyze", data={"pins": pins}, files=fs or None, timeout=180)
    if r.status_code == 200:
        SESSIONS.append(r.json()["session_id"])
    return r


def gen(s, body, token=None):
    return requests.post(f"{API}/inspo/{s['session_id']}/generate", json=body,
                         headers={"X-Inspo-Token": token or s["token"]}, timeout=30)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for sid in SESSIONS:
        db.templates.delete_many({"session_id": sid, "kind": "custom"})
        db.inspo_sessions.delete_one({"id": sid})
    for fid in FAKE:
        db.inspo_sessions.delete_one({"id": fid})


@pytest.fixture(scope="module")
def lantern():
    for p in LANTERNS:
        r = requests.post(f"{API}/inspo/pin", json={"url": f"https://www.pinterest.com/pin/{p}/"}, timeout=60)
        assert r.status_code == 200, r.text
    r = analyze(files=(), pins=",".join(LANTERNS))
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def upload():
    r = analyze()
    assert r.status_code == 200, r.text
    return r.json()


# ----- pin links -----
class TestPins:
    @pytest.mark.parametrize("pid", LANTERNS)
    def test_full_links_read(self, pid):
        r = requests.post(f"{API}/inspo/pin", json={"url": f"https://www.pinterest.com/pin/{pid}/"}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json() == {"pin_id": pid, "image_url": f"/api/inspo/pin/{pid}.jpg"}
        img = requests.get(f"{API}/inspo/pin/{pid}.jpg", timeout=30)
        assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and len(img.content) > 1000

    def test_short_link_video(self):
        r = requests.post(f"{API}/inspo/pin", json={"url": PIN_SHORT_VIDEO}, timeout=60)
        assert r.status_code == 422, r.text
        assert r.json()["code"] == "video" and "upload" in r.json()["detail"]

    @pytest.mark.parametrize("attempt", [1, 2, 3])
    def test_video_pin_every_time(self, attempt):
        r = requests.post(f"{API}/inspo/pin", json={"url": PIN_VIDEO}, timeout=60)
        assert r.status_code == 422 and r.json()["code"] == "video", r.text

    @pytest.mark.parametrize("url,code", [
        ("https://example.com/pin/123456789", "not_pinterest"),
        ("https://www.instagram.com/p/C1abcdEFG/", "instagram"),
        ("https://pinterest.com.evil.io/pin/123456789/", "not_pinterest"),
    ])
    def test_rejected(self, url, code):
        r = requests.post(f"{API}/inspo/pin", json={"url": url}, timeout=60)
        assert r.status_code == 422, r.text
        assert r.json()["code"] == code and r.json()["detail"]


# ----- fresh fetch, bypassing the cache (network to Pinterest only) -----
@pytest.mark.parametrize("attempt", [1, 2, 3])
def test_video_detection_fresh(attempt):
    sys.path.insert(0, "/app/backend")
    from pins import PinError, fetch_pin_image, resolve_pin_id
    pid = resolve_pin_id(PIN_SHORT_VIDEO)
    for p in ("890586895050660269", pid):
        with pytest.raises(PinError) as e:
            fetch_pin_image(p)
        assert e.value.code in ("video", "rate_limited"), e.value.code
        assert e.value.code == "video"


def test_image_pin_fresh_not_video():
    sys.path.insert(0, "/app/backend")
    from pins import fetch_pin_image
    for p in LANTERNS:
        url, data = fetch_pin_image(p)
        assert url.startswith("https://i.pinimg.com/") and data[:2] == b"\xff\xd8"


# ----- analyze -> brief, no presets -----
class TestBrief:
    def test_lantern_brief(self, lantern):
        b = lantern["brief"]
        print("BRIEF", b, "PALETTE", lantern["palette"])
        assert b["keep"] and len(b["keep"]) <= 5 and isinstance(b["decorations"], list) and isinstance(b["drop"], list)
        assert b["medium"] and b["composition"] and b["mood"]
        assert len(lantern["palette"]) == 5 and all(c.startswith("#") and len(c) == 7 for c in lantern["palette"])
        assert lantern["looks"] == [] and lantern["rounds_left"] == 2 and lantern["ref_count"] == 3
        assert "style" not in lantern

    def test_palette_has_warm_gold(self, lantern):
        def warm(c):
            r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
            return r > 170 and g > 120 and b < g - 25
        assert any(warm(c) for c in lantern["palette"]), lantern["palette"]

    def test_no_preset_looks_created(self, lantern, upload):
        for s in (lantern, upload):
            assert db.templates.count_documents({"session_id": s["session_id"]}) == 0

    def test_upload_reference(self, upload):
        assert upload["ref_count"] == 1 and upload["brief"]["keep"] and len(upload["palette"]) >= 3
        assert upload["brief"]["drop"] == [] or isinstance(upload["brief"]["drop"], list)
        img = requests.get(f"{API}/inspo/{upload['session_id']}/refs/0.jpg", params={"token": upload["token"]}, timeout=30)
        assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and img.content[:2] == b"\xff\xd8"

    def test_refs_and_session_token(self, lantern):
        sid, tok = lantern["session_id"], lantern["token"]
        for i in range(3):
            assert requests.get(f"{API}/inspo/{sid}/refs/{i}.jpg", params={"token": tok}, timeout=30).status_code == 200
        assert requests.get(f"{API}/inspo/{sid}/refs/3.jpg", params={"token": tok}, timeout=30).status_code == 404
        assert requests.get(f"{API}/inspo/{sid}/refs/0.jpg", params={"token": "wrong"}, timeout=30).status_code == 404
        assert requests.get(f"{API}/inspo/{sid}", headers={"X-Inspo-Token": tok}, timeout=30).status_code == 200
        assert requests.get(f"{API}/inspo/{sid}", headers={"X-Inspo-Token": "wrong"}, timeout=30).status_code == 404

    def test_validation(self):
        assert requests.post(f"{API}/inspo/analyze", data={"pins": ""}, timeout=30).status_code == 400
        assert requests.post(f"{API}/inspo/analyze", files=[("files", ("x.jpg", b"nope", "image/jpeg"))], timeout=30).status_code == 400
        assert analyze(files=(), pins="123456789012").status_code == 400
        assert analyze(files=(ART,), pins=",".join(LANTERNS)).status_code == 400


# ----- generate body validation (all rejected before a round starts) -----
class TestGenerateValidation:
    def test_wrong_token_404(self, lantern):
        assert gen(lantern, {"keep": lantern["brief"]["keep"]}, token="wrong").status_code == 404

    def test_empty_keep_400(self, lantern):
        r = gen(lantern, {"keep": [], "decorations": []})
        assert r.status_code == 400, f"{r.status_code} {r.text}"

    def test_keep_not_in_brief_400(self, lantern):
        r = gen(lantern, {"keep": ["TEST_unicorn"], "decorations": lantern["brief"]["decorations"]})
        assert r.status_code == 400 and "Keep at least one" in r.json()["detail"]
        assert db.inspo_sessions.find_one({"id": lantern["session_id"]})["rounds"] == 0


# ----- cx looks never listed -----
class TestHidden:
    def test_templates_8(self):
        r = requests.get(f"{API}/templates", params={"occasion": "house_party"}, timeout=30)
        ids = [t["id"] for t in r.json()]
        assert r.status_code == 200 and len(ids) == 8 and not any(i.startswith("cx-") for i in ids)

    def test_not_in_studio(self):
        tok = requests.post(f"{API}/studio/login", json={"passcode": "studio-1012027"}, timeout=30)
        if tok.status_code != 200:
            pytest.skip("studio login failed")
        r = requests.get(f"{API}/studio/templates", headers={"X-Studio-Token": tok.json()["token"]}, timeout=30)
        body = r.json()
        items = body if isinstance(body, list) else body.get("templates", [])
        assert r.status_code == 200 and items and not any(str(t.get("id", "")).startswith("cx-") for t in items)


# ----- caps (Mongo edits on this test's own sessions only) -----
class TestCaps:
    def test_round_cap(self, lantern):
        sid = lantern["session_id"]
        db.inspo_sessions.update_one({"id": sid}, {"$set": {"rounds": 2}})
        r = gen(lantern, {"keep": lantern["brief"]["keep"][:1]})
        assert r.status_code == 429 and "both rounds" in r.json()["detail"]
        g = requests.get(f"{API}/inspo/{sid}", headers={"X-Inspo-Token": lantern["token"]}, timeout=30).json()
        assert g["rounds_left"] == 0 and g["generating"] is False

    def test_daily_cap(self, upload):
        ip_hash = db.inspo_sessions.find_one({"id": upload["session_id"]})["ip_hash"]
        for _ in range(3):
            fid = f"TEST_{uuid.uuid4().hex}"
            FAKE.append(fid)
            db.inspo_sessions.insert_one({"id": fid, "token_hash": "x", "ip_hash": ip_hash, "rounds": 1,
                                          "first_generated_at": datetime.now(timezone.utc)})
        r = gen(upload, {"keep": upload["brief"]["keep"][:1]})
        assert r.status_code == 429, r.text
        assert "made new artwork for 3 invites today" in r.json()["detail"]
        assert db.templates.count_documents({"session_id": upload["session_id"]}) == 0
        assert db.inspo_sessions.find_one({"id": upload["session_id"]})["rounds"] == 0
