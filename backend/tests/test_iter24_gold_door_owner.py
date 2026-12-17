# Iteration 24: pearl bg 404s, gold bg, RSVP owner-mode bypass, door upload (9:16 only), door layers, opening PATCH/restore
import io
import os
import re
import pytest
import requests
from PIL import Image, ImageDraw

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120 Safari/537.36"}
RED = "open-house-door-red-1"
RED_CORNERS = [{"x": 17, "y": 7}, {"x": 84, "y": 7}, {"x": 84, "y": 86}, {"x": 17, "y": 86}]
RED_BELL = {"x": 93.5, "y": 46, "d": 6}
LOG = "/tmp/t24_created"


def _passcode():
    return re.search(r"passcode:\s*`?([^`\s]+)`?", open("/app/memory/test_credentials.md").read(), re.I).group(1)


@pytest.fixture(scope="module")
def studio():
    r = requests.post(f"{API}/studio/login", json={"passcode": _passcode()}, headers=UA, timeout=30)
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers.update({**UA, "X-Studio-Token": r.json()["token"]})
    return s


def _log(x):
    with open(LOG, "a") as f:
        f.write(x + "\n")


# ---- backgrounds ----
class TestBackgrounds:
    @pytest.mark.parametrize("path", ["/art/bg-pearl-1", "/art/bg-pearl-2/thumb", "/bg/bg-pearl-3/wide/1280.jpg"])
    def test_pearl_404(self, path):
        r = requests.get(API + path, headers=UA, timeout=30)
        assert r.status_code == 404, (path, r.status_code)

    def test_background_gold(self):
        r = requests.get(f"{API}/background", headers=UA, timeout=30)
        assert r.status_code == 200
        assert r.json() and r.json().get("id") == "bg-gold-1", r.text[:300]


# ---- red door / layers ----
class TestRedDoor:
    def test_public_opening_red(self):
        r = requests.get(f"{API}/openings", params={"occasion": "house_party"}, headers=UA, timeout=30)
        assert r.status_code == 200
        d = r.json()
        items = d if isinstance(d, list) else [d]
        ids = [i.get("id") for i in items if i]
        assert RED in ids, ids
        red = next(i for i in items if i and i["id"] == RED)
        assert red.get("leaf_url") and red.get("front_url"), red

    @pytest.mark.parametrize("layer", ["leaf", "front"])
    def test_layer_png(self, layer):
        r = requests.get(f"{API}/door-layer/{RED}/{layer}.png", headers=UA, timeout=60)
        assert r.status_code == 200 and r.headers["content-type"] == "image/png"
        im = Image.open(io.BytesIO(r.content))
        assert im.mode == "RGBA"

    def test_bad_layer_422(self):
        assert requests.get(f"{API}/door-layer/{RED}/back.png", headers=UA, timeout=30).status_code in (404, 422)

    def test_red_door_state(self, studio):
        r = studio.get(f"{API}/studio/templates", timeout=60)
        assert r.status_code == 200
        red = next(t for t in r.json() if t["id"] == RED)
        assert red["approved"] is True
        assert red["corners"] == RED_CORNERS, red["corners"]
        assert red["bell"] == RED_BELL and red.get("hinge", "left") == "left"


# ---- upload door ----
def _img(w, h):
    im = Image.new("RGB", (w, h), (230, 220, 200))
    d = ImageDraw.Draw(im)
    d.rectangle([int(w * .17), int(h * .07), int(w * .84), int(h * .86)], fill=(170, 30, 40))
    d.ellipse([int(w * .9), int(h * .44), int(w * .97), int(h * .48)], fill=(200, 180, 60))
    d.rectangle([0, int(h * .86), w, h], fill=(120, 100, 80))
    b = io.BytesIO()
    im.save(b, "JPEG")
    return b.getvalue()


class TestUpload:
    def test_requires_studio(self):
        r = requests.post(f"{API}/studio/openings", files={"file": ("d.jpg", _img(900, 1600), "image/jpeg")}, headers=UA, timeout=60)
        assert r.status_code in (401, 403)

    def test_non_916_rejected(self, studio):
        r = studio.post(f"{API}/studio/openings", files={"file": ("d.jpg", _img(1200, 800), "image/jpeg")}, timeout=60)
        assert r.status_code == 400
        assert "9:16" in r.json()["detail"]

    def test_not_image_rejected(self, studio):
        r = studio.post(f"{API}/studio/openings", files={"file": ("d.txt", b"hello", "text/plain")}, timeout=60)
        assert r.status_code == 400 and "image" in r.json()["detail"].lower()

    def test_upload_patch_flow(self, studio):
        r = studio.post(f"{API}/studio/openings", files={"file": ("TEST_door.jpg", _img(900, 1600), "image/jpeg")}, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        _log(d["id"])
        assert d["id"].startswith("open-house-upload-") and d["approved"] is False
        assert d["corners"] == RED_CORNERS and d["hinge"] == "left"
        v0 = d.get("layers_version")
        assert v0
        assert requests.get(f"{API}/door-layer/{d['id']}/leaf.png", headers=UA, timeout=60).status_code == 200
        # patch corners + hinge -> layers re-cut
        nc = [{"x": 20, "y": 8}, {"x": 82, "y": 8}, {"x": 82, "y": 85}, {"x": 20, "y": 85}]
        p = studio.patch(f"{API}/studio/templates/{d['id']}", json={"corners": nc, "hinge": "right", "bell": {"x": 92, "y": 45, "d": 7}}, timeout=120)
        assert p.status_code == 200, p.text
        pd = p.json()
        assert pd["corners"] == nc and pd["hinge"] == "right" and pd["bell"]["d"] == 7
        assert pd["layers_version"] != v0
        g = studio.get(f"{API}/studio/templates", timeout=60).json()
        saved = next(t for t in g if t["id"] == d["id"])
        assert saved["corners"] == nc and saved["hinge"] == "right"
        # red door still approved (uploaded one never approved)
        red = next(t for t in g if t["id"] == RED)
        assert red["approved"] is True


# ---- RSVP owner bypass ----
def _invite():
    tid = requests.get(f"{API}/templates", params={"occasion": "house_party"}, headers=UA, timeout=30).json()[0]["id"]
    r = requests.post(f"{API}/invites", json={"template_id": tid, "variant": 0, "fields": {
        "title": "TEST_Owner", "when": "2027-03-01T20:00", "where": "TEST_addr 1", "bring": []}}, headers=UA, timeout=30)
    assert r.status_code == 200, r.text
    _log("invite:" + r.json()["id"])
    return r.json()["id"]


class TestOwnerBypass:
    """Uses PILLtst (no owner -> no host email). 5 plain replies, 6th 429, then owner-mode replies still accepted."""
    def test_limit_then_owner_bypass(self, studio):
        iid = "PILLtst"
        url = f"{API}/invites/{iid}/rsvp"
        codes = [requests.post(url, json={"name": f"TEST_n{i}", "answer": "in"}, headers=UA, timeout=30).status_code for i in range(6)]
        assert codes == [200] * 5 + [429], codes
        bogus = requests.post(url, json={"name": "TEST_bogus", "answer": "in"}, headers={**UA, "X-Studio-Token": "bogus"}, timeout=30)
        assert bogus.status_code == 429
        owner = [studio.post(url, json={"name": f"TEST_owner{i}", "answer": "in"}, timeout=30).status_code for i in range(2)]
        assert owner == [200, 200], owner
        assert requests.post(url, json={"name": "TEST_after", "answer": "in"}, headers=UA, timeout=30).status_code == 429
