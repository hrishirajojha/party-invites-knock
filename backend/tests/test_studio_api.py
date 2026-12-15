"""Studio (knock knock invite maker) API regression tests: auth, templates, art, patch/approve, regenerate."""
import io
import os
import time

import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
PASSCODE = "studio-1012027"
IDS = ["hp-megaphone-collage", "hp-retro-editorial", "hp-desi-pop", "hp-carpet-velvet", "hp-scrapbook-note",
       "hp-sticker-party", "hp-red-line-art", "hp-disco-burgundy", "hp-mint-champagne"]


@pytest.fixture(scope="module")
def token():
    r = requests.post(f"{BASE_URL}/api/studio/login", json={"passcode": PASSCODE}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code} {r.text}")
    return r.json()["token"]


@pytest.fixture(scope="module")
def h(token):
    return {"X-Studio-Token": token}


# --- auth ---
class TestAuth:
    def test_wrong_passcode_401(self):
        r = requests.post(f"{BASE_URL}/api/studio/login", json={"passcode": "nope"}, timeout=30)
        assert r.status_code == 401
        assert "tries left" in r.json()["detail"]

    def test_correct_passcode_token(self, token):
        assert isinstance(token, str) and len(token) > 20

    def test_empty_passcode_422(self):
        r = requests.post(f"{BASE_URL}/api/studio/login", json={"passcode": ""}, timeout=30)
        assert r.status_code == 422

    @pytest.mark.parametrize("method,path,body", [
        ("get", "/api/studio/templates", None),
        ("patch", "/api/studio/templates/hp-sticker-party", {"approved": True}),
        ("post", "/api/studio/templates/hp-sticker-party/regenerate", {"model": "fast"}),
        ("post", "/api/studio/generate-missing", {"model": "fast"}),
    ])
    @pytest.mark.parametrize("hdr", [{}, {"X-Studio-Token": "bad-token"}])
    def test_routes_protected(self, method, path, body, hdr):
        r = requests.request(method, f"{BASE_URL}{path}", json=body, headers=hdr, timeout=30)
        assert r.status_code == 401, r.text


# --- templates & art ---
class TestTemplates:
    def test_studio_templates(self, h):
        r = requests.get(f"{BASE_URL}/api/studio/templates", headers=h, timeout=30)
        assert r.status_code == 200
        data = r.json()
        hp = [t for t in data if t["occasion"] == "house_party"]
        assert len(hp) == 9
        assert sorted(t["id"] for t in hp) == sorted(IDS)
        for t in hp:
            assert t["image_url"] and t["image_url"].startswith(f"/api/art/{t['id']}")
            assert len(t["prompt"]) > 10
            assert len(t["text_areas"]) >= 1
            assert len(t["variants"]) == 3
            assert isinstance(t["approved"], bool)
            assert "_id" not in t and "image_path" not in t

    def test_public_templates_hides_prompt(self):
        r = requests.get(f"{BASE_URL}/api/templates", params={"occasion": "house_party"}, timeout=30)
        assert r.status_code == 200
        for t in r.json():
            assert t["approved"] is True
            assert "prompt" not in t and "image_path" not in t

    def test_public_templates_requires_occasion(self):
        r = requests.get(f"{BASE_URL}/api/templates", timeout=30)
        assert r.status_code == 422

    @pytest.mark.parametrize("tid", IDS)
    def test_art_jpeg(self, tid):
        r = requests.get(f"{BASE_URL}/api/art/{tid}", timeout=60)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("image/jpeg")
        img = Image.open(io.BytesIO(r.content))
        assert img.size == (1080, 1920)

    def test_art_unknown_404(self):
        r = requests.get(f"{BASE_URL}/api/art/does-not-exist", timeout=30)
        assert r.status_code == 404


# --- patch / approve ---
class TestPatch:
    TID = "hp-retro-editorial"

    def _get(self, h):
        r = requests.get(f"{BASE_URL}/api/studio/templates", headers=h, timeout=30)
        return next(t for t in r.json() if t["id"] == self.TID)

    def test_patch_prompt_areas_approve_and_restore(self, h):
        orig = self._get(h)
        url = f"{BASE_URL}/api/studio/templates/{self.TID}"
        try:
            new_areas = [{"x": 5, "y": 60, "w": 80, "h": 30}]
            r = requests.patch(url, json={"prompt": orig["prompt"] + " TEST_edit", "text_areas": new_areas,
                                          "approved": True}, headers=h, timeout=30)
            assert r.status_code == 200, r.text
            got = self._get(h)
            assert got["prompt"].endswith("TEST_edit")
            assert got["text_areas"] == new_areas
            assert got["approved"] is True
            pub = requests.get(f"{BASE_URL}/api/templates", params={"occasion": "house_party"}, timeout=30).json()
            assert self.TID in [t["id"] for t in pub]
            r = requests.patch(url, json={"approved": False}, headers=h, timeout=30)
            assert r.status_code == 200
            pub = requests.get(f"{BASE_URL}/api/templates", params={"occasion": "house_party"}, timeout=30).json()
            assert self.TID not in [t["id"] for t in pub]
        finally:
            r = requests.patch(url, json={"prompt": orig["prompt"], "text_areas": orig["text_areas"],
                                          "approved": False}, headers=h, timeout=30)
            assert r.status_code == 200
            back = self._get(h)
            assert back["prompt"] == orig["prompt"] and back["text_areas"] == orig["text_areas"]

    def test_patch_validation(self, h):
        url = f"{BASE_URL}/api/studio/templates/{self.TID}"
        assert requests.patch(url, json={}, headers=h, timeout=30).status_code == 400
        assert requests.patch(url, json={"prompt": "short"}, headers=h, timeout=30).status_code == 422
        bad = [{"x": 5, "y": 60, "w": 2, "h": 30}]
        assert requests.patch(url, json={"text_areas": bad}, headers=h, timeout=30).status_code == 422
        two = [{"x": 5, "y": 5, "w": 20, "h": 20}] * 2
        assert requests.patch(url, json={"text_areas": two}, headers=h, timeout=30).status_code == 400
        assert requests.patch(f"{BASE_URL}/api/studio/templates/nope", json={"approved": False},
                              headers=h, timeout=30).status_code == 404


# --- regenerate (one template, fast model) ---
class TestRegenerate:
    TID = "hp-sticker-party"

    def test_regenerate_fast(self, h):
        before = next(t for t in requests.get(f"{BASE_URL}/api/studio/templates", headers=h, timeout=30).json()
                      if t["id"] == self.TID)
        r = requests.post(f"{BASE_URL}/api/studio/templates/{self.TID}/regenerate", json={"model": "fast"},
                          headers=h, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "generating"
        r2 = requests.post(f"{BASE_URL}/api/studio/templates/{self.TID}/regenerate", json={"model": "fast"},
                           headers=h, timeout=60)
        assert r2.status_code == 409
        after = None
        for _ in range(45):
            time.sleep(4)
            after = next(t for t in requests.get(f"{BASE_URL}/api/studio/templates", headers=h, timeout=30).json()
                         if t["id"] == self.TID)
            if after["status"] != "generating":
                break
        assert after["status"] == "ready", after
        assert after["error"] is None, after["error"]
        assert after["image_version"] != before["image_version"]
        assert after["model"] == "gemini-3.1-flash-image-preview"
        img = requests.get(f"{BASE_URL}{after['image_url']}", timeout=60)
        assert img.status_code == 200
        assert Image.open(io.BytesIO(img.content)).size == (1080, 1920)
