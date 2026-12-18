import asyncio
import base64
import hashlib
import io
import itertools
import json
import logging
import os
import re
import secrets
import shutil
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal, Optional

import numpy as np
import requests
from fastapi import APIRouter, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from PIL import Image
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from emergentintegrations.llm.chat import ImageContent, LlmChat, UserMessage
from hosts import optional_user
from invites import client_ip, sha
from textstyle import (house_order, house_variants, MIN_CONTRAST, analyse_spot, bg_extremes, busyness, compute_style_meta, panel_colour,
                       pixels, spot_box, worst_contrast)
from pins import MAX_UPLOAD, MESSAGES, PinError, download_pin_image, fetch_pin_image, resolve_pin_id, to_jpeg
from render import _contrast
from storage import APP_NAME, put_object
from templates_seed import IMAGE_RULES

logger = logging.getLogger(__name__)

PIN_CACHE = Path("/tmp/knock_pin_cache")
REF_DIR = Path("/tmp/knock_inspo_refs")
DEBUG_DIR = Path("/tmp/knock_inspo_failed")
PIN_CACHE.mkdir(exist_ok=True)
REF_DIR.mkdir(exist_ok=True)
MAX_SOURCES = 3
MAX_ROUNDS = 2
RETRIES = 1  # one automatic retry per option
REMAKES = 2  # extra goes when a take is too close to another option
MAX_GEN_PER_ACCOUNT = 5  # invites with new artwork per signed-in account per day
MAX_GEN_PER_CONNECTION = 40  # abuse ceiling per internet connection; never what an ordinary visitor meets
MAX_ANALYSES_PER_DAY = 60  # reading references, per connection
DEFAULT_DAILY_BUDGET = 200  # whole app, per day; the owner can change it in the studio
CAPS = {
    "signin": "sign in to make your own look",
    "account": f"You've made new artwork for {MAX_GEN_PER_ACCOUNT} invites today. Come back tomorrow, or pick a preset.",
    "budget": "We've made a lot of invites today. New artwork is back tomorrow, and presets are open now.",
    "rounds": "You've used both rounds of new artwork for this invite. Pick one of the options you have, or a preset.",
}
GEN_MODEL = "gemini-3.1-flash-image-preview"  # the fast painter: about 8 s an option
VISION = ("anthropic", "claude-sonnet-5-5")
INK, PAPER = "#15130F", "#F4EFE4"
DEFAULT_AREA = {"x": 14, "y": 32, "w": 72, "h": 36}
FONT_SETS = {
    "storybook": [("Cormorant Garamond", "Cormorant Garamond", False), ("Playfair Display", "Playfair Display", False), ("Marcellus", "Instrument Serif", True)],
    "elegant": [("Pinyon Script", "Marcellus", False), ("Great Vibes", "Cinzel", False), ("Pinyon Script", "Cormorant Garamond", False)],
    "bold": [("Anton", "Instrument Serif", True), ("Archivo Black", "Playfair Display", True), ("Bebas Neue", "Yellowtail", True)],
    "retro": [("Alfa Slab One", "Playfair Display", True), ("Archivo Black", "DM Serif Display", True), ("Bebas Neue", "Damion", True)],
    "handmade": [("Caveat", "Caveat", False), ("Kalam", "Kalam", False), ("Gochi Hand", "Gochi Hand", False)],
    "classic": [("Playfair Display", "Playfair Display", False), ("Cormorant Garamond", "Cormorant Garamond", False), ("Marcellus", "Cormorant Garamond", True)],
}

_hits: dict[str, deque] = defaultdict(deque)


def allow(key: str, limit: int, window: int) -> bool:
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def b64(img: bytes, longest: int = 1024) -> str:
    return base64.b64encode(to_jpeg(img, longest)).decode()


def parse_json(text: str) -> dict:
    return json.loads(re.search(r"\{.*\}", text, re.S).group(0))


async def ask_json(prompt: str, files: list) -> dict:
    """A garbled or cut-off reply from the vision model is asked again once instead of failing the attempt."""
    for i in range(2):
        reply = await vision_chat().send_message(UserMessage(text=prompt, file_contents=files))
        try:
            data = parse_json(reply)
            if isinstance(data, dict):
                return data
        except (AttributeError, ValueError):
            pass
        logger.warning("vision reply was not readable JSON (try %d): %s", i + 1, str(reply)[:120])
    raise ValueError("the artwork check reply could not be read")


# ---------- colour ----------
def _lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def distinct_palette(images: list[bytes], n: int = 5) -> list[str]:
    """Five clearly different colours. Vivid accents (a lantern's gold glow) win over muddy averages."""
    pool = []
    for raw in images:
        img = Image.open(io.BytesIO(raw)).convert("RGB").resize((200, 200))
        q = img.quantize(colors=12, method=Image.Quantize.MEDIANCUT)
        pal = q.getpalette()
        for count, i in q.getcolors():
            pool.append((np.array(pal[i * 3:i * 3 + 3], dtype=float), count / 40000 / len(images)))
    rgbs = np.array([p[0] for p in pool])
    weights = np.array([p[1] for p in pool])
    labs = _lab(rgbs)
    chroma = np.hypot(labs[:, 1], labs[:, 2])
    score = np.sqrt(weights) * (1 + chroma / 35)
    chosen = [int(np.argmax(weights))]
    while len(chosen) < n:
        d = np.min(np.linalg.norm(labs[:, None, :] - labs[chosen][None, :, :], axis=-1), axis=1)
        cand = score * np.minimum(d, 60)
        cand[chosen] = -1
        cand[d < 14] = -1
        if cand.max() <= 0:
            break
        chosen.append(int(np.argmax(cand)))
    return [f"#{int(r):02x}{int(g):02x}{int(b):02x}" for r, g, b in rgbs[chosen]]


def area_colour(art: bytes, area: dict) -> str:
    img = Image.open(io.BytesIO(art)).convert("RGB")
    w, h = img.size
    box = (int(area["x"] / 100 * w), int(area["y"] / 100 * h),
           int((area["x"] + area["w"]) / 100 * w), int((area["y"] + area["h"]) / 100 * h))
    r, g, b = np.asarray(img.crop(box), dtype=float).reshape(-1, 3).mean(0)
    return f"#{int(r):02x}{int(g):02x}{int(b):02x}"


def default_text(art: bytes, area: dict, mood: str, occasion: str = "house_party") -> tuple[dict, list[dict], Optional[str], Optional[float]]:
    """The editor's default text style for a new look, so the option tile shows exactly that.
    The text box is tried at every calm height of the artwork first, judged exactly as the editor judges it;
    the panel goes on only when no position reaches the contrast limits."""
    pairs = [p[1:] for p in house_order(mood)]
    rgb, gray, palette = pixels(art)
    first = None
    for text_w in (None, 72, 62, 52):  # full width first, then narrower boxes that fit between busy edges
        tpl = {"kind": "custom", "text_areas": [area], "variants": [{"display": pairs[0][0]}], "text_w": text_w}
        meta = compute_style_meta(art, tpl)
        f = meta["slider"]
        x0, y0 = f["start"]["x"], f["start"]["y"]
        spots = [(x0, y0)] + sorted(((x, y) for x in (50, 0, 100) for y in range(0, 101, 5)),
                                    key=lambda p: busyness(gray, spot_box(f, *p)))
        for x, y in spots:
            spot = analyse_spot(rgb, gray, palette, meta, x, y, tpl)
            first = first or (spot, None)
            if not spot["panel_needed"] and spot["colours"]:
                logger.info("inspo text: plain at %s,%s width %s (busy %s)", x, y, f["w"], spot["busy"])
                break
        else:
            continue
        break
    else:
        spot, text_w = first
        logger.info("inspo text: no calm position reaches the contrast limits; using a panel")
    panel = spot["panel_needed"] or not spot["colours"]
    colour = (spot["panel_colours"] if panel else spot["colours"])[0]["hex"]
    variants = house_variants(mood, colour, colour, occasion)  # each occasion keeps its own font pairings
    return {k: round(v, 1) for k, v in spot["box"].items()}, variants, spot["panel"] if panel else None, text_w


