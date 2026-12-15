import asyncio
import base64
import io
import json
import logging
import os
import re
import secrets
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Optional
from urllib.parse import urljoin, urlparse

import numpy as np
import requests
from fastapi import APIRouter, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from PIL import Image
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from emergentintegrations.llm.chat import ImageContent, LlmChat, UserMessage
from invites import client_ip, sha
from render import _contrast
from storage import APP_NAME, put_object
from templates_seed import IMAGE_RULES

logger = logging.getLogger(__name__)

PIN_CACHE = Path("/tmp/knock_pin_cache")
PIN_CACHE.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
MAX_SOURCES = 3
MAX_UPLOAD = 10 * 1024 * 1024
MAX_ROUNDS = 2
MAX_GEN_SESSIONS_PER_DAY = 3
MAX_ANALYSES_PER_DAY = 12
GEN_MODEL = "gemini-3-pro-image-preview"
INK, PAPER = "#15130F", "#F4EFE4"

MESSAGES = {
    "instagram": "Instagram links can't be read here. Take a screenshot of the post and upload it instead.",
    "not_pinterest": "That isn't a Pinterest link. Paste a pin link (pin.it/… or pinterest.com/pin/…), or upload the image.",
    "board": "That's a board or profile, not a single pin. Open one pin and copy its link, or save the image and upload it.",
    "video": "That pin is a video, so there's no still image to read. Save a screenshot of it and upload that instead.",
    "missing": "We couldn't open that pin. It may be private or deleted. Save the image and upload it instead.",
    "rate_limited": "Pinterest is asking us to slow down. Save the image from the pin and upload it, or try the link again in a few minutes.",
    "signin": "Pinterest wants a sign-in before it shows that pin. Save the image and upload it instead.",
    "unreadable": "We couldn't read that pin. Save the image and upload it instead.",
}
FONT_SETS = {
    "collage": [("Anton", "Instrument Serif", True), ("Archivo Black", "Playfair Display", True), ("Bebas Neue", "Yellowtail", True)],
    "watercolour": [("Cormorant Garamond", "Cormorant Garamond", False), ("Playfair Display", "Playfair Display", False), ("Pinyon Script", "Marcellus", False)],
    "photo": [("Archivo Black", "DM Serif Display", True), ("Anton", "Instrument Serif", True), ("Oswald", "Playfair Display", True)],
    "line art": [("Bebas Neue", "Yellowtail", True), ("Anton", "Caveat", True), ("Cinzel", "Cormorant Garamond", False)],
    "illustration": [("Archivo Black", "Instrument Serif", True), ("Alfa Slab One", "Playfair Display", True), ("Playfair Display", "Playfair Display", False)],
    "print": [("Anton", "Instrument Serif", True), ("Bebas Neue", "DM Serif Display", True), ("Archivo Black", "Cormorant Garamond", True)],
}
GEN_AREA = {"x": 14, "y": 32, "w": 72, "h": 36}


class PinError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ---------- small helpers ----------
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


def is_pinterest_host(host: str) -> bool:
    host = (host or "").lower()
    return host == "pin.it" or bool(re.fullmatch(r"([a-z0-9-]+\.)*pinterest\.(com|[a-z]{2}|co\.[a-z]{2}|com\.[a-z]{2})", host))


def is_pinimg(url: str) -> bool:
    u = urlparse(url)
    return u.scheme == "https" and (u.hostname or "").lower() == "i.pinimg.com"


def to_jpeg(raw: bytes, longest: int = 1600) -> bytes:
    img = Image.open(io.BytesIO(raw))
    img.seek(0)
    img = img.convert("RGB")
    img.thumbnail((longest, longest))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


# ---------- pinterest ----------
def _get(url: str, **kw) -> requests.Response:
    return requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en"}, timeout=15, allow_redirects=False, **kw)


def resolve_pin_id(url: str) -> str:
    u = urlparse(url.strip() if "://" in url else f"https://{url.strip()}")
    host = (u.hostname or "").lower()
    if host.endswith("instagram.com") or host == "instagr.am":
        raise PinError("instagram")
    if not is_pinterest_host(host):
        raise PinError("not_pinterest")
    current = u.geturl()
    for _ in range(6):
        m = re.search(r"/pin/(?:[^/]*--)?(\d{6,25})", urlparse(current).path)
        if m:
            return m.group(1)
        if urlparse(current).hostname != "pin.it" and "url_shortener" not in current:
            break
        resp = _get(current)
        if resp.status_code == 429:
            raise PinError("rate_limited")
        loc = resp.headers.get("location")
        if resp.status_code not in (301, 302, 303, 307, 308) or not loc:
            raise PinError("missing")
        current = urljoin(current, loc)
        if not is_pinterest_host(urlparse(current).hostname):
            raise PinError("unreadable")
    path = urlparse(current).path.strip("/")
    if "login" in path:
        raise PinError("signin")
    if path and "pin" not in path.split("/"):
        raise PinError("board")
    raise PinError("missing")


