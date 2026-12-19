import asyncio
import base64
import hashlib
import hmac
import io
import json
import logging
import os
import secrets
import uuid
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal, Optional

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorClient
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, IndexModel
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from emergentintegrations.llm.chat import LlmChat, UserMessage  # noqa: E402

from storage import APP_NAME, get_object, put_object  # noqa: E402
from templates_seed import IMAGE_RULES, seed_templates  # noqa: E402
from maps import create_maps_router
from clerk_auth import clerk_router
from hosts import create_host_router
from invites import create_invite_router  # noqa: E402
from reminders import create_reminder_router  # noqa: E402
from inspo import create_inspo_router  # noqa: E402
from openings import DEFAULT_BELL, DEFAULT_CORNERS, bbox, bell_box, build_layers, to_jpeg  # noqa: E402
from textstyle import HOUSE_PAIRINGS, house_fix, house_variants, look_mood  # noqa: E402

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

INDEXES: dict[str, list[IndexModel]] = {
    "templates": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("occasion", ASCENDING), ("order", ASCENDING)], name="occasion_order"),
    ],
    "studio_sessions": [
        IndexModel([("token_hash", ASCENDING)], name="token_hash", unique=True),
        IndexModel([("expires_at", ASCENDING)], name="expires_ttl", expireAfterSeconds=0),
    ],
    "studio_attempts": [IndexModel([("ip", ASCENDING)], name="ip", unique=True)],
    "invites": [IndexModel([("id", ASCENDING)], name="id", unique=True),
                IndexModel([("owner_id", ASCENDING), ("created_at", ASCENDING)], name="owner_created")],
    "hosts": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True),
              IndexModel([("unsub_token", ASCENDING)], name="unsub_token")],
    "inspo_sessions": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("ip_hash", ASCENDING), ("created_at", ASCENDING)], name="ip_created"),
        IndexModel([("ip_hash", ASCENDING), ("first_generated_at", ASCENDING)], name="ip_first_gen"),
    ],
    "pin_cache": [IndexModel([("pin_id", ASCENDING)], name="pin_id", unique=True)],
    "rsvps": [
        IndexModel([("invite_id", ASCENDING), ("guest_token_hash", ASCENDING)], name="invite_guest", unique=True),
        IndexModel([("invite_id", ASCENDING), ("claim", ASCENDING)], name="invite_claim_unique", unique=True,
                   partialFilterExpression={"claim": {"$type": "string"}}),
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("invite_id", ASCENDING), ("ip_hash", ASCENDING), ("created_at", ASCENDING)], name="invite_ip_created"),
    ],
}

IMAGE_MODELS = {"detailed": "gemini-3-pro-image-preview", "fast": "gemini-3.1-flash-image-preview"}
ART_W, ART_H = 1080, 1920
THUMB_W = 400
ART_CACHE = Path("/tmp/knock_art_cache")
ART_CACHE.mkdir(exist_ok=True)
MAX_FAILS = 5
MAX_GLOBAL_FAILS = 20
GLOBAL_KEY = "__all__"
LOCK_MINUTES = 10
SESSION_HOURS = 12

gen_lock = asyncio.Lock()
app = FastAPI()
api = APIRouter(prefix="/api")


# ---------- models ----------
class TextArea(BaseModel):
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    w: float = Field(ge=4, le=100)
    h: float = Field(ge=4, le=100)
    tilt: float = Field(default=0, ge=-30, le=30)  # degrees, clockwise; a designed text space drawn at an angle
    plate: Optional[str] = None  # paper behind a designed details area that needs it


class Bell(BaseModel):
    x: float = Field(ge=0, le=100)  # centre, % of image width
    y: float = Field(ge=0, le=100)  # centre, % of image height
    d: float = Field(ge=1, le=30)  # diameter, % of image width


class Point(BaseModel):
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)


def bell_from_box(b: dict) -> dict:
    return {"x": round(b["x"] + b["w"] / 2, 2), "y": round(b["y"] + b["h"] / 2, 2), "d": round(max(1.0, min(b["w"], 30.0)), 2)}


class Variant(BaseModel):
    display: str
    accent: str
    color: str
    accent_color: str
    caps: bool = True
    detail: Optional[str] = None  # house party: the date and place font