def text_colours(bg: str, palette: list[str]) -> tuple[str, str, Optional[str]]:
    """The colour that stands out most (name needs 7:1); if nothing does, ink on a soft palette panel."""
    ranked = sorted(palette + [PAPER], key=lambda c: _contrast(bg, c), reverse=True)
    if _contrast(bg, ranked[0]) < 7:
        from textstyle import panel_colour
        return INK, INK, panel_colour(palette)
    return ranked[0], ranked[0], None


# ---------- vision ----------
def vision_chat() -> LlmChat:
    return LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                   system_message="You are a precise art director. You answer with JSON only.").with_model(*VISION)


def _items(v, limit=8) -> list[str]:
    out = []
    for x in v or []:
        x = x.get("name") or x.get("item") or "" if isinstance(x, dict) else x  # the vision reply sometimes nests items
        x = re.sub(r"\s+", " ", str(x)).strip()[:40]
        if x and x.lower() not in [o.lower() for o in out]:
            out.append(x)
    return out[:limit]


LETTERING = re.compile(r"\b(letter\w*|text\w*|typograph\w*|headline\w*|words?|fonts?|logos?|slogans?|titles?|captions?)\b", re.I)
# people in the references never become part of the artwork: the setting, flowers and style do
PEOPLE = re.compile(r"\b(people|person|persons|guests?|dancers?|dancing|bride\w*|groom\w*|couple|man|men|woman|women|girls?|boys?|"
                    r"child\w*|kids?|faces?|figures?|hands?|musicians?|players?|crowd|family|portraits?|suits?|tuxedos?|gowns?|veils?|saris?|sarees?|lehengas?|sherwanis?|outfits?)\b", re.I)


MASS = re.compile(r"\b(foliage|greenery|confetti|bunting|garland|lace|ivy|moss|grass|smoke|mist|glitter|stars?)\b", re.I)


def is_many(item: str) -> bool:
    """Plural or mass elements (marigold garlands, white flowers, foliage) may appear many times; one-offs (a chandelier) may not."""
    last = item.strip().split()[-1].lower() if item.strip() else ""
    return bool(MASS.search(item)) or (last.endswith("s") and not last.endswith(("ss", "us", "is")))


def no_people(text: str) -> str:
    """People never come through into the description of the artwork either."""
    return re.sub(r"\s{2,}", " ", PEOPLE.sub("", text)).strip(" ,")


FIRE = re.compile(r"\b(sacred fire|havan|agni|bonfire|fire pit|fire|flames?|burning)\b", re.I)


def no_fire(item: str) -> str:
    """A wedding canopy with fire becomes a wedding canopy with flowers; fire is never offered as a pill."""
    return re.sub(r"\bflowers( and flowers)+\b", "flowers", FIRE.sub("flowers", item))


def no_lettering(items: list[str]) -> list[str]:
    """Lettering is never an element of the artwork; the invite's own text goes on top."""
    return list(dict.fromkeys(no_fire(i) for i in items if not LETTERING.search(i) and not PEOPLE.search(i)))


async def write_brief(refs: list[bytes]) -> dict:
    n = len(refs)
    prompt = (
        f"You are looking at {n} reference image{'s' if n > 1 else ''} side by side (Reference 1 to {n}) for a party invitation background. "
        "Compare them and write a structured brief. Reply with JSON only:\n"
        '{"keep": [elements that appear in most or all references, short nouns, max 5], '
        '"decorations": [smaller details that appear in at least two references, max 5], '
        '"drop": [notable things that appear in only one reference, max 6], '
        '"medium": "medium and finish in a few words, e.g. painterly storybook illustration with crayon texture", '
        '"composition": "the composition they share, e.g. symmetrical, framed by an arch, open sky in the middle", '
        '"setting": "the place they show, in a few plain words, e.g. a pink haveli room and a flower mandap", '
        '"mood": "three or four words", "has_people": true if any reference shows people, figures, guests, a bride or groom or dancers, else false, '
        '"palette": [5 distinct hex colours that define the look: the main ground colours plus the accent colours that stand out, '
        'such as the warm glow of lights. Not an average. e.g. "#2a1f4e"]}\n'
        + ("With only one reference: keep = its main elements, decorations = its smaller details, drop = []. " if n == 1 else "")
        + "Ignore any text, lettering, headlines, typography, logos, watermarks and all people: never list people, figures, guests, "
        "dancers, a bride or groom, hands or faces as elements. Take only the setting, architecture, colours, flowers, objects and "
        "art style from them. "
        "Never list them as elements "
        "(a headline area may be described as a plain panel). Describe the medium exactly as it is, e.g. cut-out paper collage "
        "if the references are collages; never call a collage a painting. Use plain everyday words."
    )
    files = [ImageContent(image_base64=b64(r)) for r in refs]
    data = await ask_json(prompt, files)
    keep = no_lettering(_items(data.get("keep"), 5))
    if not keep:
        raise ValueError("empty brief")
    return {"keep": keep, "decorations": no_lettering(_items(data.get("decorations"), 5)), "drop": no_lettering(_items(data.get("drop"), 6)),
            "medium": no_people(str(data.get("medium", "")))[:140], "composition": no_people(str(data.get("composition", "")))[:160],
            "mood": str(data.get("mood", ""))[:60], "setting": no_people(str(data.get("setting", "")))[:120], "has_people": bool(data.get("has_people")),
            "palette": [c.lower() for c in data.get("palette", []) if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c))][:5]}


def merge_palette(suggested: list[str], measured: list[str]) -> list[str]:
    """Vision-picked colours first (they include accents), topped up with measured ones; all clearly distinct."""
    out = []
    for c in suggested + measured:
        lab = _lab(np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)]], dtype=float))[0]
        if all(np.linalg.norm(lab - _lab(np.array([[int(o[i:i + 2], 16) for i in (1, 3, 5)]], dtype=float))[0]) > 12 for o in out):
            out.append(c)
        if len(out) == 5:
            break
    return out


# ---------- the takes ----------
# Option A stays true to the references. Every other take is planned to differ on these five points.
POINTS = ("background", "lead_colour", "scale", "text_area", "medium")
BACKGROUNDS = ["dark", "light", "flat colour"]
SCALES = ["many small", "few large"]
TEXT_AREAS = ["centre", "top third", "bottom third"]
STYLE_ONLY = re.compile(r"\b(background|colou?rs?|accents?|panel|block|space|texture|imagery|style|tones?)\b", re.I)
MIX = "even mix"
TINY = re.compile(r"sparkl|star|confetti|glitter|dots?\b|squiggle|doodle", re.I)


def _hex_lab(c: str) -> np.ndarray:
    return _lab(np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)]], dtype=float))[0]


def nearest(palette: list[str], c: str) -> str:
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", c or ""):
        return palette[0]
    lab = _hex_lab(c.lower())
    return min(palette, key=lambda p: float(np.linalg.norm(_hex_lab(p) - lab)))


def media_opts(media: list[str]) -> list[str]:
    return [media[0], media[1], MIX] if len(media) >= 2 else ["same"]


def _pick(v, opts: list[str]) -> str:
    v = re.sub(r"\s+", " ", str(v or "")).lower().strip()
    return next((o for o in opts if v == o.lower()), next((o for o in opts if v and (v in o.lower() or o.lower() in v)), opts[0]))


def norm_profile(d: dict, palette: list[str], media: list[str]) -> dict:
    return {"background": _pick(d.get("background"), BACKGROUNDS), "lead_colour": nearest(palette, str(d.get("lead_colour") or "")),
            "scale": _pick(d.get("scale"), SCALES), "text_area": _pick(d.get("text_area"), TEXT_AREAS),
            "medium": _pick(d.get("medium"), media_opts(media))}


def matches(a: dict, b: dict) -> int:
    return sum(a[k] == b[k] for k in POINTS)


def flip(a: dict, palette: list[str], media: list[str]) -> dict:
    """The opposite take on every point, as the host described it."""
    light = [c for c in palette if _hex_lab(c)[0] > 70]
    dark = [c for c in palette if _hex_lab(c)[0] < 30]
    bg = {"dark": "light" if light else "flat colour", "light": "dark" if dark else "flat colour",
          "flat colour": "dark" if dark else "light"}[a["background"]]
    lab = _hex_lab(a["lead_colour"])
    pool = [c for c in palette if c != a["lead_colour"] and 25 < _hex_lab(c)[0] < 85] or [c for c in palette if c != a["lead_colour"]] or palette
    lead = max(pool, key=lambda c: float(np.linalg.norm(_hex_lab(c) - lab)))
    opts = media_opts(media)
    medium = opts[0] if len(opts) == 1 else (opts[0] if a["medium"] == opts[1] else opts[1])
    return {"background": bg, "lead_colour": lead, "scale": SCALES[1 - SCALES.index(a["scale"])],
            "text_area": "top third" if a["text_area"] == "centre" else "centre", "medium": medium}


