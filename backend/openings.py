"""Door openings from an uploaded photo: the photo stays as the wall, the door leaf and the doormat-and-shoes layer are cut from it."""
import hashlib
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# starting positions for an uploaded door, as % of the image (top-left, top-right, bottom-right, bottom-left)
DEFAULT_CORNERS = [{"x": 17, "y": 7}, {"x": 84, "y": 7}, {"x": 84, "y": 86}, {"x": 17, "y": 86}]
DEFAULT_BELL = {"x": 93.5, "y": 46, "d": 6}
SHOE_BAND = 0.09  # how far above the door's bottom edge shoes may reach, as a share of the door's height


def bbox(corners: list[dict]) -> dict:
    xs, ys = [c["x"] for c in corners], [c["y"] for c in corners]
    return {"x": round(min(xs), 2), "y": round(min(ys), 2), "w": round(max(xs) - min(xs), 2), "h": round(max(ys) - min(ys), 2)}


def bell_box(bell: dict) -> dict:
    return {"x": round(bell["x"] - bell["d"] / 2, 2), "y": round(bell["y"] - bell["d"] / 2, 2), "w": max(bell["d"], 4.0), "h": 4.0}


def to_jpeg(data: bytes) -> bytes:
    """Same picture, no restyling: only re-saved as a high quality JPEG so it loads quickly."""
    img = Image.open(io.BytesIO(data)).convert("RGB")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92, optimize=True, progressive=True)
    return out.getvalue()


def _door_pixels(px: np.ndarray, door_rgb: np.ndarray) -> np.ndarray:
    """Pixels that look like the door paint: close in colour to its median, darker than any light."""
    d = np.abs(px.astype(int) - door_rgb.astype(int)).sum(-1)
    return (d < 120) & (px.max(-1) < 225)


def build_layers(jpeg: bytes, corners: list[dict]) -> dict:
    """Leaf: the door cut out with any shoes painted over in the door's colour. Front: the doormat and shoes, still."""
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    W, H = img.size
    px = np.asarray(img)
    pts = [(c["x"] / 100 * W, c["y"] / 100 * H) for c in corners]
    quad = Image.new("L", (W, H), 0)
    ImageDraw.Draw(quad).polygon(pts, fill=255)
    inside = np.asarray(quad) > 0
    b = bbox(corners)
    x0, y0 = int(b["x"] / 100 * W), int(b["y"] / 100 * H)
    x1, y1 = int(round((b["x"] + b["w"]) / 100 * W)), int(round((b["y"] + b["h"]) / 100 * H))
    top = int(y0 + (y1 - y0) * 0.1)
    door_rgb = np.median(px[top:int(y0 + (y1 - y0) * 0.7), x0:x1][inside[top:int(y0 + (y1 - y0) * 0.7), x0:x1]], axis=0)

    # shoes: anything not door paint in a band just above the door's bottom edge, inside the door
    band_top = int(y1 - (y1 - y0) * SHOE_BAND)
    shoe = np.zeros((H, W), bool)
    region = inside[band_top:y1]
    b_px = px[band_top:y1].astype(int)
    pink_light = (b_px[..., 2] > b_px[..., 1] + 15) & (b_px[..., 0] > 150)  # the frame's pink light on the door, not a shoe
    shoe[band_top:y1] = region & ~_door_pixels(px[band_top:y1], door_rgb) & ~pink_light
    # along the door's sides the frame's own light strip shows: there a pixel is a shoe only if the shoe carries on inward
    side = max(4, int((x1 - x0) * 0.025))
    shoe[band_top:y1, x0:x0 + side] &= shoe[band_top:y1, x0 + side:x0 + side + 1]
    shoe[band_top:y1, x1 - side:x1] &= shoe[band_top:y1, x1 - side - 1:x1 - side]
    # close small gaps inside straps and laces, then a little margin so no door paint shows at the shoe edges
    shoe_img = (Image.fromarray((shoe * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
                .filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(3)))
    shoe = np.asarray(shoe_img) > 0

    # below the bottom edge line (left to right corner) everything is the floor side: always in front
    xs = np.arange(W)
    (bxl, byl), (bxr, byr) = pts[3], pts[2]
    edge_y = byl + (byr - byl) * (xs - bxl) / max(1.0, bxr - bxl)
    below = np.arange(H)[:, None] > edge_y[None, :] + 1
    front_img = Image.fromarray(np.dstack([px, ((shoe | below) * 255).astype(np.uint8)]), "RGBA")

    # the leaf: shoe pixels filled from the door paint above them, so nothing on the door moves that shouldn't
    leaf = px.copy()
    paint = _door_pixels(px, door_rgb) & inside & ~shoe
    last = door_rgb
    for y in range(band_top, y1):
        row = px[y, x0:x1][paint[y, x0:x1]]
        last = np.median(row, axis=0) if len(row) > 20 else last  # the door's own shading at this height
        cols = np.nonzero(shoe[band_top:y + 1, x0:x1].any(0))[0] + x0
        leaf[y, cols] = last.astype(np.uint8)
    leaf_rgba = np.dstack([leaf, (inside * 255).astype(np.uint8)])[y0:y1, x0:x1]
    leaf_img = Image.fromarray(leaf_rgba, "RGBA")

    def png(im: Image.Image) -> bytes:
        out = io.BytesIO()
        im.save(out, "PNG", optimize=True)
        return out.getvalue()

    leaf_png, front_png = png(leaf_img), png(front_img)
    edge = "#%02x%02x%02x" % tuple(int(v * 0.62) for v in door_rgb)  # the door's thickness, a shade darker than its face
    version = hashlib.sha1(leaf_png + front_png).hexdigest()[:12]
    return {"leaf": leaf_png, "front": front_png, "edge": edge, "version": version, "box": b}
