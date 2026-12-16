import io
import re
from urllib.parse import urljoin, urlparse

import requests
from PIL import Image

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
MAX_UPLOAD = 10 * 1024 * 1024

MESSAGES = {
    "instagram": "Instagram links can't be read here. Take a screenshot of the post and upload it instead.",
    "not_pinterest": "That isn't a Pinterest link. Paste a pin link (pin.it/… or pinterest.com/pin/…), or upload the image.",
    "board": "That's a board or profile, not a single pin. Open one pin and copy its link, or save the image and upload it.",
    "video": "That pin is a video, so there's no still image to read. Save a screenshot of it and upload that instead.",
    "missing": "We couldn't open that pin. It may be private or deleted. Save the image and upload it instead.",
    "rate_limited": "Pinterest is asking us to slow down. Save the image from the pin and upload it, or try the link again in a few minutes.",
    "signin": "Pinterest keeps this pin behind a sign-in, so we can't read it. Save the image and add it here.",
    "unreadable": "We couldn't read that pin. Save the image and upload it instead.",
}

class PinError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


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


VIDEO_MARKERS = ('"video_list":{"V_', '"videoList":{')


def _is_video(page: str, pin_id: str) -> bool:
    """Pinterest serves snake_case and camelCase page variants; look for video data near the pin's own entries."""
    if re.search(r'property="og:video', page):
        return True
    for m in re.finditer(re.escape(pin_id), page):
        window = page[max(0, m.start() - 25000): m.start() + 50000]
        if any(k in window for k in VIDEO_MARKERS):
            return True
    return False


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