def _all_takes(palette: list[str], media: list[str]) -> list[dict]:
    ranked = sorted(palette, key=lambda c: _hex_lab(c)[0])
    blends = {"dark": ranked[0], "light": ranked[-1]}  # a lead colour the same tone as the ground would not show
    return [{"background": bg, "lead_colour": lead, "scale": sc, "text_area": ta, "medium": md}
            for bg, lead, sc, ta, md in itertools.product(BACKGROUNDS, palette, SCALES, TEXT_AREAS, media_opts(media))
            if blends.get(bg) != lead]


def _score(t: dict, others: list[dict]) -> tuple[int, int, int]:
    """Fewest shared points; on a tie, share least with the first option, since images drift back toward the references."""
    m = [matches(t, o) for o in others] or [0]
    return max(m), sum(m), m[0]


def plan_take(others: list[dict], palette: list[str], media: list[str]) -> dict:
    """The combination that shares the fewest points with every take made so far."""
    if len(others) == 1:
        return flip(others[0], palette, media)
    return min(_all_takes(palette, media), key=lambda t: _score(t, others))


def plan_pair(others: list[dict], palette: list[str], media: list[str]) -> list[dict]:
    """Two new takes planned together, so they differ from each other and from every earlier option."""
    cands = sorted(_all_takes(palette, media), key=lambda t: _score(t, others))[:400]
    best, score = None, None
    for i, c in enumerate(cands):
        sc = _score(c, others)
        if score and sc[0] > score[0]:
            break
        for d in cands[i + 1:]:
            sd = _score(d, others + [c])
            k = (max(sc[0], sd[0]), sc[1] + sd[1], sc[2] + sd[2])
            if score is None or k < score:
                best, score = [c, d], k
    return best


def pick_items(keep: list[str], decorations: list[str], i: int) -> tuple[list[str], list[str]]:
    """Each take gets its own selection of the host's items; they don't all have to share every one."""
    objs = [k for k in keep if not STYLE_ONLY.search(k)] or keep
    if len(objs) >= 3:
        objs = [x for j, x in enumerate(objs) if j != (len(objs) - 1 - i) % len(objs)]
    n = len(decorations)
    deco = [decorations[(j + i) % n] for j in range(0, n, 2)] if n >= 2 else list(decorations)
    return objs, deco


LAYOUTS = {
    "band": ("exactly ONE title band plus ONE details area, and no other blank shapes. The title band: a plain flat strip of "
             "one solid colour, at least 70% of the page width and about 10% of the page height, tall enough for a large party "
             "name; it may be a torn paper strip or a slightly tilted tape. The details area: a plain flat panel of one solid "
             "colour, at least 60% of the page width and 16% of the page height, big enough for four lines of text. Both "
             "completely blank, with nothing on them"),
    "panel": ("exactly ONE main panel and no other blank shapes: a plain flat card of one solid colour, at least 65% of the "
              "page width and 26% of the page height, big enough for the party name plus four lines of text. Completely blank, "
              "with nothing on it"),
}
WHERE = {"centre": "in the middle of the page", "top third": "in the top third of the page", "bottom third": "in the bottom third of the page"}


def take_text(t: Optional[dict], brief: dict, palette: list[str], keep: list[str], layout: str = "band") -> str:
    media = brief.get("ref", {}).get("media", [])
    spaces = f"Text spaces: {LAYOUTS[layout]}."
    if t is None:
        lean = (f"Lean clearly on {media[0]}: most of the image made that way, with only one or two small pieces of {media[1]}. "
                if len(media) >= 2 else "")
        return ("Option A, true to the references: the closest match to their overall look: the same background tone, the same "
                f"mix of techniques, the same density of items and the same kind of layout ({brief['composition']}). {lean}"
                f"{spaces} Put them where the references put their headline.")
    ranked = sorted(palette, key=lambda c: _hex_lab(c)[0])
    mids = [c for c in ranked[1:-1] if c != t["lead_colour"]] or [t["lead_colour"]]
    bg = {"dark": f"dark, close to {ranked[0]}, like black paper or a night sky",
          "light": f"light, close to {ranked[-1]}, bright and airy",
          "flat colour": f"ONE flat colour, {mids[0]}, filling the page edge to edge, with no scene or texture behind the items"}[t["background"]]
    scale = {"many small": "many small items scattered around the page, each one a different object",
             "few large": f"only two or three objects in the whole picture ({', '.join('one ' + k for k in keep[:3])}), big and bold, "
                          "cropped by the page edges where it looks natural; nothing else except tiny sparkles or marks"}[t["scale"]]
    if t["medium"] == MIX:
        medium = f"an even mix of {media[0]} and {media[1]}"
    elif len(media) >= 2:
        other = media[1] if t["medium"] == media[0] else media[0]
        medium = f"{t['medium']} only, everything made that way; no {other} at all"
    else:
        medium = brief["medium"] or "the references' medium"
    return ("A new take: same brief and palette, a different picture. It must not look like another option with a panel added.\n"
            f"Background: {bg}.\nLead colour: {t['lead_colour']} dominates the items and accents; the other palette colours are only small touches.\n"
            f"Scale: {scale}.\n{spaces} Put them {WHERE[t['text_area']]}, on a calm part of the artwork.\nMedium: {medium}.")


def gen_prompt(brief: dict, keep: list[str], decorations: list[str], palette: list[str], take: str) -> str:
    deco = (f"Small secondary decorations (these may appear a few times): {', '.join(decorations)}.\n"
            if decorations else "No extra decorations.\n")
    return (
        "Create ONE new original artwork: the background of a party invitation, tall portrait 9:16.\n"
        "The attached images are style references only. Match their palette and feeling so the new image clearly belongs with them, "
        "but compose a new image. Do not copy or trace any single reference.\n"
        + (f"Main elements, exactly ONE of each, never two of the same: {', '.join('one ' + k for k in keep if not is_many(k))}.\n"
           if any(not is_many(k) for k in keep) else "")
        + (f"Main elements that may repeat naturally: {', '.join(k for k in keep if is_many(k))}.\n" if any(is_many(k) for k in keep) else "")
        + f"{deco}"
        "Use only the listed elements. Nothing else: no other objects, people, characters, animals, furniture, borders, frames, "
        "light effects or patterns that are not listed.\n"
        + (f"Do not include: {', '.join(brief['drop'])}.\n" if brief.get("drop") else "")
        + take + "\n"
        + "The references contain headlines, words and logos. Do not reproduce any of them, not even partly: no letters, words "
          "or numbers anywhere.\n"
        + f"Stay within the references' techniques: {brief['medium']}.\n"
        f"Palette: {', '.join(palette)}. Mood: {brief['mood']}.\n\n{IMAGE_RULES}"
    )


async def ref_profile(refs: list[bytes], palette: list[str]) -> dict:
    """How the references look on the five points, so option A can be predicted and the others planned against it."""
    prompt = ("These are reference images for a party invitation, side by side. Reply with JSON only: "
              '{"media": [the two most different techniques used across them, e.g. "white line drawing" and "photo cut-out collage"; '
              "one item if they all use a single technique], "
              '"per_ref": [for each reference in order, the one item of media it uses most], '
              '"background": "dark", "light" or "flat colour" (their usual ground), '
              '"lead_colour": hex of their lead colour: the colour that dominates the items and accents, not counting the background, '
              '"scale": "many small" if many small items are scattered around, "few large" if two or three large items, '
              '"text_area": "centre", "top third" or "bottom third", where their headline usually sits}')
    data = await ask_json(prompt, [ImageContent(image_base64=b64(r, 768)) for r in refs])
    media = [m for m in _items(data.get("media"), 2) if not LETTERING.search(m)]
    per_ref = [_pick(m, media) if media else "same" for m in (data.get("per_ref") or [])][:len(refs)]
    return {"media": media, "per_ref": per_ref, **norm_profile(data, palette, media)}


