import io
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).parent / "fonts"
DEVANAGARI = re.compile(r"[\u0900-\u097F]")

# family -> (regular, italic, variable weight)
FONT_FILES = {
    "Anton": ("Anton-Regular.ttf", None, None),
    "Instrument Serif": ("InstrumentSerif-Regular.ttf", "InstrumentSerif-Italic.ttf", None),
    "Bebas Neue": ("BebasNeue-Regular.ttf", None, None),
    "Special Elite": ("SpecialElite-Regular.ttf", None, None),
    "Playfair Display": ("PlayfairDisplay[wght].ttf", "PlayfairDisplay-Italic[wght].ttf", 500),
    "Archivo Black": ("ArchivoBlack-Regular.ttf", None, None),
    "Cormorant Garamond": ("CormorantGaramond[wght].ttf", "CormorantGaramond-Italic[wght].ttf", 600),
    "DM Serif Display": ("DMSerifDisplay-Regular.ttf", "DMSerifDisplay-Italic.ttf", None),
    "Alfa Slab One": ("AlfaSlabOne-Regular.ttf", None, None),
    "Marcellus": ("Marcellus-Regular.ttf", None, None),
    "Caveat": ("Caveat[wght].ttf", None, 700),
    "Kalam": ("Kalam-Bold.ttf", None, None),
    "Gochi Hand": ("GochiHand-Regular.ttf", None, None),
    "Yellowtail": ("Yellowtail-Regular.ttf", None, None),
    "Pacifico": ("Pacifico-Regular.ttf", None, None),
    "Damion": ("Damion-Regular.ttf", None, None),
    "Oswald": ("Oswald[wght].ttf", None, 600),
    "Pinyon Script": ("PinyonScript-Regular.ttf", None, None),
    "Great Vibes": ("GreatVibes-Regular.ttf", None, None),
    "Cinzel": ("Cinzel[wght].ttf", None, 500),
    "DM Mono": ("DMMono-Medium.ttf", "DMMono-MediumItalic.ttf", None),
    "Old London": ("OldLondon.otf", None, None),
    "Pixel": ("Pixel.ttf", None, None),
    "Yesteryear": ("Yesteryear-Regular.ttf", None, None),
    "Josefin Sans": ("JosefinSans-SemiBold.ttf", None, None),
    "Titan One": ("TitanOne-Regular.ttf", None, None),
    "DM Sans": ("DMSans-SemiBold.ttf", None, None),
    "Sedgwick Ave Display": ("SedgwickAveDisplay-Regular.ttf", None, None),
    "Archivo Narrow": ("ArchivoNarrow-SemiBold.ttf", None, None),
    "Marcellus SC": ("MarcellusSC-Regular.ttf", None, None),
    "Fraunces": ("Fraunces-SemiBoldItalic.ttf", "Fraunces-SemiBoldItalic.ttf", None),
    "Covered By Your Grace": ("CoveredByYourGrace-Regular.ttf", None, None),
    "Space Mono": ("SpaceMono-Bold.ttf", None, None),
    "Cinzel Decorative": ("CinzelDecorative-Bold.ttf", None, None),
    "Yatra One": ("YatraOne-Regular.ttf", None, None),
    "Gloock": ("Gloock-Regular.ttf", None, None),
    "Italiana": ("Italiana-Regular.ttf", None, None),
}
# Devanagari partners that match a face better than the default serif (Yatra One draws Hindi itself)
HINDI_FILES = {"Yatra One": "YatraOne-Regular.ttf", "Gloock": "RozhaOne-Regular.ttf"}
SERIF = {"Cormorant Garamond", "Playfair Display", "Instrument Serif", "DM Serif Display", "Marcellus", "Cinzel", "Old London",
         "Marcellus SC", "Fraunces", "Cinzel Decorative", "Gloock", "Italiana"}
SCRIPT = {"Pinyon Script", "Great Vibes", "Yellowtail", "Pacifico", "Damion", "Yesteryear", "Old London", "Sedgwick Ave Display"}
HAND = {"Caveat", "Kalam", "Gochi Hand", "Covered By Your Grace"}


