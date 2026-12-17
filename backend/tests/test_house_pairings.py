# House-party six 3-font pairings (name / tagline / details): style API, layout track/pre/sizes, download, regression
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 Chrome/120"}
EXPECT = {
    "Gothic": ("Old London", "Cormorant Garamond", "Marcellus SC"),
    "Pixel": ("Pixel", "DM Mono", "DM Mono"),
    "Tall poster": ("Bebas Neue", "Instrument Serif", "DM Mono"),
    "Retro script": ("Yesteryear", "Playfair Display", "Josefin Sans"),
    "Chunky": ("Titan One", "Fraunces", "Josefin Sans"),
    "Street": ("Sedgwick Ave Display", "Covered By Your Grace", "Space Mono"),
}
BANNED = ("Archivo Narrow", "Oswald", "DM Sans")
LOOKS = ["cx-792cb541a434445aaa3ddcca3ecac8e5", "hp-megaphone-collage", "hp-red-line-art"]


def meta(look):
    r = requests.get(f"{BASE_URL}/api/looks/{look}/style", headers=UA, timeout=60)
    assert r.status_code == 200, r.text[:200]
    return r


def spot(look, m):
    s = m["slider"]["start"]
    return requests.post(f"{BASE_URL}/api/looks/{look}/spot", headers=UA, json={"x": s["x"], "y": s["y"]}, timeout=60).json()


@pytest.mark.parametrize("look", LOOKS)
def test_style_has_six_three_font_pairings(look):
    r = meta(look)
    ps = r.json()["pairings"]
    assert len(ps) == 6
    assert {p["name"] for p in ps} == set(EXPECT)
    for p in ps:
        assert (p["display"], p["accent"], p["detail"]) == EXPECT[p["name"]]
        assert p["caps"] is False
    assert "minecraft" not in r.text.lower()
    for b in BANNED:
        assert b not in r.text


def _layout(look, i, title="Priya Rooftop", line="COME HUNGRY, STAY LATE"):
    m = meta(look).json()
    sp = spot(look, m)
    s = m["slider"]["start"]
    col = sp["colours"][0]["hex"] if sp.get("colours") else "#15130F"
    body = {"template_id": look, "style": {"pairing": i, "colour": col, "panel": bool(sp.get("panel_needed")), "x": s["x"], "y": s["y"]},
            "title": title, "line": line, "when": "Sat 14 Feb · 9 PM", "where": "12 Lane"}
    r = requests.post(f"{BASE_URL}/api/layout", headers=UA, json=body, timeout=60)
    assert r.status_code == 200, r.text[:300]
    return m["pairings"][i], r.json()


def _lines(j):
    out = []
    for a in (j if isinstance(j, list) else j.get("areas", [])):
        out += a.get("lines", [])
    return out


@pytest.mark.parametrize("look", LOOKS)
@pytest.mark.parametrize("i", range(6))
def test_layout_track_pre_sizes(look, i):
    p, j = _layout(look, i)
    lines = _lines(j)
    assert lines, str(j)[:300]
    titles = [l for l in lines if l["kind"] == "title"]
    tag = [l for l in lines if l["kind"] == "line"]
    metas = [l for l in lines if l["kind"] == "meta"]
    assert titles and tag and metas
    assert all(l["family"] == p["display"] for l in titles)
    assert " ".join(l["text"] for l in titles) == "Priya Rooftop"  # not forced to capitals
    assert all(l["family"] == p["accent"] and l["italic"] for l in tag)
    assert tag[0]["text"].startswith("Come hungry"), tag[0]["text"]
    assert all(l["family"] == p["detail"] for l in metas)
    assert all(l["text"] == l["text"].upper() for l in metas)
    assert all(l["track"] > 0 for l in metas)
    assert max(l["size"] for l in metas) < min(l["size"] for l in tag)
    ratio = tag[0]["size"] / titles[0]["size"]
    print(p["name"], look[:8], "tag/title", round(ratio, 2), "meta/tag", round(metas[0]["size"] / tag[0]["size"], 2), "pre", metas[0]["pre"])
    assert 0.3 <= ratio <= 0.7
    # pre only when the first meta follows the tagline in the same area
    for a in j:
        ks = [l["kind"] for l in a["lines"]]
        if "meta" in ks:
            first = ks.index("meta")
            if first > 0:
                assert a["lines"][first]["pre"] > 0, a["lines"][first]
            assert all(l["pre"] == 0 for l in a["lines"][first + 1:])


@pytest.mark.parametrize("i", range(6))
def test_layout_40_char_name(i):
    look = LOOKS[0]
    p, j = _layout(look, i, title="The Very Long Rooftop Party Name For Us!"[:40])
    for a in j:
        assert a["box"][0] >= 0 and a["box"][0] + a["box"][2] <= 1.0001, a["box"]
        for ln in a["lines"]:
            assert ln["w"] <= a["iw"] + 1e-3, (ln["text"], ln["w"], a["iw"])


def test_hindi_title_layout():
    p, j = _layout(LOOKS[0], 0, title="प्रिया की छत पार्टी")
    t = [l for l in _lines(j) if l["kind"] == "title"]
    assert t and "प्रिया" in "".join(l["text"] for l in t)


def test_regression_presets_default_layout():
    # only house_party exists in DB; presets with no style (default variant) still lay out
    r = requests.get(f"{BASE_URL}/api/templates", params={"occasion": "house_party"}, headers=UA, timeout=60)
    assert r.status_code == 200
    ts = r.json()
    assert len(ts) >= 1
    for t in ts:
        body = {"template_id": t["id"], "title": "TEST Bday", "line": "Cake at 6", "when": "Sat 14 Feb", "where": "Home"}
        rr = requests.post(f"{BASE_URL}/api/layout", headers=UA, json=body, timeout=60)
        assert rr.status_code == 200, (t["id"], rr.text[:200])
        assert _lines(rr.json())


@pytest.mark.parametrize("path", ["/fonts/old-london.otf", "/fonts/pixel.ttf"])
def test_font_files_served(path):
    r = requests.get(f"{BASE_URL}{path}", timeout=60)
    assert r.status_code == 200
    assert len(r.content) > 10000
