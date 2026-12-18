import base64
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
# Generated looks: only faces whose strokes stay thick at a large size.
BOLD_PAIRINGS = {
    "bold": [("Anton", "DM Serif Display", True), ("Archivo Black", "Playfair Display", True)],
    "retro": [("Alfa Slab One", "DM Serif Display", True), ("Oswald", "Playfair Display", True)],
    "handmade": [("Caveat", "Caveat", False), ("Kalam", "Kalam", False)],
    "storybook": [("Playfair Display", "Playfair Display", False), ("DM Serif Display", "DM Serif Display", False)],
    "elegant": [("Pacifico", "Playfair Display", False), ("DM Serif Display", "Playfair Display", False)],
    "classic": [("Oswald", "DM Serif Display", True), ("DM Serif Display", "Instrument Serif", True)],
}
# House party: the host's six pairings (name, party name, tagline, details, all caps). Names stay as the host typed them.
HOUSE_PAIRINGS = {
    "gothic": ("Gothic", "Old London", "Cormorant Garamond", "Marcellus SC", False),
    "pixel": ("Pixel", "Pixel", "DM Mono", "DM Mono", False),
    "poster": ("Tall poster", "Bebas Neue", "Instrument Serif", "DM Mono", False),
    "retro": ("Retro script", "Yesteryear", "Playfair Display", "Josefin Sans", False),
    "chunky": ("Chunky", "Titan One", "Fraunces", "Josefin Sans", False),
    "street": ("Street", "Sedgwick Ave Display", "Covered By Your Grace", "Space Mono", False),
}
# best match first for the artwork's mood
HOUSE_ORDER = {
    "bold": ["poster", "chunky", "street", "pixel", "retro", "gothic"],
    "retro": ["retro", "poster", "chunky", "pixel", "street", "gothic"],
    "handmade": ["street", "retro", "chunky", "pixel", "poster", "gothic"],
    "storybook": ["gothic", "retro", "poster", "chunky", "street", "pixel"],
    "elegant": ["gothic", "retro", "poster", "chunky", "street", "pixel"],
    "classic": ["gothic", "poster", "retro", "chunky", "pixel", "street"],
}
OUTDOOR_PAIRINGS = {
    "garden": ("Garden serif", "Cormorant Garamond", "Cormorant Garamond", "Marcellus SC", False),
    "postcard": ("Postcard", "Playfair Display", "Covered By Your Grace", "DM Mono", False),
    "sunny": ("Sunny script", "Yesteryear", "Playfair Display", "Josefin Sans", False),
    "picnic": ("Picnic", "Titan One", "Fraunces", "Josefin Sans", False),
    "typewriter": ("Typewriter", "Special Elite", "Instrument Serif", "DM Mono", False),
    "poster": ("Poster", "Bebas Neue", "Instrument Serif", "DM Mono", False),
}
OUTDOOR_ORDER = {
    "bold": ["poster", "picnic", "postcard", "typewriter", "sunny", "garden"],
    "retro": ["sunny", "poster", "picnic", "postcard", "typewriter", "garden"],
    "handmade": ["postcard", "typewriter", "sunny", "picnic", "garden", "poster"],
    "storybook": ["garden", "sunny", "postcard", "typewriter", "picnic", "poster"],
    "elegant": ["garden", "sunny", "postcard", "typewriter", "poster", "picnic"],
    "classic": ["garden", "postcard", "sunny", "typewriter", "poster", "picnic"],
}
# Indian wedding: the two names / tagline / details
INDIAN_PAIRINGS = {
    "royal": ("Royal", "Cinzel Decorative", "Cormorant Garamond", "Marcellus SC", False),
    "classic": ("Classic", "Cormorant Garamond", "Cormorant Garamond", "Marcellus SC", False),
    "script": ("Flowing script", "Great Vibes", "Playfair Display", "Josefin Sans", False),
    "regal": ("Regal serif", "Playfair Display", "Playfair Display", "Marcellus", False),
    "folk": ("Folk", "Yatra One", "Fraunces", "Josefin Sans", False),
    "modern": ("Modern", "Gloock", "Instrument Serif", "DM Mono", False),
}
INDIAN_ORDER = {
    "bold": ["folk", "modern", "regal", "royal", "classic", "script"],
    "retro": ["modern", "regal", "folk", "royal", "classic", "script"],
    "handmade": ["folk", "script", "classic", "royal", "regal", "modern"],
    "storybook": ["classic", "folk", "royal", "script", "regal", "modern"],
    "elegant": ["royal", "script", "classic", "regal", "modern", "folk"],
    "classic": ["classic", "royal", "regal", "script", "modern", "folk"],
}
US_PAIRINGS = {
    "timeless": ("Timeless", "Cormorant Garamond", "Cormorant Garamond", "Marcellus SC", False),
    "editorial": ("Editorial", "Playfair Display", "Playfair Display", "Josefin Sans", False),
    "calligraphy": ("Calligraphy", "Great Vibes", "Cormorant Garamond", "Marcellus SC", False),
    "modern": ("Modern serif", "Gloock", "Instrument Serif", "DM Mono", False),
    "romantic": ("Romantic", "Italiana", "Fraunces", "Josefin Sans", False),
    "coastal": ("Coastal", "Marcellus", "Cormorant Garamond", "Josefin Sans", False),
}
US_ORDER = {
    "bold": ["editorial", "modern", "timeless", "coastal", "romantic", "calligraphy"],
    "retro": ["editorial", "modern", "romantic", "timeless", "coastal", "calligraphy"],
    "handmade": ["calligraphy", "romantic", "timeless", "coastal", "editorial", "modern"],
    "storybook": ["timeless", "calligraphy", "romantic", "editorial", "coastal", "modern"],
    "elegant": ["calligraphy", "timeless", "romantic", "editorial", "modern", "coastal"],
    "classic": ["timeless", "coastal", "editorial", "calligraphy", "modern", "romantic"],
}
# each occasion's six three-font pairings, best match first for the artwork's mood
PAIRING_SETS = {"house_party": (HOUSE_PAIRINGS, HOUSE_ORDER), "seasonal_party": (HOUSE_PAIRINGS, HOUSE_ORDER),
                "birthday": (HOUSE_PAIRINGS, HOUSE_ORDER), "outdoor_party": (OUTDOOR_PAIRINGS, OUTDOOR_ORDER),
                "indian_wedding": (INDIAN_PAIRINGS, INDIAN_ORDER), "us_wedding": (US_PAIRINGS, US_ORDER)}
