import asyncio
import base64
import hashlib
import io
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
from typing import Annotated, Optional

import numpy as np
import requests
from fastapi import APIRouter, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from PIL import Image
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from emergentintegrations.llm.chat import ImageContent, LlmChat, UserMessage
from invites import client_ip, sha
from textstyle import HOUSE_ORDER, HOUSE_PAIRINGS, analyse_spot, busyness, compute_style_meta, pixels, spot_box
from pins import MAX_UPLOAD, MESSAGES, PinError, download_pin_image, fetch_pin_image, resolve_pin_id, to_jpeg
from render import _contrast
from storage import APP_NAME, put_object
from templates_seed import IMAGE_RULES

logger = logging.getLogger(__name__)

PIN_CACHE = Path("/tmp/knock_pin_cache")
REF_DIR = Path("/tmp/knock_inspo_refs")
PIN_CACHE.mkdir(exist_ok=True)
REF_DIR.mkdir(exist_ok=True)
MAX_SOURCES = 3
MAX_ROUNDS = 2
RETRIES = 2
MAX_GEN_SESSIONS_PER_DAY = 3
MAX_ANALYSES_PER_DAY = 12
GEN_MODEL = "gemini-3-pro-image-preview"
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


def default_text(art: bytes, area: dict, mood: str) -> tuple[dict, list[dict], Optional[str], Optional[float]]:
    """The editor's default text style for a new look, so the option tile shows exactly that.
    The text box is tried at every calm height of the artwork first, judged exactly as the editor judges it;
    the panel goes on only when no position reaches the contrast limits."""
    pairs = [HOUSE_PAIRINGS[k][1:] for k in HOUSE_ORDER.get(mood, HOUSE_ORDER["bold"])]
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
    variants = [{"display": d, "accent": a, "color": colour, "accent_color": colour, "caps": caps} for d, a, caps in pairs]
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


def no_lettering(items: list[str]) -> list[str]:
    """Lettering is never an element of the artwork; the invite's own text goes on top."""
    return [i for i in items if not LETTERING.search(i)]


def wants_panel(brief: dict) -> bool:
    return bool(re.search(r"\bpanel|card|plain centre|plain center|banner", brief.get("composition", ""), re.I))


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
        '"mood": "three or four words", '
        '"palette": [5 distinct hex colours that define the look: the main ground colours plus the accent colours that stand out, '
        'such as the warm glow of lights. Not an average. e.g. "#2a1f4e"]}\n'
        + ("With only one reference: keep = its main elements, decorations = its smaller details, drop = []. " if n == 1 else "")
        + "Ignore any text, lettering, headlines, typography, logos, watermarks and people's faces: never list them as elements "
        "(a headline area may be described as a plain panel). Describe the medium exactly as it is, e.g. cut-out paper collage "
        "if the references are collages; never call a collage a painting. Use plain everyday words."
    )
    files = [ImageContent(image_base64=b64(r)) for r in refs]
    data = parse_json(await vision_chat().send_message(UserMessage(text=prompt, file_contents=files)))
    keep = no_lettering(_items(data.get("keep"), 5))
    if not keep:
        raise ValueError("empty brief")
    return {"keep": keep, "decorations": no_lettering(_items(data.get("decorations"), 5)), "drop": _items(data.get("drop"), 6),
            "medium": str(data.get("medium", ""))[:140], "composition": str(data.get("composition", ""))[:160],
            "mood": str(data.get("mood", ""))[:60],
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


# Each round makes two options in the references' own medium: A a full composition, B the decorations as a border
# around one large plain panel. Later rounds vary the layout, never the medium.
DIRECTIONS = [
    {"key": "scene", "name": "scene", "text": (
        "Option A: a full composition in exactly this medium: {medium}. Composition: {composition}. "
        "Let {dom} be the dominant colour. {panel_a}")},
    {"key": "frame", "name": "border", "frame": True, "text": (
        "Option B: in exactly this medium: {medium}. Arrange the decorations as a border around all four edges, thicker at "
        "the top and bottom. Inside the border: ONE large plain panel of a single flat colour, {dom}, covering about half "
        "of the page, clearly visible, with nothing on it at all.")},
    {"key": "closeup", "name": "close-up", "text": (
        "Option A: a close-up composition in exactly this medium: {medium}. Two or three of the main elements shown large "
        "and cropped by the page edges. Let {dom} be the dominant colour. {panel_a}")},
    {"key": "corners", "name": "corner border", "frame": True, "text": (
        "Option B: in exactly this medium: {medium}. Cluster the decorations in the four corners and along the bottom edge. "
        "In the middle: ONE large plain panel of a single flat colour, {dom}, covering about half of the page, "
        "clearly visible, with nothing on it at all.")},
]
PANEL_A = ("Include ONE large plain flat panel in the middle of the page, clearly visible, about a third of the page tall "
           "and most of its width, with nothing on it at all, for the invitation text.")
CALM_A = ("Leave a large calm plain area in the middle of the page, about a third of the page tall, with nothing in it, "
          "for the invitation text.")


def round_directions(round_no: int) -> list[dict]:
    i = ((round_no - 1) * 2) % len(DIRECTIONS)
    return DIRECTIONS[i:i + 2]


def dominant_colours(palette: list[str], n: int) -> list[str]:
    """Palette colours as far apart as possible, so each option is led by a different colour."""
    lab = {c: _lab(np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)]], dtype=float))[0] for c in palette}
    out = [palette[0]]
    while len(out) < n:
        rest = [c for c in palette if c not in out] or palette
        out.append(max(rest, key=lambda c: min(np.linalg.norm(lab[c] - lab[o]) for o in out)))
    return out