HEAVY_TITLE = {"Playfair Display", "Cormorant Garamond"}  # three-font pairings: Postcard 800, Garden serif 700
HEAVY = {"Playfair Display": 800, "Cormorant Garamond": 700, "Caveat": 700, "Oswald": 700, "Cinzel": 700}
ITALIC_WEIGHT = {"Playfair Display": 600}


@lru_cache(maxsize=512)
def _font(family: str, italic: bool, size: int, hindi: bool, heavy: bool = False) -> ImageFont.FreeTypeFont:
    if hindi:
        if family in HINDI_FILES:
            return ImageFont.truetype(str(FONT_DIR / HINDI_FILES[family]), size, layout_engine=ImageFont.Layout.RAQM)
        if family in HAND:
            return ImageFont.truetype(str(FONT_DIR / "Kalam-Bold.ttf"), size, layout_engine=ImageFont.Layout.RAQM)
        if family in SERIF or family in SCRIPT:
            name = "TiroDevanagariHindi-Italic.ttf" if italic else "TiroDevanagariHindi-Regular.ttf"
            return ImageFont.truetype(str(FONT_DIR / name), size, layout_engine=ImageFont.Layout.RAQM)
        return ImageFont.truetype(str(FONT_DIR / "Mukta-Bold.ttf"), size, layout_engine=ImageFont.Layout.RAQM)
    regular, ital, weight = FONT_FILES.get(family, FONT_FILES["Instrument Serif"])
    f = ImageFont.truetype(str(FONT_DIR / (ital if italic and ital else regular)), size)
    if italic and family in ITALIC_WEIGHT:
        weight = ITALIC_WEIGHT[family]
    if heavy and family in HEAVY:
        weight = HEAVY[family]
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except OSError:
            pass
    return f


def font_for(family: str, text: str, size: int, italic: bool = False, heavy: bool = False) -> ImageFont.FreeTypeFont:
    return _font(family, italic, max(8, int(size)), bool(DEVANAGARI.search(text or "")), heavy)


def is_script(family: str) -> bool:
    return family in SCRIPT or family in HAND


def format_when(when: Optional[str]) -> str:
    if not when:
        return ""
    try:
        d = datetime.fromisoformat(when)
    except ValueError:
        return when
    hour = d.strftime("%I").lstrip("0") + (f":{d.minute:02d}" if d.minute else "")
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')} · {hour} {d.strftime('%p').lower()}"


def _tracked(draw, t, font, track=0.0):
    return draw.textlength(t, font=font) + track * max(0, len(t) - 1)


def _wrap(draw, text, font, width, track=0.0):
    def fits(t):
        return _tracked(draw, t, font, track) <= width

    words, lines, cur = text.split(), [], ""
    for w in words:
        while not fits(w) and len(w) > 1:  # a single word wider than the area breaks by letters
            cut = next((i for i in range(len(w) - 1, 0, -1) if fits(w[:i])), 1)
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(w[:cut])
            w = w[cut:]
        test = f"{cur} {w}".strip()
        if fits(test) or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _hex(c: str) -> tuple:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


# Text fitting, mirrored exactly in frontend/src/lib/fit.js. Sizes are fractions of the area width (aw)
# or of the invite width (W, for the readable minimums).
FIT_STEP, FIT_ROUNDS = 0.92, 40
MIN_TITLE, MIN_LINE, MIN_META = 0.058, 0.037, 0.031


def _lh(kind: str, family: str, text: str) -> float:
    hindi = bool(DEVANAGARI.search(text or ""))
    if kind == "title":
        return 1.4 if hindi else 1.25 if is_script(family) else 1.14
    return 1.5 if hindi else 1.3


TRACK, PRE = 0.14, 1.0  # house party details: letter spacing (em) and extra space above them (in gaps)


def _house(v: dict) -> bool:
    return bool(v.get("detail"))


def sentence(text: str) -> str:
    """The one line in sentence case, never all capitals."""
    t = text.strip()
    if sum(c.isupper() for c in t) > 1 and t == t.upper():
        t = t.lower()
    return t[:1].upper() + t[1:]


def _line(v: dict, content: dict) -> str:
    return sentence(content["line"]) if _house(v) else content["line"]


