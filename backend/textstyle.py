import io
import json
from typing import Optional

import numpy as np
from PIL import Image

from render import _contrast

INK, PAPER = "#15130F", "#F4EFE4"
MIN_CONTRAST = 4.5
BUSY_MAX = 16
PANEL_BUSY = 10

PAIRINGS = {
    "storybook": [("Cormorant Garamond", "Cormorant Garamond", False), ("Playfair Display", "Playfair Display", False)],
    "elegant": [("Pinyon Script", "Marcellus", False), ("Great Vibes", "Cinzel", False)],
    "bold": [("Anton", "Instrument Serif", True), ("Archivo Black", "Playfair Display", True)],
    "retro": [("Alfa Slab One", "Playfair Display", True), ("Bebas Neue", "Damion", True)],
    "handmade": [("Caveat", "Caveat", False), ("Kalam", "Kalam", False)],
    "classic": [("Marcellus", "Cormorant Garamond", True), ("Cinzel", "Cormorant Garamond", False)],
}
AFFINITY = {
    "storybook": ["storybook", "classic", "elegant", "handmade", "retro", "bold"],
    "elegant": ["elegant", "classic", "storybook", "handmade", "retro", "bold"],
    "bold": ["bold", "retro", "classic", "handmade", "storybook", "elegant"],
    "retro": ["retro", "bold", "handmade", "classic", "storybook", "elegant"],
    "handmade": ["handmade", "retro", "storybook", "bold", "elegant", "classic"],
    "classic": ["classic", "elegant", "storybook", "retro", "bold", "handmade"],
}
FONT_MOOD = {
    "Anton": "bold", "Archivo Black": "bold", "Bebas Neue": "bold", "Oswald": "bold",
    "Alfa Slab One": "retro", "DM Serif Display": "retro",
    "Caveat": "handmade", "Kalam": "handmade", "Gochi Hand": "handmade",
    "Pinyon Script": "elegant", "Great Vibes": "elegant", "Yellowtail": "elegant", "Pacifico": "elegant", "Damion": "elegant",
    "Cormorant Garamond": "storybook", "Playfair Display": "storybook", "Marcellus": "classic", "Cinzel": "classic",
}
BANDS = {"top": {"x": 10, "y": 6, "w": 80, "h": 26}, "middle": {"x": 10, "y": 37, "w": 80, "h": 26},
         "bottom": {"x": 10, "y": 66, "w": 80, "h": 26}}
LABELS = {"saved": "as designed", "top": "top", "middle": "middle", "bottom": "bottom"}


def _hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)


def _crop(arr: np.ndarray, a: dict) -> np.ndarray:
    h, w = arr.shape[:2]
    return arr[int(a["y"] / 100 * h):int((a["y"] + a["h"]) / 100 * h), int(a["x"] / 100 * w):int((a["x"] + a["w"]) / 100 * w)]


def busyness(gray: np.ndarray, a: dict) -> float:
    g = _crop(gray, a)
    return float(np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean())


def bg_extremes(rgb: np.ndarray, areas: list[dict], qs=(0.1, 0.5, 0.9)) -> list[str]:
    px = np.concatenate([_crop(rgb, a).reshape(-1, 3) for a in areas])
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    order = np.argsort(lum)
    return [_hex(px[order[int(len(order) * q)]]) for q in qs]


def panel_colour(palette: list[str]) -> str:
    """A soft paper tint of the artwork's lightest colour."""
    return _mix(max(palette, key=lambda c: _contrast(c, INK)), (244, 239, 228), 0.7)


def with_panel(p: dict, rgb: np.ndarray, palette: list[str]) -> dict:
    """Measure behind the text; when it's busy or any part reads below 4.5:1, a panel goes on by default."""
    panel = panel_colour(palette)
    strict = bg_extremes(rgb, p["areas"], (0.03, 0.5, 0.97))
    best = p["colours"][0]["hex"] if p["colours"] else None
    needed = not best or p["busy"] > PANEL_BUSY or worst_contrast(best, strict) < MIN_CONTRAST
    return {**p, "plate": None, "panel": panel, "panel_colours": colour_choices(palette, [panel]), "panel_needed": needed}


def worst_contrast(colour: str, backgrounds: list[str]) -> float:
    return min(_contrast(colour, b) for b in backgrounds)


def _mix(c: str, to: tuple, t: float) -> str:
    rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    return _hex([a + (b - a) * t for a, b in zip(rgb, to)])


def colour_choices(palette: list[str], backgrounds: list[str]) -> list[dict]:
    """Palette colours first, then light and dark tints of them, keeping only ones that pass 4.5:1 everywhere."""
    family = palette + [_mix(c, to, t) for t in (0.55, 0.72, 0.85) for to in ((255, 250, 240), (10, 8, 6)) for c in palette]
    scored, seen = [], []
    for c in family:
        if any(_contrast(c, o) < 1.25 for o in seen):
            continue
        seen.append(c)
        scored.append({"hex": c, "contrast": round(worst_contrast(c, backgrounds), 2)})
    ok = sorted([c for c in scored if c["contrast"] >= MIN_CONTRAST], key=lambda c: -c["contrast"])
    if len(ok) < 3:
        extra = [{"hex": c, "contrast": round(worst_contrast(c, backgrounds), 2)} for c in (INK, PAPER)]
        ok += sorted([c for c in extra if c["contrast"] >= MIN_CONTRAST and c["hex"] not in [o["hex"] for o in ok]],
                     key=lambda c: -c["contrast"])
    return sorted(ok[:3], key=lambda c: -c["contrast"])