class Template(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    occasion: str
    order: int
    prompt: str
    text_areas: list[TextArea]
    align: str
    plate: Optional[str] = None
    theme: Optional[str] = None  # no longer used: birthday is its own occasion
    group: Optional[str] = None  # a seasonal party's kind: "christmas", "new_year"
    plate_fit: bool = False
    text_w: Optional[float] = None
    variants: list[Variant] = []
    kind: Literal["template", "opening", "custom", "background", "pattern"] = "template"  # pattern: a home card's printed tile
    wide_version: Optional[str] = None  # backgrounds only: the laptop-shaped version
    bell: Optional[Bell] = None
    corners: Optional[list[Point]] = None  # uploaded door: top-left, top-right, bottom-right, bottom-left, % of the image
    hinge: Literal["left", "right"] = "left"
    layers_version: Optional[str] = None  # the door leaf and the doormat-and-shoes layer cut from the photo
    edge: Optional[str] = None  # the door's thickness colour
    spaces: bool = False  # text_areas are blank spaces the artwork made for the text
    title_band: bool = False  # the first space is a title band for the party name alone
    cake: bool = False  # birthday opening: the lit cake (image) and the same cake blown out
    effect: Optional[str] = None  # opening from the host's closed + open photos: door, blanket, doors, envelope, gift, cork, cake
    line: Optional[float] = None  # the hinge or fold line, % (doors: the centre split across; envelope: the fold down)
    sound_version: Optional[str] = None
    open_area: Optional[TextArea] = None
    card_version: Optional[str] = None  # blanket: where the spread blanket lies in the open photo
    out_version: Optional[str] = None
    flames: list[Point] = []  # each candle flame, % of the image, found from the two photos
    approved: bool = False
    status: str = "pending"
    error: Optional[str] = None
    image_path: Optional[str] = None
    image_version: Optional[str] = None
    model: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_mongo(cls, doc: dict) -> "Template":
        return cls(**{k: v for k, v in doc.items() if k != "_id"})

    def public(self) -> dict:
        d = self.model_dump(exclude={"prompt", "error", "image_path", "model"})
        d["image_url"] = f"/api/art/{self.id}?v={self.image_version}" if self.image_version else None
        tv = self.card_version or self.image_version  # the envelope's card shows the sealed reference photo
        d["thumb_url"] = f"/api/art/{self.id}/thumb?v={tv}" if tv else None
        if self.layers_version:
            d["leaf_url"] = f"/api/door-layer/{self.id}/leaf.png?v={self.layers_version}"
            d["front_url"] = f"/api/door-layer/{self.id}/front.png?v={self.layers_version}"
        if self.out_version:
            d["out_url"] = f"/api/art/{self.id}/out?v={self.out_version}"
        d["sound_url"] = f"/api/sound/{self.id}?v={self.sound_version}" if self.sound_version else None
        if self.kind == "background":
            d["wide_url"] = f"/api/bg/{self.id}/wide/1280.jpg?v={self.wide_version}" if self.wide_version else None
        return d

    def studio(self) -> dict:
        d = self.public()
        d.update(prompt=self.prompt, error=self.error, model=self.model)
        return d


class LoginIn(BaseModel):
    passcode: str = Field(min_length=1, max_length=200)


class TemplatePatch(BaseModel):
    prompt: Optional[str] = Field(default=None, min_length=10, max_length=4000)
    text_areas: Optional[list[TextArea]] = Field(default=None, min_length=1, max_length=3)
    approved: Optional[bool] = None
    bell: Optional[Bell] = None
    corners: Optional[list[Point]] = Field(default=None, min_length=4, max_length=4)
    hinge: Optional[Literal["left", "right"]] = None
    flames: Optional[list[Point]] = Field(default=None, max_length=40)
    line: Optional[float] = Field(default=None, ge=0, le=100)


class RegenIn(BaseModel):
    model: Literal["detailed", "fast"] = "detailed"
    edit: Optional[str] = Field(default=None, max_length=1000)  # change the current artwork instead of making a new one


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------- studio auth ----------
def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    hops = [h.strip() for h in fwd.split(",")] if fwd else []
    if hops:
        return hops[-3] if len(hops) >= 3 else hops[0]
    return request.client.host if request.client else "unknown"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def require_studio(x_studio_token: Annotated[Optional[str], Header()] = None) -> None:
    if not x_studio_token:
        raise HTTPException(401, "Studio passcode required")
    sess = await db.studio_sessions.find_one({"token_hash": hash_token(x_studio_token)})
    if not sess or sess["expires_at"].replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(401, "Studio session expired")


async def check_locked(key: str, now: datetime) -> None:
    rec = await db.studio_attempts.find_one({"ip": key}) or {}
    locked = rec.get("locked_until")
    if locked and locked.replace(tzinfo=timezone.utc) > now:
        wait = int((locked.replace(tzinfo=timezone.utc) - now).total_seconds())
        raise HTTPException(429, f"Too many wrong tries. Try again in {max(1, wait // 60 + 1)} min.")


async def record_fail(key: str, limit: int, now: datetime) -> int:
    rec = await db.studio_attempts.find_one({"ip": key}) or {}
    fails = rec.get("fails", 0) + 1
    update = {"fails": fails, "locked_until": None}
    if fails >= limit:
        update = {"fails": 0, "locked_until": now + timedelta(minutes=LOCK_MINUTES)}
    await db.studio_attempts.update_one({"ip": key}, {"$set": update}, upsert=True)
    return fails


@api.post("/studio/login")
async def studio_login(body: LoginIn, request: Request):
    ip = client_ip(request)
    now = datetime.now(timezone.utc)
    # per-visitor lock, plus a site-wide lock so spoofed forwarding headers can't buy unlimited tries
    await check_locked(GLOBAL_KEY, now)
    await check_locked(ip, now)
    if not hmac.compare_digest(body.passcode.encode(), os.environ["STUDIO_PASSCODE"].encode()):
        fails = await record_fail(ip, MAX_FAILS, now)
        global_fails = await record_fail(GLOBAL_KEY, MAX_GLOBAL_FAILS, now)
        if fails >= MAX_FAILS or global_fails >= MAX_GLOBAL_FAILS:
            raise HTTPException(429, f"Too many wrong tries. Try again in {LOCK_MINUTES} min.")
        raise HTTPException(401, f"Wrong passcode. {MAX_FAILS - fails} tries left.")
    await db.studio_attempts.update_one({"ip": ip}, {"$set": {"fails": 0, "locked_until": None}}, upsert=True)
    token = secrets.token_urlsafe(32)
    await db.studio_sessions.insert_one({"token_hash": hash_token(token),
                                         "expires_at": now + timedelta(hours=SESSION_HOURS)})
    return {"token": token}


# ---------- art generation ----------
def to_portrait_jpeg(raw: bytes, size: tuple[int, int] = (ART_W, ART_H)) -> bytes:
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = img.size
    target = size[0] / size[1]
    if w / h > target:
        nw = int(h * target)
        img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / target)
        img = img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    img = img.resize(size, Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90, optimize=True, progressive=True)
    return out.getvalue()


async def make_wide(template_id: str, tall: bytes, prompt: str, model: str) -> None:
    """The laptop shape of a background: the same surface, made wide, using the tall one as its reference."""
    from emergentintegrations.llm.chat import ImageContent
    chat = (LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                    system_message="You are an artist making abstract background textures. You return only an image.")
            .with_model("gemini", model).with_params(modalities=["image", "text"], image_config={"aspect_ratio": "16:9"}))
    text, images = await chat.send_message_multimodal_response(UserMessage(
        text=f"{prompt}\nMake the same surface as the attached image, in a wide landscape shape: same colours, strokes and "
             "softness, continued at the left and right so the join cannot be seen; leave the middle as it is.",
        file_contents=[ImageContent(image_base64=base64.b64encode(tall).decode())]))
    if not images:
        raise RuntimeError(text or "No wide image came back")
    jpeg = await run_in_threadpool(to_portrait_jpeg, base64.b64decode(images[0]["data"]), (1920, 1080))
    version = uuid.uuid4().hex
    res = await run_in_threadpool(put_object, f"{APP_NAME}/art/{template_id}/wide-{version}.jpg", jpeg, "image/jpeg")
    (ART_CACHE / f"{version}.jpg").write_bytes(jpeg)
    await db.templates.update_one({"id": template_id}, {"$set": {"wide_path": res["path"], "wide_version": version}})