def _metas(v: dict, content: dict, base: float, low: float, heavy: bool, after: bool) -> list:
    """Date and place: capitals; a house party sets them in its details font, wide spaced, a little apart from the line."""
    fam, out = v.get("detail") or v["accent"], []
    for m in (content.get("when"), content.get("where")):
        if m:
            track = TRACK if _house(v) and not DEVANAGARI.search(m) else 0.0
            out.append((m.upper(), fam, False, base, low, v["accent_color"], _lh("meta", fam, m), "meta", heavy and not _house(v),
                        track, _house(v) and after and not out))
    return out


MONO_TRACK = 0.2  # the couple's initials, small and wide spaced above the names


def _mono(v: dict, content: dict, base: float, low: float, heavy: bool) -> list:
    m = content.get("mono")
    if not m:
        return []
    return [(m, v["display"], False, base, low, v["color"], _lh("meta", v["display"], m), "mono", heavy,
             0.0 if DEVANAGARI.search(m) else MONO_TRACK, False)]


def _blessing(v: dict, content: dict, base: float, low: float) -> list:
    b = content.get("blessing")
    return [(b, v["accent"], True, base, low, v["accent_color"], _lh("line", v["accent"], b), "blessing", False, 0.0, False)] if b else []


def _blocks(v: dict, content: dict, area_index: int, n_areas: int, aw: float, W: float):
    """(text, family, italic, base size, minimum size, colour, line height, kind, heavy, tracking, extra space above)"""
    blocks = []
    k = 0.18 if is_script(v["display"]) else 0.14 if v["caps"] else 0.16
    if area_index == 0:
        title = content.get("title") or ""
        title = title.upper() if v["caps"] else title
        blocks += _mono(v, content, 0.38 * k * aw, MIN_META * W, False)
        blocks.append((title, v["display"], False, k * aw, MIN_TITLE * W, v["color"], _lh("title", v["display"], title), "title",
                       v["display"] in HEAVY_TITLE, 0.0, False))
        if content.get("line"):
            blocks.append((_line(v, content), v["accent"], True, 0.52 * k * aw, MIN_LINE * W, v["accent_color"],
                           _lh("line", v["accent"], content["line"]), "line", False, 0.0, False))
        blocks += _blessing(v, content, 0.4 * k * aw, MIN_META * W)
    if n_areas == 1 or area_index == 1:
        # the one line is about half the height of the party name; house party details are clearly smaller again
        blocks += _metas(v, content, (0.29 if _house(v) else 0.52) * k * aw, MIN_META * W, False, bool(blocks))
    return blocks


# Big, bold text for generated looks: the name aims for about three quarters of the invite width.
BOLD_TARGET, BOLD_MAX, BOLD_ROOM, BOLD_WIDTH = 0.75, 0.28, 0.42, 0.84
BOLD_MIN_TITLE, BOLD_MIN_LINE, BOLD_MIN_META, BOLD_META = 0.075, 0.04, 0.04, 0.045
BOLD_LINES = ((1, 0.1), (2, 0.085), (3, 0.075))


def _band_title(measure, v: dict, title: str, iw: float, ih: float) -> float:
    """The party name on a title band: as wide as the band on one line, or two lines when one would be too small."""
    fam, lh = v["display"], _lh("title", v["display"], title)
    one = min(iw / max(1.0, measure.width(title, fam, False, 100, True)) * 100, ih / lh)
    if len(title.split()) < 2:
        return one
    size = ih / (2 * lh)
    while size > 4 and (len(lines := measure.wrap(title, fam, False, size, iw, True)) > 2
                        or max(measure.width(ln, fam, False, size, True) for ln in lines) > iw):
        size *= 0.97
    return one if one >= 0.9 * size else size  # one line unless two lines make the name clearly bigger


