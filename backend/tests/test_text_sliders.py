# Text position sliders: /looks/{id}/spot, invite creation with x/y, guest payload, tall image (text + QR corner), OG image
import io
import os

import numpy as np
import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
CX = "cx-792cb541a434445aaa3ddcca3ecac8e5"
MEGA = "hp-megaphone-collage"
MINT = "hp-mint-champagne"
T = 90
CREATED = []


@pytest.fixture(scope="module", autouse=True)
def cleanup_created():
    """Delete only the invites this module created, by id."""
    yield
    if CREATED:
        from dotenv import dotenv_values
        from pymongo import MongoClient
        c = dotenv_values(os.path.join(os.path.dirname(__file__), "..", ".env"))
        MongoClient(c["MONGO_URL"])[c["DB_NAME"]].invites.delete_many({"id": {"$in": CREATED}})


def spot(look, x, y):
    r = requests.post(f"{BASE_URL}/api/looks/{look}/spot", json={"x": x, "y": y}, timeout=T)
    assert r.status_code == 200, r.text
    return r.json()


def meta(look):
    r = requests.get(f"{BASE_URL}/api/looks/{look}/style", timeout=T)
    assert r.status_code == 200
    return r.json()


def inside(box, b, eps=0.05):
    return (box["x"] >= b["x"] - eps and box["y"] >= b["y"] - eps and box["x"] + box["w"] <= b["x"] + b["w"] + eps
            and box["y"] + box["h"] <= b["y"] + b["h"] + eps)


# ---- spot reading ----
class TestSpot:
    def test_cx_frame(self):
        m = meta(CX)
        s = m["slider"]
        assert s["bounds"] == {"x": 3, "y": 3, "w": 94, "h": 90}
        assert 0 <= s["start"]["x"] <= 100 and 0 <= s["start"]["y"] <= 100

    @pytest.mark.parametrize("x,y", [(0, 0), (100, 100), (0, 100), (100, 0), (50, 50)])
    def test_box_inside_bounds_and_above_footer(self, x, y):
        for look in (CX, MEGA, MINT):
            b = meta(look)["slider"]["bounds"]
            s = spot(look, x, y)
            if s.get("saved"):
                continue
            assert inside(s["box"], b), (look, x, y, s["box"], b)
            assert s["box"]["y"] + s["box"]["h"] <= 93.01

    def test_mint_object_bounds(self):
        assert meta(MINT)["slider"]["bounds"] == {"x": 16, "y": 30, "w": 68, "h": 42}

    def test_align_thirds(self):
        assert spot(MEGA, 10, 80)["align"] == "left"
        assert spot(MEGA, 50, 80)["align"] == "center"
        assert spot(MEGA, 90, 80)["align"] == "right"
        assert spot(MEGA, 90, 10)["valign"] == "top"
        assert spot(MEGA, 90, 90)["valign"] == "bottom"

    def test_cx_busy_top_bottom_calm_middle(self):
        top, mid, bot = spot(CX, 50, 0), spot(CX, 50, 50), spot(CX, 50, 100)
        assert top["panel_needed"] and bot["panel_needed"]
        assert not mid["panel_needed"]
        assert all(c["contrast"] >= 7 for c in mid["colours"]), mid["colours"]
        assert 1 <= len(mid["colours"]) <= 3

    def test_preset_start_is_saved(self):
        st = meta(MEGA)["slider"]["start"]
        s = spot(MEGA, st["x"], st["y"])
        assert s.get("saved") is True and s["areas"] == [{"x": 10.0, "y": 38.0, "w": 80.0, "h": 24.0}]

    def test_preset_panel_travels(self):
        s = spot(MEGA, 100, 100)
        assert s["panel"] == "#F3EAD7" and s["panel_needed"]

    def test_invalid(self):
        r = requests.post(f"{BASE_URL}/api/looks/{MEGA}/spot", json={"x": 120, "y": 0}, timeout=T)
        assert r.status_code == 422
        r = requests.post(f"{BASE_URL}/api/looks/nope/spot", json={"x": 1, "y": 0}, timeout=T)
        assert r.status_code == 404


# ---- invites + images ----
def create(look, x, y, title):
    s = spot(look, x, y)
    panel = bool(s.get("panel")) and (s["panel_needed"] or not s["colours"])
    offered = s["panel_colours"] if panel else s["colours"]
    if s.get("saved"):
        offered = s["colours"]
    body = {"template_id": look, "style": {"pairing": 1, "colour": offered[0]["hex"], "panel": panel, "x": x, "y": y},
            "fields": {"title": title, "line": "", "when": "2027-02-14T21:00", "where": "TEST_ flat 4", "dress_code": "", "bring": []}}
    r = requests.post(f"{BASE_URL}/api/invites", json=body, timeout=T)
    assert r.status_code == 200, r.text
    CREATED.append(r.json()["id"])
    return r.json()["id"], s