def gen_prompt(brief: dict, keep: list[str], decorations: list[str], palette: list[str], direction: dict, dom: str,
               differ: bool = False) -> str:
    deco = f"Small secondary decorations: {', '.join(decorations)}.\n" if decorations else "No extra decorations.\n"
    forbidden = "light effects or patterns" if direction.get("frame") else "borders, frames, light effects or patterns"
    panel_a = PANEL_A if wants_panel(brief) else CALM_A
    return (
        "Create ONE new original artwork: the background of a party invitation, tall portrait 9:16.\n"
        "The attached images are style references only. Match their palette and feeling so the new image clearly belongs with them, "
        "but compose a new image. Do not copy or trace any single reference.\n"
        f"Main elements (all must appear): {', '.join(keep)}.\n{deco}"
        f"Use only the listed elements. Nothing else: no other objects, people, characters, animals, furniture, {forbidden} "
        "that are not listed.\n"
        + (f"Do not include: {', '.join(brief['drop'])}.\n" if brief.get("drop") else "")
        + direction["text"].format(composition=brief["composition"], dom=dom, medium=brief["medium"] or "the references' medium",
                                   panel_a=panel_a) + "\n"
        + "The references contain headlines, words and logos. Do not reproduce any of them, not even partly: no letters, words "
          "or numbers anywhere. Where a reference has a headline, leave a blank plain panel instead.\n"
        + ("This must look completely different from the other option: a different layout, viewpoint, dominant colour "
           "and amount of detail. Not the same picture with small changes.\n" if differ else "")
        + f"Medium (both options, never anything else): {brief['medium']}.\n"
        f"Palette: {', '.join(palette)}. Mood: {brief['mood']}.\n\n{IMAGE_RULES}"
    )


async def compare_options(a: bytes, b: bytes) -> bool:
    """True when the two options look like the same picture with small changes."""
    prompt = ("Two invitation backgrounds, Image 1 and Image 2, side by side. Do they differ clearly in layout, viewpoint, "
              "dominant colour and amount of detail? Reply with JSON only: "
              '{"same_picture": true if they look like the same picture with small changes, "note": "one short sentence"}')
    data = parse_json(await vision_chat().send_message(UserMessage(
        text=prompt, file_contents=[ImageContent(image_base64=b64(a, 768)), ImageContent(image_base64=b64(b, 768))])))
    return bool(data.get("same_picture"))


