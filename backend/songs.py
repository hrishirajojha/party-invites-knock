import re
from typing import Optional
from urllib.parse import urlparse

SPOTIFY_TYPES = {"track", "album", "playlist", "episode", "show", "artist"}
APPLE_TYPES = {"album", "playlist", "song", "music-video", "station"}

SONG_HELP = "Paste a song, album or playlist link from open.spotify.com or music.apple.com."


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
    if host == "open.spotify.com":
        if parts and parts[0].startswith("intl-"):
            parts = parts[1:]
        if len(parts) >= 2 and parts[0] in SPOTIFY_TYPES and re.fullmatch(r"[A-Za-z0-9]{10,40}", parts[1]):
            compact = parts[0] in ("track", "episode")
            return {"provider": "spotify", "url": url.strip(),
                    "embed_url": f"https://open.spotify.com/embed/{parts[0]}/{parts[1]}",
                    "height": 152 if compact else 352}
    if host in ("music.apple.com", "embed.music.apple.com"):
        if len(parts) >= 3 and re.fullmatch(r"[a-z]{2}", parts[0]) and parts[1] in APPLE_TYPES:
            query = f"?{u.query}" if u.query else ""
            compact = parts[1] == "song" or "i=" in u.query
            return {"provider": "apple", "url": url.strip(),
                    "embed_url": f"https://embed.music.apple.com/{'/'.join(parts)}{query}",
                    "height": 175 if compact else 450}
    return None
