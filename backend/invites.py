import asyncio
import logging
import csv
import unicodedata
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import string
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from starlette.concurrency import run_in_threadpool

from emergentintegrations.llm.chat import LlmChat, UserMessage
from clerk_auth import require_user
from emailer import app_url
from storage import APP_NAME, get_object, put_object
from hosts import ensure_host, notify_host, optional_user
from maps import is_share_link, maps_link, place_line, street_line
from render import dominant_color, format_when, layout_json, render_og, render_tall
from songs import SongError, clean_title, parse_song, song_details
from textstyle import CURATED_COLOURS, guest_colours, guest_theme, analyse_spot, apply_style, at_start, compute_style_meta, meta_key, pixels, resolve_move, resolve_style, saved_ok

RENDER_CACHE = Path("/tmp/knock_render_cache")
RENDER_CACHE.mkdir(exist_ok=True)
ALPHABET = string.ascii_letters + string.digits
HIDDEN_WHERE = "address unlocks when you RSVP"
# link-preview fetchers (WhatsApp, Facebook, iMessage, X, Slack, Telegram, LinkedIn, Discord, search engines); people never see the tag page
PREVIEW_BOT = re.compile(r"facebookexternalhit|facebot|whatsapp|twitterbot|slackbot|telegrambot|linkedinbot|discordbot|skypeuripreview|"
                         r"pinterest|redditbot|embedly|vkshare|applebot|googlebot|bingbot|duckduckbot|iframely|bot\b|crawler|spider|preview", re.I)


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def clean(s: Optional[str]) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


# ---------- models ----------
class PlaceIn(BaseModel):
    """The exact place: picked from Google (name, address, coordinates, ID), a dropped pin, or a pasted share link."""
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    place_id: Optional[str] = Field(default=None, max_length=300)
    name: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=300)
    link: Optional[str] = Field(default=None, max_length=600)

    @model_validator(mode="after")
    def check(self):
        if self.link and not is_share_link(self.link):
            raise ValueError("That doesn't look like a Google Maps link.")
        if not self.link and (self.lat is None or self.lng is None):
            raise ValueError("A place needs its coordinates or a Google Maps link.")
        return self


EVENT_KEYS = ("haldi", "mehendi", "sangeet", "wedding", "reception")
EVENT_LABELS = {"haldi": "Haldi", "mehendi": "Mehendi", "sangeet": "Sangeet", "wedding": "Wedding", "reception": "Reception"}


class WeddingEvent(BaseModel):
    key: Literal["haldi", "mehendi", "sangeet", "wedding", "reception"]
    when: str = Field(min_length=1, max_length=40)
    where: str = Field(min_length=1, max_length=200)
    area: str = Field(default="", max_length=80)
    place: Optional["PlaceIn"] = None
    dress: str = Field(default="", max_length=80)

    @field_validator("where", "area", "dress", "when")
    @classmethod
    def _clean(cls, v):
        return clean(v)


class PartyFields(BaseModel):
    title: str = Field(min_length=1, max_length=46)  # weddings: the two names, "Asha & Ravi"
    line: str = Field(default="", max_length=90)
    when: str = Field(min_length=1, max_length=40)
    where: str = Field(min_length=1, max_length=200)
    area: str = Field(default="", max_length=80)
    place: Optional[PlaceIn] = None
    dress_code: str = Field(default="", max_length=80)
    bring: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default=[], max_length=15)
    bring_none: bool = False  # "nothing, just yourselves": no list, no claiming
    carry: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default=[], max_length=12)  # outdoor: what guests should carry
    plus_ones_max: Optional[int] = Field(default=None, ge=0, le=5)  # None means the default of 5
    # birthday: title is whose birthday; the age can join it in the heading ("Riya turns 25")
    turning: Optional[int] = Field(default=None, ge=1, le=120)
    show_age: bool = True
    gifts: str = Field(default="", max_length=80)
    events: list[WeddingEvent] = Field(default=[], max_length=5)  # Indian wedding: the events the host switched on
    # US wedding: optional links and the meal options guests pick from
    registry_url: Optional[str] = Field(default=None, max_length=300, pattern=r"^https://\S+$")
    hotel_url: Optional[str] = Field(default=None, max_length=300, pattern=r"^https://\S+$")
    meals: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default=[], max_length=6)
    # Indian wedding: optional "with the blessings of" both families
    bride_family: str = Field(default="", max_length=40)
    groom_family: str = Field(default="", max_length=40)

    @model_validator(mode="after")
    def _none_clears(self):
        if self.bring_none:
            self.bring = []
        return self

    @field_validator("events")
    @classmethod
    def _one_each(cls, v):
        if len({e.key for e in v}) != len(v):
            raise ValueError("Each event can be added once")
        return sorted(v, key=lambda e: EVENT_KEYS.index(e.key))

    @field_validator("title", "line", "where", "area", "dress_code", "when", "gifts", "bride_family", "groom_family")
    @classmethod
    def _clean(cls, v):
        return clean(v)

    @field_validator("bring", "carry")
    @classmethod
    def _items(cls, v):
        out = []
        for item in (clean(i) for i in v):
            if item and item.lower() not in [o.lower() for o in out]:
                out.append(item)
        return out


_tzf = None


