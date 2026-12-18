import re
from html import unescape
from typing import Optional
from urllib.parse import quote, urlparse

import requests

SPOTIFY_TYPES = {"track", "album", "playlist", "episode", "show", "artist"}
APPLE_TYPES = {"album", "playlist", "song", "music-video", "station"}

SONG_HELP = "Paste a YouTube or YouTube Music link. Spotify and Apple Music links work too, as a button."
NO_EMBED = "this video can't be played here. try another upload of the same song."
CHOOSE_NOTE = "to choose the part that plays, paste a YouTube link"
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}
CLIP_LENGTHS = (15, 30, 45, 60)


def youtube_id(u) -> Optional[str]:
    host = (u.hostname or "").lower()
    if host not in YT_HOSTS:
        return None
    parts = [p for p in u.path.split("/") if p]
    if host.endswith("youtu.be"):
        vid = parts[0] if parts else None
    elif parts[:1] == ["watch"]:
        vid = next((q[2:] for q in u.query.split("&") if q.startswith("v=")), None)
    elif len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v"):
        vid = parts[1]
    else:
        vid = None
    return vid if vid and re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None


def parse_song(url: str) -> Optional[dict]:
    """Return the official embed for a Spotify or Apple Music link, or None if it isn't one."""
    try:
        u = urlparse(url.strip())
    except ValueError:
        return None
    if u.scheme not in ("http", "https"):
        return None
    host = (u.hostname or "").lower()
    parts = [p for p in u.path.split("/") if p]
    vid = youtube_id(u)
    if vid:
        return {"provider": "youtube", "url": f"https://www.youtube.com/watch?v={vid}", "video_id": vid}
    if host == "open.spotify.com":
        if parts and parts[0].startswith("intl-"):
            parts = parts[1:]
        if len(parts) >= 2 and parts[0] in SPOTIFY_TYPES and re.fullmatch(r"[A-Za-z0-9]{10,40}", parts[1]):
            return {"provider": "spotify", "url": url.strip(), "note": CHOOSE_NOTE}
    if host in ("music.apple.com", "embed.music.apple.com"):
        if len(parts) >= 3 and re.fullmatch(r"[a-z]{2}", parts[0]) and parts[1] in APPLE_TYPES:
            return {"provider": "apple", "url": url.strip(), "note": CHOOSE_NOTE}
    return None


def song_title(song: dict) -> Optional[str]:
    """Track name from the service's own oEmbed / page title; None if it can't be read."""
    try:
        if song["provider"] == "youtube":
            return youtube_info(song)[1]
        if song["provider"] == "spotify":
            r = requests.get(f"https://open.spotify.com/oembed?url={quote(song['url'], safe='')}", timeout=6)
            return (r.json().get("title") or None) if r.ok else None
        r = requests.get(song["url"], timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        r.encoding = "utf-8"
        m = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', r.text) if r.ok else None
        if not m:
            return None
        title = re.sub(r"\s+", " ", unescape(m.group(1)).replace("\xa0", " "))
        title = re.sub(r"^(.*?) by .+ on Apple Music$", r"\1", title).split(" - ")[0]
        return title.strip()[:80] or None
    except (requests.RequestException, ValueError):
        return None


def youtube_info(song: dict) -> tuple[bool, Optional[str], Optional[str]]:
    """(allowed on other sites, title, channel). YouTube's oEmbed refuses videos whose owner turned off embedding."""
    try:
        r = requests.get("https://www.youtube.com/oembed", params={"url": song["url"], "format": "json"}, timeout=6)
    except requests.RequestException:
        return True, None, None  # can't tell now; the player itself reports a refusal
    if r.status_code in (401, 403):
        return False, None, None
    if not r.ok:
        return False, None, None
    j = r.json()
    return True, (j.get("title") or "").strip()[:80] or None, (j.get("author_name") or "").strip()[:60] or None