async def check_art(art: bytes, keep: list[str], decorations: list[str], need_panel: bool = False) -> dict:
    prompt = (
        "Check this generated invitation background against its brief.\n"
        f"Must include: {', '.join(keep)}. Allowed decorations: {', '.join(decorations) or 'none'}.\n"
        "Reply with JSON only: {"
        '"keep_missing": [required elements that are absent], '
        '"extras": [prominent, clearly separate objects or characters that are neither required nor allowed. '
        'Do NOT count natural parts of a listed element (railings or steps of a pavilion, clouds in a sky, the glow of lanterns, '
        'more of the same listed object) or small ambient details], '
        '"text_area_empty": true if there is a large calm empty area suitable for invitation text, '
        '"empty_area": {"x": left %, "y": top %, "w": width %, "h": height %} of that calm area, '
        '"warped": true if anything is melted, warped or malformed, '
        '"letters": true if ANY letters, words, numbers or letter-like marks appear anywhere, even tiny or partial, '
        '"panel": {"present": true if there is one large plain flat panel or card with nothing on it, "x": left %, "y": top %, '
        '"w": width %, "h": height %} of that plain panel, or {"present": false}, '
        f'"font_mood": one of {list(FONT_SETS)} that suits the artwork, '
        '"name": "two to four plain words naming what this picture shows, in its medium, like Collage cocktail party, Cut-out glasses border or Lantern close-up", '
        '"note": "one short plain sentence naming what is off, or empty"}'
    )
    data = parse_json(await vision_chat().send_message(
        UserMessage(text=prompt, file_contents=[ImageContent(image_base64=b64(art))])))
    missing, extras = _items(data.get("keep_missing"), 5), _items(data.get("extras"), 5)
    panel = panel_area(data.get("panel"))
    ok = (not missing and not extras and not data.get("warped") and not data.get("letters")
          and (bool(panel) if need_panel else bool(data.get("text_area_empty"))))
    return {"pass": ok, "missing": missing, "extras": extras, "letters": bool(data.get("letters")), "panel": panel,
            "area": panel or clean_area(data.get("empty_area")),
            "font_mood": data.get("font_mood") if data.get("font_mood") in FONT_SETS else "storybook",
            "name": short_name(str(data.get("name") or "")),
            "note": str(data.get("note") or "")[:160]}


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


def short_name(raw: str) -> str:
    words, out = re.sub(r"[^A-Za-z '\-]", "", raw).split(), []
    for w in words:
        if len(" ".join(out + [w])) > 32:
            break
        out.append(w)
    return " ".join(out).capitalize()


def clean_area(a) -> dict:
    try:
        x, y, w, h = (float(a[k]) for k in ("x", "y", "w", "h"))
    except (TypeError, KeyError, ValueError):
        return DEFAULT_AREA
    if w < 40 or h < 16 or x < 0 or y < 0 or x + w > 100 or y + h > 100:
        return DEFAULT_AREA
    return {"x": round(x + w * 0.04, 1), "y": round(y + h * 0.04, 1), "w": round(w * 0.92, 1), "h": round(h * 0.92, 1)}


def qa_note(qa: dict) -> str:
    parts = []
    if qa["missing"]:
        parts.append(f"missing {', '.join(qa['missing'])}")
    if qa["extras"]:
        parts.append(f"has extra {', '.join(qa['extras'])}")
    if qa.get("letters"):
        parts.append("has lettering")
    return "; ".join(parts) or qa["note"] or "not quite on brief"