async def check_art(art: bytes, keep: list[str], decorations: list[str], palette: list[str], media: list[str]) -> dict:
    prompt = (
        "Check this generated invitation background against its brief.\n"
        f"Must include: {', '.join(keep)}. Allowed decorations: {', '.join(decorations) or 'none'}.\n"
        "Reply with JSON only: {"
        '"keep_missing": [required elements that are absent], '
        '"extras": [prominent, clearly separate objects or characters that are neither required nor allowed. '
        'Do NOT count natural parts of a listed element (railings or steps of a pavilion, clouds in a sky, the glow of lanterns, '
        'more of the same listed object) or small ambient details], '
        '"spaces": [every blank plain shape made for text (bands, strips, tapes, panels, cards, labels), each '
        '{"kind": "title band" for a long strip or "main panel" for a card, "cx": centre x %, "cy": centre y %, '
        '"w": its own width in % of the image width, "h": its own height in % of the image height, measured along the shape, '
        '"tilt": degrees the shape is turned, positive clockwise, 0 if straight}], '
        '"empty_area": {"x": left %, "y": top %, "w": width %, "h": height %} of the largest calm empty area outside those spaces, '
        '"warped": true if anything is melted, warped or malformed, '
        '"letters": true if ANY letters, words, numbers or letter-like marks appear anywhere, even tiny or partial, '
        '"panel": {"present": true if there is one large plain flat panel or card with nothing on it, "x": left %, "y": top %, '
        '"w": width %, "h": height %} of that plain panel, or {"present": false}, '
        f'"font_mood": one of {list(FONT_SETS)} that suits the artwork, '
        '"name": "two or three plain words naming what makes this picture different: its background or lead colour plus its medium or main object, like Midnight doodles or Red cup pop", '
        '"counts": {each main element: how many times it appears in the picture, counting cropped and partly hidden ones}, '
        '"objects": the total number of separate objects (glasses, bottles, cups, fruit, disco balls and the like), '
        'ignoring sparkles, stars and tiny marks, '
        '"repeated": [main elements that appear more than once], '
        '"background": "dark", "light" or "flat colour" (one flat colour fill with no scene or texture behind), '
        '"lead_colour": hex of the lead colour: the colour that dominates the items and accents, not counting the background, '
        '"scale": "many small" if many small items are scattered around, "few large" if two or three large items, '
        '"text_area": "centre", "top third" or "bottom third", where the calm empty area for text is, '
        f'"medium": one of {media_opts(media)}, the technique it leans on, '
        '"note": "one short plain sentence naming what is off, or empty"}'
    )
    data = await ask_json(prompt, [ImageContent(image_base64=b64(art))])
    missing, extras = _items(data.get("keep_missing"), 5), _items(data.get("extras"), 5)
    single = [k for k in keep if not is_many(k)]  # only one-off elements count as repeated
    repeated = [x for x in _items(data.get("repeated"), 5) if any(x.lower() in k.lower() or k.lower() in x.lower() for k in single)]
    counts = data.get("counts") if isinstance(data.get("counts"), dict) else {}
    repeated += [k for k, c in counts.items() if isinstance(c, (int, float)) and c > 1 and k not in repeated
                 and any(k.lower() in x.lower() or x.lower() in k.lower() for x in single)]
    panel = panel_area(data.get("panel"))
    spaces, space_note = text_spaces(data.get("spaces"), clean_area(data.get("empty_area"), None))
    ok = (not missing and not extras and not repeated and not data.get("warped") and not data.get("letters") and bool(spaces))
    return {"pass": ok, "missing": missing, "extras": extras, "repeated": repeated, "letters": bool(data.get("letters")), "panel": panel,
            "profile": norm_profile(data | ({"scale": "few large" if data["objects"] <= 4 else "many small"}
                                            if isinstance(data.get("objects"), (int, float)) else {}), palette, media),
            "area": panel or clean_area(data.get("empty_area")), "spaces": spaces, "space_note": space_note,
            "font_mood": data.get("font_mood") if data.get("font_mood") in FONT_SETS else "storybook",
            "name": short_name(str(data.get("name") or "")),
            "note": str(data.get("note") or "")[:160]}


# ---------- weddings: one framed composition around an open centre, never painted text boxes ----------
WEDDINGS = {"indian_wedding", "us_wedding"}
WEDDING_TAKES = {
    "band": ("a frame: the kept elements form one ornamental frame or border that runs around the page, heavier at the top "
             "(an arch, a canopy or a garland swag), down both sides and along the base, all joined into one piece"),
    "panel": ("a scene: the references' own setting seen through its own architecture, an arch, doorway, mandap canopy or window "
              "framing the page, with the kept elements set into that scene along the edges and the base"),
}


def wedding_prompt(brief: dict, keep: list[str], decorations: list[str], palette: list[str], layout: str) -> str:
    setting = brief.get("setting") or "the setting shown in the references"
    return (
        "Create ONE original wedding invitation artwork, tall portrait 9:16, filling the frame edge to edge.\n"
        f"The attached images are the host's references. Stay close to them: the same setting ({setting}), the same subjects, "
        "the same colours and the same art style. This is a fresh take on those same pictures, not a new subject or place. "
        "Do not copy any single reference exactly. No new settings such as forest paths, garden walks, beaches or skylines "
        "unless the references show them.\n"
        f"Style, followed exactly: {brief['medium']}. Every part of the picture is made in that style and finish. "
        "No flat vector shapes, no cartoon colour fills, no clip-art and no stickers.\n"
        f"Built from these elements: {', '.join(keep)}."
        + (f" Small details: {', '.join(decorations)}." if decorations else "") + "\n"
        f"Composition: {WEDDING_TAKES[layout]}. Compose it like a real printed invitation: everything belongs to one connected "
        "composition around ONE open centre. Nothing floats loose or is scattered over an empty background.\n"
        "The open centre: about 60% of the page width and 35 to 45% of its height, in the middle of the page. It is a calm "
        "stretch of the picture itself: plain paper, pale sky, the plain inside of an arch or frame, or a plain wall, with only "
        "the soft texture of the medium.\n"
        "Never paint any box, bar, band, strip, banner, ribbon scroll, label, card, plaque, panel or blank rectangle for text.\n"
        "No people at all: no figures, faces, hands or silhouettes, no bride, groom or guests. No fire or flames.\n"
        + (f"Do not include: {', '.join(brief['drop'])}.\n" if brief.get("drop") else "")
        + "No letters, words or numbers anywhere, not even partly.\n"
        f"Palette: {', '.join(palette)}. Mood: {brief['mood']}.\n"
        "Not a mockup: no card photographed on a table and no blank white margin. Visible paper grain and brush or ink texture. "
        "Flat, even lighting, no glossy 3D render."
    )


WEDDING_FAULTS = {"painted_boxes": "has painted boxes or bars", "flat_vector": "flat vector or cartoon colour",
                  "scattered": "loose stickers scattered over a plain background", "people": "shows people",
                  "letters": "has lettering", "warped": "something is warped"}


async def check_wedding(art: bytes, refs: list[bytes], brief: dict, keep: list[str]) -> dict:
    """Compared with the host's references and the brief before it is shown."""
    prompt = (
        "The first image is a generated wedding invitation artwork. The other images are the host's references.\n"
        f"Brief: style \"{brief['medium']}\"; setting \"{brief.get('setting', '')}\"; elements: {', '.join(keep)}.\n"
        "Reply with JSON only: {"
        '"painted_boxes": true if it has any painted blank box, bar, band, strip, banner, label, card, plaque or plain rectangle '
        'made to hold text (the plain inside of an arch, a frame, sky, wall or open paper does NOT count), '
        '"flat_vector": true if it uses flat vector shapes, cartoon colour fills or clip-art, '
        '"style_match": true if its medium and finish match the style sentence of the brief, '
        '"scattered": true if the items are loose stickers scattered over a plain background instead of one composition, '
        '"framed": true if the elements form one frame, border or scene around a single open centre, '
        '"off_subject": [settings or main subjects that do not appear in the references, e.g. a forest path], '
        '"people": true if any person, figure, face, hand or silhouette appears, '
        '"letters": true if ANY letters, words, numbers or letter-like marks appear, '
        '"warped": true if anything is melted, warped or malformed, '
        '"open_centre": {"x": left %, "y": top %, "w": width %, "h": height %} of the calm open centre, '
        f'"font_mood": one of {list(FONT_SETS)} that suits the artwork, '
        '"name": "two or three plain words naming this take, like Haveli arch or Rose garland frame", '
        '"note": "one short plain sentence naming what is off, or empty"}'
    )
    data = await ask_json(prompt, [ImageContent(image_base64=b64(art))] + [ImageContent(image_base64=b64(r, 512)) for r in refs])
    faults = [v for k, v in WEDDING_FAULTS.items() if data.get(k)]
    if data.get("style_match") is False:
        faults.append(f"not {brief['medium']}")
    if data.get("framed") is False:
        faults.append("not framed around one open centre")
    off = no_people(", ".join(_items(data.get("off_subject"), 3)))
    if off:
        faults.append(f"new subject not in your pictures: {off}")
    return {"pass": not faults, "missing": [], "extras": [], "repeated": [], "letters": bool(data.get("letters")), "panel": None,
            "profile": norm_profile({}, [PAPER], []), "area": clean_area(data.get("open_centre")),
            "spaces": None, "space_note": "", "font_mood": data.get("font_mood") if data.get("font_mood") in FONT_SETS else "elegant",
            "name": short_name(str(data.get("name") or "")), "note": "; ".join(faults) or str(data.get("note") or "")[:160]}