def _space_blocks(measure, v: dict, content: dict, space: str, iw: float, ih: float, W: float):
    """Text for a blank space the artwork made: the band takes the name, the details space the rest, a lone panel all of it."""
    title = content.get("title") or ""
    title = title.upper() if v["caps"] else title
    blocks = []
    if space == "band" and title:
        size = _band_title(measure, v, title, iw, ih)
        return [(title, v["display"], False, size, size, v["color"], _lh("title", v["display"], title), "title", True, 0.0, False)]
    size = BOLD_MAX * W
    if space == "panel" and title:
        blocks += _mono(v, content, 0.38 * size, 0.0, True)
        blocks.append((title, v["display"], False, size, 0.0, v["color"], _lh("title", v["display"], title), "title", True, 0.0, False))
    line_size = 0.5 * size if space == "panel" else 1.4 * BOLD_META * W
    if content.get("line"):
        blocks.append((_line(v, content), v["accent"], True, line_size, 0.0, v["accent_color"], _lh("line", v["accent"], content["line"]), "line",
                       not _house(v), 0.0, False))
    blocks += _blessing(v, content, 0.75 * line_size, 0.0)
    meta = 0.56 * line_size if _house(v) else max(BOLD_META * W, 0.52 * size) if space == "panel" else BOLD_META * W * 1.1
    return blocks + _metas(v, content, meta, 0.0, True, bool(blocks))


def _bold_blocks(measure, v: dict, content: dict, area_index: int, n_areas: int, iw: float, W: float):
    blocks = []
    title = content.get("title") or ""
    title = title.upper() if v["caps"] else title
    size = BOLD_MAX * W
    target = min(iw, BOLD_TARGET * W)
    if area_index == 0 and title:
        def fits(sz, k):
            lines = measure.wrap(title, v["display"], False, sz, target, True)
            return len(lines) <= k and all(measure.width(w, v["display"], False, sz, True) <= target for w in title.split()) \
                and max(measure.width(ln, v["display"], False, sz, True) for ln in lines) <= target
        for k, floor in BOLD_LINES:  # fewest lines first, so the name runs wide rather than tall
            size = BOLD_MAX * W
            while size > floor * W and not fits(size, k):
                size *= 0.95
            if fits(size, k) and size >= floor * W:
                break
        blocks += _mono(v, content, 0.38 * size, BOLD_MIN_META * W, True)
        blocks.append((title, v["display"], False, size, BOLD_MIN_TITLE * W, v["color"], _lh("title", v["display"], title), "title", True, 0.0, False))
        if content.get("line"):
            blocks.append((_line(v, content), v["accent"], True, 0.5 * size, BOLD_MIN_LINE * W, v["accent_color"],
                           _lh("line", v["accent"], content["line"]), "line", not _house(v), 0.0, False))
        blocks += _blessing(v, content, 0.36 * size, BOLD_MIN_META * W)
    if n_areas == 1 or area_index == 1:
        if _house(v):
            blocks += _metas(v, content, min(max(MIN_META * W, 0.28 * size), 0.036 * W), MIN_META * W, False, bool(blocks))
        else:
            blocks += _metas(v, content, max(BOLD_META * W, 0.52 * size), BOLD_MIN_META * W, True, bool(blocks))
    return blocks


MOVE_PAD = 0.035  # equal padding around a moved text block (and its panel), in invite widths


def _place_block(L: dict, move: dict, W: float, H: float) -> dict:
    """Name, line and date as one block: its edges travel evenly from margin to margin as the sliders go 0 to 100."""
    p = MOVE_PAD * W
    bw, bh = L["widest"] + 2 * p, L["total"] + 2 * p
    b = move["bounds"]
    x0, y0, w0, h0 = b["x"] / 100 * W, b["y"] / 100 * H, b["w"] / 100 * W, b["h"] / 100 * H
    left = x0 + max(0.0, w0 - bw) * move["fx"]
    top = y0 + max(0.0, h0 - bh) * move["fy"]
    return {**L, "box": (left, top, bw, bh), "top": top + p, "pad_x": p, "iw": L["widest"]}


def area_space(t: dict, i: int) -> Optional[str]:
    """Which designed space an area is, while the text sits where the artwork made room for it (not moved)."""
    if not t.get("spaces") or t.get("move"):
        return None
    return ("band" if i == 0 else "details") if t.get("title_band") else "panel"