TITLE_CONTRAST = 7.0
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


def _space_extremes(rgb: np.ndarray, a: dict, qs) -> list[str]:
    """bg_extremes for one designed space, following its tilt (a tilted tape's box would also catch what's around it)."""
    h, w = rgb.shape[:2]
    cx, cy = (a["x"] + a["w"] / 2) / 100 * w, (a["y"] + a["h"] / 2) / 100 * h
    u, v = np.meshgrid(np.linspace(-0.5, 0.5, 80) * a["w"] / 100 * w, np.linspace(-0.5, 0.5, 24) * a["h"] / 100 * h)
    t = np.radians(a.get("tilt") or 0)
    xs = np.clip((cx + u * np.cos(t) - v * np.sin(t)).astype(int), 0, w - 1)
    ys = np.clip((cy + u * np.sin(t) + v * np.cos(t)).astype(int), 0, h - 1)
    px = rgb[ys, xs].reshape(-1, 3)
    order = np.argsort(px @ np.array([0.2126, 0.7152, 0.0722]))
    return [_hex(px[order[int(len(order) * q)]]) for q in qs]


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


def with_panel(p: dict, rgb: np.ndarray, palette: list[str], minimum: float) -> dict:
    """Measure behind the text; when it's busy or any part reads below 4.5:1, a panel goes on by default."""
    panel = panel_colour(palette)
    strict = bg_extremes(rgb, p["areas"], (0.03, 0.5, 0.97))
    best = p["colours"][0]["hex"] if p["colours"] else None
    needed = not best or p["busy"] > PANEL_BUSY or worst_contrast(best, strict) < MIN_CONTRAST
    return {**p, "plate": None, "panel": panel, "panel_colours": colour_choices(palette, [panel], minimum), "panel_needed": needed}