def place_zone(f: "PartyFields") -> Optional[str]:
    """The party's time zone, from the map location of its place (or the first event's)."""
    global _tzf
    spot = next((p for p in [f.place, *(e.place for e in f.events)] if p and p.lat is not None and p.lng is not None), None)
    if not spot:
        return None
    if _tzf is None:
        from timezonefinder import TimezoneFinder
        _tzf = TimezoneFinder()
    return _tzf.timezone_at(lat=spot.lat, lng=spot.lng)


def heading(f: "PartyFields") -> str:
    return f"{f.title} turns {f.turning}" if f.turning and f.show_age else f.title


WEDDINGS = ("indian_wedding", "us_wedding")


def initial(name: str) -> str:
    """First letter with its marks (Hindi vowel signs); a half letter loses its virama. Same rule as the page."""
    name = name.strip()
    if not name:
        return ""
    out = name[0]
    for ch in name[1:]:
        if not unicodedata.category(ch).startswith("M"):
            break
        out += ch
    return out.rstrip("\u094d").upper()


def monogram(title: str) -> str:
    """The couple's initials above the names: "A · R"."""
    parts = [initial(p) for p in title.split(" & ", 1)]
    return " · ".join(parts) if len(parts) == 2 and all(parts) else ""


def blessing(f: "PartyFields") -> str:
    fams = [x for x in (f.bride_family.strip(), f.groom_family.strip()) if x]
    return f"with the blessings of {' & '.join(fams)}" if fams else ""


def extras(occasion: str, f: "PartyFields") -> dict:
    """Weddings: the monogram; Indian weddings: the optional families line."""
    if occasion not in WEDDINGS:
        return {}
    return {"mono": monogram(f.title), "blessing": blessing(f) if occasion == "indian_wedding" else ""}


class StyleIn(BaseModel):
    position: str = Field(default="spot", max_length=20)
    pairing: int = Field(ge=0, le=5)
    colour: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    panel: bool = False
    panel_colour: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    snap: Optional[str] = Field(default=None, max_length=12)  # "saved" or "space:N": the text sits in the artwork's own space
    x: Optional[float] = Field(default=None, ge=0, le=100)
    y: Optional[float] = Field(default=None, ge=0, le=100)


class SpotIn(BaseModel):
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)


class InviteIn(BaseModel):
    template_id: str
    style: Optional[StyleIn] = None
    variant: int = Field(default=0, ge=0, le=2)
    fields: PartyFields
    song_url: Optional[str] = Field(default=None, max_length=400)
    song_clip: Optional["ClipIn"] = None
    song_title: Optional[str] = Field(default=None, max_length=80)
    song_by: Optional[str] = Field(default=None, max_length=80)
    song_year: Optional[str] = Field(default=None, pattern=r"^(\d{4})?$")
    inspo_token: Optional[str] = Field(default=None, max_length=100)