def layout_area(measure, v, content, i, n, box, W, H, bold=False, valign="middle", move=None, widen=True, space=None):
    """Shrink in small steps to the readable minimum, then grow the area. Never clips.
    In a designed space the text shrinks as far as needed instead, so it never crosses the space's edge."""
    ax, ay, aw, ah = box
    if space:
        pad = min(0.05 * aw, 0.14 * ah) if space == "band" else 0.07 * min(aw, ah)
        pad_x = pad if space == "band" else max(pad, 0.06 * aw)  # panels keep clear side margins too
        iw, ih, gap = aw - 2 * pad_x, ah - 2 * pad, 0.018 * aw
        blocks = _space_blocks(measure, v, content, space, iw, ih, W)
        scale = 1.0
        for _ in range(FIT_ROUNDS * 2):
            laid, total, widest = [], 0.0, 0.0
            for text, fam, ital, base, low, color, lh, kind, heavy, track, pre in blocks:
                size = base * scale
                lines = measure.wrap(text, fam, ital, size, iw, heavy, track)
                widest = max([widest] + [measure.width(ln, fam, ital, size, heavy, track) for ln in lines])
                laid.append({"lines": lines, "family": fam, "italic": ital, "size": size, "color": color, "step": size * lh,
                             "kind": kind, "heavy": heavy, "track": track, "pre": PRE * gap if pre else 0.0})
                total += size * lh * len(lines) + laid[-1]["pre"]
            total += gap * max(0, len(laid) - 1)
            if total <= ih and widest <= iw + 0.5:
                break
            scale *= 0.96
        return {"box": (ax, ay, aw, ah), "laid": laid, "total": total, "widest": widest,
                "top": ay + pad + (ih - total) / 2, "pad_x": pad_x, "iw": iw, "gap": gap}
    # big text needs a wide area, centred where the calm area is; a look that chose a narrow box keeps it (off the drawings)
    if bold and widen and aw < BOLD_WIDTH * W:
        ax = min(max(ax + aw / 2 - BOLD_WIDTH * W / 2, 0.02 * W), 0.98 * W - BOLD_WIDTH * W)
        aw = BOLD_WIDTH * W
        box = (ax, ay, aw, ah)
    pad_x, pad_y, gap = 0.04 * aw, 0.03 * aw, 0.025 * aw
    iw, ih = aw - 2 * pad_x, ah - 2 * pad_y
    blocks = _bold_blocks(measure, v, content, i, n, iw, W) if bold else _blocks(v, content, i, n, aw, W)
    room = max(ih, BOLD_ROOM * H - 2 * pad_y) if bold else ih  # bold text may grow the area before it shrinks
    scale = 1.0
    for _ in range(FIT_ROUNDS):
        laid, total, widest = [], 0.0, 0.0
        for text, fam, ital, base, low, color, lh, kind, heavy, track, pre in blocks:
            size = max(base * scale, min(base, low))
            lines = measure.wrap(text, fam, ital, size, iw, heavy, track)
            widest = max([widest] + [measure.width(ln, fam, ital, size, heavy, track) for ln in lines])
            laid.append({"lines": lines, "family": fam, "italic": ital, "size": size, "color": color, "step": size * lh,
                         "kind": kind, "heavy": heavy, "track": track, "pre": PRE * gap if pre else 0.0})
            total += size * lh * len(lines) + laid[-1]["pre"]
        total += gap * max(0, len(laid) - 1)
        at_min = all(max(b[3] * scale, min(b[3], b[4])) <= min(b[3], b[4]) + 0.01 for b in blocks)
        if (total <= room and widest <= iw + 0.5) or at_min:
            break
        scale *= FIT_STEP
    if total > ih:  # still too tall at the minimum: the area grows away from its anchored edge, staying on the page
        ah = total + 2 * pad_y
        grow = {"top": 0, "bottom": ah - box[3]}.get(valign, (ah - box[3]) / 2)
        ay = min(max(ay - grow, 0.01 * H), 0.99 * H - ah)
        ih = total
    top = {"top": ay + pad_y, "bottom": ay + pad_y + ih - total}.get(valign, ay + pad_y + (ih - total) / 2)
    L = {"box": (ax, ay, aw, ah), "laid": laid, "total": total, "widest": widest,
         "top": top, "pad_x": pad_x, "iw": iw, "gap": gap}
    return _place_block(L, move, W, H) if move else L