def _is_video(page: str, pin_id: str) -> bool:
    if re.search(r'property="og:video', page):
        return True
    anchor = page.find(f'"id":"{pin_id}"')
    if anchor < 0:
        return False
    window = page[max(0, anchor - 25000): anchor + 25000]
    return '"video_list":{"V_' in window


def fetch_pin_image(pin_id: str) -> tuple[str, bytes]:
    canonical = f"https://www.pinterest.com/pin/{pin_id}/"
    image_url = None
    o = _get(f"https://www.pinterest.com/oembed.json?url={canonical}")
    if o.status_code == 429:
        raise PinError("rate_limited")
    if o.status_code == 200:
        thumb = o.json().get("thumbnail_url") or ""
        if is_pinimg(thumb):
            image_url = re.sub(r"/\d+x/", "/736x/", thumb, count=1)
    page = _get(canonical)
    if page.status_code == 429:
        raise PinError("rate_limited")
    if page.status_code in (301, 302) and "login" in (page.headers.get("location") or ""):
        if not image_url:
            raise PinError("signin")
    elif page.status_code == 200:
        if _is_video(page.text, pin_id):
            raise PinError("video")
        if not image_url:
            m = re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', page.text) or \
                re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', page.text)
            if m and is_pinimg(m.group(1)):
                image_url = m.group(1)
    elif not image_url:
        raise PinError("missing" if page.status_code == 404 else "unreadable")
    if not image_url:
        raise PinError("signin" if page.status_code == 200 else "unreadable")
    return image_url, download_pin_image(image_url)


def download_pin_image(image_url: str) -> bytes:
    if not is_pinimg(image_url):
        raise PinError("unreadable")
    img = _get(image_url)
    if img.status_code == 429:
        raise PinError("rate_limited")
    if img.status_code != 200 or len(img.content) > MAX_UPLOAD:
        raise PinError("unreadable")
    try:
        return to_jpeg(img.content)
    except Exception:
        raise PinError("unreadable")


# ---------- colour ----------
def _srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def _lab_to_srgb(lab: np.ndarray) -> np.ndarray:
    fy = (lab[..., 0] + 16) / 116
    fx, fz = fy + lab[..., 1] / 500, fy - lab[..., 2] / 200
    f = np.stack([fx, fy, fz], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.95047, 1.0, 1.08883])
    m = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    c = np.clip(xyz @ m.T, 0, 1)
    c = np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(c * 255, 0, 255).astype(np.uint8)


def composite(images: list[bytes]) -> Image.Image:
    tiles = [Image.open(io.BytesIO(b)).convert("RGB").resize((160, 160)) for b in images]
    sheet = Image.new("RGB", (160 * len(tiles), 160))
    for i, t in enumerate(tiles):
        sheet.paste(t, (160 * i, 0))
    return sheet


def palette_of(img: Image.Image, n: int = 5) -> list[str]:
    q = img.quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[: n * 3]
    counts = sorted(q.getcolors(), reverse=True)
    return [f"#{pal[i * 3]:02x}{pal[i * 3 + 1]:02x}{pal[i * 3 + 2]:02x}" for _, i in counts][:n]


def _rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def palette_distance(a: list[str], b: list[str]) -> float:
    la = _srgb_to_lab(np.array([_rgb(c) for c in a]))
    lb = _srgb_to_lab(np.array([_rgb(c) for c in b]))
    d = np.linalg.norm(la[:, None, :] - lb[None, :, :], axis=-1)
    return float(d.min(axis=1).mean() + d.min(axis=0).mean())


def recolour(art: bytes, target: Image.Image) -> bytes:
    src = np.asarray(Image.open(io.BytesIO(art)).convert("RGB"), dtype=float)
    lab = _srgb_to_lab(src)
    tl = _srgb_to_lab(np.asarray(target, dtype=float)).reshape(-1, 3)
    ms, ss = lab.reshape(-1, 3).mean(0), lab.reshape(-1, 3).std(0) + 1e-6
    mt, st = tl.mean(0), tl.std(0) + 1e-6
    ratio = np.clip(st / ss, 0.6, 1.8)
    moved = (lab - ms) * ratio + mt
    out = _lab_to_srgb(lab * 0.15 + moved * 0.85)
    buf = io.BytesIO()
    Image.fromarray(out).save(buf, "JPEG", quality=90, optimize=True, progressive=True)
    return buf.getvalue()