def panel_area(p) -> Optional[dict]:
    """The plain panel, only when it is big enough for the party name, one line and the details."""
    if not isinstance(p, dict) or not p.get("present"):
        return None
    try:
        x, y, w, h = (float(p[k]) for k in ("x", "y", "w", "h"))
    except (TypeError, KeyError, ValueError):
        return None
    if w < 50 or h < 22 or x < 0 or y < 0 or x + w > 100.5 or y + h > 100.5:
        return None
    return {"x": round(x + w * 0.06, 1), "y": round(y + h * 0.08, 1), "w": round(w * 0.88, 1), "h": round(h * 0.84, 1)}


BAND_MIN, DETAILS_MIN, PANEL_MIN = (70, 6), (55, 12), (55, 20)  # (width %, height %) the text needs


def _overlap(a: dict, b: dict) -> bool:
    return a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]


def text_spaces(raw, calm: Optional[dict]) -> tuple[Optional[dict], str]:
    """The blank spaces the artwork made for text, as text areas: a title band plus a details space, or one main panel.
    None when they are missing, extra or too small for the text, so the image is made again."""
    found = []
    for sp in raw if isinstance(raw, list) else []:
        try:
            cx, cy, w, h = (float(sp[k]) for k in ("cx", "cy", "w", "h"))
            tilt = max(-30.0, min(30.0, float(sp.get("tilt") or 0)))
        except (TypeError, KeyError, ValueError):
            continue
        if w < 6 or h < 2:
            continue
        box = {"x": max(0.0, cx - w / 2), "y": max(0.0, cy - h / 2), "w": min(w, 100.0), "h": min(h, 100.0)}
        found.append({"band": "band" in str(sp.get("kind", "")).lower(), "box": box, "tilt": round(tilt, 1)})
    bands, panels = [f for f in found if f["band"]], [f for f in found if not f["band"]]
    inset = lambda f, kx, ky: {"x": round(f["box"]["x"] + f["box"]["w"] * kx, 1), "y": round(f["box"]["y"] + f["box"]["h"] * ky, 1),  # noqa: E731
                               "w": round(f["box"]["w"] * (1 - 2 * kx), 1), "h": round(f["box"]["h"] * (1 - 2 * ky), 1),
                               "tilt": f["tilt"]}
    big = lambda f, m: f["box"]["w"] >= m[0] and f["box"]["h"] >= m[1]  # noqa: E731
    if len(bands) == 1 and len(panels) <= 1:
        band = bands[0]
        if not big(band, BAND_MIN):
            return None, "title band too small for the name"
        if panels:
            if not big(panels[0], DETAILS_MIN) or _overlap(band["box"], panels[0]["box"]):
                return None, "details panel too small"
            details = inset(panels[0], 0.05, 0.07)
        elif calm and not _overlap(band["box"], calm) and calm["w"] >= DETAILS_MIN[0] and calm["h"] >= DETAILS_MIN[1]:
            details = {**calm, "tilt": 0, "calm": True}
        else:
            return None, "no room for the details beside the title band"
        return {"title_band": True, "areas": [inset(band, 0.03, 0.1), details]}, ""
    if not bands and len(panels) == 1:
        if not big(panels[0], PANEL_MIN):
            return None, "main panel too small for the text"
        return {"title_band": False, "areas": [inset(panels[0], 0.05, 0.06)]}, ""
    return None, "no clear text spaces" if not found else "extra blank spaces would be left empty"


def space_text(art: bytes, spaces: dict, mood: str, occasion: str = "house_party") -> tuple[list[dict], list[dict]]:
    """Each space gets the colour that reads best on it; a calm details area gets paper only if nothing reads there."""
    rgb, _, palette = pixels(art)
    choices = list(dict.fromkeys(palette + [PAPER, INK]))
    areas, colours = [], []
    for a in spaces["areas"]:
        core = {"x": a["x"] + a["w"] * 0.2, "y": a["y"] + a["h"] * 0.2, "w": a["w"] * 0.6, "h": a["h"] * 0.6}
        bgs = bg_extremes(rgb, [core])
        best = max(choices, key=lambda c: worst_contrast(c, bgs))
        area = {k: a[k] for k in ("x", "y", "w", "h", "tilt")}
        if a.get("calm") and worst_contrast(best, bg_extremes(rgb, [a])) < MIN_CONTRAST:
            area["plate"] = panel_colour(palette)
            best = max(choices, key=lambda c: _contrast(c, area["plate"]))
        areas.append(area)
        colours.append(best)
    title_c, detail_c = colours[0], colours[-1]
    return areas, house_variants(mood, title_c, detail_c, occasion)


def short_name(raw: str) -> str:
    words, out = re.sub(r"[^A-Za-z '\-]", "", raw).split(), []
    for w in words[:3]:
        if len(" ".join(out + [w])) > 32:
            break
        out.append(w)
    return " ".join(out).capitalize()


def clean_area(a, default=DEFAULT_AREA) -> Optional[dict]:
    try:
        x, y, w, h = (float(a[k]) for k in ("x", "y", "w", "h"))
    except (TypeError, KeyError, ValueError):
        return default
    if w < 40 or h < 16 or x < 0 or y < 0 or x + w > 100 or y + h > 100:
        return default
    return {"x": round(x + w * 0.04, 1), "y": round(y + h * 0.04, 1), "w": round(w * 0.92, 1), "h": round(h * 0.92, 1)}


def qa_note(qa: dict) -> str:
    parts = []
    if qa["missing"]:
        parts.append(f"missing {', '.join(qa['missing'])}")
    if qa["extras"]:
        parts.append(f"has extra {', '.join(qa['extras'])}")
    if qa.get("repeated"):
        parts.append(f"shows {', '.join(qa['repeated'])} twice")
    if qa.get("letters"):
        parts.append("has lettering")
    if qa.get("space_note"):
        parts.append(qa["space_note"])
    return "; ".join(parts) or qa["note"] or "not quite on brief"


# ---------- router ----------
class PinIn(BaseModel):
    url: str = Field(min_length=3, max_length=500)


class BudgetIn(BaseModel):
    daily_budget: int = Field(ge=0, le=100000)


class GenIn(BaseModel):
    keep: list[str] = Field(default=[], max_length=5)
    decorations: list[str] = Field(default=[], max_length=5)
    bring_back: list[str] = Field(default=[], max_length=6)  # "leaving out" items the host switched back on