class _PilMeasure:
    def __init__(self, draw):
        self.draw = draw

    def width(self, text, fam, ital, size, heavy=False, track=0.0):
        return _tracked(self.draw, text, font_for(fam, text, size, ital, heavy), track * size)

    def wrap(self, text, fam, ital, size, width, heavy=False, track=0.0):
        return _wrap(self.draw, text, font_for(fam, text, size, ital, heavy), width, track * size)


def layout_json(template: dict, variant: int, content: dict) -> list[dict]:
    """The exact layout the download uses, in units of the invite width, for the live page to draw."""
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    m = _PilMeasure(draw)
    v = template["variants"][variant] if variant < len(template["variants"]) else template["variants"][0]
    areas, W, H = template["text_areas"], 1080, 1920
    out = []
    for i, a in enumerate(areas):
        box = (a["x"] / 100 * W, a["y"] / 100 * H, a["w"] / 100 * W, a["h"] / 100 * H)
        L = layout_area(m, v, content, i, len(areas), box, W, H, template.get("kind") == "custom", template.get("valign", "middle"),
                        template.get("move"), not template.get("text_w"), area_space(template, i))
        u = lambda x: round(x / W, 5)  # noqa: E731
        lines = []
        for b in L["laid"]:
            for j, ln in enumerate(b["lines"]):
                lines.append({"text": ln, "size": u(b["size"]), "step": u(b["step"]), "family": b["family"], "italic": b["italic"],
                              "heavy": b["heavy"], "color": b["color"], "kind": b["kind"], "track": b["track"],
                              "pre": u(b["pre"]) if j == 0 else 0.0,
                              "w": u(m.width(ln, b["family"], b["italic"], b["size"], b["heavy"], b["track"]))})
            if lines:
                lines[-1]["gap_after"] = True
        out.append({"box": [u(x) for x in L["box"]], "top": u(L["top"]), "total": u(L["total"]), "widest": u(L["widest"]),
                    "pad_x": u(L["pad_x"]), "iw": u(L["iw"]), "gap": u(L["gap"]), "lines": lines,
                    "tilt": a.get("tilt") or 0, "plate": a.get("plate")})
    return out


def _draw_area(draw, t, v, content, i, n, box, W, H, area=None):
    L = layout_area(_PilMeasure(draw), v, content, i, n, box, W, H, t.get("kind") == "custom", t.get("valign", "middle"), t.get("move"),
                    not t.get("text_w"), area_space(t, i))
    ax, ay, aw, ah = L["box"]
    y = L["top"]
    if area_space(t, i) and (area or {}).get("plate"):  # a calm details area that needed paper under it
        _paper(draw, (ax, ay, ax + aw, ay + ah), area["plate"], W)
    if t.get("plate") and not t.get("plate_fit"):
        draw.rectangle([ax, ay, ax + aw, ay + ah], fill=_hex(t["plate"]))
    if t.get("plate") and t.get("move"):  # a paper panel hugging the block, equal padding all round
        bx, bw = ax, aw
        _paper(draw, (ax, ay, ax + aw, ay + ah), t["plate"], W)
    elif t.get("plate") and t.get("plate_fit"):
        bw = L["widest"] + 0.14 * aw
        bx = ax if t["align"] == "left" else ax + aw - bw if t["align"] == "right" else ax + (aw - bw) / 2
        draw.rounded_rectangle([bx, y - 0.05 * aw, bx + bw, y + L["total"] + 0.05 * aw], radius=4, fill=_hex(t["plate"]))
    align = "center" if area_space(t, i) else t["align"]  # text in a designed space is always centred
    for b in L["laid"]:
        y += b["pre"]
        tr = b["track"] * b["size"]
        for ln in b["lines"]:
            font = font_for(b["family"], ln, b["size"], b["italic"], b["heavy"])
            w = _tracked(draw, ln, font, tr)
            x = ax + L["pad_x"] if align == "left" else ax + L["pad_x"] + L["iw"] - w if align == "right" \
                else ax + L["pad_x"] + (L["iw"] - w) / 2
            if tr:  # wide letter spacing: each letter where the spaced line puts it, keeping the font's kerning
                for j, ch in enumerate(ln):
                    draw.text((x + draw.textlength(ln[:j], font=font) + j * tr, y + b["step"] / 2), ch, font=font, fill=_hex(b["color"]), anchor="lm")
            else:
                draw.text((x, y + b["step"] / 2), ln, font=font, fill=_hex(b["color"]), anchor="lm")
            y += b["step"]
        y += L["gap"]
    # what was actually drawn (grown area or fitted panel), in percent, for keeping the QR clear of it
    if t.get("plate") and t.get("move"):
        x0, y0, x1, y1 = ax, ay, ax + aw, ay + ah
    elif t.get("plate") and t.get("plate_fit"):
        x0, y0, x1, y1 = bx, L["top"] - 0.05 * aw, bx + bw, L["top"] + L["total"] + 0.05 * aw
    else:
        x0, y0, x1, y1 = ax, min(ay, L["top"]), ax + aw, max(ay + ah, L["top"] + L["total"])
    return {"x": x0 / W * 100, "y": y0 / H * 100, "w": (x1 - x0) / W * 100, "h": (y1 - y0) / H * 100}