def worst_contrast(colour: str, backgrounds: list[str]) -> float:
    return min(_contrast(colour, b) for b in backgrounds)


def _mix(c: str, to: tuple, t: float) -> str:
    rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    return _hex([a + (b - a) * t for a, b in zip(rgb, to)])


def colour_choices(palette: list[str], backgrounds: list[str], minimum: float = MIN_CONTRAST) -> list[dict]:
    """Palette colours first, then light and dark tints of them, keeping only ones that pass 4.5:1 everywhere.
    For the big bold text (7:1) only saturated palette colours, their deeper or lighter shades, and cream."""
    steps = (0.35, 0.55) if minimum > MIN_CONTRAST else (0.55, 0.72, 0.85)
    family = palette + [_mix(c, to, t) for t in steps for to in ((255, 250, 240), (10, 8, 6)) for c in palette]
    if minimum > MIN_CONTRAST:
        family.append(PAPER)
    scored = [{"hex": c, "contrast": round(worst_contrast(c, backgrounds), 2)} for c in family]
    ok, seen = [], []
    for c in sorted([c for c in scored if c["contrast"] >= minimum], key=lambda c: -c["contrast"]):
        if all(_contrast(c["hex"], o) >= 1.25 for o in seen):  # keep the offered colours clearly different
            seen.append(c["hex"])
            ok.append(c)
    if len(ok) < (1 if minimum > MIN_CONTRAST else 3):
        extra = [{"hex": c, "contrast": round(worst_contrast(c, backgrounds), 2)} for c in (INK, PAPER)]
        ok += sorted([c for c in extra if c["contrast"] >= minimum and c["hex"] not in [o["hex"] for o in ok]],
                     key=lambda c: -c["contrast"])
    return sorted(ok[:3], key=lambda c: -c["contrast"])


def look_mood(template: dict) -> str:
    v = (template.get("variants") or [{}])[0]
    return template.get("font_mood") or FONT_MOOD.get(v.get("display"), "storybook")


def house_order(mood: str, occasion: str = "house_party") -> list[tuple]:
    sets, order = PAIRING_SETS[occasion]
    return [sets[k] for k in order.get(mood, order["bold"])]


def house_variants(mood: str, color: str, accent_color: str, occasion: str = "house_party") -> list[dict]:
    return [{"display": d, "accent": a, "detail": dt, "caps": c, "color": color, "accent_color": accent_color}
            for _, d, a, dt, c in house_order(mood, occasion)]


def house_fix(v: dict) -> dict:
    """A stored house party style or variant, brought onto the current six pairings by its party-name font."""
    p = next((p for p in HOUSE_PAIRINGS.values() if p[1] == v.get("display")), None)
    return {**v, "accent": p[2], "detail": p[3], "caps": p[4]} if p else v


def pairings_for(template: dict) -> list[dict]:
    if template.get("occasion") in PAIRING_SETS:  # (a birthday look keeps its own occasion's pairings)
        mood = look_mood(template)
        return [{"name": n, "display": d, "accent": a, "detail": dt, "caps": c} for n, d, a, dt, c in house_order(mood, template["occasion"])]
    out, seen = [], set()

    def add(display, accent, caps):
        if (display, accent) not in seen:
            seen.add((display, accent))
            out.append({"display": display, "accent": accent, "caps": caps})
    if template.get("kind") == "template":
        for v in template["variants"]:
            add(v["display"], v["accent"], v["caps"])
    sets = BOLD_PAIRINGS if template.get("kind") == "custom" else PAIRINGS
    order = AFFINITY[look_mood(template)]
    for rank in range(2):
        for mood in order:
            add(*sets[mood][rank])
    return out[:6]


