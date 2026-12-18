"""Turns generated pattern art into the cards' printed tiles: two shades of the card colour only, seamless, with paper grain and uneven ink.
Run: python3 /app/scripts/make_print_tiles.py <folder of raw 1024px images named <occasion>.jpg> <out folder>"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

# (card colour, ink colour 25% darker, or lighter on the dark cards)
SHADES = {
    "birthday": ("#F2D5D1", "#B6A09D"),
    "seasonal_party": ("#1F4636", "#577468"),
    "house_party": ("#8B2A22", "#A85F59"),
    "outdoor_party": ("#CBD9C2", "#98A392"),
    "indian_wedding": ("#EDB04A", "#B28438"),
    "us_wedding": ("#F6EEDB", "#B9B3A4"),
}
N = 1024
rng = np.random.default_rng(7)
rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32)


def soft_noise(scale: int, amount: float) -> np.ndarray:
    """Low-frequency wobble that wraps around, for slightly uneven ink."""
    small = rng.random((N // scale, N // scale)).astype(np.float32)
    big = np.tile(small, (3, 3))
    img = Image.fromarray((big * 255).astype(np.uint8)).resize((N * 3, N * 3), Image.BICUBIC).filter(ImageFilter.GaussianBlur(scale / 2))
    a = np.asarray(img, dtype=np.float32)[N:2 * N, N:2 * N] / 255
    return 1 - amount + amount * a


def seamless(ink: np.ndarray) -> np.ndarray:
    """Blend the art with itself shifted half a tile, using the shifted copy near the edges, so tiles meet without a seam."""
    rolled = np.roll(np.roll(ink, N // 2, 0), N // 2, 1)
    t = np.linspace(0, 1, N, dtype=np.float32)
    edge = np.minimum(t, 1 - t) * 2  # 0 at the edges, 1 in the middle
    w = np.clip(np.minimum.outer(edge, edge) * 3.2, 0, 1) ** 1.5  # the original wins over most of the tile
    return ink * w + rolled * (1 - w)


def tile(src: Path, bg: str, fg: str) -> Image.Image:
    g = np.asarray(Image.open(src).convert("L").resize((N, N), Image.LANCZOS), dtype=np.float32) / 255
    lo, hi = np.percentile(g, 6), np.percentile(g, 82)
    ink = np.clip((hi - g) / max(hi - lo, 1e-3), 0, 1)
    ink = seamless(ink)
    ink = np.clip((ink - 0.28) / 0.44, 0, 1)  # firm, printed edges: two shades, not a photo of grey
    ink *= soft_noise(64, 0.22) * soft_noise(12, 0.12)  # uneven ink
    b, f = rgb(bg), rgb(fg)
    out = b[None, None] * (1 - ink[..., None]) + f[None, None] * ink[..., None]
    grain = (rng.standard_normal((N, N)).astype(np.float32) * 0.5 + soft_noise(4, 1.0) - 0.5) * 5.5  # paper tooth
    out = np.clip(out + grain[..., None], 0, 255)
    return Image.fromarray(out.astype(np.uint8))


if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    for k, (bg, fg) in SHADES.items():
        tile(src / f"{k}.jpg", bg, fg).save(dst / f"{k}.jpg", "JPEG", quality=88, optimize=True, progressive=True)
        print(k)