class Invite(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    occasion: str
    template_id: str
    variant: int
    fields: PartyFields
    song: Optional[dict] = None
    style: Optional[dict] = None
    style_in: Optional[dict] = None  # the host's own style choice, to reopen the editor where they left it
    edit_seq: int = 0
    created_at: str

    @classmethod
    def from_mongo(cls, doc: dict) -> "Invite":
        return cls(**{k: v for k, v in doc.items() if k != "_id"})


class RsvpIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    answer: Literal["in", "maybe", "out"]
    plus_ones: int = Field(default=0, ge=0, le=99)
    claim: Optional[str] = Field(default=None, max_length=40)
    note: str = Field(default="", max_length=80)
    ride: Optional[Literal["need", "offer"]] = None  # outdoor parties: I need a ride / I can offer a ride
    events: dict[str, bool] = {}  # Indian wedding: attending each event or not
    side: Optional[Literal["bride", "groom"]] = None
    meal: Optional[str] = Field(default=None, max_length=40)  # US wedding
    song_request: str = Field(default="", max_length=80)

    @field_validator("name", "note", "claim", "song_request")
    @classmethod
    def _clean(cls, v):
        return clean(v) if v is not None else v


class Rsvp(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    invite_id: str
    name: str
    answer: str
    plus_ones: int
    claim: Optional[str] = None
    note: str = ""
    ride: Optional[str] = None
    events: dict[str, bool] = {}
    side: Optional[str] = None
    meal: Optional[str] = None
    song_request: str = ""
    reminder_email: Optional[str] = None
    created_at: str
    updated_at: str

    @classmethod
    def from_mongo(cls, doc: dict) -> "Rsvp":
        return cls(**{k: v for k, v in doc.items() if k != "_id"})

    def mine(self) -> dict:
        return self.model_dump(include={"name", "answer", "plus_ones", "claim", "note", "ride", "events", "side", "meal", "song_request", "reminder_email"})


class LineIn(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    when: str = Field(default="", max_length=40)
    dress_code: str = Field(default="", max_length=80)
    occasion: str = Field(default="house_party", max_length=30)


class SongIn(BaseModel):
    url: str = Field(min_length=1, max_length=400)


class ClipIn(BaseModel):
    """The part of a YouTube song that plays: start in seconds, length 15/30/45/60, and whether it starts on opening."""
    start: float = Field(default=0, ge=0, le=6 * 3600)
    length: Literal[15, 30, 45, 60] = 30
    autoplay: bool = True


InviteIn.model_rebuild()


def csv_safe(v) -> str:
    v = str(v)
    return f"'{v}" if v[:1] in ("=", "+", "-", "@") else v


LINE_LIMIT, LINE_WINDOW = 15, 600
logger = logging.getLogger("invites")
LIVE_OCCASIONS = ("house_party", "seasonal_party", "outdoor_party", "birthday", "indian_wedding", "us_wedding")
NEEDS_OPENING = ("birthday",)  # hidden from hosts until its opening is approved
RSVP_LIMIT, RSVP_WINDOW = 5, 3600  # new answers per connection per invite per hour (not in owner mode)
_line_hits: dict[str, deque] = defaultdict(deque)


def client_ip(request: Request) -> str:
    hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
    if hops:
        return hops[-3] if len(hops) >= 3 else hops[0]
    return request.client.host if request.client else "unknown"


def allow_line_call(ip: str) -> bool:
    now = time.monotonic()
    hits = _line_hits[ip]
    while hits and now - hits[0] > LINE_WINDOW:
        hits.popleft()
    if len(hits) >= LINE_LIMIT:
        return False
    hits.append(now)
    return True


PLUS_DEFAULT = 5


class PlusLimitIn(BaseModel):
    max: Optional[int] = Field(default=None, ge=0, le=5)


def plus_limit(f: "PartyFields") -> int:
    return PLUS_DEFAULT if f.plus_ones_max is None else f.plus_ones_max


def plus_error(n: int) -> str:
    return "this invite doesn't allow plus-ones" if n == 0 else f"this invite allows up to {n} plus-one{'' if n == 1 else 's'}"


def first_name(name: str) -> str:
    return name.split(" ")[0]


def create_invite_router(db, Template, load_art) -> APIRouter:
    r = APIRouter(prefix="/api")

    async def get_invite(invite_id: str) -> Invite:
        doc = await db.invites.find_one({"id": invite_id}, {"_id": 0, "manage_token_hash": 0})
        if not doc:
            raise HTTPException(404, "Invite not found")
        return Invite.from_mongo(doc)

    async def get_template(template_id: str):
        doc = await db.templates.find_one({"id": template_id}, {"_id": 0})
        if not doc:
            raise HTTPException(404, "Template not found")
        return doc

    async def template_bg(doc: dict) -> str:
        if doc.get("bg_version") == doc.get("image_version") and doc.get("bg"):
            return doc["bg"]
        bg = await run_in_threadpool(dominant_color, await load_art(doc))
        await db.templates.update_one({"id": doc["id"]}, {"$set": {"bg": bg, "bg_version": doc["image_version"]}})
        return bg

    async def check_manage(invite_id: str, token: Optional[str], user: Optional[dict]) -> dict:
        """The owner's session, or the private link from before sign-in existed; anyone else sees nothing."""
        doc = await db.invites.find_one({"id": invite_id})
        owner = bool(doc and user and doc.get("owner_id") == user["user_id"])
        linked = bool(doc and token and hmac.compare_digest(doc["manage_token_hash"], sha(token)))
        if not (owner or linked):
            raise HTTPException(404, "This invite isn't on your account")
        return doc

    async def studio_owner(token: Optional[str]) -> bool:
        """Owner mode: signed in to the studio with the passcode."""
        if not token:
            return False
        sess = await db.studio_sessions.find_one({"token_hash": hashlib.sha256(token.encode()).hexdigest()})
        return bool(sess and sess["expires_at"].replace(tzinfo=timezone.utc) > datetime.now(timezone.utc))

    async def rsvps_for(invite_id: str) -> list[Rsvp]:
        docs = await db.rsvps.find({"invite_id": invite_id}, {"_id": 0, "guest_token_hash": 0}).sort("created_at", 1).to_list(2000)
        return [Rsvp.from_mongo(d) for d in docs]

    async def style_meta(t: dict) -> dict:
        key = meta_key(t)
        if t.get("style_meta_key") == key and t.get("style_meta"):
            return t["style_meta"]
        meta = await run_in_threadpool(compute_style_meta, await load_art(t), t)
        await db.templates.update_one({"id": t["id"]}, {"$set": {"style_meta": meta, "style_meta_key": key}})
        return meta

    _pixels: dict = {}
    _tasks: set = set()

    async def look_pixels(t: dict):
        key = t["image_version"]
        if key not in _pixels:
            if len(_pixels) > 24:
                _pixels.pop(next(iter(_pixels)))
            _pixels[key] = await run_in_threadpool(pixels, await load_art(t))
        return _pixels[key]

    async def look_theme(t: dict) -> dict:
        """Every look keeps its three guest-page colours (paper, ink, accent); picked once from the artwork, then stored."""
        colours = CURATED_COLOURS.get(t["id"]) or t.get("guest_colours")
        palette = (await look_pixels(t))[2]
        if not colours:
            colours = guest_colours(palette, t.get("bg"))
            await db.templates.update_one({"id": t["id"]}, {"$set": {"guest_colours": colours}})
        return guest_theme(palette, colours)

    async def read_spot(t: dict, meta: dict, x: float, y: float) -> dict:
        """The text box at slider values x, y; a preset left at its starting spot keeps its own designed layout."""
        if meta["default_position"] == "saved" and at_start(meta, {"x": x, "y": y}):
            pos = next(p for p in meta["positions"] if p["key"] == "saved")
            return {**pos, "saved": True, "x": x, "y": y, "align": t.get("align", "center"),
                    "panel": None, "panel_colours": [], "panel_needed": False}
        rgb, gray, palette = await look_pixels(t)
        return await run_in_threadpool(analyse_spot, rgb, gray, palette, meta, x, y, t)

    async def resolve(t: dict, style: "StyleIn") -> Optional[dict]:
        meta = await style_meta(t)
        choice = style.model_dump()
        if style.x is None or style.y is None:
            return resolve_style(meta, choice)
        if saved_ok(meta) and at_start(meta, choice):
            return resolve_style(meta, {**choice, "position": "saved"})
        return resolve_move(meta, choice)

    @r.post("/looks/{look_id}/spot")
    async def look_spot(look_id: str, body: SpotIn):
        t = await db.templates.find_one({"id": look_id, "$or": [
            {"kind": "template", "approved": True, "retired": {"$ne": True}}, {"kind": "custom", "status": "ready"}]}, {"_id": 0})
        if not t:
            raise HTTPException(404, "Look not found")
        return await read_spot(t, await style_meta(t), body.x, body.y)

    @r.get("/looks/{look_id}/style")
    async def look_style(look_id: str):
        t = await db.templates.find_one({"id": look_id, "$or": [
            {"kind": "template", "approved": True, "retired": {"$ne": True}}, {"kind": "custom", "status": "ready"}]}, {"_id": 0})
        if not t:
            raise HTTPException(404, "Look not found")
        return await style_meta(t)

    def styled(t: dict, inv: Invite) -> tuple[dict, int]:
        return (apply_style(t, inv.style), 0) if inv.style else (t, inv.variant)

    class LayoutIn(BaseModel):
        template_id: str
        style: Optional[StyleIn] = None
        title: str = Field(default="", max_length=52)
        line: str = Field(default="", max_length=90)
        when: str = Field(default="", max_length=60)
        where: str = Field(default="", max_length=60)
        mono: str = Field(default="", max_length=12)
        blessing: str = Field(default="", max_length=110)

    @r.post("/layout")
    async def layout(body: LayoutIn):
        t = await db.templates.find_one({"id": body.template_id, "$or": [
            {"kind": "template", "approved": True, "retired": {"$ne": True}}, {"kind": "custom", "status": "ready"}]}, {"_id": 0})
        if not t:
            raise HTTPException(404, "Look not found")
        style = await resolve(t, body.style) if body.style else None
        if body.style and not style:
            raise HTTPException(400, "That text style isn't available for this look")
        content = {"title": clean(body.title), "line": clean(body.line), "when": body.when, "where": body.where,
                   "mono": clean(body.mono), "blessing": clean(body.blessing)}
        return await run_in_threadpool(layout_json, apply_style(t, style), 0, content)

    # ----- maker -----
    async def checked_song(url: str) -> dict:
        """One song from YouTube, Spotify or Apple Music with its public title, artist, year and cover."""
        try:
            song = await run_in_threadpool(lambda: song_details(parse_song(url)))
        except SongError as e:
            raise HTTPException(400, str(e))
        if song["provider"] == "youtube":
            title, by = clean_title(song.get("title") or "")
            by = by or re.sub(r"\s*(-\s*Topic|VEVO|Official)$", "", song.get("author") or "", flags=re.I).strip()
        else:
            title, by = song.get("title") or "", song.get("author") or ""
        song["show_title"], song["show_by"] = title[:80] or "our song", by[:80]
        return song

    @r.post("/song/check")
    async def song_check(body: SongIn):
        return await checked_song(body.url)

    @r.post("/write-line")
    async def write_line(body: LineIn, request: Request):
        if not allow_line_call(client_ip(request)):
            raise HTTPException(429, "That's a lot of lines. Take a breather and try again in a few minutes.")
        wedding = body.occasion in ("indian_wedding", "us_wedding")
        kind = "wedding" if wedding else "party"
        prompt = (f"{'The couple (bride & groom)' if wedding else 'Party name'}: {clean(body.title)}\nWhen: {format_when(body.when) or 'not set'}\n"
                  f"Dress code: {clean(body.dress_code) or 'none'}\n\n"
                  'Write the one-line invite tagline in three tones. Reply with JSON only: '
                  '{"sweet": "...", "funny": "...", "dramatic": "..."}. Each line 4 to 10 words, lowercase, '
                  f'no hashtags, no emoji, no quotation marks, do not repeat the {"names" if wedding else "party name"}.'
                  + (' Warm and graceful wedding lines, never party slang.' if wedding else ''))
        chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                       system_message=f"You write short, warm {kind} invitation lines. You answer with JSON only."
                       ).with_model("anthropic", "claude-sonnet-5-5")
        try:
            text = await chat.send_message(UserMessage(text=prompt))
            data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
            return {k: clean(str(data[k]))[:90] for k in ("sweet", "funny", "dramatic")}
        except Exception:
            raise HTTPException(502, "Couldn't write lines right now. Try again.")

    async def build(body: InviteIn, keep_look: Optional[str] = None) -> tuple[dict, dict]:
        """Checks a made or edited invite and returns its look and the stored parts (fields, song, style)."""
        t = await db.templates.find_one({"id": body.template_id, "$or": [
            {"approved": True, "kind": "template", "retired": {"$ne": True}}, {"kind": "custom"}]})
        if not t:
            raise HTTPException(400, "That look isn't available")
        if t["occasion"] not in LIVE_OCCASIONS:
            raise HTTPException(400, "This occasion isn't open yet")
        occasion = t["occasion"]
        if occasion in NEEDS_OPENING and not await db.templates.count_documents({"occasion": occasion, "kind": "opening", "approved": True}):
            raise HTTPException(400, "This occasion isn't open yet")
        if occasion != "birthday":
            body.fields.turning, body.fields.gifts = None, ""
        if occasion != "us_wedding":
            body.fields.registry_url = body.fields.hotel_url = None
            body.fields.meals = []
        if occasion != "indian_wedding":
            body.fields.events = []
        elif not body.fields.events:
            raise HTTPException(400, "Switch on at least one event")
        else:
            body.fields.bring = []  # Indian weddings have no "what to bring"
        song = None
        if body.song_url and body.song_url.strip():
            song = await checked_song(body.song_url)
            clip = body.song_clip or ClipIn()
            if song["provider"] == "youtube":
                song.update(start=round(clip.start, 1), end=round(clip.start + clip.length, 1), autoplay=False)
            elif song["provider"] == "spotify":
                song.update(start=round(min(clip.start, max(0, (song.get("duration") or 600) - 5)), 1))
            # Apple Music plays its own 30-second preview: no start point
            if body.song_title and body.song_title.strip():
                song["show_title"] = clean(body.song_title)[:80]
            if body.song_by is not None:
                song["show_by"] = clean(body.song_by)[:80]
            if body.song_year is not None:
                song["year"] = body.song_year
        style = None
        if body.style:
            style = await resolve(t, body.style)
            if not style:
                raise HTTPException(400, "That text style isn't available for this look. Pick again.")
        return t, {"tz": place_zone(body.fields), "occasion": occasion, "template_id": t["id"], "variant": min(body.variant, len(t["variants"]) - 1),
                   "fields": body.fields.model_dump(), "song": song, "style": style, "style_in": body.style.model_dump() if body.style else None}

    @r.post("/invites")
    async def create_invite(body: InviteIn, request: Request, user: dict = Depends(require_user)):
        await ensure_host(db, user["user_id"])
        t, parts = await build(body)
        from inspo import finish_session, verify_custom_look
        session = await verify_custom_look(db, t, body.inspo_token) if t["kind"] == "custom" else None
        token = secrets.token_urlsafe(32)
        doc = {**parts, "created_at": now_iso(), "manage_token_hash": sha(token), "owner_id": user["user_id"]}
        for _ in range(5):
            doc["id"] = "".join(secrets.choice(ALPHABET) for _ in range(7))
            try:
                await db.invites.insert_one(dict(doc))
                break
            except DuplicateKeyError:
                continue
        if session:
            await finish_session(db, session, doc["id"])
        start_prepare(doc["id"], base_url(request))
        return {"id": doc["id"], "manage_token": token}

    def when_where(f: dict) -> list:
        """What guests plan around: the time and place (and each wedding event's)."""
        return [f.get("when"), f.get("where"), f.get("area"), (f.get("place") or {}).get("place_id"),
                [[e.get("key"), e.get("when"), e.get("where"), e.get("area")] for e in f.get("events") or []]]

    @r.put("/invites/{invite_id}")
    async def edit_invite(invite_id: str, body: InviteIn, request: Request, x_manage_token: Annotated[Optional[str], Header()] = None,
                          user: Optional[dict] = Depends(optional_user)):
        old = await check_manage(invite_id, x_manage_token, user)
        t, parts = await build(body)
        if parts["occasion"] != old["occasion"]:
            raise HTTPException(400, "Pick a look for the same kind of party")
        if t["kind"] == "custom" and t["id"] != old["template_id"]:
            raise HTTPException(400, "That look isn't available")
        moved = when_where(old["fields"]) != when_where(parts["fields"])
        done = await db.invites.find_one_and_update({"id": invite_id}, {"$set": {**parts, "edited_at": now_iso()}, "$inc": {"edit_seq": 1}},
                                                    projection={"edit_seq": 1}, return_document=ReturnDocument.AFTER)
        seq = done["edit_seq"]
        # a claimed item the host took off the list goes back to the guest as "nothing"
        await db.rsvps.update_many({"invite_id": invite_id, "claim": {"$nin": [None, *parts["fields"]["bring"]]}}, {"$set": {"claim": None}})
        start_prepare(invite_id, base_url(request))
        if moved:
            from reminders import tell_guests_of_change
            task = asyncio.create_task(tell_guests_of_change(db, invite_id, seq))
            _tasks.add(task)
            task.add_done_callback(_tasks.discard)
        return {"id": invite_id, "moved": moved}

    # ----- guest -----
    async def guest_payload(inv: Invite, me: Optional[Rsvp]) -> dict:
        t = await get_template(inv.template_id)
        oq = {"group": t.get("group")} if inv.occasion == "seasonal_party" else {}
        opening = await db.templates.find_one({"occasion": inv.occasion, "kind": "opening", "approved": True,
                                               "image_version": {"$ne": None}, **oq}, {"_id": 0})
        rsvps = await rsvps_for(inv.id)
        claimed = {x.claim: first_name(x.name) for x in rsvps if x.claim}
        f = inv.fields
        where = place_line(f.where, f.area) if me and me.answer == "in" else None
        st, var = styled(t, inv)
        layout = layout_json(st, var, {"title": heading(f), "line": f.line, "when": format_when(f.when), "where": where or HIDDEN_WHERE,
                                       **extras(inv.occasion, f)})
        return {
            "id": inv.id, "occasion": inv.occasion, "variant": 0 if inv.style else inv.variant,
            "template": apply_style(Template.from_mongo(t).public(), inv.style), "bg": await template_bg(t), "layout": layout,
            "theme": await look_theme(t),
            "opening": Template.from_mongo(opening).public() if opening else None,
            "title": heading(f), "name": f.title, "turning": f.turning, "gifts": f.gifts, "line": f.line, "when": f.when, "when_label": format_when(f.when),
            "dress_code": f.dress_code, "song": inv.song, "plus_ones_max": plus_limit(f),
            "bring": [{"item": i, "claimed_by": claimed.get(i)} for i in f.bring], "bring_none": f.bring_none, "carry": f.carry, "edit_seq": inv.edit_seq,
            "registry_url": f.registry_url, "hotel_url": f.hotel_url, "meals": f.meals, "blessing": blessing(f) if inv.occasion == "indian_wedding" else "",
            # each event's exact place shows once the guest says they're coming to it
            "events": [{"key": e.key, "label": EVENT_LABELS[e.key], "when": e.when, "when_label": format_when(e.when), "dress": e.dress,
                        "area": e.area, "where": place_line(e.where, e.area) if me and me.events.get(e.key) else None,
                        "place": e.place.model_dump() if e.place and me and me.events.get(e.key) else None} for e in f.events],
            "notes": [{"name": first_name(x.name), "note": x.note} for x in rsvps if x.note],
            "me": me.mine() if me else None,
            "where": where,
            "area": f.area or None,
            # the exact spot and its link leave the server only after "I'm in"
            "place": ({**f.place.model_dump(), "url": maps_link(f.place.model_dump(), f.where, f.area)} if f.place else
                      {"url": maps_link(None, f.where, f.area)}) if where else None,
            # the smaller line under "place, area": the street, when the host's place has one
            "address_line": (street_line(f.place.model_dump() if f.place else None, where, f.area) if where else None),
        }

    async def find_me(invite_id: str, token: Optional[str]) -> Optional[Rsvp]:
        if not token:
            return None
        doc = await db.rsvps.find_one({"invite_id": invite_id, "guest_token_hash": sha(token)}, {"_id": 0})
        return Rsvp.from_mongo(doc) if doc else None

    @r.get("/invites/{invite_id}")
    async def guest_invite(invite_id: str, x_guest_token: Annotated[Optional[str], Header()] = None):
        inv = await get_invite(invite_id)
        return await guest_payload(inv, await find_me(invite_id, x_guest_token))

    @r.post("/invites/{invite_id}/rsvp")
    async def rsvp(invite_id: str, body: RsvpIn, request: Request,
                   x_guest_token: Annotated[Optional[str], Header()] = None,
                   x_studio_token: Annotated[Optional[str], Header()] = None):
        inv = await get_invite(invite_id)
        # only "I'm in" guests hold an item; any other answer releases it
        claim = body.claim if body.answer == "in" else None
        if claim:
            match = next((i for i in inv.fields.bring if i.lower() == claim.lower()), None)
            if not match:
                raise HTTPException(400, "That item isn't on the list")
            claim = match
        me = await find_me(invite_id, x_guest_token)
        events = {}
        if inv.occasion == "indian_wedding" and not body.side:
            raise HTTPException(400, "Please choose the bride's or the groom's side")
        if inv.occasion == "indian_wedding":  # attending is per event; any yes means "in"
            events = {e.key: bool(body.events.get(e.key)) for e in inv.fields.events}
            body.answer = "in" if any(events.values()) else "out"
        us = inv.occasion == "us_wedding"
        if us and body.answer == "maybe":
            raise HTTPException(400, "Please choose attending or not")
        if us and body.answer == "in" and inv.fields.meals and body.meal not in inv.fields.meals:
            raise HTTPException(400, "Please choose a meal")
        limit = plus_limit(inv.fields)
        # a reply sent before the host lowered the limit may keep its number, never go higher
        if body.answer != "out" and body.plus_ones > max(limit, me.plus_ones if me else 0):
            raise HTTPException(400, plus_error(limit))
        ip_hash = sha(client_ip(request))
        if not me and not await studio_owner(x_studio_token):
            since = (datetime.now(timezone.utc) - timedelta(seconds=RSVP_WINDOW)).isoformat()
            recent = await db.rsvps.count_documents({"invite_id": invite_id, "ip_hash": ip_hash, "created_at": {"$gte": since}})
            if recent >= RSVP_LIMIT:
                raise HTTPException(429, "Lots of answers from this connection already. If you've answered before, open the invite on that phone to change it, or try again in an hour.")
        token = x_guest_token if me else secrets.token_urlsafe(24)
        fields = {"name": body.name, "answer": body.answer, "plus_ones": body.plus_ones if body.answer != "out" else 0,
                  "claim": claim, "note": body.note, "updated_at": now_iso(),
                  "ride": body.ride if body.answer != "out" and inv.occasion == "outdoor_party" else None,
                  "events": events, "side": body.side if inv.occasion == "indian_wedding" else None,
                  "meal": body.meal if us and body.answer == "in" else None, "song_request": body.song_request if us else ""}
        try:
            if me:
                await db.rsvps.update_one({"id": me.id}, {"$set": fields})
            else:
                await db.rsvps.insert_one({**fields, "id": uuid.uuid4().hex, "invite_id": invite_id,
                                           "guest_token_hash": sha(token), "ip_hash": ip_hash, "created_at": now_iso()})
        except DuplicateKeyError:
            raise HTTPException(409, "Someone just claimed that item. Pick another.")
        payload = await guest_payload(inv, await find_me(invite_id, token))
        task = asyncio.create_task(notify_host(db, invite_id))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return {"guest_token": token, **payload}

    # ----- share -----
    def base_url(request: Request) -> str:
        proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
        host = request.headers.get("x-forwarded-host") or request.headers.get("host")
        return f"{proto}://{host}"

    def og_title(inv: Invite) -> str:
        f = inv.fields
        if inv.occasion in WEDDINGS:
            return f"{f.title} are getting married"
        if inv.occasion == "birthday":
            return f"You're invited to {f.title}'s {ordinal(f.turning)} birthday" if f.turning and f.show_age else f"You're invited to {f.title}'s birthday"
        return f"You're invited to {f.title}"

    def og_description(inv: Invite) -> str:
        # the date and the area only: the exact place stays private
        f = inv.fields
        return " · ".join(x for x in [format_when(f.when), (f.area or "").split(",")[0].strip()] if x)

    def og_hash(inv: Invite, t: dict) -> str:
        f = inv.fields
        return sha(json.dumps([t["id"], t.get("image_version"), inv.style, inv.variant, heading(f), f.line, f.when, inv.edit_seq], sort_keys=True, default=str))[:12]

    @r.api_route("/s/{invite_id}", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def share_page(invite_id: str, request: Request):
        inv = await get_invite(invite_id)
        target = f"/i/{inv.id}"
        if not PREVIEW_BOT.search(request.headers.get("user-agent", "")):
            return RedirectResponse(target, status_code=302)  # people go straight to the invite
        base = app_url()
        t = await get_template(inv.template_id)
        title, desc = escape(og_title(inv)), escape(og_description(inv) or "Tap to open the invite and RSVP.")
        img = f"{base}/api/s/{inv.id}/preview-{og_hash(inv, t)}.jpg"
        return HTMLResponse(f"""<!doctype html><html><head><meta charset="utf-8">
<title>{title}</title><meta name="description" content="{desc}">
<meta property="og:type" content="website"><meta property="og:site_name" content="knock knock">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}">
<meta property="og:url" content="{base}/api/s/{inv.id}">
<meta property="og:image" content="{img}"><meta property="og:image:secure_url" content="{img}"><meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{title}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}"><meta name="twitter:image" content="{img}">
<meta http-equiv="refresh" content="0;url={target}">
</head><body><a href="{target}">open the invite</a></body></html>""")

    async def cached_render(key: str, make) -> bytes:
        path = RENDER_CACHE / key
        if path.exists():
            return path.read_bytes()
        data = await make()
        path.write_bytes(data)
        return data

    def tall_key(inv: Invite, t: dict, qr: int) -> str:
        return f"tall6-{inv.id}-{t['id']}-{t['image_version']}-e{inv.edit_seq}-qr{1 if qr else 0}.jpg"

    async def og_bytes(inv: Invite, t: dict) -> bytes:
        """The link-preview picture: made once per version of the invite and kept in storage under its own name."""
        h = og_hash(inv, t)
        path = f"{APP_NAME}/og/{inv.id}/{h}.jpg"
        local = RENDER_CACHE / f"og3-{inv.id}-{h}.jpg"
        if local.exists():
            return local.read_bytes()
        doc = await db.invites.find_one({"id": inv.id}, {"_id": 0, "og_hash": 1})
        data = None
        if doc and doc.get("og_hash") == h:
            try:
                data, _ = await run_in_threadpool(get_object, path)
            except Exception as exc:
                logger.warning("og fetch %s: %s", inv.id, str(exc)[:120])
        if data is None:
            art = await load_art(t)
            st, var = styled(t, inv)
            data = await run_in_threadpool(render_og, art, st, var, heading(inv.fields), inv.fields.line, await template_bg(t), format_when(inv.fields.when))
            await run_in_threadpool(put_object, path, data, "image/jpeg")
            await db.invites.update_one({"id": inv.id}, {"$set": {"og_hash": h}})
        local.write_bytes(data)
        return data

    async def tall_bytes(inv: Invite, t: dict, base: str, qr: int) -> bytes:
        content = {"title": heading(inv.fields), "line": inv.fields.line,
                   "when": format_when(inv.fields.when), "where": HIDDEN_WHERE, "song": bool(inv.song), **extras(inv.occasion, inv.fields)}

        async def make():
            art = await load_art(t)
            st, var = styled(t, inv)
            meta = await style_meta(t)
            qr_url = f"{app_url()}/api/s/{inv.id}" if qr else None
            return await run_in_threadpool(render_tall, art, st, var, content, qr_url, meta["palette"])
        return await cached_render(tall_key(inv, t, qr), make)

    preparing: set[str] = set()

    async def prepare(invite_id: str, base: str) -> None:
        """The download image (with and without QR) and the link preview, made in the background after saving."""
        if invite_id in preparing:
            return
        preparing.add(invite_id)
        try:
            inv = await get_invite(invite_id)
            t = await get_template(inv.template_id)
            await tall_bytes(inv, t, base, 1)
            await tall_bytes(inv, t, base, 0)
            await og_bytes(inv, t)
        except Exception as exc:
            logger.error("prepare %s: %s", invite_id, str(exc)[:200])
        finally:
            preparing.discard(invite_id)

    def start_prepare(invite_id: str, base: str) -> None:
        task = asyncio.create_task(prepare(invite_id, base))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)

    @r.get("/invites/{invite_id}/image-ready")
    async def image_ready(invite_id: str, request: Request):
        inv = await get_invite(invite_id)
        t = await get_template(inv.template_id)
        ready = all((RENDER_CACHE / tall_key(inv, t, q)).exists() for q in (0, 1))
        if not ready:
            start_prepare(invite_id, base_url(request))  # e.g. the full-size artwork arrived after the invite was made
        return {"ready": ready}

    @r.api_route("/s/{invite_id}/preview.jpg", methods=["GET", "HEAD"])
    @r.api_route("/s/{invite_id}/preview-{version}.jpg", methods=["GET", "HEAD"])
    async def og_image(invite_id: str, version: str = ""):
        inv = await get_invite(invite_id)
        data = await og_bytes(inv, await get_template(inv.template_id))
        # a versioned name never changes its picture; the plain name follows the latest
        cache = "public, max-age=31536000, immutable" if version else "public, max-age=3600"
        return Response(data, media_type="image/jpeg", headers={"Cache-Control": cache})

    @r.get("/invites/{invite_id}/image.jpg")
    async def tall_image(invite_id: str, request: Request, qr: int = 1):
        inv = await get_invite(invite_id)
        data = await tall_bytes(inv, await get_template(inv.template_id), base_url(request), qr)
        safe = re.sub(r"[^a-z0-9]+", "-", inv.fields.title.lower()).strip("-") or "invite"
        return Response(data, media_type="image/jpeg",
                        headers={"Content-Disposition": f'attachment; filename="{safe}-invite.jpg"',
                                 "Cache-Control": "public, max-age=3600"})

    # ----- host -----
    def counts(rsvps: list[Rsvp]) -> dict:
        c = {"in": 0, "maybe": 0, "out": 0}
        for x in rsvps:
            c[x.answer] += 1
        c["heads"] = sum(1 + x.plus_ones for x in rsvps if x.answer == "in")
        c["events"], c["sides"] = {}, {"bride": 0, "groom": 0}  # weddings: guests (with plus-ones) per event and per side
        for x in rsvps:
            for k, yes in (x.events or {}).items():
                c["events"][k] = c["events"].get(k, 0) + (1 + x.plus_ones if yes else 0)
            if x.side in c["sides"] and x.answer == "in":
                c["sides"][x.side] += 1 + x.plus_ones
        c["meals"] = {}  # US wedding: replies per meal choice
        for x in rsvps:
            if x.meal and x.answer == "in":
                c["meals"][x.meal] = c["meals"].get(x.meal, 0) + 1
        return c

    @r.get("/manage/{invite_id}")
    async def manage(invite_id: str, x_manage_token: Annotated[Optional[str], Header()] = None,
                     user: Optional[dict] = Depends(optional_user)):
        doc = await check_manage(invite_id, x_manage_token, user)
        inv = await get_invite(invite_id)
        t = await get_template(inv.template_id)
        rsvps = await rsvps_for(invite_id)
        claimed = {x.claim: x.name for x in rsvps if x.claim}
        return {"invite": inv.model_dump(), "when_label": format_when(inv.fields.when),
                "template": Template.from_mongo(t).public(),
                "guests": [x.model_dump(exclude={"invite_id"}) for x in rsvps], "counts": counts(rsvps),
                "bring": [{"item": i, "claimed_by": claimed.get(i)} for i in inv.fields.bring],
                "owned": bool(user and doc.get("owner_id") == user["user_id"]), "has_owner": bool(doc.get("owner_id"))}

    @r.put("/manage/{invite_id}/plus-ones")
    async def set_plus_limit(invite_id: str, body: PlusLimitIn, x_manage_token: Annotated[Optional[str], Header()] = None,
                             user: Optional[dict] = Depends(optional_user)):
        await check_manage(invite_id, x_manage_token, user)
        await db.invites.update_one({"id": invite_id}, {"$set": {"fields.plus_ones_max": body.max}})
        return {"plus_ones_max": body.max}

    @r.get("/manage/{invite_id}/guests.csv")
    async def manage_csv(invite_id: str, x_manage_token: Annotated[Optional[str], Header()] = None,
                         user: Optional[dict] = Depends(optional_user)):
        await check_manage(invite_id, x_manage_token, user)
        us = (await get_invite(invite_id)).occasion == "us_wedding"
        labels = {"in": "attending", "maybe": "maybe", "out": "not attending"} if us else {"in": "I'm in", "maybe": "maybe", "out": "can't"}
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["name", "answer", "plus ones", "bringing", "ride", "side", "events", "meal", "song request", "note", "answered at"])
        for x in await rsvps_for(invite_id):
            ride = {"need": "needs a ride", "offer": "can offer a ride"}.get(x.ride or "", "")
            evs = ", ".join(f"{EVENT_LABELS.get(k, k)}: {'yes' if v else 'no'}" for k, v in (x.events or {}).items())
            w.writerow([csv_safe(c) for c in (x.name, labels[x.answer], x.plus_ones, x.claim or "", ride, x.side or "", evs, x.meal or "", x.song_request, x.note, x.updated_at)])
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="guests-{invite_id}.csv"'})

    return r