def pixels(art: bytes) -> tuple[np.ndarray, np.ndarray, list[str]]:
    img = Image.open(io.BytesIO(art)).convert("RGB").resize((270, 480))
    rgb = np.asarray(img, dtype=float)
    gray = rgb @ np.array([0.299, 0.587, 0.114])
    q = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    found = [_hex(pal[i * 3:i * 3 + 3]) for _, i in sorted(q.getcolors(), reverse=True)][:6]
    # ink and paper always on offer, so text on a plain light or dark part needs no panel
    return rgb, gray, found + [c for c in ("#15130F", "#F4EFE4") if c not in found]


MARGIN, FOOTER_TOP = 3, 93


def _union(areas: list[dict]) -> dict:
    x0, y0 = min(a["x"] for a in areas), min(a["y"] for a in areas)
    x1, y1 = max(a["x"] + a["w"] for a in areas), max(a["y"] + a["h"] for a in areas)
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


def slider_frame(template: dict, start_areas: list[dict]) -> dict:
    """Size of the moving text box, the range it may travel, and the sliders' starting values."""
    u = _union(start_areas)
    if template.get("object_bounds"):
        b = template["object_bounds"]  # text belongs on a note, card or frame in the artwork
    elif template.get("on_object") and template.get("text_areas"):
        b = _union(template["text_areas"])
    else:  # the bottom edge stops above the "made with emergent" footer
        b = {"x": MARGIN, "y": MARGIN, "w": 100 - 2 * MARGIN, "h": FOOTER_TOP - MARGIN}
    # a narrower box leaves room to travel sideways; the big bold text of generated looks keeps its full width
    # a generated look may keep a narrower box when that is what lets its text sit on calm art without a panel
    w = min(template.get("text_w") or (84 if template.get("kind") == "custom" else min(u["w"], 64)), b["w"])
    # about the height of the name, line and date together, so the reading matches where the block really sits
    h = min(u["h"], 45 if template.get("kind") == "custom" else 30, b["h"])
    f = {"w": round(w, 2), "h": round(h, 2), "bounds": b}
    cx, cy = u["x"] + u["w"] / 2, u["y"] + u["h"] / 2
    f["start"] = {"x": round(_to_slider(cx, b["x"], b["w"], w), 1), "y": round(_to_slider(cy, b["y"], b["h"], h), 1)}
    return f


def _to_slider(c, lo, span, size):
    room = span - size
    return 50.0 if room <= 0.01 else min(100.0, max(0.0, (c - lo - size / 2) / room * 100))


def spot_box(frame: dict, x: float, y: float) -> dict:
    b, w, h = frame["bounds"], frame["w"], frame["h"]
    return {"x": round(b["x"] + (b["w"] - w) * x / 100, 2), "y": round(b["y"] + (b["h"] - h) * y / 100, 2), "w": w, "h": h}


def align_for(x: float) -> str:
    return "left" if x < 100 / 3 else "right" if x > 200 / 3 else "center"


def valign_for(y: float) -> str:
    return "top" if y < 100 / 3 else "bottom" if y > 200 / 3 else "middle"


def own_first(choices: list[dict], template: dict, backgrounds: list[str], minimum: float) -> list[dict]:
    """The look's own text colour leads the list whenever it reads well enough here."""
    own = ((template.get("variants") or [{}])[0].get("color") or "").upper()
    if not own or not backgrounds:
        return choices
    c = worst_contrast(own, backgrounds)
    if c < minimum:
        return choices
    rest = [x for x in choices if x["hex"].upper() != own]
    return [{"hex": own, "contrast": round(c, 1)}] + rest


