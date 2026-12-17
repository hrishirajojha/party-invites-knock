import os
import re
import time
from datetime import datetime, timezone
from urllib.parse import parse_qs, quote, unquote_plus, urlparse

import requests
from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool

DAILY_CAP = 1500  # map loads + suggestion/lookup requests per day, across all hosts


# Google's own domains only: google.com, google.co.in, google.com.au, google.de and the like
SHARE_HOST = re.compile(r"^(maps\.app\.goo\.gl|goo\.gl|(www\.|maps\.)?google\.(com|co\.[a-z]{2}|com\.[a-z]{2}|[a-z]{2}))$")


def is_share_link(url: str) -> bool:
    u = urlparse(url or "")
    host = (u.hostname or "").lower()
    return u.scheme == "https" and bool(SHARE_HOST.match(host)) and (
        host == "maps.app.goo.gl" or (host == "goo.gl" and u.path.startswith("/maps")) or u.path.startswith("/maps") or host.startswith("maps."))


def typed_query(address: str, area: str = "") -> str:
    return address if not area or area.lower() in address.lower() else f"{address}, {area}"


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def place_line(where: str, area: str = "") -> str:
    """'Jolly Gunj, Whitefield': the place, a comma, then its area, unless the place name already says the area."""
    hood = (area or "").split(",")[0].strip()
    return f"{where}, {hood}" if hood and _key(hood) not in _key(where) else where


def street_line(place: dict | None, line: str, area: str = "") -> str | None:
    """The street part of a picked place's full address: the parts before the area, city or postcode."""
    parts = [p.strip() for p in ((place or {}).get("address") or "").split(",") if p.strip()]
    stop = {_key(x) for x in (area or "").split(",") if x.strip()}
    out = []
    for p in parts:
        if _key(p) in stop or re.search(r"\b\d{5,6}\b", p) or _key(p) == "india":
            break
        if _key(p) not in _key(line):
            out.append(p)
    return ", ".join(out[:3]) or None


def maps_link(place: dict | None, address: str, area: str = "") -> str:
    """What "open in Google Maps" opens: a pasted share link as it is; a picked place's own page by its ID (its
    coordinates as the fallback, so never a list of results); a dropped pin; or a search for everything typed."""
    if place and place.get("link"):
        return place["link"]
    if place and place.get("lat") is not None:
        url = f"https://www.google.com/maps/search/?api=1&query={place['lat']},{place['lng']}"
        return url + (f"&query_place_id={quote(place['place_id'])}" if place.get("place_id") else "")
    return f"https://www.google.com/maps/search/?api=1&query={quote(typed_query(address, area))}"


def parse_maps_url(url: str) -> dict:
    """Name and coordinates read from a full Google Maps address, when it carries them."""
    u = urlparse(url)
    out = {"name": None, "lat": None, "lng": None}
    m = re.search(r"/maps/place/([^/@]+)", u.path)
    if m:
        out["name"] = unquote_plus(m.group(1))[:120]
    exact = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", url) or re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", url)
    q = parse_qs(u.query).get("q", [""])[0] or parse_qs(u.query).get("query", [""])[0]
    if not exact and q:
        exact = re.fullmatch(r"\s*(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)\s*", q)
        if not exact and not out["name"]:
            out["name"] = q[:120]
    if exact:
        out["lat"], out["lng"] = float(exact.group(1)), float(exact.group(2))
    return out