async def generate_art(template_id: str, model_key: str, refs: Optional[list[bytes]] = None, edit: Optional[str] = None) -> None:
    async with gen_lock:
        doc = await db.templates.find_one({"id": template_id})
        if not doc:
            return
        try:
            role = ("You are a photographer making architectural product photos." if doc.get("photo")
                    else "You are an artist making abstract background textures." if doc.get("plain")
                    else "You are an illustrator making invitation artwork.")
            chat = (LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                            system_message=f"{role} You return only an image.")
                    .with_model("gemini", IMAGE_MODELS[model_key])
                    .with_params(modalities=["image", "text"], image_config={"aspect_ratio": "9:16"}))
            prompt = doc["prompt"] if doc.get("photo") or doc.get("plain") else f"{doc['prompt']}\n\n{IMAGE_RULES}"
            files = None
            if edit and doc.get("image_version"):
                from emergentintegrations.llm.chat import ImageContent
                prompt = (f"Edit the attached artwork. {edit}\nKeep everything else exactly as it is: same picture, colours, "
                          "texture, composition and empty text space. No words, letters or numbers. Return the full tall 9:16 image.")
                files = [ImageContent(image_base64=base64.b64encode(await load_art(doc)).decode())]
            elif refs:
                from emergentintegrations.llm.chat import ImageContent
                prompt += ("\nThe attached photo is a style reference only: make an original photo in the same spirit, "
                           "do not copy it.")
                files = [ImageContent(image_base64=base64.b64encode(r).decode()) for r in refs]
            text, images = await chat.send_message_multimodal_response(UserMessage(text=prompt, file_contents=files))
            if not images:
                raise RuntimeError(text or "No image came back")
            jpeg = await run_in_threadpool(to_portrait_jpeg, base64.b64decode(images[0]["data"]))
            version = uuid.uuid4().hex
            path = f"{APP_NAME}/art/{template_id}/{version}.jpg"
            result = await run_in_threadpool(put_object, path, jpeg, "image/jpeg")
            (ART_CACHE / f"{version}.jpg").write_bytes(jpeg)
            await db.templates.update_one({"id": template_id}, {
                "$set": {"status": "ready", "error": None, "image_path": result["path"],
                         "image_version": version, "model": IMAGE_MODELS[model_key], "updated_at": now_iso()},
                "$push": {"history": {"path": result["path"], "at": now_iso()}}})
            logger.info("art ready for %s", template_id)
            if doc.get("approved"):
                await pin_approvals()
            if doc.get("photo"):
                await measure_door(template_id, jpeg)
            if doc.get("kind") == "background":
                await make_wide(template_id, jpeg, doc["prompt"], IMAGE_MODELS[model_key])
        except Exception as exc:
            logger.error("art failed for %s: %s", template_id, str(exc)[:300])
            fields = {"status": "failed", "error": str(exc)[:300], "updated_at": now_iso()}
            if doc.get("image_version"):
                fields["status"] = "ready"
            await db.templates.update_one({"id": template_id}, {"$set": fields})


def _box(b) -> Optional[dict]:
    try:
        x, y, w, h = (round(float(b[k]), 1) for k in ("x", "y", "w", "h"))
    except (TypeError, KeyError, ValueError):
        return None
    return {"x": x, "y": y, "w": w, "h": h} if w > 0 and h > 0 and x >= 0 and y >= 0 and x + w <= 100.5 and y + h <= 100.5 else None


def refine_door(jpeg: bytes, door: dict, bell: dict) -> tuple[dict, dict]:
    """Snap the vision boxes to the photo: door edges to the strongest straight seams, bell to the small object on the wall."""
    import numpy as np
    g = np.asarray(Image.open(io.BytesIO(jpeg)).convert("L").resize((270, 480)), dtype=float)
    H, W = g.shape
    gx, gy = np.abs(np.diff(g, axis=1)), np.abs(np.diff(g, axis=0))

    def snap(profile, guess, span):
        lo, hi = max(0, int(guess - span)), min(len(profile) - 1, int(guess + span))
        return lo + int(np.argmax(profile[lo:hi + 1]))
    y0, y1 = int(door["y"] / 100 * H), int((door["y"] + door["h"]) / 100 * H)
    cols = gx[max(0, y0):min(H, y1)].mean(0)
    def inner(profile, edge, step, span):
        """A same-colour frame: the leaf's own seam is a weaker line just inside the frame's outer edge."""
        lo, hi = sorted((edge + step, edge + step * span))
        lo, hi = max(0, lo), min(len(profile) - 1, hi)
        if hi <= lo:
            return edge
        i = lo + int(np.argmax(profile[lo:hi + 1]))
        return i if profile[i] >= 0.35 * profile[edge] else edge
    left = snap(cols, door["x"] / 100 * W, 0.06 * W)
    right = snap(cols, (door["x"] + door["w"]) / 100 * W, 0.06 * W)
    left, right = inner(cols, left, 2, 7), inner(cols, right, -2, 7)
    rows = gy[:, max(0, left):min(W - 1, right)].mean(1)
    top = snap(rows, door["y"] / 100 * H, 0.06 * H)
    top = inner(rows, top, 2, 9)
    bottom = snap(rows, (door["y"] + door["h"]) / 100 * H, 0.04 * H)
    if right - left > 0.3 * W and bottom - top > 0.4 * H:
        door = {"x": round(left / W * 100, 1), "y": round(top / H * 100, 1),
                "w": round((right - left) / W * 100, 1), "h": round((bottom - top) / H * 100, 1)}
    # the bell: the most contrasting small spot on the wall right of the door
    # search near the vision guess, past the door frame, so a patch of sunlight isn't mistaken for the bell
    gx_c, gy_c = (bell["x"] + bell["w"] / 2) / 100 * W, (bell["y"] + bell["h"] / 2) / 100 * H
    x_from = max(min(W - 10, int((door["x"] + door["w"] + 5) / 100 * W)), int(gx_c - 0.08 * W))
    r0 = max(0, int(gy_c - 0.14 * H))
    wall = g[r0:min(H, int(gy_c + 0.14 * H)), x_from:min(W - 2, int(gx_c + 0.1 * W))]
    if wall.size > 100:
        k = 7
        from numpy.lib.stride_tricks import sliding_window_view
        win = sliding_window_view(wall, (k, k)).std((-1, -2))  # a small button with a ring, not a soft patch of light
        r, c = np.unravel_index(int(np.argmax(win)), win.shape)
        cy, cx = r + k / 2 + r0, c + k / 2 + x_from
        bw, bh = max(bell["w"], 4.0), max(bell["h"], 4.0)  # text areas are at least 4% each way
        bell = {"x": round(cx / W * 100 - bw / 2, 1), "y": round(cy / H * 100 - bh / 2, 1), "w": bw, "h": bh}
    return door, bell