def changed_bbox(img, art, region):
    """Bounding box (in %) of pixels that differ from the bare artwork inside region (x0,y0,x1,y1 in px)."""
    a = np.asarray(img).astype(int)
    b = np.asarray(art).astype(int)
    d = np.abs(a - b).sum(axis=2) > 90
    x0, y0, x1, y1 = region
    mask = np.zeros_like(d)
    mask[y0:y1, x0:x1] = d[y0:y1, x0:x1]
    ys, xs = np.nonzero(mask)
    H, W = d.shape
    return (xs.min() / W * 100, ys.min() / H * 100, xs.max() / W * 100, ys.max() / H * 100) if len(xs) else None


def qr_box(img):
    import cv2
    ok, pts = cv2.QRCodeDetector().detect(cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR))
    data, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR))
    return (pts[0] if ok else None), data


class TestInviteRender:
    @pytest.mark.parametrize("x,y,align", [(100, 100, "right"), (0, 0, "left")])
    def test_megaphone_moved(self, x, y, align):
        iid, s = create(MEGA, x, y, f"TEST_slider {x}-{y}")
        g = requests.get(f"{BASE_URL}/api/invites/{iid}", timeout=T).json()
        tpl = g["template"]
        assert tpl["text_areas"] == [s["box"]], (tpl["text_areas"], s["box"])
        assert tpl["align"] == align and tpl["plate"] == "#F3EAD7"
        # tall image: text drawn inside the box region, QR in a bottom corner not overlapping
        art = Image.open(io.BytesIO(requests.get(BASE_URL + tpl["image_url"], timeout=T).content)).convert("RGB").resize((1080, 1920))
        r = requests.get(f"{BASE_URL}/api/invites/{iid}/image.jpg?qr=1", timeout=T)
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
        pts, data = qr_box(img)
        assert pts is not None, "QR not found"
        assert data.endswith(f"/api/s/{iid}"), data
        qx0, qy0 = pts[:, 0].min() / 1080 * 100, pts[:, 1].min() / 1920 * 100
        qx1, qy1 = pts[:, 0].max() / 1080 * 100, pts[:, 1].max() / 1920 * 100
        assert qy1 > 70, "QR not at bottom"
        b = s["box"]
        ov_x = min(qx1, b["x"] + b["w"]) - max(qx0, b["x"])
        ov_y = min(qy1, b["y"] + b["h"]) - max(qy0, b["y"])
        print("QR", (qx0, qy0, qx1, qy1), "box", b)
        assert not (ov_x > 0 and ov_y > 0), "QR overlaps the text box"
        # no-QR image: changed pixels above the footer sit around the text box
        img0 = Image.open(io.BytesIO(requests.get(f"{BASE_URL}/api/invites/{iid}/image.jpg?qr=0", timeout=T).content)).convert("RGB")
        bb = changed_bbox(img0, art, (0, 0, 1080, int(1920 * 0.93)))
        print("changed", bb, "box", b)
        assert bb and bb[0] >= b["x"] - 4 and bb[2] <= b["x"] + b["w"] + 4 and bb[1] >= b["y"] - 4 and bb[3] <= b["y"] + b["h"] + 4
        # OG image: artwork panel 354x630 left; text drawn in same relative spot
        og = requests.get(f"{BASE_URL}/api/s/{iid}/preview.jpg", timeout=T)
        assert og.status_code == 200 and og.headers["content-type"] == "image/jpeg"
        ogi = Image.open(io.BytesIO(og.content)).convert("RGB").crop((0, 0, 354, 630))
        # the OG artwork panel must equal the downloaded (no-QR) image scaled down: same text spot
        ref = np.asarray(img0.resize((354, 630))).astype(int)
        diff = np.abs(np.asarray(ogi).astype(int) - ref).mean()
        print("og vs tall mean diff", diff)
        assert diff < 12

    def test_megaphone_untouched_keeps_saved(self):
        st = meta(MEGA)["slider"]["start"]
        iid, s = create(MEGA, st["x"], st["y"], "TEST_slider start")
        g = requests.get(f"{BASE_URL}/api/invites/{iid}", timeout=T).json()
        assert g["template"]["text_areas"] == [{"x": 10.0, "y": 38.0, "w": 80.0, "h": 24.0}]
        assert g["template"]["plate"] == "#F3EAD7"

    def test_mint_corner_inside_frame(self):
        iid, s = create(MINT, 100, 100, "TEST_slider mint")
        g = requests.get(f"{BASE_URL}/api/invites/{iid}", timeout=T).json()
        a = g["template"]["text_areas"][0]
        assert inside(a, {"x": 16, "y": 30, "w": 68, "h": 42})
        for blk in g["layout"]:
            print(blk.get("box") if isinstance(blk, dict) else blk)
