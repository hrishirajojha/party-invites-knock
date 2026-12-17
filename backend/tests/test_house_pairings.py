# House-party six font pairings: style API + hosted font files
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
NAMES = {"Gothic", "Pixel", "Tall poster", "Retro script", "Chunky", "Street"}
EXPECT = {
    "Gothic": ("Old London", "Marcellus", False), "Pixel": ("Pixel", "DM Mono", False),
    "Tall poster": ("Bebas Neue", "Instrument Serif", True), "Retro script": ("Yesteryear", "Josefin Sans", False),
    "Chunky": ("Titan One", "DM Sans", True), "Street": ("Sedgwick Ave Display", "Archivo Narrow", False),
}
LOOKS = ["hp-red-line-art", "hp-megaphone-collage", "cx-883719d0e793415bacaa803813fc532d"]


@pytest.mark.parametrize("look", LOOKS)
def test_style_has_six_pairings(look):
    r = requests.get(f"{BASE_URL}/api/looks/{look}/style", timeout=60)
    assert r.status_code == 200, r.text[:200]
    ps = r.json()["pairings"]
    print(look, [p["name"] for p in ps])
    assert len(ps) == 6
    assert {p["name"] for p in ps} == NAMES
    for p in ps:
        assert (p["display"], p["accent"], p["caps"]) == EXPECT[p["name"]]
    assert "minecraft" not in r.text.lower()


@pytest.mark.parametrize("path", ["/fonts/old-london.otf", "/fonts/pixel.ttf"])
def test_font_files_served(path):
    r = requests.get(f"{BASE_URL}{path}", timeout=60)
    assert r.status_code == 200
    assert len(r.content) > 10000
    assert r.content[:4] in (b"OTTO", b"\x00\x01\x00\x00", b"true")