def analyse_spot(rgb, gray, palette: list[str], meta: dict, x: float, y: float, template: dict) -> dict:
    """Colours, busyness and panel need for the text box at slider values x, y (0-100)."""
    box = spot_box(meta["slider"], x, y)
    minimum = TITLE_CONTRAST if template.get("kind") == "custom" else MIN_CONTRAST
    bgs = bg_extremes(rgb, [box])
    p = {"key": "spot", "areas": [box], "busy": round(busyness(gray, box), 1),
         "colours": own_first(colour_choices(palette, bgs, minimum), template, bgs, minimum)}
    p = with_panel(p, rgb, palette, minimum)
    if template.get("kind") == "template" and template.get("plate"):  # the preset's own text panel travels with the text
        p.update(panel=template["plate"], panel_colours=colour_choices(palette, [template["plate"]], minimum), panel_needed=True)
    move = {"fx": x / 100, "fy": y / 100, "bounds": meta["slider"]["bounds"]}
    return {**p, "box": box, "align": align_for(x), "valign": valign_for(y), "x": x, "y": y, "move": move}


WHITE = "#FFFFFF"
READ_W, READ_H = 135, 240


def _rel_lum(c: str) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def reading_meta(rgb: np.ndarray, palette: list[str], template: dict, minimum: float) -> dict:
    """What the editor needs to read contrast behind the text at any position, on the host's own device:
    a small luminance map of the artwork, the text colours worth trying (light and dark), the artwork's own
    colours for a panel, and the text spaces the artwork already has."""
    small = np.asarray(Image.fromarray(rgb.astype(np.uint8)).resize((READ_W, READ_H), Image.BILINEAR), dtype=float) / 255
    lin = np.where(small <= 0.03928, small / 12.92, ((small + 0.055) / 1.055) ** 2.4)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722])
    enc = np.clip(np.round(255 * lum ** (1 / 2.2)), 0, 255).astype(np.uint8)
    art = [c for c in palette if c not in (INK, PAPER)]
    own = [v["color"] for v in (template.get("variants") or [])[:1] if v.get("color")]
    steps = (0.35, 0.55, 0.72, 0.85)
    family = art + own + [PAPER, WHITE, INK] + [_mix(c, to, t) for t in steps for to in ((255, 250, 240), (10, 8, 6)) for c in art]
    cands = list(dict.fromkeys(c.upper() for c in family))
    spaces = []
    if template.get("spaces"):
        spaces = [{"area": {k: a[k] for k in ("x", "y", "w", "h") if k in a} | ({"tilt": a["tilt"]} if a.get("tilt") else {}),
                   "kind": "band" if template.get("title_band") and i == 0 else "panel"} for i, a in enumerate(template["text_areas"])]
    return {"w": READ_W, "h": READ_H, "lum": base64.b64encode(enc.tobytes()).decode(), "min": minimum,
            "cands": [{"hex": c, "L": round(_rel_lum(c), 5)} for c in cands],
            "art": [{"hex": c.upper(), "L": round(_rel_lum(c), 5)} for c in art],
            "fallback_panel": panel_colour(palette).upper(), "spaces": spaces,
            "pref": template["plate"].upper() if template.get("kind") == "template" and template.get("plate") else None}


def compute_style_meta(art: bytes, template: dict) -> dict:
    rgb, gray, palette = pixels(art)

    minimum = TITLE_CONTRAST  # the party name needs 7:1, and the name, line and date share one colour
    candidates = {}
    if template.get("kind") == "template" or template.get("spaces"):  # designed text spots open as designed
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
        # the designed spot opens as designed: its own colour first, straight on the artwork, no panel
        backgrounds = bg_extremes(rgb, areas, (0.05, 0.5, 0.95))
        safe = minimum * 1.08  # a little headroom: the letters sit on part of the area, which can be lighter or darker
        positions.append({"key": key, "label": LABELS[key], "areas": areas, "plate": None,
                          "colours": own_first(colour_choices(palette, backgrounds, safe), template, backgrounds, safe),
                          "busy": round(busy[key], 1)})
    if "calm" in candidates:
        # a generated look already knows its empty area: use it for the band it sits in
        a = candidates["calm"][0]
        centre = a["y"] + a["h"] / 2
        band = "top" if centre < 33 else "middle" if centre < 63 else "bottom"
        for p in positions:
            if p["key"] == band:
                p["areas"] = candidates["calm"]
                p["busy"] = round(busyness(gray, a), 1)
                p["colours"] = colour_choices(palette, bg_extremes(rgb, p["areas"]), minimum)
    positions = [p if p["key"] == "saved" else with_panel(p, rgb, palette, minimum) for p in positions]
    if template.get("spaces"):  # each space keeps the colour chosen for it, if the name still reaches 7:1 there
        v = template["variants"][0]
        ok = worst_contrast(v["color"], _space_extremes(rgb, template["text_areas"][0], (0.05, 0.5, 0.95))) >= TITLE_CONTRAST
        for p in positions:
            if p["key"] == "saved":
                p["colours"] = [{"hex": v["color"], "contrast": None}] if ok else []
                p["spaces"] = {"color": v["color"], "accent_color": v["accent_color"], "title_band": bool(template.get("title_band"))}
    default = "saved" if "saved" in candidates else min(
        (p for p in positions if p["key"] in BANDS), key=lambda p: p["busy"])["key"]
    start = next(p for p in positions if p["key"] == default)["areas"]
    return {"palette": palette, "pairings": pairings_for(template), "positions": positions, "default_position": default,
            "slider": slider_frame(template, start), "reading": reading_meta(rgb, palette, template, minimum)}


