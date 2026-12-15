# Text style step, style validation, tall-image QR, song title (iteration 6)
import io
import json
import os

import pytest
import requests
import zxingcpp
from PIL import Image
from dotenv import load_dotenv
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
LANTERN = ["cx-5a4f1e863aac4118afcc8f47d0356926", "cx-c0ee83866d3f44318e701d2f0aa0fc6e"]
PRESETS = ["hp-carpet-velvet", "hp-megaphone-collage"]
SESSION = json.load(open("/tmp/an3.json"))
SPOTIFY = "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"
APPLE = "https://music.apple.com/us/album/1989/1440935467?i=1440935808"
CREATED = []
SHOTS = "/app/test_reports/shots"
os.makedirs(SHOTS, exist_ok=True)


def fields(title="TEST_Lantern Night"):
    return {"title": title, "line": "TEST line", "when": "2027-02-14T21:00", "where": "TEST 1 street", "bring": ["ice"]}


def style_of(look):
    r = requests.get(f"{BASE_URL}/api/looks/{look}/style", timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def make(look, style, song=None, title="TEST_Lantern Night"):
    body = {"template_id": look, "style": style, "fields": fields(title), "song_url": song}
    if look.startswith("cx-"):
        body["inspo_token"] = SESSION["token"]
    r = requests.post(f"{BASE_URL}/api/invites", json=body, timeout=60)
    if r.status_code == 200:
        CREATED.append(r.json()["id"])
    return r


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    load_dotenv("/app/backend/.env")
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    before = db.inspo_sessions.find_one({"id": SESSION["session_id"]}, {"_id": 0, "invite_id": 1})
    yield
    for i in CREATED:
        db.rsvps.delete_many({"invite_id": i})
        db.invites.delete_one({"id": i})
    if before is not None:  # creating test invites rewrites the session's invite_id; put it back
        db.inspo_sessions.update_one({"id": SESSION["session_id"]}, {"$set": {"invite_id": before.get("invite_id")}})


# ---- style meta ----
@pytest.mark.parametrize("look", LANTERN + PRESETS)
def test_style_meta_shape(look):
    m = style_of(look)
    assert len(m["palette"]) >= 3
    assert len(m["pairings"]) == 6
    assert m["positions"], "no positions"
    assert m["default_position"] in [p["key"] for p in m["positions"]]
    for p in m["positions"]:
        assert p["colours"], f"{p['key']} has no colours"
        cs = [c["contrast"] for c in p["colours"]]
        assert all(c >= 4.5 for c in cs), cs
        assert cs == sorted(cs, reverse=True)


@pytest.mark.parametrize("look", LANTERN)
def test_lantern_busy_bands_hidden(look):
    keys = [p["key"] for p in style_of(look)["positions"]]
    assert "top" not in keys and "bottom" not in keys, keys


def test_preset_default_saved():
    m = style_of("hp-carpet-velvet")
    assert m["default_position"] == "saved"
    assert next(p for p in m["positions"] if p["key"] == "saved")["label"] == "as designed"


@pytest.mark.parametrize("look", LANTERN + PRESETS)
def test_three_colour_choices(look):
    """Spec: 3 text colour choices per position"""
    m = style_of(look)
    short = {p["key"]: len(p["colours"]) for p in m["positions"] if len(p["colours"]) < 3}
    assert not short, f"positions with fewer than 3 colours: {short}"


# ---- style validation on create ----
def test_unknown_colour_400():
    m = style_of("hp-carpet-velvet")
    r = make("hp-carpet-velvet", {"position": "saved", "pairing": 0, "colour": "#123456"})
    assert r.status_code == 400


def test_unknown_position_400():
    m = style_of("hp-carpet-velvet")
    r = make("hp-carpet-velvet", {"position": "top", "pairing": 0, "colour": m["positions"][0]["colours"][0]["hex"]})
    assert r.status_code == 400


def test_bad_pairing_422():
    m = style_of("hp-carpet-velvet")
    r = make("hp-carpet-velvet", {"position": "saved", "pairing": 9, "colour": m["positions"][0]["colours"][0]["hex"]})
    assert r.status_code in (400, 422)


# ---- create with style + guest payload + QR ----
@pytest.mark.parametrize("look", LANTERN + ["hp-megaphone-collage"])
def test_create_style_guest_and_qr(look):
    m = style_of(look)
    pos = next(p for p in m["positions"] if p["key"] == m["default_position"])
    choice = {"position": pos["key"], "pairing": 2, "colour": pos["colours"][-1]["hex"]}
    r = make(look, choice, song=SPOTIFY)
    assert r.status_code == 200, r.text
    iid = r.json()["id"]
    g = requests.get(f"{BASE_URL}/api/invites/{iid}", timeout=60).json()
    v = g["template"]["variants"][0]
    assert v["display"] == m["pairings"][2]["display"] and v["color"] == choice["colour"]
    assert g["template"]["text_areas"] == pos["areas"]
    assert g["song"]["title"] == "Never Gonna Give You Up"
    img = requests.get(f"{BASE_URL}/api/invites/{iid}/image.jpg", timeout=120)
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    open(f"{SHOTS}/tall_{look}.jpg", "wb").write(img.content)
    codes = zxingcpp.read_barcodes(Image.open(io.BytesIO(img.content)))
    assert [c.text for c in codes] == [f"{BASE_URL}/api/s/{iid}"]
    # QR box clear of text areas
    pos_box = codes[0].position
    xs = [pos_box.top_left.x, pos_box.bottom_right.x]
    ys = [pos_box.top_left.y, pos_box.bottom_right.y]
    for a in pos["areas"]:
        ax0, ax1 = a["x"] / 100 * 1080, (a["x"] + a["w"]) / 100 * 1080
        ay0, ay1 = a["y"] / 100 * 1920, (a["y"] + a["h"]) / 100 * 1920
        assert max(xs) < ax0 or min(xs) > ax1 or max(ys) < ay0 or min(ys) > ay1, "QR overlaps text area"
    s = requests.get(codes[0].text, timeout=60)
    assert s.status_code == 200 and f'location.replace("/i/{iid}")' in s.text
    noqr = requests.get(f"{BASE_URL}/api/invites/{iid}/image.jpg?qr=0", timeout=120)
    open(f"{SHOTS}/tall_{look}_noqr.jpg", "wb").write(noqr.content)
    assert zxingcpp.read_barcodes(Image.open(io.BytesIO(noqr.content))) == []


def test_apple_song_title():
    m = style_of("hp-megaphone-collage")
    r = make("hp-megaphone-collage", {"position": "saved", "pairing": 0, "colour": m["positions"][0]["colours"][0]["hex"]},
             song=APPLE, title="TEST_Apple")
    assert r.status_code == 200, r.text
    g = requests.get(f"{BASE_URL}/api/invites/{r.json()['id']}", timeout=60).json()
    assert g["song"]["provider"] == "apple" and g["song"]["title"]
    print("apple title:", g["song"]["title"])
    with open("/tmp/it6_apple_invite", "w") as f:
        f.write(r.json()["id"])


def test_create_without_style_still_works():
    r = make("hp-carpet-velvet", None, title="TEST_NoStyle")
    assert r.status_code == 200
    g = requests.get(f"{BASE_URL}/api/invites/{r.json()['id']}", timeout=60).json()
    assert g["template"]["variants"]