def look_mood(template: dict) -> str:
    v = (template.get("variants") or [{}])[0]
    return FONT_MOOD.get(v.get("display"), "storybook")


def pairings_for(template: dict) -> list[dict]:
    out, seen = [], set()

    def add(display, accent, caps):
        if (display, accent) not in seen:
            seen.add((display, accent))
            out.append({"display": display, "accent": accent, "caps": caps})
    if template.get("kind") == "template":
        for v in template["variants"]:
            add(v["display"], v["accent"], v["caps"])
    order = AFFINITY[look_mood(template)]
    for rank in range(2):
        for mood in order:
            add(*PAIRINGS[mood][rank])
    return out[:6]


def compute_style_meta(art: bytes, template: dict) -> dict:
    img = Image.open(io.BytesIO(art)).convert("RGB").resize((270, 480))
    rgb = np.asarray(img, dtype=float)
    gray = rgb @ np.array([0.299, 0.587, 0.114])
    q = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    palette = [_hex(pal[i * 3:i * 3 + 3]) for _, i in sorted(q.getcolors(), reverse=True)][:6]

    candidates = {}
    if template.get("kind") == "template":
        candidates["saved"] = template["text_areas"]
    elif template.get("text_areas"):
        candidates["calm"] = template["text_areas"]
    for k, a in BANDS.items():
        candidates[k] = [a]
    busy = {k: max(busyness(gray, a) for a in areas) for k, areas in candidates.items()}
    calmest = min(BANDS, key=lambda k: busy[k])
    limit = min(max(busy[calmest] * 1.45, busy[calmest] + 3), max(BUSY_MAX, busy[calmest]))

    positions = []
    for key, areas in candidates.items():
        if key in BANDS and busy[key] > limit:
            continue
        if key == "calm":
            continue  # the generated look's checked area replaces its matching band below
        plate = template.get("plate") if key == "saved" else None
        backgrounds = [plate] if plate else bg_extremes(rgb, areas)
        positions.append({"key": key, "label": LABELS[key], "areas": areas, "plate": plate,
                          "colours": colour_choices(palette, backgrounds), "busy": round(busy[key], 1)})
    if "calm" in candidates:
        # a generated look already knows its empty area: use it for the band it sits in
        a = candidates["calm"][0]
        centre = a["y"] + a["h"] / 2
        band = "top" if centre < 33 else "middle" if centre < 63 else "bottom"
        for p in positions:
            if p["key"] == band:
                p["areas"] = candidates["calm"]
                p["colours"] = colour_choices(palette, bg_extremes(rgb, p["areas"]))
    positions = [p if p["key"] == "saved" else with_panel(p, rgb, palette) for p in positions]
    default = "saved" if "saved" in candidates else min(
        (p for p in positions if p["key"] in BANDS), key=lambda p: p["busy"])["key"]
    return {"palette": palette, "pairings": pairings_for(template), "positions": positions, "default_position": default}


def meta_key(template: dict) -> str:
    return f"{template.get('image_version')}:{json.dumps(template.get('text_areas'))}:{template.get('plate')}:v5"


def resolve_style(meta: dict, choice: dict) -> Optional[dict]:
    """Turn the host's picks into a stored style; None if any pick isn't one we offered."""
    pos = next((p for p in meta["positions"] if p["key"] == choice.get("position")), None)
    if not pos or not 0 <= choice.get("pairing", -1) < len(meta["pairings"]):
        return None
    panel = pos.get("panel") and (choice.get("panel") or not pos["colours"])
    offered = pos["panel_colours"] if panel else pos["colours"]
    colour = next((c["hex"] for c in offered if c["hex"] == choice.get("colour")), None)
    if not colour:
        return None
    pairing = meta["pairings"][choice["pairing"]]
    plate = pos["panel"] if panel else pos["plate"]
    return {"display": pairing["display"], "accent": pairing["accent"], "caps": pairing["caps"],
            "color": colour, "accent_color": colour, "areas": pos["areas"], "plate": plate,
            "plate_fit": bool(plate) and pos["key"] != "saved"}


def apply_style(template: dict, style: Optional[dict]) -> dict:
    if not style:
        return template
    v = {k: style[k] for k in ("display", "accent", "caps", "color", "accent_color")}
    return {**template, "text_areas": style["areas"], "plate": style["plate"], "variants": [v],
            "plate_fit": style.get("plate_fit", False),
            "align": template.get("align", "center") if style["areas"] == template.get("text_areas") else "center"}