def meta_key(template: dict) -> str:
    return f"{template.get('image_version')}:{json.dumps(template.get('text_areas'))}:{template.get('plate')}:{template.get('text_w')}:v21"


def at_start(meta: dict, choice: dict) -> bool:
    st = meta["slider"]["start"]
    return abs(choice["x"] - st["x"]) < 0.5 and abs(choice["y"] - st["y"]) < 0.5


def saved_ok(meta: dict) -> bool:
    """The designed spot is offered only while a colour reaches the limits there."""
    pos = next((p for p in meta["positions"] if p["key"] == "saved"), None)
    return meta["default_position"] == "saved" and bool(pos and pos["colours"])


def resolve_move(meta: dict, choice: dict) -> Optional[dict]:
    """The style the editor showed for slider values x, y: the editor read the contrast itself, so here we only check
    that every pick is one it could have offered. None if not."""
    r = meta.get("reading")
    if not r or not 0 <= choice.get("pairing", -1) < len(meta["pairings"]):
        return None
    colour = (choice.get("colour") or "").upper()
    if colour not in {c["hex"] for c in r["cands"]}:
        return None
    snap = choice.get("snap")
    if snap == "saved":
        return resolve_style(meta, {**choice, "position": "saved"}) if saved_ok(meta) else None
    p = meta["pairings"][choice["pairing"]]
    base = {"display": p["display"], "accent": p["accent"], "detail": p.get("detail"), "caps": p["caps"], "color": colour, "accent_color": colour}
    if snap:  # inside one of the artwork's own text spaces: its own colour, never a panel over it
        i = int(snap.split(":")[1]) if snap.startswith("space:") and snap.split(":")[1].isdigit() else -1
        if not 0 <= i < len(r["spaces"]):
            return None
        return {**base, "areas": [r["spaces"][i]["area"]], "plate": None, "plate_fit": False, "title_band": False,
                "align": "center", "valign": "middle", "move": None}
    plate = None
    if choice.get("panel"):
        plate = (choice.get("panel_colour") or "").upper()
        if plate not in {c["hex"] for c in r["art"]} | {r["fallback_panel"], r.get("pref")}:
            return None
    x, y = choice["x"], choice["y"]
    return {**base, "areas": [spot_box(meta["slider"], x, y)], "plate": plate, "plate_fit": bool(plate), "align": align_for(x),
            "valign": valign_for(y), "move": {"fx": x / 100, "fy": y / 100, "bounds": meta["slider"]["bounds"]}}


