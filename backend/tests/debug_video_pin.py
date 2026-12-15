# Debug helper: repeat the fresh video-pin detection (no DB writes) to measure how reliable _is_video is.
import re
import sys
sys.path.insert(0, "/app/backend")
from inspo import _get, _is_video  # noqa: E402

PIN = "890586895050660269"
for i in range(5):
    p = _get(f"https://www.pinterest.com/pin/{PIN}/")
    t = p.text
    print(i, p.status_code, len(t), "og:video" in t, '"video_list":{"V_' in t, f'"id":"{PIN}"' in t,
          "->", _is_video(t, PIN) if p.status_code == 200 else "n/a", p.headers.get("location", "")[:60])
    if i == 0:
        print("  og:video tags:", re.findall(r'<meta[^>]+og:video[^>]*>', t)[:2])
