import json
import re
from html import unescape
from typing import Optional
from urllib.parse import parse_qs, quote, urlparse

import requests

SONG_HELP = "Paste a YouTube, Spotify or Apple Music link to one song."
ONE_SONG = "Paste a link to one song."
NO_EMBED = "this video can't be played here. try another upload of the same song."
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}
SPOTIFY_OTHER = {"album", "playlist", "episode", "show", "artist", "user", "collection"}
APPLE_OTHER = {"album", "playlist", "artist", "music-video", "station", "curator", "podcast"}
CLIP_LENGTHS = (15, 30, 45, 60)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}


class SongError(ValueError):
    pass


def youtube_id(u) -> Optional[str]:
    host = (u.hostname or "").lower()
    if host not in YT_HOSTS:
        return None
    parts = [p for p in u.path.split("/") if p]
    if host.endswith("youtu.be"):
        vid = parts[0] if parts else None
    elif parts[:1] == ["watch"]:
        vid = (parse_qs(u.query).get("v") or [None])[0]
    elif len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v"):
        vid = parts[1]
    else:
        vid = None
    return vid if vid and re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None


def _unshort(url: str) -> str:
    """spotify.link short links redirect to the open.spotify.com page."""
    try:
        r = requests.get(url, headers=UA, timeout=6, allow_redirects=True)
        return r.url
    except requests.RequestException:
        raise SongError("That short link didn't open. Paste the full Spotify song link.")


def parse_song(url: str) -> dict:
    """One song from YouTube, Spotify or Apple Music, with its official embed; anything else raises SongError."""
    try:
        u = urlparse(url.strip())
    except ValueError:
        raise SongError(SONG_HELP)
    if u.scheme not in ("http", "https"):
        raise SongError(SONG_HELP)
    host = (u.hostname or "").lower()
    parts = [p for p in u.path.split("/") if p]
    if host in YT_HOSTS:
        vid = youtube_id(u)
        if not vid:
            raise SongError(ONE_SONG)
        return {"provider": "youtube", "url": f"https://www.youtube.com/watch?v={vid}", "video_id": vid}
    if host in ("spotify.link", "spotify.app.link"):
        return parse_song(_unshort(url.strip()))
    if host == "open.spotify.com":
        if parts and parts[0].startswith("intl-"):
            parts = parts[1:]
        if len(parts) >= 2 and parts[0] == "embed":
            parts = parts[1:]
        if len(parts) >= 2 and parts[0] == "track" and re.fullmatch(r"[A-Za-z0-9]{22}", parts[1]):
            tid = parts[1]
            return {"provider": "spotify", "url": f"https://open.spotify.com/track/{tid}", "track_id": tid}
        raise SongError(ONE_SONG)
    if host in ("music.apple.com", "embed.music.apple.com", "geo.music.apple.com"):
        cc = parts[0] if parts and re.fullmatch(r"[a-z]{2}", parts[0]) else "us"
        rest = parts[1:] if parts and re.fullmatch(r"[a-z]{2}", parts[0]) else parts
        song_id = None
        if len(rest) >= 2 and rest[0] == "song":
            song_id = rest[-1]
        elif len(rest) >= 2 and rest[0] == "album":
            song_id = (parse_qs(u.query).get("i") or [None])[0]
        if song_id and re.fullmatch(r"\d{5,15}", song_id):
            return {"provider": "apple", "url": f"https://music.apple.com/{cc}/song/{song_id}", "song_id": song_id, "country": cc,
                    "embed": f"https://embed.music.apple.com/{cc}/song/{song_id}"}
        raise SongError(ONE_SONG)
    raise SongError(SONG_HELP)


def _year(text: str) -> str:
    m = re.search(r"\b(19[5-9]\d|20[0-4]\d)\b", text or "")
    return m.group(1) if m else ""


def youtube_info(song: dict) -> tuple[bool, dict]:
    """(allowed on other sites, details). YouTube's oEmbed refuses videos whose owner turned off embedding."""
    try:
        r = requests.get("https://www.youtube.com/oembed", params={"url": song["url"], "format": "json"}, timeout=6)
    except requests.RequestException:
        return True, {}  # can't tell now; the player itself reports a refusal
    if not r.ok:
        return False, {}
    j = r.json()
    title = (j.get("title") or "").strip()[:120]
    return True, {"title": title or None, "author": (j.get("author_name") or "").strip()[:60] or None, "year": _year(title),
                  "cover": f"https://i.ytimg.com/vi/{song['video_id']}/hqdefault.jpg"}


def spotify_info(song: dict) -> dict:
    """Title and cover from Spotify's oEmbed; artist and year from its public embed page."""
    out = {}
    try:
        r = requests.get("https://open.spotify.com/oembed", params={"url": song["url"]}, timeout=6)
        if r.ok:
            j = r.json()
            out = {"title": (j.get("title") or "")[:120] or None, "cover": j.get("thumbnail_url")}
        p = requests.get(f"https://open.spotify.com/embed/track/{song['track_id']}", headers=UA, timeout=6)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', p.text, re.S) if p.ok else None
        if m:
            e = json.loads(m.group(1))["props"]["pageProps"]["state"]["data"]["entity"]
            out["title"] = out.get("title") or e.get("name")
            out["author"] = ", ".join(a["name"] for a in e.get("artists") or [])[:80] or None
            out["year"] = ((e.get("releaseDate") or {}).get("isoString") or "")[:4]
            out["duration"] = round((e.get("duration") or 0) / 1000)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    return out


def apple_info(song: dict) -> dict:
    """Apple's public iTunes lookup: title, artist, year and cover for one song."""
    try:
        r = requests.get("https://itunes.apple.com/lookup", params={"id": song["song_id"], "country": song["country"]}, timeout=6)
        res = (r.json().get("results") or [{}])[0] if r.ok else {}
    except (requests.RequestException, ValueError):
        return {}
    if res.get("kind") not in (None, "song"):
        raise SongError(ONE_SONG)
    cover = (res.get("artworkUrl100") or "").replace("100x100bb", "300x300bb") or None
    return {"title": res.get("trackName"), "author": res.get("artistName"), "year": (res.get("releaseDate") or "")[:4], "cover": cover}


def song_details(song: dict) -> dict:
    """The song's public details from its own service; raises SongError for a YouTube video that can't be embedded."""
    if song["provider"] == "youtube":
        ok, info = youtube_info(song)
        if not ok:
            raise SongError(NO_EMBED)
    elif song["provider"] == "spotify":
        info = spotify_info(song)
    else:
        info = apple_info(song)
    return {**song, **{k: v for k, v in info.items() if v not in (None, "")}}


def clean_title(raw: str) -> tuple[str, str]:
    """"Artist - Title (Official Video)" or "Title | Film | Label" -> (title, artist or film)."""
    t = re.sub(r"#\S+", "", raw or "").strip()
    t = re.sub(r"\s*[(\[][^)\]]*\b(official|video|audio|lyrics?|full song|hd|4k|remaster(ed)?|visuali[sz]er|music|song|mv)\b[^)\]]*[)\]]", "", t, flags=re.I)
    t = re.sub(r"\b(19[5-9]\d|20[0-4]\d)\b", "", t)
    parts = [p.strip(" ,-()") for p in re.split(r"\s+\|\s+", t) if p.strip(" ,-()")]
    title, by = (parts[0] if parts else ""), (parts[1] if len(parts) > 1 else "")
    m = re.match(r"^(.+?)\s+[-–—]\s+(.+)$", title)
    if m:
        by, title = by or m.group(1), m.group(2)
    return unescape(title).strip('"“” ')[:80], unescape(by).strip()[:80]