def area_colour(art: bytes, area: dict) -> str:
    img = Image.open(io.BytesIO(art)).convert("RGB")
    w, h = img.size
    box = (int(area["x"] / 100 * w), int(area["y"] / 100 * h),
           int((area["x"] + area["w"]) / 100 * w), int((area["y"] + area["h"]) / 100 * h))
    r, g, b = np.asarray(img.crop(box), dtype=float).reshape(-1, 3).mean(0)
    return f"#{int(r):02x}{int(g):02x}{int(b):02x}"


def text_colours(bg: str, palette: list[str]) -> tuple[str, Optional[str]]:
    """Best readable text colour on bg; if nothing reaches 4.5:1, fall back to ink on a paper plate."""
    best = max(palette + [INK, PAPER], key=lambda c: _contrast(bg, c))
    if _contrast(bg, best) >= 4.5:
        return best, None
    return INK, PAPER


# ---------- vision ----------
async def describe(images: list[bytes]) -> dict:
    contents = [ImageContent(image_base64=base64.b64encode(to_jpeg(b, 1024)).decode()) for b in images]
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                   system_message="You are an art director describing visual style. You answer with JSON only."
                   ).with_model("anthropic", "claude-sonnet-5-5")
    prompt = ('Describe the shared visual style of these inspiration images for a party invitation designer. '
              'Reply with JSON only: {"medium": one of ["collage","watercolour","photo","line art","illustration","print"], '
              '"motifs": [up to 6 short object nouns], "layout": "one short phrase", "mood": "three or four words", '
              '"note": "one or two sentences describing the style in your own words"}. '
              'Describe style only. Do not mention any text, brand, logo, artist or person.')
    text = await chat.send_message(UserMessage(text=prompt, file_contents=contents))
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    medium = data.get("medium") if data.get("medium") in FONT_SETS else "illustration"
    return {"medium": medium, "motifs": [str(m)[:30] for m in data.get("motifs", [])][:6],
            "layout": str(data.get("layout", ""))[:120], "mood": str(data.get("mood", ""))[:80],
            "note": str(data.get("note", ""))[:400]}


def gen_prompt(style: dict, palette: list[str], take: int) -> str:
    angle = ("Stay close to the described medium and mood." if take == 0 else
             "Make a bolder, different composition with the same medium and palette.")
    return (f"Original background artwork for a house party invitation, made only from this written brief.\n"
            f"Medium: {style['medium']}. Motifs: {', '.join(style['motifs']) or 'party objects'}. "
            f"Layout: {style['layout']}. Mood: {style['mood']}. {style['note']}\n"
            f"Main colours: {', '.join(palette)}.\n{angle}\n"
            "Place the motifs around the edges and keep a large calm empty area in the middle of the page "
            "(roughly the middle third, from 15% to 85% across) for text.\n"
            "This is new original artwork from a written description; do not imitate any specific existing image, "
            "invitation, poster or brand.\n\n" + IMAGE_RULES)


# ---------- router ----------
class PinIn(BaseModel):
    url: str = Field(min_length=3, max_length=500)


