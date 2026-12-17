# Text in the blank spaces the artwork made (title band + details panel): layout, guest payload, download render.
import io
import os

import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
SID, TOK = open("/tmp/insp2/sess").read().split()[:2]
ST = open("/tmp/insp2/st").read().strip()
LOOKS = ["cx-3c6b87071461408990cef06e0d0393d7", "cx-3ecf0680c1574165856ae4668ee2a5bd"]
NAMES = ["Riya's 25th", "Meera and Kabir Housewarming Night Party"]
INVITE = os.environ.get("SPACES_INVITE_ID", "RuomiKF")  # created through the maker UI for this run


def _style(look):
    r = requests.get(f"{BASE_URL}/api/looks/{look}/style", timeout=60)
    assert r.status_code == 200
    return r.json()


def _layout(look, title, x=None, y=None):
    m = _style(look)
    st = m["slider"]["start"]
    body = {"template_id": look, "style": {"pairing": 0, "colour": m["positions"][0]["colours"][0]["hex"], "panel": False,
                                           "x": st["x"] if x is None else x, "y": st["y"] if y is None else y},
            "title": title, "line": "bring your loudest laugh", "when": "SAT 26 DEC · 10 PM", "where": "Address unlocks when you RSVP"}
    r = requests.post(f"{BASE_URL}/api/layout", json=body, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la, lb = sorted([_lum(a), _lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


# Session exposes looks with spaces
def test_session_looks_have_spaces():
    r = requests.get(f"{BASE_URL}/api/inspo/{SID}", headers={"X-Inspo-Token": TOK, "X-Studio-Token": ST}, timeout=60)
    assert r.status_code == 200
    looks = {l["id"]: l for l in r.json()["looks"]}
    for lid in LOOKS:
        assert looks[lid]["spaces"] is True and looks[lid]["title_band"] is True
        assert len(looks[lid]["text_areas"]) == 2


# Style meta opens on the designed spaces with each space's own colours
@pytest.mark.parametrize("look", LOOKS)
def test_style_meta_saved_spaces(look):
    m = _style(look)
    assert m["default_position"] == "saved"
    saved = next(p for p in m["positions"] if p["key"] == "saved")
    assert saved["spaces"]["title_band"] is True


# Layout: name only in band, details in second space, every line inside its space and centred
@pytest.mark.parametrize("look", LOOKS)
@pytest.mark.parametrize("name", NAMES)
def test_layout_in_spaces(look, name):
    L = _layout(look, name)
    assert len(L) == 2
    band, det = L
    assert all(l["kind"] == "title" for l in band["lines"])
    assert " ".join(l["text"] for l in band["lines"]) == name
    assert 1 <= len(band["lines"]) <= 2
    assert all(l["kind"] != "title" for l in det["lines"]) and len(det["lines"]) >= 3
    for a in L:
        x, y, w, h = a["box"]
        assert a["total"] <= h - 2 * a["pad_x"] + 1e-3, "text taller than space"
        for l in a["lines"]:
            assert l["w"] <= a["iw"] + 1e-3, f"{l['text']} wider than space"
        assert a["top"] >= y - 1e-4 and a["top"] + a["total"] <= y + h + 1e-4


# Contrast: band text vs band colour, details text vs details area colour on the artwork
@pytest.mark.parametrize("look", LOOKS)
def test_space_text_contrast(look):
    art = Image.open(io.BytesIO(requests.get(f"{BASE_URL}/api/art/{look}", timeout=60).content)).convert("RGB")
    W, H = art.size
    L = _layout(look, NAMES[0])
    for a in L:
        x, y, w, h = a["box"]
        crop = art.crop((int((x + w * 0.3) * W), int((y * W) + h * W * 0.3), int((x + w * 0.7) * W), int((y + h * 0.7) * W)))
        avg = tuple(int(v) for v in crop.resize((1, 1), Image.BOX).getpixel((0, 0)))
        c = _contrast(_hex(a["lines"][0]["color"]), avg)
        assert c >= 3.0, f"contrast {c:.2f} for {a['lines'][0]['color']} on {avg}"


# Moving a slider leaves the spaces: one block (old behaviour)
def test_moved_slider_single_block():
    L = _layout(LOOKS[0], NAMES[0], x=50, y=90)
    assert len(L) == 1
    kinds = [l["kind"] for l in L[0]["lines"]]
    assert kinds[0] == "title" and "meta" in kinds


# Preset look still lays out as before (regression)
def test_preset_layout_regression():
    L = _layout("hp-red-line-art", NAMES[0])
    assert len(L) >= 1 and any(l["kind"] == "title" for l in L[0]["lines"])


# Guest payload of the invite made from the maker keeps band + panel
def test_guest_invite_layout():
    r = requests.get(f"{BASE_URL}/api/invites/{INVITE}", timeout=60)
    if r.status_code == 404:
        pytest.skip("test invite removed")
    assert r.status_code == 200
    d = r.json()
    assert d["template"]["spaces"] is True and d["template"]["title_band"] is True
    band, det = d["layout"]
    assert [l["kind"] for l in band["lines"]] == ["title"] * len(band["lines"])
    assert det["tilt"] == -5.0
    assert d["template"]["variants"][0]["color"].upper() == "#F4EFE4"


# Download image renders (tilted panel on an RGBA layer)
@pytest.mark.parametrize("qr", [0, 1])
def test_download_image(qr):
    r = requests.get(f"{BASE_URL}/api/invites/{INVITE}/image.jpg?qr={qr}", timeout=120)
    if r.status_code == 404:
        pytest.skip("test invite removed")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    img = Image.open(io.BytesIO(r.content))
    assert img.size == (1080, 1920)