def resolve_share(url: str) -> dict:
    """Follows a short share link to the full address once, only to show the host what it points at."""
    final = url
    if urlparse(url).hostname in ("maps.app.goo.gl", "goo.gl"):
        try:
            res = requests.get(url, allow_redirects=True, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
            final = res.url
            if "consent.google" in (urlparse(final).hostname or ""):
                final = parse_qs(urlparse(final).query).get("continue", [final])[0]
        except requests.RequestException:
            pass
    return parse_maps_url(final)


def _area(components: list[dict], long_key: str) -> str:
    def find(*types):
        return next((c[long_key] for c in components if any(t in c.get("types", []) for t in types)), None)
    hood = find("sublocality_level_1", "neighborhood", "sublocality")
    city = find("locality", "postal_town", "administrative_area_level_2")
    return ", ".join(x for x in (hood, city) if x)


def create_maps_router(db) -> APIRouter:
    r = APIRouter(prefix="/api/maps")

    async def spend(n: int = 1) -> str:
        key = os.environ.get("GOOGLE_MAPS_API_KEY")
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        doc = await db.maps_usage.find_one_and_update({"day": day}, {"$inc": {"count": n}}, upsert=True, return_document=True)
        if not key or doc["count"] > DAILY_CAP:
            raise HTTPException(503, detail={"code": "maps_off", "message": "Maps are resting for today."})
        return key

    def call(method: str, url: str, key: str, **kw) -> dict:
        try:
            res = requests.request(method, url, timeout=8, **kw)
        except requests.RequestException:
            res = None
        if res is None or not res.ok:
            raise HTTPException(503, detail={"code": "maps_off", "message": "Maps aren't available right now."})
        return res.json()

    checked = {"at": 0.0, "ok": False}

    def key_works(key: str) -> bool:
        try:
            res = requests.get("https://maps.googleapis.com/maps/api/geocode/json", params={"address": "Bengaluru", "key": key}, timeout=8)
        except requests.RequestException:
            return False
        return res.ok and res.json().get("status") == "OK"

    @r.get("/config")
    async def config():
        key = await spend()
        if time.time() - checked["at"] > 3600:
            checked.update(at=time.time(), ok=await run_in_threadpool(key_works, key))
        if not checked["ok"]:
            raise HTTPException(503, detail={"code": "maps_off", "message": "Maps aren't available right now."})
        return {"key": key, "enabled": True}

    @r.get("/share")
    async def share(url: str = Query(min_length=10, max_length=600)):
        """A pasted Google Maps link: no key needed. The invite opens the link exactly as pasted."""
        if not is_share_link(url):
            raise HTTPException(400, "That doesn't look like a Google Maps link. In Google Maps, tap Share, then Copy link.")
        info = await run_in_threadpool(resolve_share, url)
        return {**info, "link": url}

    @r.get("/open")
    async def open_url(where: str = Query(default="", max_length=200), area: str = Query(default="", max_length=80),
                       place_id: str = Query(default="", max_length=300), lat: float | None = Query(default=None, ge=-90, le=90),
                       lng: float | None = Query(default=None, ge=-180, le=180), link: str = Query(default="", max_length=600)):
        """Exactly what guests' "open in Google Maps" will open, so the host can test it."""
        if link and not is_share_link(link):
            raise HTTPException(400, "That doesn't look like a Google Maps link.")
        place = {"link": link or None, "lat": lat, "lng": lng, "place_id": place_id or None} if (link or lat is not None) else None
        return {"url": maps_link(place, where, area)}

    @r.get("/suggest")
    async def suggest(q: str = Query(min_length=3, max_length=120), session: str = Query(default="", max_length=64)):
        key = await spend()
        data = await run_in_threadpool(call, "POST", "https://places.googleapis.com/v1/places:autocomplete", key,
                                       json={"input": q, **({"sessionToken": session} if session else {})},
                                       headers={"X-Goog-Api-Key": key})
        out = []
        for s in data.get("suggestions", [])[:5]:
            p = s.get("placePrediction")
            if p:
                fmt = p.get("structuredFormat") or {}
                out.append({"place_id": p["placeId"], "text": p.get("text", {}).get("text", ""),
                            "main": (fmt.get("mainText") or {}).get("text", ""), "secondary": (fmt.get("secondaryText") or {}).get("text", "")})
        return out

    @r.get("/place/{place_id}")
    async def place(place_id: str, session: str = Query(default="", max_length=64)):
        key = await spend()
        data = await run_in_threadpool(call, "GET", f"https://places.googleapis.com/v1/places/{quote(place_id)}", key,
                                       params={"sessionToken": session} if session else None,
                                       headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": "id,displayName,formattedAddress,location,addressComponents"})
        loc = data.get("location") or {}
        return {"place_id": data.get("id", place_id), "name": (data.get("displayName") or {}).get("text", ""),
                "address": data.get("formattedAddress", ""), "lat": loc.get("latitude"),
                "lng": loc.get("longitude"), "area": _area(data.get("addressComponents", []), "longText")}

    @r.get("/reverse")
    async def reverse(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180)):
        key = await spend()
        data = await run_in_threadpool(call, "GET", "https://maps.googleapis.com/maps/api/geocode/json", key,
                                       params={"latlng": f"{lat},{lng}", "key": key})
        if data.get("status") not in ("OK", "ZERO_RESULTS"):
            raise HTTPException(503, detail={"code": "maps_off", "message": "Maps aren't available right now."})
        top = (data.get("results") or [{}])[0]
        return {"place_id": top.get("place_id"), "address": top.get("formatted_address", ""), "lat": lat, "lng": lng,
                "area": _area(top.get("address_components", []), "long_name")}

    return r
