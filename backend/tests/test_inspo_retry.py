# Inspiration session: failed-look retry, rounds unchanged, ready looks load (no generation is started by these tests)
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
SID = "16e0911626a94245ad1adc28d11d2ac8"
TOKEN = "bP1nf_bYh0sRsGG9tvIOj_dPWpUcTdAU"
H = {"X-Inspo-Token": TOKEN}


@pytest.fixture(scope="module")
def session():
    r = requests.get(f"{BASE_URL}/api/inspo/{SID}", headers=H, timeout=60)
    assert r.status_code == 200
    return r.json()


# session state after the one retry
def test_rounds_unchanged(session):
    assert session["rounds_used"] == 2
    assert session["generating"] is False


def test_no_failed_looks_left(session):
    assert [l for l in session["looks"] if l["status"] == "failed"] == []
    assert len([l for l in session["looks"] if l["status"] == "ready"]) == 4


def test_names_are_full_words(session):
    for l in session["looks"]:
        assert l["name"] and len(l["name"]) <= 32
        assert all(w.isalpha() or "-" in w for w in l["name"].split())


# retry endpoint
def test_retry_nothing_failed_400():
    r = requests.post(f"{BASE_URL}/api/inspo/{SID}/retry", headers=H, timeout=60)
    assert r.status_code == 400
    assert r.json()["detail"] == "Nothing to try again."


def test_retry_wrong_token_404():
    r = requests.post(f"{BASE_URL}/api/inspo/{SID}/retry", headers={"X-Inspo-Token": "nope"}, timeout=60)
    assert r.status_code == 404


# ready looks are public through /looks and their art loads
def test_ready_looks_and_art(session):
    for l in session["looks"]:
        r = requests.get(f"{BASE_URL}/api/looks/{l['id']}", timeout=60)
        assert r.status_code == 200
        url = r.json()["image_url"]
        img = requests.get(f"{BASE_URL}{url}", timeout=60)
        assert img.status_code == 200 and img.headers["content-type"].startswith("image/") and len(img.content) > 10000
