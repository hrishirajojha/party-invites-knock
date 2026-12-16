import os
import time
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool

DAILY_CAP = 1500  # map loads + suggestion/lookup requests per day, across all hosts


def maps_link(place: dict | None, address: str) -> str:
    """Opens Google Maps (the app on phones) at the saved place, or searches the typed address. No key needed."""
    if place and place.get("lat") is not None:
        url = f"https://www.google.com/maps/search/?api=1&query={place['lat']},{place['lng']}"
        return url + (f"&query_place_id={quote(place['place_id'])}" if place.get("place_id") else "")
    return f"https://www.google.com/maps/search/?api=1&query={quote(address)}"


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
                out.append({"place_id": p["placeId"], "text": p.get("text", {}).get("text", "")})
        return out

    @r.get("/place/{place_id}")
    async def place(place_id: str, session: str = Query(default="", max_length=64)):
        key = await spend()
        data = await run_in_threadpool(call, "GET", f"https://places.googleapis.com/v1/places/{quote(place_id)}", key,
                                       params={"sessionToken": session} if session else None,
                                       headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": "id,formattedAddress,location,addressComponents"})
        loc = data.get("location") or {}
        return {"place_id": data.get("id", place_id), "address": data.get("formattedAddress", ""), "lat": loc.get("latitude"),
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
