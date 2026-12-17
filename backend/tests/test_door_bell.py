# Door opening bell point + sounds: guest API exposes bell, studio PATCH validates bell, sound files served
import os, re
import pytest
import requests

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
TID = "open-house-door-walnut-1"
ORIG = {"x": 86.7, "y": 51.5, "d": 5.6}


@pytest.fixture(scope="module")
def token():
    code = re.search(r"passcode:\s*`?([^`\s]+)`?", open("/app/memory/test_credentials.md").read(), re.I).group(1)
    r = requests.post(f"{BASE}/api/studio/login", json={"passcode": code}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"studio login failed {r.status_code}")
    return r.json()["token"]


def _tpl(token):
    r = requests.get(f"{BASE}/api/studio/templates", headers={"X-Studio-Token": token}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    items = data if isinstance(data, list) else data.get("templates", data.get("items", []))
    return next(t for t in items if t["id"] == TID)


def test_guest_invite_has_bell():
    r = requests.get(f"{BASE}/api/invites/b7FJvmI", timeout=30)
    assert r.status_code == 200
    bell = r.json()["opening"]["bell"]
    assert bell == ORIG


@pytest.mark.parametrize("bell", [{"x": 50, "y": 50, "d": 0}, {"x": 150, "y": 50, "d": 5}, {"x": 50, "y": -1, "d": 5}, {"x": 50, "y": 50, "d": 31}, {"x": 50, "y": 50}])
def test_patch_rejects_invalid_bell(token, bell):
    r = requests.patch(f"{BASE}/api/studio/templates/{TID}", json={"bell": bell}, headers={"X-Studio-Token": token}, timeout=30)
    assert r.status_code == 422, r.text


def test_patch_requires_token():
    r = requests.patch(f"{BASE}/api/studio/templates/{TID}", json={"bell": ORIG}, timeout=30)
    assert r.status_code in (401, 403)
    r = requests.patch(f"{BASE}/api/studio/templates/{TID}", json={"bell": ORIG}, headers={"X-Studio-Token": "bogus"}, timeout=30)
    assert r.status_code in (401, 403)


def test_patch_bell_roundtrip_and_restore(token):
    before = _tpl(token)
    try:
        r = requests.patch(f"{BASE}/api/studio/templates/{TID}", json={"bell": {"x": 50.25, "y": 40.5, "d": 7.3}}, headers={"X-Studio-Token": token}, timeout=30)
        assert r.status_code == 200, r.text
        after = _tpl(token)
        assert after["bell"] == {"x": 50.25, "y": 40.5, "d": 7.3}
        assert after["approved"] == before["approved"]
        assert after["text_areas"] == before["text_areas"]
        assert requests.get(f"{BASE}/api/invites/b7FJvmI", timeout=30).json()["opening"]["bell"] == {"x": 50.25, "y": 40.5, "d": 7.3}
    finally:
        r = requests.patch(f"{BASE}/api/studio/templates/{TID}", json={"bell": ORIG}, headers={"X-Studio-Token": token}, timeout=30)
        assert r.status_code == 200
    assert _tpl(token)["bell"] == ORIG


@pytest.mark.parametrize("name,size", [("doorbell", 14496), ("door-open", 10896)])
def test_sound_files(name, size):
    r = requests.get(f"{BASE}/sounds/{name}.mp3", timeout=30)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("audio/mpeg")
    assert len(r.content) == size