def create_inspo_router(db, Template, load_art) -> APIRouter:
    r = APIRouter(prefix="/api")

    def visitor(request: Request) -> str:
        return sha(client_ip(request))

    async def session_for(sid: str, token: Optional[str]) -> dict:
        s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})
        if not s or not token or s["token_hash"] != sha(token):
            raise HTTPException(404, "Inspiration not found")
        return s

    async def looks_for(s: dict) -> list[dict]:
        docs = await db.templates.find({"session_id": s["id"], "kind": "custom"}, {"_id": 0}).sort("order", 1).to_list(20)
        return [Template.from_mongo(d).public() | {"status": d["status"], "source": d.get("source")} for d in docs]

    async def session_payload(s: dict) -> dict:
        return {"session_id": s["id"], "palette": s["palette"], "style": s["style"], "rounds_used": s["rounds"],
                "rounds_left": MAX_ROUNDS - s["rounds"], "generating": s.get("generating", False),
                "looks": await looks_for(s)}

    # ----- pins -----
    @r.post("/inspo/pin")
    async def read_pin(body: PinIn, request: Request):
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

    # ----- analyse -----
    async def save_look(s_id: str, order: int, name: str, source: str, art: bytes, base: dict, prompt: str) -> None:
        version = uuid.uuid4().hex
        path = f"{APP_NAME}/custom/{s_id}/{version}.jpg"
        res = await run_in_threadpool(put_object, path, art, "image/jpeg")
        await db.templates.update_one({"id": base["id"]}, {"$set": {
            **base, "name": name, "source": source, "order": order, "prompt": prompt, "status": "ready",
            "image_path": res["path"], "image_version": version, "updated_at": now_utc().isoformat()}}, upsert=True)

    def styled_variants(fonts: list, colour: str) -> list[dict]:
        return [{"display": d, "accent": a, "color": colour, "accent_color": colour, "caps": caps} for d, a, caps in fonts]

    async def instant_look(s_id: str, palette: list[str], target: Image.Image) -> None:
        presets = await db.templates.find({"occasion": "house_party", "kind": "template", "approved": True,
                                           "image_version": {"$ne": None}}, {"_id": 0}).to_list(50)
        if not presets:
            return
        scored = []
        for t in presets:
            if t.get("palette_version") != t["image_version"]:
                art = await load_art(t)
                t["palette"] = await run_in_threadpool(lambda: palette_of(Image.open(io.BytesIO(art)).convert("RGB").resize((180, 320))))
                await db.templates.update_one({"id": t["id"]}, {"$set": {"palette": t["palette"], "palette_version": t["image_version"]}})
            scored.append((palette_distance(palette, t["palette"]), t))
        t = min(scored, key=lambda x: x[0])[1]
        art = await run_in_threadpool(recolour, await load_art(t), target)
        variants = t["variants"]
        if not t.get("plate"):
            colour, plate = text_colours(await run_in_threadpool(area_colour, art, t["text_areas"][0]), palette)
            variants = [{**v, "color": colour, "accent_color": colour} for v in variants]
        else:
            plate = t["plate"]
        base = {"id": f"cx-{uuid.uuid4().hex}", "kind": "custom", "session_id": s_id, "occasion": "house_party",
                "text_areas": t["text_areas"], "align": t["align"], "plate": plate, "variants": variants,
                "approved": False, "error": None, "model": None, "based_on": t["id"]}
        await save_look(s_id, 0, f"{t['name']}, in your colours", "instant", art, base, "recoloured preset")

    @r.post("/inspo/analyze")
    async def analyze(request: Request, pins: str = Form(default=""), files: list[UploadFile] = File(default=[])):
        v = visitor(request)
        pin_ids = [p for p in pins.split(",") if p.strip()][:MAX_SOURCES]
        if not pin_ids and not files:
            raise HTTPException(400, "Add a pin link or an image first.")
        if len(pin_ids) + len(files) > MAX_SOURCES:
            raise HTTPException(400, f"Use up to {MAX_SOURCES} images in total.")
        since = now_utc() - timedelta(days=1)
        if await db.inspo_sessions.count_documents({"ip_hash": v, "created_at": {"$gte": since}}) >= MAX_ANALYSES_PER_DAY:
            raise HTTPException(429, "That's a lot of inspiration for one day. Pick one of the presets, or come back tomorrow.")
        images = []
        for p in pin_ids:
            f = PIN_CACHE / f"{p}.jpg"
            if not re.fullmatch(r"\d{6,25}", p) or not f.exists():
                raise HTTPException(400, "One of the pins needs to be added again.")
            images.append(f.read_bytes())
        for up in files:
            raw = await up.read(MAX_UPLOAD + 1)
            if len(raw) > MAX_UPLOAD:
                raise HTTPException(413, "Each image must be under 10 MB.")
            try:
                images.append(await run_in_threadpool(to_jpeg, raw))
            except Exception:
                raise HTTPException(400, "That file isn't an image we can read. Try a JPG or PNG.")
        target = await run_in_threadpool(composite, images)
        palette = await run_in_threadpool(palette_of, target)
        try:
            style = await describe(images)
        except Exception as exc:
            logger.error("describe failed: %s", str(exc)[:200])
            raise HTTPException(502, "Couldn't read the style right now. Try again.")
        token = secrets.token_urlsafe(24)
        s = {"id": uuid.uuid4().hex, "token_hash": sha(token), "ip_hash": v, "palette": palette, "style": style,
             "pin_ids": pin_ids, "rounds": 0, "generating": False, "invite_id": None, "created_at": now_utc()}
        await db.inspo_sessions.insert_one(dict(s))
        await instant_look(s["id"], palette, target)
        return {"token": token, **(await session_payload(s))}

    @r.get("/inspo/{sid}")
    async def get_session(sid: str, x_inspo_token: Annotated[Optional[str], Header()] = None):
        return await session_payload(await session_for(sid, x_inspo_token))

    # ----- generate -----
    async def generate_one(s: dict, look_id: str, take: int) -> None:
        prompt = gen_prompt(s["style"], s["palette"], take)
        try:
            chat = (LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                            system_message="You are an illustrator making invitation artwork. You return only an image.")
                    .with_model("gemini", GEN_MODEL)
                    .with_params(modalities=["image", "text"], image_config={"aspect_ratio": "9:16"}))
            _, imgs = await chat.send_message_multimodal_response(UserMessage(text=prompt))
            if not imgs:
                raise RuntimeError("no image")
            from server import to_portrait_jpeg
            art = await run_in_threadpool(to_portrait_jpeg, base64.b64decode(imgs[0]["data"]))
            colour, plate = text_colours(await run_in_threadpool(area_colour, art, GEN_AREA), s["palette"])
            doc = await db.templates.find_one({"id": look_id}, {"_id": 0})
            base = {k: doc[k] for k in ("id", "kind", "session_id", "occasion", "text_areas", "align", "approved")}
            base.update(plate=plate, variants=styled_variants(FONT_SETS[s["style"]["medium"]], colour), error=None, model=GEN_MODEL)
            await save_look(s["id"], doc["order"], doc["name"], "generated", art, base, prompt)
        except Exception as exc:
            logger.error("inspo generation failed: %s", str(exc)[:200])
            await db.templates.update_one({"id": look_id}, {"$set": {"status": "failed", "error": "generation failed"}})

    async def run_round(s: dict, look_ids: list[str]) -> None:
        await asyncio.gather(*(generate_one(s, lid, i) for i, lid in enumerate(look_ids)))
        await db.inspo_sessions.update_one({"id": s["id"]}, {"$set": {"generating": False}})

    @r.post("/inspo/{sid}/generate")
    async def generate(sid: str, request: Request, x_inspo_token: Annotated[Optional[str], Header()] = None):
        s = await session_for(sid, x_inspo_token)
        if s.get("invite_id"):
            raise HTTPException(400, "This inspiration already became an invite.")
        if s.get("generating"):
            raise HTTPException(409, "Still making your look.")
        if s["rounds"] >= MAX_ROUNDS:
            raise HTTPException(429, "You've used both rounds of new artwork for this invite. Pick one of the looks you have, or use the recoloured preset.")
        if s["rounds"] == 0:
            since = now_utc() - timedelta(days=1)
            used = await db.inspo_sessions.count_documents({"ip_hash": s["ip_hash"], "first_generated_at": {"$gte": since}})
            if used >= MAX_GEN_SESSIONS_PER_DAY:
                raise HTTPException(429, "You've made new artwork for 3 invites today. Come back tomorrow, or use the recoloured preset, which is always free.")
        res = await db.inspo_sessions.update_one(
            {"id": sid, "rounds": s["rounds"], "generating": False},
            {"$inc": {"rounds": 1}, "$set": {"generating": True, **({"first_generated_at": now_utc()} if s["rounds"] == 0 else {})}})
        if not res.modified_count:
            raise HTTPException(409, "Still making your look.")
        round_no = s["rounds"] + 1
        look_ids = []
        for i in range(2):
            lid = f"cx-{uuid.uuid4().hex}"
            look_ids.append(lid)
            await db.templates.insert_one({
                "id": lid, "kind": "custom", "session_id": sid, "occasion": "house_party",
                "order": round_no * 10 + i, "name": f"New look {round_no * 2 - 1 + i}", "source": "generated",
                "prompt": "", "text_areas": [GEN_AREA], "align": "center", "plate": None, "variants": [],
                "approved": False, "status": "generating", "error": None, "image_path": None, "image_version": None,
                "updated_at": now_utc().isoformat()})
        s = await db.inspo_sessions.find_one({"id": sid}, {"_id": 0})
        asyncio.create_task(run_round(s, look_ids))
        return await session_payload(s)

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
    """The invite is made: drop the host's reference images; only the original artwork stays."""
    await db.inspo_sessions.update_one({"id": s["id"]}, {"$set": {"invite_id": invite_id, "pin_ids": []}})
    for p in s.get("pin_ids", []):
        (PIN_CACHE / f"{p}.jpg").unlink(missing_ok=True)