def resolve_style(meta: dict, choice: dict, spot: Optional[dict] = None) -> Optional[dict]:
    """Turn the host's picks into a stored style; None if any pick isn't one we offered.
    With slider values, `spot` is the server's own reading of that exact box."""
    if spot:
        if not 0 <= choice.get("pairing", -1) < len(meta["pairings"]):
            return None
        panel = bool(choice.get("panel")) or not spot["colours"]
        offered = spot["panel_colours"] if panel else spot["colours"]
        colour = next((c["hex"] for c in offered if c["hex"] == choice.get("colour")), offered[0]["hex"] if offered else None)
        if not colour:
            return None
        pairing = meta["pairings"][choice["pairing"]]
        plate = spot["panel"] if panel else None
        return {"display": pairing["display"], "accent": pairing["accent"], "detail": pairing.get("detail"), "caps": pairing["caps"], "color": colour,
                "accent_color": colour, "areas": [spot["box"]], "plate": plate, "plate_fit": bool(plate), "align": spot["align"],
                "valign": spot["valign"], "move": spot.get("move")}
    pos = next((p for p in meta["positions"] if p["key"] == choice.get("position")), None)
    if not pos or not 0 <= choice.get("pairing", -1) < len(meta["pairings"]):
        return None
    pairing = meta["pairings"][choice["pairing"]]
    if pos.get("spaces"):
        return {"display": pairing["display"], "accent": pairing["accent"], "detail": pairing.get("detail"), "caps": pairing["caps"],
                "color": pos["spaces"]["color"],
                "accent_color": pos["spaces"]["accent_color"], "areas": pos["areas"], "plate": None, "plate_fit": False,
                "title_band": pos["spaces"]["title_band"]}
    panel = pos.get("panel") and (choice.get("panel") or not pos["colours"])
    offered = pos["panel_colours"] if panel else pos["colours"]
    colour = next((c["hex"] for c in offered if c["hex"] == choice.get("colour")), None)
    if not colour:
        return None
    plate = pos["panel"] if panel else (None if pos["key"] == "saved" else pos["plate"])
    return {"display": pairing["display"], "accent": pairing["accent"], "detail": pairing.get("detail"), "caps": pairing["caps"],
            "color": colour, "accent_color": colour, "areas": pos["areas"], "plate": plate,
            "plate_fit": bool(plate) and pos["key"] != "saved"}


def apply_style(template: dict, style: Optional[dict]) -> dict:
    if not style:
        return template
    v = {k: style.get(k) for k in ("display", "accent", "detail", "caps", "color", "accent_color")}
    return {**template, "text_areas": style["areas"], "plate": style["plate"], "variants": [v],
            "plate_fit": style.get("plate_fit", False), "valign": style.get("valign", "middle"), "move": style.get("move"),
            "title_band": style.get("title_band", False),
            "align": style.get("align") or (template.get("align", "center") if style["areas"] == template.get("text_areas") else "center")}


INK, PAPER = "#15130F", "#F4EFE4"


def _lum(c: str) -> float:
    return _contrast(c, "#000000") * 0.05 - 0.05


import colorsys

# hand-picked from the artwork; every other look gets its colours picked from its own palette (guest_colours)
CURATED_COLOURS = {
    "ny-deco-champagne": {"paper": "#efe6d2", "ink": "#1b1712", "accent": "#8a6a2a"},
    "ny-disco-dancer": {"paper": "#141a3a", "ink": "#f3e9d2", "accent": "#e2b43a"},
    "ny-gold-gown": {"paper": "#111a44", "ink": "#f3e9d2", "accent": "#d9a441"},
    "xm-lace-and-stripes": {"paper": "#efe4cc", "ink": "#4a1418", "accent": "#7a1e22"},
    "xm-ornament-garland": {"paper": "#5a1418", "ink": "#f6eadb", "accent": "#f0b9c0"},
    "iw-maroon-durbar": {"paper": "#5c1a24", "ink": "#f6ead3", "accent": "#e3a73c"},
    "iw-palace-scroll": {"paper": "#f6dcd6", "ink": "#3e1631", "accent": "#a2566b"},
    "iw-theatre-stage": {"paper": "#4a1118", "ink": "#f5e6c8", "accent": "#d9a441"},
    "us-night-sky": {"paper": "#13223d", "ink": "#f3e9d2", "accent": "#d8b45c"},
    "bd-cake-top": {"paper": "#e3aaae", "ink": "#220d0b", "accent": "#821b1b"},
    "bd-instant-photo": {"paper": "#e8dbc4", "ink": "#342b1b", "accent": "#7e5211"},
    "bd-sprinkle-sheet": {"paper": "#f4efe4", "ink": "#36322e", "accent": "#b02f62"},
    "ny-gold-fringe": {"paper": "#252b2a", "ink": "#f5ecd9", "accent": "#cab07c"},
    "ny-midnight-watch": {"paper": "#060b0e", "ink": "#d2cfc6", "accent": "#c9a45c"},
    "xm-stitched-wreath": {"paper": "#bcb6aa", "ink": "#1d1611", "accent": "#812121"},
    "xm-tartan-place-card": {"paper": "#ece6da", "ink": "#170d0a", "accent": "#b60713"},
}