async def measure_door(template_id: str, jpeg: bytes) -> None:
    """Find the door leaf and the bell so the opening can cut the door out as its own layer."""
    from emergentintegrations.llm.chat import ImageContent
    prompt = ("This photo shows a closed front door in a wall. Give the exact boxes in percent of the image width and height. "
              'Reply with JSON only: {"door": {"x": left %, "y": top %, "w": width %, "h": height %} of the door leaf itself, '
              'inside its frame, not the frame or wall; "bell": {"x", "y", "w", "h"} of the doorbell button with its light ring}')
    try:
        chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                       system_message="You measure photos precisely. You answer with JSON only.").with_model("anthropic", "claude-sonnet-5-5")
        text = await chat.send_message(UserMessage(text=prompt, file_contents=[ImageContent(image_base64=base64.b64encode(jpeg).decode())]))
        import json, re
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        door, bell = _box(data.get("door")), _box(data.get("bell"))
        if door and bell:
            door, bell = await run_in_threadpool(refine_door, jpeg, door, bell)
            await db.templates.update_one({"id": template_id}, {"$set": {"text_areas": [door, bell], "bell": bell_from_box(bell)}})
    except Exception as exc:
        logger.error("door measure failed for %s: %s", template_id, str(exc)[:200])


PINS_FILE = ROOT_DIR / "approved_looks.json"
PIN_FIELDS = ("approved", "image_path", "image_version", "wide_path", "wide_version", "text_areas", "prompt", "variants",
              "corners", "bell", "hinge", "plate", "spaces", "title_band", "plate_fit", "text_w", "object_bounds",
              "cake", "out_path", "out_version", "flames", "effect", "line", "group", "open_area", "card_path", "card_version", "sound_path", "sound_version", "bell", "hinge", "photo", "uploaded", "name", "occasion", "kind", "order", "align", "font_mood", "guest_colours")


async def pin_approvals() -> None:
    """Writes every approved look and its artwork to a file in the code, so a fresh database (a new build) starts approved."""
    pins = {}
    # approved looks, plus your own uploaded artwork awaiting approval (it can't be painted again on a new build)
    async for d in db.templates.find({"$or": [{"approved": True}, {"uploaded": True, "retired": {"$ne": True}}], "kind": {"$in": ["template", "opening", "background", "pattern"]},
                                      "image_version": {"$ne": None}}, {"_id": 0}).sort("id", 1):
        pins[d["id"]] = {k: d[k] for k in PIN_FIELDS if d.get(k) is not None}
    try:
        PINS_FILE.write_text(json.dumps(pins, indent=1, sort_keys=True))
    except OSError as exc:
        logger.error("pin_approvals: %s", exc)


IDENTITY = ("name", "occasion", "kind", "order", "align", "photo", "uploaded")


def load_pins() -> dict:
    return json.loads(PINS_FILE.read_text()) if PINS_FILE.exists() else {}


def queue_generation(template_id: str, model_key: str, edit: Optional[str] = None) -> None:
    asyncio.create_task(generate_art(template_id, model_key, edit=edit))


# ---------- studio routes ----------
@api.get("/studio/templates", dependencies=[Depends(require_studio)])
async def studio_templates():
    docs = await db.templates.find({"kind": {"$ne": "custom"}, "retired": {"$ne": True}}, {"_id": 0}).sort([("occasion", 1), ("order", 1)]).to_list(200)
    return [Template.from_mongo(d).studio() for d in docs]