# ---------- router ----------
class PinIn(BaseModel):
    url: str = Field(min_length=3, max_length=500)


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

    async def session_for(sid: str, token: Optional[str]) -> dict:
        s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})
        if not s or not token or s["token_hash"] != sha(token):
            raise HTTPException(404, "Inspiration not found")
        return s

    async def session_payload(s: dict, owner: bool = False) -> dict:
        docs = await db.templates.find({"session_id": s["id"], "kind": "custom"}, {"_id": 0}).sort("order", 1).to_list(20)
        looks = [Template.from_mongo(d).public() | {"status": d["status"], "qa_note": d.get("qa_note")} for d in docs]
        if "brief" not in s:
            raise HTTPException(404, "Inspiration not found")
        return {"session_id": s["id"], "palette": s["palette"], "brief": s["brief"], "ref_count": s["ref_count"],
                "rounds_used": s["rounds"], "rounds_left": 99 if owner else max(0, MAX_ROUNDS - s["rounds"]), "owner": owner,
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
    @r.post("/inspo/analyze")
    async def analyze(request: Request, pins: str = Form(default=""), files: list[UploadFile] = File(default=[]),
                      x_studio_token: Annotated[Optional[str], Header()] = None):
        v = visitor(request)
        owner = await is_owner(x_studio_token)
        pin_ids = [p.strip() for p in pins.split(",") if p.strip()]
        if not pin_ids and not files:
            raise HTTPException(400, "Add a pin link or an image first.")
        if len(pin_ids) + len(files) > MAX_SOURCES:
            raise HTTPException(400, f"Use up to {MAX_SOURCES} images in total.")
        since = now_utc() - timedelta(days=1)
        if not owner and await db.inspo_sessions.count_documents(
                {"ip_hash": v, "created_at": {"$gte": since}, "cap_reset": {"$ne": True}}) >= MAX_ANALYSES_PER_DAY:
            raise HTTPException(429, "That's a lot of inspiration for one day. Try the presets, or come back tomorrow.")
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
        try:
            brief = await write_brief(refs)
        except Exception as exc:
            logger.error("brief failed: %s", str(exc)[:200])
            raise HTTPException(502, "Couldn't read your inspiration right now. Try again.")
        palette = merge_palette(brief.pop("palette"), await run_in_threadpool(distinct_palette, refs))
        token = secrets.token_urlsafe(24)
        s = {"id": uuid.uuid4().hex, "token_hash": sha(token), "ip_hash": v, "palette": palette, "brief": brief,
             "ref_count": len(refs), "rounds": 0, "generating": False, "invite_id": None, "created_at": now_utc()}
        # the session keeps its own copy of the references until the invite is made
        (REF_DIR / s["id"]).mkdir(exist_ok=True)
        for path, data in zip(ref_paths(s["id"], len(refs)), refs):
            path.write_bytes(await run_in_threadpool(to_jpeg, data, 1024))
        await db.inspo_sessions.insert_one(dict(s))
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
        files = [ImageContent(image_base64=b64(x)) for x in refs]
        _, imgs = await chat.send_message_multimodal_response(UserMessage(text=prompt, file_contents=files))
        if not imgs:
            raise RuntimeError("no image")
        from server import to_portrait_jpeg
        return await run_in_threadpool(to_portrait_jpeg, base64.b64decode(imgs[0]["data"]))

    async def make_art(s: dict, look_id: str, keep: list[str], decorations: list[str], refs: list[bytes],
                       direction: dict, dom: str, differ: bool = False) -> tuple[bytes, dict, str]:
        prompt = gen_prompt(s["brief"], keep, decorations, s["palette"], direction, dom, differ)
        need_panel = bool(direction.get("frame")) or wants_panel(s["brief"])
        last = "no image"
        for attempt in range(1 + RETRIES):  # a failed option is made again, up to 2 more times
            try:
                art = await render_once(prompt, refs)
                qa = await check_art(art, keep, decorations, need_panel)
            except Exception as exc:
                last = str(exc)[:160]
                logger.error("inspo %s %s attempt %d error: %s", look_id, direction["key"], attempt + 1, last)
                continue
            logger.info("inspo %s %s attempt %d qa=%s", look_id, direction["key"], attempt + 1,
                        {k: qa[k] for k in ("pass", "missing", "extras", "letters")} | {"panel": bool(qa["panel"])})
            if qa["pass"]:
                return art, qa, prompt
            last = qa_note(qa) if not need_panel or qa["panel"] else "no large plain panel for the text"
        raise RuntimeError(f"no attempt passed: {last}")

    async def save_look(s: dict, look_id: str, art: bytes, qa: dict, prompt: str, name: str, on_object: bool = False) -> None:
        area, variants, plate, text_w = await run_in_threadpool(default_text, art, qa["area"], qa["font_mood"])
        version = uuid.uuid4().hex
        res = await run_in_threadpool(put_object, f"{APP_NAME}/custom/{s['id']}/{version}.jpg", art, "image/jpeg")
        await db.templates.update_one({"id": look_id}, {"$set": {
            "status": "ready", "image_path": res["path"], "image_version": version, "prompt": prompt, "name": name,
            "text_areas": [area], "variants": variants, "plate": plate, "plate_fit": bool(plate), "model": GEN_MODEL,
            "on_object": on_object, "text_w": text_w, "font_mood": qa["font_mood"],
            "qa_note": None if qa["pass"] else qa_note(qa), "updated_at": now_utc().isoformat()}})

    async def run_round(s: dict, look_ids: list[str], keep: list[str], decorations: list[str], round_no: int,
                        dirs: Optional[list[dict]] = None, retry: bool = False) -> None:
        refs = [p.read_bytes() for p in ref_paths(s["id"], s["ref_count"]) if p.exists()]
        dirs = dirs or round_directions(round_no)
        doms = [dominant_colours(s["palette"], 4)[DIRECTIONS.index(d)] for d in dirs]
        results = await asyncio.gather(*(make_art(s, lid, keep, decorations, refs, d, dom)
                                         for lid, d, dom in zip(look_ids, dirs, doms)), return_exceptions=True)
        try:
            if len(results) == 2 and not any(isinstance(x, Exception) for x in results) and await compare_options(results[0][0], results[1][0]):
                logger.info("inspo %s options too alike; remaking the second", s["id"])
                results[1] = await make_art(s, look_ids[1], keep, decorations, refs, dirs[1], doms[1], differ=True)
        except Exception as exc:
            logger.error("inspo compare failed: %s", str(exc)[:200])
        names = [d["name"].lower() async for d in db.templates.find(
            {"session_id": s["id"], "kind": "custom", "status": "ready", "id": {"$nin": look_ids}}, {"name": 1})]
        for lid, d, res in zip(look_ids, dirs, results):
            if isinstance(res, Exception):
                logger.error("inspo %s failed after retries: %s", lid, str(res)[:200])
                await db.templates.update_one({"id": lid}, {"$set": {"status": "failed", "error": str(res)[:200]}})
                continue
            art, qa, prompt = res
            fallback = f"{keep[0]} {d['name']}".capitalize()
            name = qa.get("name") or fallback
            if name.lower() in names:
                name = fallback
            n = 2
            while name.lower() in names:  # owner rounds past the second reuse the four directions
                name, n = f"{fallback} {n}", n + 1
            names.append(name.lower())
            await save_look(s, lid, art, qa, prompt, name, bool(qa.get("panel")))
        # a round where nothing came out doesn't use up one of the host's rounds
        if all(isinstance(x, Exception) for x in results) and not retry:
            await db.inspo_sessions.update_one({"id": s["id"], "rounds": {"$gt": 0}}, {"$inc": {"rounds": -1}})
        await db.inspo_sessions.update_one({"id": s["id"]}, {"$set": {"generating": False}})

    @r.post("/inspo/{sid}/generate")
    async def generate(sid: str, body: GenIn, x_inspo_token: Annotated[Optional[str], Header()] = None,
                       x_studio_token: Annotated[Optional[str], Header()] = None):
        s = await session_for(sid, x_inspo_token)
        owner = await is_owner(x_studio_token)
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
            raise HTTPException(429, "You've used both rounds of new artwork for this invite. Pick one of the options you have, or start over with other images tomorrow.")
        if s["rounds"] == 0 and not owner:
            since = now_utc() - timedelta(days=1)
            used = await db.inspo_sessions.count_documents(
                {"ip_hash": s["ip_hash"], "first_generated_at": {"$gte": since}, "cap_reset": {"$ne": True}})
            if used >= MAX_GEN_SESSIONS_PER_DAY:
                raise HTTPException(429, "You've made new artwork for 3 invites today. Come back tomorrow, or pick one of the presets.")
        res = await db.inspo_sessions.update_one(
            {"id": sid, "rounds": s["rounds"], "generating": False},
            {"$inc": {"rounds": 1}, "$set": {"generating": True, "chosen": {"keep": keep, "decorations": decorations},
                                             **({"first_generated_at": now_utc()} if s["rounds"] == 0 else {})}})
        if not res.modified_count:
            raise HTTPException(409, "Still making your look.")
        round_no = s["rounds"] + 1
        look_ids = []
        for i in range(2):
            lid = f"cx-{uuid.uuid4().hex}"
            look_ids.append(lid)
            await db.templates.insert_one({
                "id": lid, "kind": "custom", "session_id": sid, "occasion": "house_party",
                "order": round_no * 10 + i, "name": "", "direction": round_directions(round_no)[i]["key"], "source": "generated",
                "prompt": "", "text_areas": [DEFAULT_AREA], "align": "center", "plate": None, "variants": [],
                "approved": False, "status": "generating", "error": None, "image_path": None, "image_version": None,
                "updated_at": now_utc().isoformat()})
        s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})
        s["brief"] = {**s["brief"], "drop": [d for d in s["brief"].get("drop", []) if d not in restored]}
        asyncio.create_task(run_round(s, look_ids, keep, decorations, round_no))
        return await session_payload(s, owner)

    def start_retry(s: dict, failed: list[dict]) -> None:
        dirs = [next((d for d in DIRECTIONS if d["key"] == f.get("direction")), DIRECTIONS[i % 2]) for i, f in enumerate(failed)]
        chosen = s.get("chosen") or {"keep": s["brief"]["keep"], "decorations": s["brief"]["decorations"]}
        asyncio.create_task(run_round(s, [f["id"] for f in failed], chosen["keep"], chosen["decorations"], s["rounds"], dirs, True))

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
        await db.templates.update_many({"id": {"$in": [f["id"] for f in failed]}}, {"$set": {"status": "generating", "error": None}})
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