def _paper(draw, rect, colour: str, W: float) -> None:
    """A piece of paper laid on the artwork: soft, slightly uneven torn edges and no shadow."""
    import numpy as np
    from PIL import ImageFilter
    x0, y0, x1, y1 = (int(round(v)) for v in rect)
    m = max(4, int(0.012 * W))
    w, h = x1 - x0 + 2 * m, y1 - y0 + 2 * m
    base = Image.new("L", (w, h), 0)
    ImageDraw.Draw(base).rounded_rectangle([m, m, w - m, h - m], radius=0.01 * W, fill=255)
    base = base.filter(ImageFilter.GaussianBlur(0.005 * W))
    rng = np.random.default_rng(w * 7919 + h)  # the same edge every time for the same panel
    noise = Image.fromarray((rng.random((max(2, h // 9), max(2, w // 9))) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    a = np.asarray(base, dtype=float) + (np.asarray(noise, dtype=float) - 128) * 0.9
    mask = Image.fromarray(np.clip((a - 128) * 6 + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.0012 * W))
    draw.bitmap((x0 - m, y0 - m), mask, fill=_hex(colour))


def _mix_dark(c: str) -> tuple:
    rgb = _hex(c)
    return tuple(int(v * 0.82) for v in rgb[:3])


def _footer(draw, W, H):
    font = font_for("DM Mono", "made with emergent", int(W * 0.024))
    text = "made with emergent"
    tw = draw.textlength(text, font=font)
    ph, pw = W * 0.05, tw + W * 0.06
    x0, y0 = (W - pw) / 2, H - ph - W * 0.04
    draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=ph / 2, fill=(244, 239, 228), outline=(21, 19, 15), width=2)
    draw.text((W / 2, y0 + ph / 2), text, font=font, fill=(21, 19, 15), anchor="mm")


def _qr(draw, img, url: str, palette: list[str], areas: list[dict], W: int, H: int, song: bool = True) -> None:
    import qrcode
    dark = min(palette + ["#15130F"], key=lambda c: _lum(c))
    light = max(palette + ["#F4EFE4"], key=lambda c: _lum(c))
    if _contrast(dark, light) < 7:
        dark, light = "#15130F", "#F4EFE4"
    q = qrcode.QRCode(border=2, box_size=6, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(url)
    q.make(fit=True)
    code = q.make_image(fill_color=_hex(dark), back_color=_hex(light)).convert("RGB").resize((190, 190), Image.NEAREST)
    font = font_for("DM Mono", "scan", 17)
    lines = ["scan to RSVP and", "hear the song"] if song else ["scan to open", "and RSVP"]
    pw, ph, pad = 230, 190 + 64, 20
    y0 = H - 110 - ph
    def overlap_at(x0, y0):
        tot = 0.0
        for a in areas:
            ax0, ax1 = a["x"] / 100 * W, (a["x"] + a["w"]) / 100 * W
            ay0, ay1 = a["y"] / 100 * H, (a["y"] + a["h"]) / 100 * H
            tot += max(0, min(x0 + pw, ax1) - max(x0, ax0)) * max(0, min(y0 + ph, ay1) - max(y0, ay0))
        return tot
    # whichever bottom corner is clear of the text; if the text spans both, the clearer top corner
    corners = [(W - pw - 44, H - 110 - ph), (44, H - 110 - ph)]
    x0, y0 = min(corners, key=lambda c: overlap_at(*c))
    if overlap_at(x0, y0) > 0:
        x0, y0 = min([(W - pw - 44, 44), (44, 44)] + corners, key=lambda c: overlap_at(*c))
    draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=18, fill=_hex(light))
    img.paste(code, (int(x0 + (pw - 190) / 2), int(y0 + pad - 10)))
    for i, ln in enumerate(lines):
        draw.text((x0 + pw / 2, y0 + 190 + 10 + 22 * i + 11), ln, font=font, fill=_hex(dark), anchor="mm")


def render_tall(art: bytes, template: dict, variant: int, content: dict,
                qr_url: Optional[str] = None, palette: Optional[list] = None) -> bytes:
    img = Image.open(io.BytesIO(art)).convert("RGB").resize((1080, 1920))
    draw = ImageDraw.Draw(img)
    v = template["variants"][variant] if variant < len(template["variants"]) else template["variants"][0]
    areas = template["text_areas"]
    drawn = []
    for i, a in enumerate(areas):
        box = (a["x"] / 100 * 1080, a["y"] / 100 * 1920, a["w"] / 100 * 1080, a["h"] / 100 * 1920)
        tilt = (a.get("tilt") or 0) if area_space(template, i) else 0
        if not tilt:
            drawn.append(_draw_area(draw, template, v, content, i, len(areas), box, 1080, 1920, a))
            continue
        # a tilted band: draw its text on a clear layer and turn it about the band's centre (clockwise is positive)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        drawn.append(_draw_area(ImageDraw.Draw(layer), template, v, content, i, len(areas), box, 1080, 1920, a))
        layer = layer.rotate(-tilt, resample=Image.BICUBIC, center=(box[0] + box[2] / 2, box[1] + box[3] / 2))
        img.paste(layer, (0, 0), layer)
        draw = ImageDraw.Draw(img)
    _footer(draw, 1080, 1920)
    if qr_url:
        _qr(draw, img, qr_url, palette or [], drawn, 1080, 1920, content.get("song", True))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def dominant_color(art: bytes) -> str:
    img = Image.open(io.BytesIO(art)).convert("RGB").resize((90, 160))
    pal = img.quantize(colors=5).convert("RGB").getcolors(90 * 160)
    r, g, b = max(pal)[1]
    return f"#{r:02x}{g:02x}{b:02x}"


def _lum(hex_color: str) -> float:
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _hex(hex_color)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def render_og(art: bytes, template: dict, variant: int, title: str, line: str, bg: str, when: str = "") -> bytes:
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), _hex(bg))
    # the artwork shows the text where the host placed it, as on the invite
    styled = render_tall(art, template, variant, {"title": title, "line": line, "when": when})
    panel = Image.open(io.BytesIO(styled)).convert("RGB").resize((354, 630))
    img.paste(panel, (0, 0))
    draw = ImageDraw.Draw(img)
    v = template["variants"][variant] if variant < len(template["variants"]) else template["variants"][0]
    ink = (21, 19, 15) if _contrast(bg, "#15130F") >= _contrast(bg, "#F4EFE4") else (244, 239, 228)
    x0, width = 420, W - 420 - 70
    shown = title.upper() if v["caps"] else title
    size = 96
    font = font_for(v["display"], shown, size)
    lines = _wrap(draw, shown, font, width)
    while len(lines) > 3 and size > 40:
        size -= 8
        font = font_for(v["display"], shown, size)
        lines = _wrap(draw, shown, font, width)
    line = sentence(line) if line and _house(v) else line
    lf = font_for(v["accent"], line or "", 40, True)
    llines = _wrap(draw, line, lf, width)[:2] if line else []
    total = size * 1.0 * len(lines) + (30 + 48 * len(llines) if llines else 0)
    y = (H - total) / 2
    for ln in lines:
        draw.text((x0, y + size / 2), ln, font=font, fill=ink, anchor="lm")
        y += size
    y += 30
    for ln in llines:
        draw.text((x0, y + 24), ln, font=lf, fill=ink, anchor="lm")
        y += 48
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()