def create_inspo_router(db, Template, load_art) -> APIRouter:
    r = APIRouter(prefix="/api")

    def visitor(request: Request) -> str:
        return sha(client_ip(request))

    async def is_owner(token: Optional[str]) -> bool:
        """Signed in to the studio with the passcode: the daily and per-invite caps don't apply."""
        if not token:
            return False
        sess = await db.studio_sessions.find_one({"token_hash": hashlib.sha256(token.encode()).hexdigest()})
        return bool(sess and sess["expires_at"].replace(tzinfo=timezone.utc) > now_utc())

    def capped(code: str) -> JSONResponse:
        return JSONResponse({"detail": CAPS[code], "code": code}, 401 if code == "signin" else 429)

    async def daily_budget() -> int:
        doc = await db.app_settings.find_one({"id": "inspo"}, {"_id": 0})
        return int((doc or {}).get("daily_budget", DEFAULT_DAILY_BUDGET))

    async def over_limit(s: dict, user: Optional[dict]) -> Optional[str]:
        """Who may start new artwork for an invite: signed in, under their own 5, under the connection and app ceilings."""
        if not user:
            return "signin"
        since = now_utc() - timedelta(days=1)
        fresh = {"first_generated_at": {"$gte": since}, "cap_reset": {"$ne": True}, "owner": {"$ne": True}, "id": {"$ne": s["id"]}}
        if await db.inspo_sessions.count_documents({**fresh, "user_id": user["user_id"]}) >= MAX_GEN_PER_ACCOUNT:
            return "account"
        if await db.inspo_sessions.count_documents({**fresh, "ip_hash": s["ip_hash"]}) >= MAX_GEN_PER_CONNECTION:
            logger.warning("inspo connection ceiling reached")
            return "account"
        if await db.inspo_sessions.count_documents(fresh) >= await daily_budget():
            return "budget"
        return None

    async def session_for(sid: str, token: Optional[str]) -> dict:
        s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})
        if not s or not token or s["token_hash"] != sha(token):
            raise HTTPException(404, "Inspiration not found")
        for k in ("keep", "decorations", "drop"):  # sessions read before fire was turned into flowers
            if k in s.get("brief", {}):
                s["brief"][k] = no_lettering(s["brief"][k])
        return s

    async def session_payload(s: dict, owner: bool = False) -> dict:
        docs = await db.templates.find({"session_id": s["id"], "kind": "custom"}, {"_id": 0}).sort("order", 1).to_list(20)
        looks = [Template.from_mongo(d).public() | {"status": d["status"], "stage": d.get("stage"), "qa_note": d.get("qa_note"), "profile": d.get("profile")} for d in docs]
        if "brief" not in s:
            raise HTTPException(404, "Inspiration not found")
        return {"session_id": s["id"], "occasion": s.get("occasion", "house_party"), "palette": s["palette"], "brief": s["brief"], "ref_count": s["ref_count"],
                "rounds_used": s["rounds"], "rounds_left": 99 if owner else max(0, MAX_ROUNDS - s["rounds"]), "owner": owner,
                "account_limit": MAX_GEN_PER_ACCOUNT,
                "generating": s.get("generating", False), "looks": looks}

    def ref_paths(sid: str, count: int) -> list[Path]:
        return [REF_DIR / sid / f"{i}.jpg" for i in range(count)]

    def purge_old_pins() -> None:
        cutoff = time.time() - 24 * 3600
        for f in PIN_CACHE.glob("*.jpg"):
            if f.stat().st_mtime < cutoff:
                f.unlink(missing_ok=True)

    # ----- pins -----
    @r.post("/inspo/pin")
    async def read_pin(body: PinIn, request: Request):
        await run_in_threadpool(purge_old_pins)
        if not allow(f"pin:{visitor(request)}", 20, 600):
            return JSONResponse({"detail": MESSAGES["rate_limited"], "code": "rate_limited"}, 429)
        try:
            pin_id = await run_in_threadpool(resolve_pin_id, body.url)
            cached = await db.pin_cache.find_one({"pin_id": pin_id})
            file = PIN_CACHE / f"{pin_id}.jpg"
            if cached and cached["status"] != "ok" and cached["at"].replace(tzinfo=timezone.utc) > now_utc() - timedelta(hours=1):
                raise PinError(cached["status"])
            if cached and cached["status"] == "ok":
                if not file.exists():
                    file.write_bytes(await run_in_threadpool(download_pin_image, cached["image_url"]))
            else:
                try:
                    image_url, data = await run_in_threadpool(fetch_pin_image, pin_id)
                except PinError as e:
                    if e.code != "rate_limited":
                        await db.pin_cache.update_one({"pin_id": pin_id}, {"$set": {"status": e.code, "at": now_utc()}}, upsert=True)
                    raise
                file.write_bytes(data)
                await db.pin_cache.update_one({"pin_id": pin_id}, {"$set": {"status": "ok", "image_url": image_url, "at": now_utc()}}, upsert=True)
        except PinError as e:
            return JSONResponse({"detail": MESSAGES[e.code], "code": e.code}, 422)
        except requests.RequestException:
            return JSONResponse({"detail": MESSAGES["unreadable"], "code": "unreadable"}, 422)
        return {"pin_id": pin_id, "image_url": f"/api/inspo/pin/{pin_id}.jpg"}

    @r.get("/inspo/pin/{pin_id}.jpg")
    async def pin_image(pin_id: str):
        file = PIN_CACHE / f"{pin_id}.jpg"
        if not re.fullmatch(r"\d{6,25}", pin_id) or not file.exists():
            raise HTTPException(404, "Not available")
        return Response(file.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})

    # ----- brief -----
    @r.get("/inspo/owner")
    async def owner_status(x_studio_token: Annotated[Optional[str], Header()] = None):
        return {"owner": await is_owner(x_studio_token)}

    @r.get("/studio/inspo-settings")
    async def get_settings(x_studio_token: Annotated[Optional[str], Header()] = None):
        if not await is_owner(x_studio_token):
            raise HTTPException(401, "Studio passcode required")
        since = now_utc() - timedelta(days=1)
        used = await db.inspo_sessions.count_documents({"first_generated_at": {"$gte": since}, "cap_reset": {"$ne": True}, "owner": {"$ne": True}})
        return {"daily_budget": await daily_budget(), "used_today": used}

    @r.put("/studio/inspo-settings")
    async def put_settings(body: BudgetIn, x_studio_token: Annotated[Optional[str], Header()] = None):
        if not await is_owner(x_studio_token):
            raise HTTPException(401, "Studio passcode required")
        await db.app_settings.update_one({"id": "inspo"}, {"$set": {"daily_budget": body.daily_budget}}, upsert=True)
        return await get_settings(x_studio_token)

    @r.post("/inspo/analyze")
    async def analyze(request: Request, pins: str = Form(default=""), files: list[UploadFile] = File(default=[]),
                      occasion: Literal["house_party", "seasonal_party", "outdoor_party", "birthday", "indian_wedding", "us_wedding"] = Form(default="house_party"),
                      x_studio_token: Annotated[Optional[str], Header()] = None):
        v = visitor(request)
        owner = await is_owner(x_studio_token)
        if not owner and not optional_user(request):  # your own look needs an account, so a stranger can't spend the budget
            return capped("signin")
        pin_ids = [p.strip() for p in pins.split(",") if p.strip()]
        if not pin_ids and not files:
            raise HTTPException(400, "Add a pin link or an image first.")
        if len(pin_ids) + len(files) > MAX_SOURCES:
            raise HTTPException(400, f"Use up to {MAX_SOURCES} images in total.")
        since = now_utc() - timedelta(days=1)
        if not owner and await db.inspo_sessions.count_documents(
                {"ip_hash": v, "created_at": {"$gte": since}, "cap_reset": {"$ne": True}}) >= MAX_ANALYSES_PER_DAY:
            return JSONResponse({"detail": CAPS["budget"], "code": "budget"}, 429)
        refs = []
        for p in pin_ids:
            f = PIN_CACHE / f"{p}.jpg"
            if not re.fullmatch(r"\d{6,25}", p) or not f.exists():
                raise HTTPException(400, "One of the pins needs to be added again.")
            refs.append(f.read_bytes())
        for up in files:
            raw = await up.read(MAX_UPLOAD + 1)
            if len(raw) > MAX_UPLOAD:
                raise HTTPException(413, "Each image must be under 10 MB.")
            try:
                refs.append(await run_in_threadpool(to_jpeg, raw))
            except Exception:
                raise HTTPException(400, "That file isn't an image we can read. Try a JPG or PNG.")
        t0 = time.monotonic()
        try:
            brief = await write_brief(refs)
        except Exception as exc:
            logger.error("brief failed: %s", str(exc)[:200])
            raise HTTPException(502, "Something went wrong on our side. Your pictures are saved, try again in a minute.")
        palette = merge_palette(brief.pop("palette"), await run_in_threadpool(distinct_palette, refs))
        token = secrets.token_urlsafe(24)
        s = {"id": uuid.uuid4().hex, "token_hash": sha(token), "ip_hash": v, "palette": palette, "brief": brief,
             "ref_count": len(refs), "occasion": occasion, "rounds": 0, "generating": False, "invite_id": None, "created_at": now_utc()}
        # the session keeps its own copy of the references until the invite is made
        (REF_DIR / s["id"]).mkdir(exist_ok=True)
        for path, data in zip(ref_paths(s["id"], len(refs)), refs):
            path.write_bytes(await run_in_threadpool(to_jpeg, data, 1024))
        await db.inspo_sessions.insert_one(dict(s))
        logger.info("inspo timing %s brief=%.1fs", s["id"], time.monotonic() - t0)
        # how the references look on the five points, worked out while the host reads the brief
        asyncio.create_task(ensure_ref_profile(dict(s, brief=dict(brief)), refs))
        return {"token": token, **(await session_payload(s, owner))}

    @r.get("/inspo/{sid}")
    async def get_session(sid: str, x_inspo_token: Annotated[Optional[str], Header()] = None,
                          x_studio_token: Annotated[Optional[str], Header()] = None):
        return await session_payload(await session_for(sid, x_inspo_token), await is_owner(x_studio_token))

    @r.get("/inspo/{sid}/refs/{i}.jpg")
    async def ref_image(sid: str, i: int, token: str):
        s = await session_for(sid, token)
        if not 0 <= i < s["ref_count"] or not (path := ref_paths(sid, s["ref_count"])[i]).exists():
            raise HTTPException(404, "Not available")
        return Response(path.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

    # ----- generate -----
    async def render_once(prompt: str, refs: list[bytes]) -> bytes:
        chat = (LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                        system_message="You are an illustrator making invitation artwork. You return only an image.")
                .with_model("gemini", GEN_MODEL)
                .with_params(modalities=["image", "text"], image_config={"aspect_ratio": "9:16"}))
        files = [ImageContent(image_base64=b64(x, 768)) for x in refs]
        _, imgs = await chat.send_message_multimodal_response(UserMessage(text=prompt, file_contents=files))
        if not imgs:
            raise RuntimeError("no image")
        from server import to_portrait_jpeg
        return await run_in_threadpool(to_portrait_jpeg, base64.b64decode(imgs[0]["data"]))

    async def set_stage(look_id: str, stage: Optional[str]) -> None:
        await db.templates.update_one({"id": look_id}, {"$set": {"stage": stage}})

    async def make_art(s: dict, look_id: str, keep: list[str], decorations: list[str], refs: list[bytes],
                       target: Optional[dict], layout: str = "band", too_close=None) -> tuple[bytes, dict, str]:
        brief = s["brief"]
        wedding = s.get("occasion") in WEDDINGS
        if target and target["scale"] == "few large":  # two or three big items: decorations only as tiny marks
            decorations = [d for d in decorations if TINY.search(d)]
        prompt = (wedding_prompt(brief, keep, decorations, s["palette"], layout) if wedding
                  else gen_prompt(brief, keep, decorations, s["palette"], take_text(target, brief, s["palette"], keep, layout)))
        label = "true" if target is None else "take"
        last = "no image"
        # a take that leans on one technique only sees the references made that way
        per_ref = brief["ref"].get("per_ref", [])
        lean = [r for r, m in zip(refs, per_ref) if target and m == target["medium"]]
        for attempt in range(1 + RETRIES):
            final = attempt == RETRIES
            try:
                await set_stage(look_id, "painting" if attempt == 0 else "painting again")
                t0 = time.monotonic()
                art = await render_once(prompt, lean or refs)
                t1 = time.monotonic()
                await set_stage(look_id, "checking")
                qa = (await check_wedding(art, refs, brief, keep) if wedding else
                      await check_art(art, keep, decorations, s["palette"], brief["ref"]["media"]))  # one pass: lettering, objects, spaces, five points, name
                t2 = time.monotonic()
            except Exception as exc:
                last = str(exc)[:160]
                logger.error("inspo %s %s attempt %d error: %s", look_id, label, attempt + 1, last)
                continue
            logger.info("inspo timing %s %s attempt %d paint=%.1fs check=%.1fs", look_id, label, attempt + 1, t1 - t0, t2 - t1)
            logger.info("inspo %s %s attempt %d qa=%s profile=%s", look_id, label, attempt + 1,
                        {k: qa[k] for k in ("pass", "missing", "extras", "repeated", "letters", "space_note")}, qa["profile"])
            if qa["pass"] and too_close and too_close(qa["profile"]) and not final:
                logger.info("inspo %s shares too many points with another option; making it again", look_id)
                last = "too close to the other option"
                continue
            if qa["pass"]:
                return art, qa, prompt
            last = qa_note(qa)
            DEBUG_DIR.mkdir(exist_ok=True)
            (DEBUG_DIR / f"{look_id}-{attempt + 1}.jpg").write_bytes(art)  # kept briefly so a failed attempt can be looked at
        raise RuntimeError(f"no attempt passed: {last}")

    async def save_look(s: dict, look_id: str, art: bytes, qa: dict, prompt: str, name: str, items: dict) -> None:
        if qa.get("spaces"):  # the words go in the blank spaces the artwork made for them
            areas, variants = await run_in_threadpool(space_text, art, qa["spaces"], qa["font_mood"], s.get("occasion", "house_party"))
            plate, text_w, spaces = None, None, {"spaces": True, "title_band": qa["spaces"]["title_band"]}
        else:
            area, variants, plate, text_w = await run_in_threadpool(default_text, art, qa["area"], qa["font_mood"], s.get("occasion", "house_party"))
            areas, spaces = [area], {"spaces": False, "title_band": False}
        version = uuid.uuid4().hex
        res = await run_in_threadpool(put_object, f"{APP_NAME}/custom/{s['id']}/{version}.jpg", art, "image/jpeg")
        await db.templates.update_one({"id": look_id}, {"$set": {
            "status": "ready", "image_path": res["path"], "image_version": version, "prompt": prompt, "name": name,
            "text_areas": areas, "variants": variants, "plate": plate, "plate_fit": bool(plate), "model": GEN_MODEL, **spaces,
            "on_object": bool(qa.get("panel")) and not spaces["spaces"], "text_w": text_w, "font_mood": qa["font_mood"], "profile": qa["profile"],
            "items": items, "qa_note": None if qa["pass"] else qa_note(qa), "stage": None, "updated_at": now_utc().isoformat()}})

    async def safe(coro):
        try:
            return await coro
        except Exception as exc:
            return exc

    async def ensure_ref_profile(s: dict, refs: list[bytes]) -> None:
        if "per_ref" in s["brief"].get("ref", {}):
            return
        try:
            s["brief"]["ref"] = await ref_profile(refs, s["palette"])
        except Exception as exc:
            logger.error("inspo %s reference profile failed: %s", s["id"], str(exc)[:200])
            s["brief"]["ref"] = {"media": [], "per_ref": [], **norm_profile({}, s["palette"], [])}
        await db.inspo_sessions.update_one({"id": s["id"]}, {"$set": {"brief.ref": s["brief"]["ref"]}})

    async def run_round(s: dict, look_ids: list[str], keep: list[str], decorations: list[str], retry: bool = False) -> None:
        """Both options are painted at the same time; each is saved and shown the moment it passes its check."""
        t_round = time.monotonic()
        refs = [p.read_bytes() for p in ref_paths(s["id"], s["ref_count"]) if p.exists()]
        await ensure_ref_profile(s, refs)
        ref, palette = s["brief"]["ref"], s["palette"]
        media = ref["media"]
        done = await db.templates.find({"session_id": s["id"], "kind": "custom", "status": "ready", "id": {"$nin": look_ids}},
                                       {"_id": 0, "name": 1, "profile": 1}).to_list(20)
        names = [d["name"].lower() for d in done]
        mine = {d["id"]: d for d in await db.templates.find({"id": {"$in": look_ids}}, {"_id": 0, "id": 1, "direction": 1, "order": 1}).to_list(10)}
        docs = [mine[i] for i in look_ids]
        actual = [d["profile"] for d in done if d.get("profile")]
        # takes are planned against how option A is expected to look (from the references), so nothing waits for it
        guess = {k: ref[k] for k in POINTS if k != "medium"} | {"medium": media_opts(media)[0]}
        others = actual or [guess]
        takes = [d for d in docs if d["direction"] != "true"]
        targets = plan_pair(others, palette, media) if len(takes) == 2 and len(others) >= 2 else [plan_take(others, palette, media) for _ in takes]
        finished = list(actual)

        async def one(d: dict, target: Optional[dict]) -> bool:
            lid = d["id"]
            idx = (d["order"] // 10 - 1) * 2 + d["order"] % 10
            wedding = s.get("occasion") in WEDDINGS
            items = (list(keep), list(decorations)) if wedding else pick_items(keep, decorations, idx)
            layout = "band" if idx % 2 == 0 else "panel"
            target = None if wedding else target
            close = None if target is None else (lambda pr: max([matches(pr, o) for o in finished] or [0]) > 1)
            res = await safe(make_art(s, lid, *items, refs, target, layout, close))
            if isinstance(res, Exception):
                logger.error("inspo %s failed after retries: %s", lid, str(res)[:200])
                await db.templates.update_one({"id": lid}, {"$set": {"status": "failed", "stage": None, "error": str(res)[:200]}})
                return False
            art, qa, prompt = res
            finished.append(qa["profile"])
            pr = qa["profile"]
            fallback = f"{'Dark' if pr['background'] == 'dark' else 'Bright'} {items[0][0]}".capitalize()
            base = qa.get("name") or fallback
            name, n = base, 2
            while name.lower() in names:
                name, n = f"{base} {n}", n + 1
            names.append(name.lower())
            try:
                await save_look(s, lid, art, qa, prompt, name, {"keep": items[0], "decorations": items[1]})
            except Exception as exc:  # a look that can't be laid out is marked failed; the round still finishes
                logger.error("inspo %s save failed: %s", lid, str(exc)[:200])
                await db.templates.update_one({"id": lid}, {"$set": {"status": "failed", "stage": None, "error": str(exc)[:200]}})
                return False
            logger.info("inspo timing %s on screen after %.1fs", lid, time.monotonic() - t_round)
            return True

        it = iter(targets)
        results = await asyncio.gather(*(one(d, None if d["direction"] == "true" else next(it)) for d in docs))
        # a round where nothing came out doesn't use up one of the host's rounds
        if not any(results) and not retry:
            await db.inspo_sessions.update_one({"id": s["id"], "rounds": {"$gt": 0}}, {"$inc": {"rounds": -1}})
            # nothing came out, so this invite doesn't count against the host's or the app's day
            await db.inspo_sessions.update_one({"id": s["id"], "rounds": 0}, {"$unset": {"first_generated_at": ""}})
        await db.inspo_sessions.update_one({"id": s["id"]}, {"$set": {"generating": False}})

    @r.post("/inspo/{sid}/generate")
    async def generate(sid: str, body: GenIn, request: Request, x_inspo_token: Annotated[Optional[str], Header()] = None,
                       x_studio_token: Annotated[Optional[str], Header()] = None):
        s = await session_for(sid, x_inspo_token)
        owner = await is_owner(x_studio_token)
        user = None if owner else optional_user(request)
        if not owner and not user:
            return capped("signin")
        brief = s["brief"]
        keep = [k for k in body.keep if k in brief["keep"]]
        restored = [d for d in body.bring_back if d in brief.get("drop", [])]
        decorations = [d for d in body.decorations if d in brief["decorations"]] + restored
        if not keep:
            raise HTTPException(400, "Keep at least one main element.")
        if s.get("invite_id"):
            raise HTTPException(400, "This inspiration already became an invite.")
        if s.get("generating"):
            raise HTTPException(409, "Still making your look.")
        if s["rounds"] >= MAX_ROUNDS and not owner:
            return capped("rounds")
        if s["rounds"] == 0 and not owner and (code := await over_limit(s, user)):
            return capped(code)
        first = {"first_generated_at": now_utc(), "owner": owner, "user_id": user["user_id"] if user else None} if s["rounds"] == 0 else {}
        res = await db.inspo_sessions.update_one(
            {"id": sid, "rounds": s["rounds"], "generating": False},
            {"$inc": {"rounds": 1}, "$set": {"generating": True, "chosen": {"keep": keep, "decorations": decorations}, **first}})
        if not res.modified_count:
            raise HTTPException(409, "Still making your look.")
        round_no = s["rounds"] + 1
        look_ids = []
        for i in range(2):
            lid = f"cx-{uuid.uuid4().hex}"
            look_ids.append(lid)
            await db.templates.insert_one({
                "id": lid, "kind": "custom", "session_id": sid, "occasion": s.get("occasion", "house_party"),
                "order": round_no * 10 + i, "name": "", "direction": "true" if round_no == 1 and i == 0 else "take", "source": "generated",
                "prompt": "", "text_areas": [DEFAULT_AREA], "align": "center", "plate": None, "variants": [],
                "approved": False, "status": "generating", "stage": "colours", "error": None, "image_path": None, "image_version": None,
                "updated_at": now_utc().isoformat()})
        s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})
        s["brief"] = {**s["brief"], "drop": [d for d in s["brief"].get("drop", []) if d not in restored]}
        asyncio.create_task(run_round(s, look_ids, keep, decorations))
        return await session_payload(s, owner)

    def start_retry(s: dict, failed: list[dict]) -> None:
        chosen = s.get("chosen") or {"keep": s["brief"]["keep"], "decorations": s["brief"]["decorations"]}
        asyncio.create_task(run_round(s, [f["id"] for f in failed], chosen["keep"], chosen["decorations"], True))

    @r.post("/inspo/{sid}/retry")
    async def retry_failed(sid: str, x_inspo_token: Annotated[Optional[str], Header()] = None,
                           x_studio_token: Annotated[Optional[str], Header()] = None):
        """Makes the options that didn't come out again; never counts against the host's rounds."""
        s = await session_for(sid, x_inspo_token)
        failed = await db.templates.find({"session_id": sid, "kind": "custom", "status": "failed"}, {"_id": 0, "id": 1, "direction": 1}).to_list(10)
        if not failed:
            raise HTTPException(400, "Nothing to try again.")
        res = await db.inspo_sessions.update_one({"id": sid, "generating": False}, {"$set": {"generating": True}})
        if not res.modified_count:
            raise HTTPException(409, "Still making your look.")
        await db.templates.update_many({"id": {"$in": [f["id"] for f in failed]}}, {"$set": {"status": "generating", "stage": "colours", "error": None}})
        start_retry(s, failed)
        s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})  # generating: true, so the page shows progress and polls
        return await session_payload(s, await is_owner(x_studio_token))

    async def resume_interrupted() -> None:
        """A restart stops looks mid-way; make them again instead of showing them as failed."""
        stuck = await db.templates.find({"kind": "custom", "status": "generating"}, {"_id": 0, "id": 1, "session_id": 1, "direction": 1}).to_list(50)
        for sid in {t["session_id"] for t in stuck}:
            s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})
            looks = [t for t in stuck if t["session_id"] == sid]
            if not s or s.get("invite_id"):
                await db.templates.update_many({"id": {"$in": [t["id"] for t in looks]}}, {"$set": {"status": "failed", "error": "interrupted"}})
                continue
            logger.info("inspo %s resuming %d interrupted looks", sid, len(looks))
            await db.inspo_sessions.update_one({"id": sid}, {"$set": {"generating": True}})
            start_retry(s, looks)

    r.resume_interrupted = resume_interrupted

    # ----- looks for the editor -----
    @r.get("/looks/{look_id}")
    async def get_look(look_id: str):
        doc = await db.templates.find_one({"id": look_id, "$or": [
            {"kind": "template", "approved": True}, {"kind": "custom", "status": "ready"}]}, {"_id": 0})
        if not doc:
            raise HTTPException(404, "Look not found")
        return Template.from_mongo(doc).public()

    return r


async def verify_custom_look(db, look: dict, token: Optional[str]) -> dict:
    s = await db.inspo_sessions.find_one({"id": look.get("session_id")}, {"_id": 0})
    if not s or not token or s["token_hash"] != sha(token) or look.get("status") != "ready":
        raise HTTPException(400, "That look isn't available")
    return s


async def finish_session(db, s: dict, invite_id: str) -> None:
    """The invite is made: delete this session's reference images; only the new artwork stays."""
    await db.inspo_sessions.update_one({"id": s["id"]}, {"$set": {"invite_id": invite_id, "ref_count": 0}})
    shutil.rmtree(REF_DIR / s["id"], ignore_errors=True)