def _sat(c: str) -> float:
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)[2]


def _toward(c: str, dark: bool, t: float) -> str:
    return _mix(c, (12, 9, 8) if dark else (255, 251, 244), t)


def guest_colours(palette: list[str], base: Optional[str] = None) -> dict:
    """Paper, ink and accent from the artwork. Dark looks get a dark page with light ink, light looks the reverse;
    ink reads 7:1 on the paper, the accent 3:1 against the paper and its own text 4.5:1."""
    own = [c for c in palette if c.upper() not in (INK, PAPER)] or palette
    paper = base or own[0]
    dark = _lum(paper) < 0.18
    ink = _mix(max(own, key=_lum) if dark else min(own, key=_lum), (255, 250, 238) if dark else (14, 10, 8), 0.82)
    for _ in range(14):
        # light looks get a light page (room for a deep accent with paper-coloured text); dark looks a dark one
        if _contrast(ink, paper) >= 7 and (dark or _lum(paper) >= 0.45):
            break
        paper = _toward(paper, dark, 0.15)
    # a coloured accent from the artwork that stands apart from the paper; otherwise a deep (or bright) shade of the paper's own hue
    picks = [c for c in own if _sat(c) >= 0.35 and _contrast(c, paper) >= 1.6]
    deep = _mix(paper, (255, 236, 200) if dark else (60, 14, 10), 0.55)
    accent = max(picks, key=_sat) if picks else deep
    if _sat(accent) < 0.3:  # a muddy pick reads as black; the paper's own deep shade is the accent then
        accent = deep
    return fit_accent({"paper": paper, "ink": ink, "accent": accent})


def on_accent(c: dict) -> str:
    return max((c["ink"], c["paper"]), key=lambda t: _contrast(t, c["accent"]))


def fit_accent(c: dict) -> dict:
    """Move the accent away from the paper until it stands out (3:1) and its own text reads (4.5:1)."""
    dark = _lum(c["paper"]) < 0.18
    acc = c["accent"]
    for _ in range(20):
        txt = max((c["ink"], c["paper"]), key=lambda t: _contrast(t, acc))
        if _contrast(acc, c["paper"]) >= 3 and _contrast(txt, acc) >= 4.5:
            break
        # on a dark page the accent goes lighter (paper-coloured text on it); on a light page darker
        acc = _mix(acc, (255, 250, 238) if dark else (20, 12, 10), 0.1)
    return {**c, "accent": acc}


def guest_theme(palette: list[str], colours: Optional[dict] = None) -> dict:
    """Colours for the guest page below the invite, from the look's own paper / ink / accent."""
    c = fit_accent(colours or guest_colours(palette))
    dark = _lum(c["paper"]) < 0.18
    card = _mix(c["paper"], (255, 250, 240) if dark else (20, 12, 10), 0.08)
    own = [x for x in palette if x.upper() not in (INK, PAPER)] or palette
    deep = min(own + [c["paper"]], key=_lum)
    while _lum(deep) > 0.03:
        deep = _mix(deep, (0, 0, 0), 0.25)
    return {"details_bg": c["paper"], "details_ink": c["ink"], "accent": c["accent"], "on_accent": on_accent(c), "card": card,
            "dark": dark, "deep": deep, "colours": {k: c[k] for k in ("paper", "ink", "accent")}}