@api.patch("/studio/templates/{template_id}", dependencies=[Depends(require_studio)])
async def studio_update(template_id: str, body: TemplatePatch):
    fields = body.model_dump(exclude_none=True)
    if not fields:
        raise HTTPException(400, "Nothing to save")
    doc = await db.templates.find_one({"id": template_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Template not found")
    if fields.get("approved") and not doc.get("image_version"):
        raise HTTPException(400, "This template has no artwork yet")
    if fields.get("approved") and doc.get("kind") == "background":  # one page background at a time
        if not doc.get("wide_version"):
            raise HTTPException(400, "This background has no wide version yet")
        await db.templates.update_many({"kind": "background", "id": {"$ne": template_id}}, {"$set": {"approved": False}})
    if fields.get("approved") and doc.get("kind") == "opening":  # one opening per occasion (and seasonal kind)
        if not doc.get("layers_version") and doc.get("corners"):
            raise HTTPException(400, "This door's layers aren't ready yet")
        await db.templates.update_many({"kind": "opening", "occasion": doc["occasion"], "group": doc.get("group"), "id": {"$ne": template_id}}, {"$set": {"approved": False}})
    if fields.get("approved") and doc.get("kind") == "pattern":  # one printed tile per home card
        await db.templates.update_many({"kind": "pattern", "occasion": doc["occasion"], "id": {"$ne": template_id}}, {"$set": {"approved": False}})
    if "text_areas" in fields and len(fields["text_areas"]) != len(doc["text_areas"]):
        raise HTTPException(400, "Text area count must stay the same")
    if doc.get("corners") and ("corners" in fields or "bell" in fields):
        corners, bell = fields.get("corners", doc["corners"]), fields.get("bell", doc.get("bell") or DEFAULT_BELL)
        fields["text_areas"] = [bbox(corners), bell_box(bell)]
        if "corners" in fields and fields["corners"] != doc["corners"]:
            fields.update(await make_layers(doc, corners))
    fields["updated_at"] = now_iso()
    await db.templates.update_one({"id": template_id}, {"$set": fields})
    await pin_approvals()
    return Template.from_mongo(await db.templates.find_one({"id": template_id}, {"_id": 0})).studio()


@api.post("/studio/templates/{template_id}/regenerate", dependencies=[Depends(require_studio)])
async def studio_regenerate(template_id: str, body: RegenIn):
    res = await db.templates.update_one({"id": template_id, "status": {"$ne": "generating"}},
                                        {"$set": {"status": "generating", "error": None}})
    if not res.matched_count:
        exists = await db.templates.count_documents({"id": template_id})
        raise HTTPException(404 if not exists else 409, "Template not found" if not exists else "Already generating")
    queue_generation(template_id, body.model, body.edit)
    return {"status": "generating"}


@api.post("/studio/generate-missing", dependencies=[Depends(require_studio)])
async def studio_generate_missing(body: RegenIn):
    docs = await db.templates.find({"image_version": None, "status": {"$ne": "generating"}, "retired": {"$ne": True},
                                    "kind": {"$in": ["template", "opening", "background"]}}, {"id": 1}).to_list(200)
    ids = [d["id"] for d in docs]
    if ids:
        await db.templates.update_many({"id": {"$in": ids}}, {"$set": {"status": "generating", "error": None}})
    for tid in ids:
        queue_generation(tid, body.model)
    return {"queued": ids}


# ---------- public routes ----------
@api.get("/templates")
async def public_templates(occasion: str, group: Optional[str] = None):
    q = {"approved": True, "kind": "template", "retired": {"$ne": True}, "occasion": occasion}
    if group:
        q["group"] = group
    docs = await db.templates.find(q, {"_id": 0}).sort("order", 1).to_list(100)
    return [Template.from_mongo(d).public() for d in docs]


SEASONS = [  # starting dates, as month-day; the host sets the real ones in the studio
    {"id": "christmas", "label": "Christmas", "starts": "11-15", "ends": "12-26", "order": 0},
    {"id": "new_year", "label": "New Year's Eve", "starts": "12-01", "ends": "01-01", "order": 1},
]
MMDD = r"^(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$"


def in_season(s: dict, today: Optional[str] = None) -> bool:
    today = today or datetime.now(timezone.utc).strftime("%m-%d")
    a, b = s["starts"], s["ends"]
    return a <= today <= b if a <= b else today >= a or today <= b  # a season may run over New Year


class SeasonPatch(BaseModel):
    starts: Optional[str] = Field(default=None, pattern=MMDD)
    ends: Optional[str] = Field(default=None, pattern=MMDD)


@api.get("/seasons")
async def public_seasons():
    docs = await db.seasons.find({}, {"_id": 0}).sort("order", 1).to_list(20)
    return [{"id": d["id"], "label": d["label"]} for d in docs if in_season(d)]


@api.get("/studio/seasons", dependencies=[Depends(require_studio)])
async def studio_seasons():
    docs = await db.seasons.find({}, {"_id": 0}).sort("order", 1).to_list(20)
    return [d | {"in_season": in_season(d)} for d in docs]


@api.patch("/studio/seasons/{season_id}", dependencies=[Depends(require_studio)])
async def studio_season_update(season_id: str, body: SeasonPatch):
    fields = body.model_dump(exclude_none=True)
    res = await db.seasons.update_one({"id": season_id}, {"$set": fields})
    if not res.matched_count:
        raise HTTPException(404, "No such season")
    d = await db.seasons.find_one({"id": season_id}, {"_id": 0})
    return d | {"in_season": in_season(d)}


async def load_art(doc: dict) -> bytes:
    cached = ART_CACHE / f"{doc['image_version']}.jpg"
    if cached.exists():
        return cached.read_bytes()
    data, _ = await run_in_threadpool(get_object, doc["image_path"])
    cached.write_bytes(data)
    return data


async def make_layers(doc: dict, corners: list[dict]) -> dict:
    """Cut the leaf and the front layer from the door photo and store them."""
    r = await run_in_threadpool(build_layers, await load_art(doc), corners)
    for name in ("leaf", "front"):
        await run_in_threadpool(put_object, f"{APP_NAME}/art/{doc['id']}/{name}-{r['version']}.png", r[name], "image/png")
    return {"layers_version": r["version"], "edge": r["edge"]}


@api.get("/door-layer/{template_id}/{layer}.png")
async def door_layer(template_id: str, layer: Literal["leaf", "front"], w: Optional[int] = None):
    doc = await db.templates.find_one({"id": template_id, "kind": "opening"}, {"_id": 0, "layers_version": 1})
    if not doc or not doc.get("layers_version"):
        raise HTTPException(404, "Door layers pending")
    cached = ART_CACHE / f"{doc['layers_version']}-{layer}.png"
    if not cached.exists():
        try:
            data, _ = await run_in_threadpool(get_object, f"{APP_NAME}/art/{template_id}/{layer}-{doc['layers_version']}.png")
        except Exception:
            raise HTTPException(502, "Door layer temporarily unavailable")
        cached.write_bytes(data)
    data = await sized(cached.read_bytes(), f"{doc['layers_version']}-{layer}", w, layer=True)
    return Response(content=data, media_type="image/webp" if w == PHONE_W else "image/png",
                    headers={"Cache-Control": "public, max-age=31536000, immutable"})


MAX_DOOR_BYTES = 15 * 1024 * 1024


@api.post("/studio/openings", dependencies=[Depends(require_studio)])
async def upload_door(file: UploadFile = File(...)):
    """A door photo from the studio: used as it is, with starting positions to fine-tune by eye."""
    data = await file.read(MAX_DOOR_BYTES + 1)
    if len(data) > MAX_DOOR_BYTES:
        raise HTTPException(413, "That image is over 15 MB")
    try:
        jpeg = await run_in_threadpool(to_jpeg, data)
        w, h = Image.open(io.BytesIO(jpeg)).size
    except Exception:
        raise HTTPException(400, "That file isn't an image we can read")
    if abs(w / h - 9 / 16) > 0.03:
        raise HTTPException(400, "Use a tall 9:16 photo, like a phone screen, so the door lines up on every screen")
    tid = f"open-house-upload-{uuid.uuid4().hex[:8]}"
    version = hashlib.sha1(jpeg).hexdigest()[:10]
    path = f"{APP_NAME}/art/{tid}/{version}.jpg"
    await run_in_threadpool(put_object, path, jpeg, "image/jpeg")
    count = await db.templates.count_documents({"kind": "opening", "occasion": "house_party"})
    doc = {"id": tid, "name": f"Uploaded door {count + 1}", "occasion": "house_party", "order": 100 + count, "kind": "opening",
           "prompt": "A door photo uploaded in the studio, used as it is.", "photo": True, "uploaded": True,
           "text_areas": [bbox(DEFAULT_CORNERS), bell_box(DEFAULT_BELL)], "align": "center", "variants": [],
           "corners": DEFAULT_CORNERS, "bell": DEFAULT_BELL, "hinge": "left", "approved": False, "status": "ready",
           "error": None, "image_path": path, "image_version": version, "history": [], "updated_at": now_iso()}
    doc.update(await make_layers(doc, DEFAULT_CORNERS))
    await db.templates.insert_one(doc)
    return Template.from_mongo(doc).studio()


def find_flames(lit: bytes, out: bytes) -> list[dict]:
    """The candle flames: bright spots in the lit photo that are gone in the blown-out one, left to right."""
    import numpy as np
    size = (180, 320)
    a = np.asarray(Image.open(io.BytesIO(lit)).convert("L").resize(size), dtype=np.int16)
    b = np.asarray(Image.open(io.BytesIO(out)).convert("L").resize(size), dtype=np.int16)
    mask = (a - b > 70) & (a > 200)
    seen, spots = np.zeros_like(mask), []
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        stack, pts = [(y0, x0)], []
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            pts.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < size[1] and 0 <= nx < size[0] and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(pts) >= 3:
            ys, xs = zip(*pts)
            spots.append({"x": round(sum(xs) / len(xs) / size[0] * 100, 1), "y": round(sum(ys) / len(ys) / size[1] * 100, 1), "n": len(pts)})
    merged = []  # one flame can show as a few bright pieces
    for p in sorted(spots, key=lambda p: -p["n"]):
        if all(abs(p["x"] - m["x"]) > 3 or abs(p["y"] - m["y"]) > 6 for m in merged):
            merged.append(p)
    return sorted(({"x": float(p["x"]), "y": float(p["y"])} for p in merged), key=lambda p: p["x"])[:40]


async def store_jpeg(tid: str, jpeg: bytes, prefix: str = "") -> tuple[str, str]:
    version = hashlib.sha1(jpeg).hexdigest()[:10]
    path = f"{APP_NAME}/art/{tid}/{prefix}{version}.jpg"
    await run_in_threadpool(put_object, path, jpeg, "image/jpeg")
    (ART_CACHE / f"{version}.jpg").write_bytes(jpeg)
    return path, version


async def read_tall(file: UploadFile) -> bytes:
    data = await file.read(MAX_DOOR_BYTES + 1)
    if len(data) > MAX_DOOR_BYTES:
        raise HTTPException(413, "That image is over 15 MB")
    try:
        return await run_in_threadpool(to_portrait_jpeg, data)
    except Exception:
        raise HTTPException(400, "That file isn't an image we can read")


@api.post("/studio/cakes", dependencies=[Depends(require_studio)])
async def upload_cake(lit: UploadFile = File(...), out: UploadFile = File(...)):
    """The birthday opening from two photos of the same cake: candles lit, then blown out. Both are cropped to 9:16."""
    lit_jpeg, out_jpeg = await read_tall(lit), await read_tall(out)
    count = await db.templates.count_documents({"kind": "opening", "occasion": "birthday"})
    tid = f"open-birthday-cake-{uuid.uuid4().hex[:8]}"
    path, version = await store_jpeg(tid, lit_jpeg)
    out_path, out_version = await store_jpeg(tid, out_jpeg, "out-")
    flames = await run_in_threadpool(find_flames, lit_jpeg, out_jpeg)
    doc = {"id": tid, "name": f"Birthday cake {count + 1}", "occasion": "birthday", "order": count, "kind": "opening",
           "prompt": "The host's two cake photos, used as they are.", "photo": True, "uploaded": True, "cake": True,
           "text_areas": [_area_all()], "align": "center", "variants": [], "approved": False, "status": "ready", "error": None,
           "image_path": path, "image_version": version, "out_path": out_path, "out_version": out_version,
           "flames": flames, "history": [], "updated_at": now_iso()}
    await db.templates.insert_one(doc)
    return Template.from_mongo(doc).studio()


def _area_all() -> dict:
    return {"x": 0, "y": 0, "w": 100, "h": 100}


@api.get("/sound/{template_id}")
async def opening_sound(template_id: str):
    doc = await db.templates.find_one({"id": template_id, "kind": "opening"}, {"sound_path": 1, "sound_version": 1})
    if not doc or not doc.get("sound_path"):
        raise HTTPException(404, "No sound")
    cached = ART_CACHE / f"{doc['sound_version']}.mp3"
    if not cached.exists():
        data, _ = await run_in_threadpool(get_object, doc["sound_path"])
        cached.write_bytes(data)
    return Response(content=cached.read_bytes(), media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@api.post("/studio/openings/{template_id}/file", dependencies=[Depends(require_studio)])
async def replace_opening_file(template_id: str, which: Literal["closed", "open", "sound"], file: UploadFile = File(...)):
    """Replace an opening's closed photo, open photo or sound with the host's own file, used as it is."""
    doc = await db.templates.find_one({"id": template_id, "kind": "opening"}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Opening not found")
    if which == "sound":
        data = await file.read(MAX_DOOR_BYTES + 1)
        if len(data) > MAX_DOOR_BYTES or not data:
            raise HTTPException(400, "Use an mp3 under 15 MB")
        version = hashlib.sha1(data).hexdigest()[:10]
        path = f"{APP_NAME}/sound/{template_id}/{version}.mp3"
        await run_in_threadpool(put_object, path, data, "audio/mpeg")
        fields = {"sound_path": path, "sound_version": version}
    else:
        jpeg = await read_tall(file)
        path, version = await store_jpeg(template_id, jpeg, "" if which == "closed" else "out-")
        fields = {"image_path": path, "image_version": version} if which == "closed" else {"out_path": path, "out_version": version}
    doc.update(fields)
    if which != "sound" and doc.get("cake") and doc.get("out_path"):
        fields["flames"] = await run_in_threadpool(find_flames, await load_art(doc),
                                                   await load_art({"image_path": doc["out_path"], "image_version": doc["out_version"]}))
    if which == "closed" and doc.get("corners"):
        fields.update(await make_layers(doc, doc["corners"]))
    fields["updated_at"] = now_iso()
    await db.templates.update_one({"id": template_id}, {"$set": fields})
    await pin_approvals()
    return Template.from_mongo(await db.templates.find_one({"id": template_id}, {"_id": 0})).studio()


PHONE_W = 828  # phones get a smaller, compressed copy of full-screen pictures
PHONE_CACHE = Path("/tmp/knock_phone_art")
PHONE_CACHE.mkdir(exist_ok=True)


async def sized(data: bytes, key: str, w: Optional[int], layer: bool = False) -> bytes:
    if w != PHONE_W:
        return data
    f = PHONE_CACHE / f"{key}-{w}.webp"
    if f.exists():
        return f.read_bytes()

    def shrink():
        img = Image.open(io.BytesIO(data)).convert("RGBA" if layer else "RGB")
        # a door layer is cut from a 1080px-wide photo: it shrinks by the same factor, keeping its see-through parts
        k = w / 1080 if layer else w / img.width
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, "WEBP", quality=70, method=5)  # shown only once fully decoded anyway
        return out.getvalue()
    small = await run_in_threadpool(shrink)
    f.write_bytes(small)
    return small


@api.get("/art/{template_id}/out")
async def cake_out(template_id: str, w: Optional[int] = None):
    doc = await db.templates.find_one({"id": template_id, "kind": "opening"}, {"out_path": 1, "out_version": 1})
    if not doc or not doc.get("out_path"):
        raise HTTPException(404, "Artwork pending")
    try:
        data = await load_art({"image_path": doc["out_path"], "image_version": doc["out_version"]})
    except Exception:
        raise HTTPException(502, "Artwork temporarily unavailable")
    data = await sized(data, f"{template_id}-out-{doc['out_version']}", w)
    return Response(content=data, media_type="image/webp" if w == PHONE_W else "image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@api.get("/art/{template_id}")
async def art(template_id: str, w: Optional[int] = None):
    doc = await db.templates.find_one({"id": template_id}, {"image_path": 1, "image_version": 1})
    if not doc or not doc.get("image_path"):
        raise HTTPException(404, "Artwork pending")
    try:
        data = await load_art(doc)
    except Exception:
        raise HTTPException(502, "Artwork temporarily unavailable")
    data = await sized(data, f"{template_id}-{doc['image_version']}", w)
    return Response(content=data, media_type="image/webp" if w == PHONE_W else "image/jpeg",
                    headers={"Cache-Control": "public, max-age=31536000, immutable"})


def make_thumb(data: bytes) -> bytes:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img = img.resize((THUMB_W, round(THUMB_W * ART_H / ART_W)), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    return out.getvalue()


@api.get("/art/{template_id}/thumb")
async def art_thumb(template_id: str):
    doc = await db.templates.find_one({"id": template_id}, {"image_path": 1, "image_version": 1, "card_path": 1, "card_version": 1})
    if doc and doc.get("card_path"):
        doc = {"image_path": doc["card_path"], "image_version": doc["card_version"]}
    if not doc or not doc.get("image_path"):
        raise HTTPException(404, "Artwork pending")
    cached = ART_CACHE / f"{doc['image_version']}-w{THUMB_W}.jpg"
    if cached.exists():
        data = cached.read_bytes()
    else:
        try:
            data = await run_in_threadpool(make_thumb, await load_art(doc))
        except Exception:
            raise HTTPException(502, "Artwork temporarily unavailable")
        cached.write_bytes(data)
    return Response(content=data, media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=31536000, immutable"})


BG_WIDTHS = {"tall": (480, 780, 1080), "wide": (1280, 1920)}


@api.get("/patterns")
async def card_patterns(preview: bool = False):
    """Each home card's approved printed tile. preview=1 shows the newest tiles still awaiting approval, for review screenshots."""
    q = {"kind": "pattern", "image_version": {"$ne": None}, "retired": {"$ne": True}, **({} if preview else {"approved": True})}
    out = {}
    async for d in db.templates.find(q, {"_id": 0, "id": 1, "occasion": 1, "image_version": 1, "approved": 1}).sort("updated_at", 1):
        if preview or d.get("approved"):
            out[d["occasion"]] = f"/api/art/{d['id']}?v={d['image_version']}"
    return out


@api.get("/background")
async def page_background():
    """The maker screens' approved page background, or none (the screens then use a plain ivory-gold wash)."""
    doc = await db.templates.find_one({"kind": "background", "approved": True}, {"_id": 0})
    if not doc:
        return {"id": None}
    return {"id": doc["id"], "tall": doc["image_version"], "wide": doc["wide_version"]}


@api.get("/bg/{template_id}/{shape}/{width}.jpg")
async def bg_image(template_id: str, shape: Literal["tall", "wide"], width: int):
    """A background sized for the screen and compressed, so a phone's first screen stays quick."""
    if width not in BG_WIDTHS[shape]:
        raise HTTPException(404, "Size not offered")
    doc = await db.templates.find_one({"id": template_id, "kind": "background"}, {"_id": 0})
    path, version = (doc.get("image_path"), doc.get("image_version")) if shape == "tall" and doc else (
        (doc.get("wide_path"), doc.get("wide_version")) if doc else (None, None))
    if not path:
        raise HTTPException(404, "Background pending")
    cached = ART_CACHE / f"{version}-bg{width}.jpg"
    if not cached.exists():
        data = await load_art({"image_path": path, "image_version": version})

        def shrink() -> bytes:
            img = Image.open(io.BytesIO(data)).convert("RGB")
            img = img.resize((width, round(width * img.height / img.width)), Image.LANCZOS)
            out = io.BytesIO()
            img.save(out, "JPEG", quality=68, optimize=True, progressive=True)
            return out.getvalue()
        cached.write_bytes(await run_in_threadpool(shrink))
    return Response(content=cached.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@api.get("/openings")
async def public_openings(occasion: str, group: Optional[str] = None):
    q = {"occasion": occasion, "approved": True, "kind": "opening", **({"group": group} if group else {})}
    docs = await db.templates.find(q, {"_id": 0}).to_list(10)
    return [Template.from_mongo(d).public() for d in docs]


@api.get("/")
async def root():
    return {"ok": True}


app.include_router(api)
app.include_router(create_maps_router(db))
app.include_router(clerk_router)
app.include_router(create_host_router(db))
app.include_router(create_invite_router(db, Template, load_art))
app.include_router(create_reminder_router(db))
inspo_router = create_inspo_router(db, Template, load_art)
app.include_router(inspo_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)


RETIRED_LOOKS = ["hp-sticker-party", "hp-desi-pop", "hp-carpet-velvet", "open-house-door",
                 "open-house-door-modern-1", "open-house-door-modern-2", "open-house-door-modern-3",
                 "bd-sprinkle-sheet", "xm-pine-tag-1", "xm-pine-and-paper",
                 "bd-candle-glow", "bd-party-hat-collage", "bd-cake-top", "bd-instant-photo",
                 "xm-red-velvet-bow", "xm-snowy-window", "xm-pine-tag-2", "xm-retro-ornaments",
                 "us-oxblood-seal", "us-coastal-navy", "us-night-sky",
                 "ny-midnight-sparklers", "ny-disco-countdown", "ny-confetti-morning", "ny-midnight-watch", "ny-gold-fringe",
                 "bd-kids-pop", "bd-evening-glam", "bd-soft-pastel", "hp-scrapbook-note"]


async def retire_looks() -> None:
    for tid in RETIRED_LOOKS:
        doc = await db.templates.find_one({"id": tid}, {"_id": 0, "image_version": 1, "history": 1})
        if not doc:
            continue
        if await db.invites.count_documents({"template_id": tid}, limit=1):
            await db.templates.update_one({"id": tid}, {"$set": {"retired": True}})
            continue
        versions = {doc.get("image_version")} | {Path(h["path"]).stem for h in doc.get("history") or []}
        for v in filter(None, versions):
            for f in ART_CACHE.glob(f"{v}*"):
                f.unlink(missing_ok=True)
        await db.templates.delete_one({"id": tid})
        logger.info("retired look %s removed", tid)


ON_OBJECT = ["hp-scrapbook-note", "hp-mint-champagne"]  # text belongs on a note or frame in the artwork


WALNUT_1_BELL = ("open-house-door-walnut-1", "e33f5a1f01c644c6b21adb7088f5c40e", {"x": 86.7, "y": 51.5, "d": 5.6})


async def door_layers() -> None:
    """Uploaded doors get their layers cut once (also on a fresh database after publishing)."""
    async for d in db.templates.find({"kind": "opening", "corners": {"$ne": None}, "layers_version": None, "image_path": {"$ne": None}}, {"_id": 0}):
        try:
            await db.templates.update_one({"id": d["id"]}, {"$set": await make_layers(d, d["corners"])})
        except Exception as exc:
            logger.error("door_layers(%s): %s", d["id"], exc)
    # the host's red door replaces the walnut doors, once
    if not await db.migrations.find_one({"id": "red-door"}):
        red = await db.templates.find_one({"id": "open-house-door-red-1", "layers_version": {"$ne": None}})
        if red:
            await db.templates.update_many({"kind": "opening", "occasion": "house_party"}, {"$set": {"approved": False}})
            await db.templates.update_one({"id": "open-house-door-red-1"}, {"$set": {"approved": True}})
            await db.migrations.insert_one({"id": "red-door", "at": now_iso()})


async def place_bells() -> None:
    tid, version, bell = WALNUT_1_BELL  # measured by hand on the chosen door photo
    await db.templates.update_one({"id": tid, "image_version": version, "bell": None}, {"$set": {"bell": bell}})
    async for d in db.templates.find({"kind": "opening", "text_areas.h": {"$lt": 4}}, {"_id": 0, "id": 1, "text_areas": 1}):
        fixed = [{**b, "y": round(max(0, b["y"] - (4 - b["h"]) / 2), 1), "h": 4.0} if b["h"] < 4 else b for b in d["text_areas"]]
        await db.templates.update_one({"id": d["id"]}, {"$set": {"text_areas": fixed}})
    async for d in db.templates.find({"kind": "opening", "bell": None}, {"_id": 0, "id": 1, "text_areas": 1}):
        if len(d["text_areas"]) > 1:
            await db.templates.update_one({"id": d["id"]}, {"$set": {"bell": bell_from_box(d["text_areas"][1])}})


async def house_fonts() -> None:
    """House party looks and saved invite styles use the current six pairings (name, tagline, details)."""
    async for d in db.templates.find({"occasion": {"$in": ["house_party", "seasonal_party"]}, "kind": {"$in": ["template", "custom"]}, "variants.0": {"$exists": True}},
                                     {"_id": 0, "id": 1, "variants": 1, "font_mood": 1}):
        mood, v = look_mood(d), d["variants"][0]
        want = house_variants(mood, v["color"], v["accent_color"])
        if d["variants"] != want or d.get("font_mood") != mood:
            await db.templates.update_one({"id": d["id"]}, {"$set": {"variants": want, "font_mood": mood}})
    displays = [p[1] for p in HOUSE_PAIRINGS.values()]
    async for d in db.invites.find({"occasion": {"$in": ["house_party", "seasonal_party"]}, "style.display": {"$in": displays}}, {"_id": 0, "id": 1, "style": 1}):
        if house_fix(d["style"]) != d["style"]:
            await db.invites.update_one({"id": d["id"]}, {"$set": {"style": house_fix(d["style"])}})


async def seed() -> None:
    for se in SEASONS:
        await db.seasons.update_one({"id": se["id"]}, {"$setOnInsert": se}, upsert=True)
    pins = load_pins()
    seeded = seed_templates()
    ids = {t["id"] for t in seeded}
    for tid, pin in pins.items():  # looks uploaded in the studio come back with their approval too
        if tid not in ids and pin.get("uploaded"):
            await db.templates.update_one({"id": tid}, {"$setOnInsert": {
                "id": tid, "status": "ready", "error": None, "history": [], "variants": [], "updated_at": now_iso(), **pin}}, upsert=True)
    for t in seeded:
        pin = {k: v for k, v in pins.get(t["id"], {}).items() if k not in IDENTITY}
        await db.templates.update_one({"id": t["id"]}, {"$setOnInsert": {
            "status": "pending", "image_path": None, "image_version": None, **t, "approved": False, "error": None,
            "model": None, "history": [], "updated_at": now_iso(), **pin, **({"status": "ready"} if pin else {})}}, upsert=True)
    # the pearl candidates are dropped (kept, hidden) in favour of the host's gold picture
    # the host asked for the pearl images to be deleted: drop every link to them so no route can serve them
    await db.templates.update_many({"id": {"$regex": "^bg-pearl-"}}, {"$set": {"retired": True, "approved": False},
                                    "$unset": {"image_path": "", "image_version": "", "wide_path": "", "wide_version": ""}})
    await db.templates.update_many({"kind": {"$exists": False}}, {"$set": {"kind": "template"}})
    # a restart stops in-flight generations: sessions are released, then their looks are made again
    await db.inspo_sessions.update_many({"generating": True}, {"$set": {"generating": False}})
    await db.templates.update_many({"kind": {"$ne": "custom"}, "status": "generating", "image_version": None}, {"$set": {"status": "pending"}})
    await db.templates.update_many({"kind": {"$ne": "custom"}, "status": "generating"}, {"$set": {"status": "ready"}})


@app.on_event("startup")
async def startup():
    await db.templates.update_many({"theme": "birthday"}, {"$set": {"occasion": "birthday"}, "$unset": {"theme": ""}})
    for t in seed_templates():  # the birthday looks keep the order they have in their own occasion
        if t["occasion"] == "birthday":
            await db.templates.update_one({"id": t["id"]}, {"$set": {"order": t["order"]}})
    await seed()
    await pin_approvals()
    await db.templates.update_many({"id": {"$in": ON_OBJECT}}, {"$set": {"on_object": True}})
    # the mint frame's open centre, between the chandelier and the champagne tower
    await db.templates.update_one({"id": "hp-mint-champagne"}, {"$set": {"object_bounds": {"x": 16, "y": 30, "w": 68, "h": 42}}})
    await retire_looks()
    await place_bells()
    await door_layers()
    await house_fonts()
    await inspo_router.resume_interrupted()
    app.state.index_task = asyncio.create_task(ensure_indexes())


@app.on_event("shutdown")
async def shutdown_db_client():
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()
