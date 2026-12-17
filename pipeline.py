#!/usr/bin/env python3
"""
product-visual-pipeline
-----------------------
Turn a plain product photo (phone photo, white or messy background) into an
ad-ready square visual: product cut out, placed on a clean studio background
with a soft shadow and a subtle vignette, then exported at 1080x1080.

Usage:
    python pipeline.py input.jpg output.jpg --bg warm --margin 0.14

The background removal here is a lightweight, dependency-light heuristic
(flood fill from the border + edge feathering). It is deliberately simple and
works best on products shot against a plain, reasonably uniform background.
For busy backgrounds, pass --cutout with a pre-made transparent PNG.

No network calls, no API keys, no model downloads.
"""
import argparse
import math
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


PALETTES = {
    "warm":   ((246, 240, 232), (214, 200, 186)),
    "cool":   ((238, 242, 246), (198, 208, 220)),
    "studio": ((250, 250, 250), (226, 226, 226)),
    "sand":   ((240, 232, 218), (206, 190, 165)),
}


def _bg_mask(arr, tol=28):
    """Flood fill from the border to find background pixels (True = background)."""
    h, w, _ = arr.shape
    bg = np.zeros((h, w), dtype=bool)
    seed = np.array([arr[0, 0], arr[0, w - 1], arr[h - 1, 0], arr[h - 1, w - 1]], dtype=np.int16)
    ref = seed.mean(axis=0)
    visited = np.zeros((h, w), dtype=bool)
    q = deque()
    for x, y in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        q.append((x, y))
    while q:
        x, y = q.popleft()
        if x < 0 or y < 0 or x >= w or y >= h or visited[y, x]:
            continue
        visited[y, x] = True
        if np.abs(arr[y, x].astype(np.int16) - ref).mean() <= tol:
            bg[y, x] = True
            q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return bg


def _largest_component(mask):
    """Keep only the largest connected foreground region (removes stray specks)."""
    h, w = mask.shape
    seen = np.zeros((h, w), dtype=bool)
    best = []
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not seen[y, x]:
                comp = []
                q = deque([(x, y)])
                seen[y, x] = True
                while q:
                    cx, cy = q.popleft()
                    comp.append((cx, cy))
                    for nx, ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
                        if 0 <= nx < w and 0 <= ny < h and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((nx, ny))
                if len(comp) > len(best):
                    best = comp
    out = np.zeros((h, w), dtype=bool)
    for x, y in best:
        out[y, x] = True
    return out


def _erode(mask, px=1):
    out = mask.copy()
    for _ in range(px):
        out = out & np.roll(out, 1, axis=0) & np.roll(out, -1, axis=0) \
                  & np.roll(out, 1, axis=1) & np.roll(out, -1, axis=1)
    return out


def cutout(img, tol=28, feather=2):
    """Return RGBA product layer with a feathered alpha channel."""
    rgb = np.array(img.convert("RGB"))
    bg = _bg_mask(rgb, tol=tol)
    fg = _largest_component(~bg)
    fg = _erode(fg, 1)
    alpha = Image.fromarray((fg * 255).astype(np.uint8), mode="L")
    if feather:
        alpha = alpha.filter(ImageFilter.GaussianBlur(feather))
    out = img.convert("RGBA")
    out.putalpha(alpha)
    return out


def _background(size, palette, angle=115):
    top, bottom = PALETTES[palette]
    w, h = size
    grad = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(grad)
    rad = math.radians(angle)
    for i in range(h):
        t = i / max(h - 1, 1)
        # slight diagonal shift so the gradient does not look flat
        shift = int(math.sin(rad) * w * 0.15 * t)
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        d.line([(-shift, i), (w + shift, i)], fill=c)
    return grad


def _shadow(layer, offset=(0, 18), blur=26, opacity=90):
    alpha = layer.split()[-1]
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", layer.size, (0, 0, 0, opacity)), (0, 0), alpha)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    out.paste(sh, offset, sh)
    return out


def compose(img, size=1080, palette="warm", margin=0.14, cutout_png=None):
    if cutout_png:
        product = Image.open(cutout_png).convert("RGBA")
    else:
        product = cutout(img)

    bbox = product.split()[-1].getbbox()
    if bbox:
        product = product.crop(bbox)

    inner = int(size * (1 - 2 * margin))
    scale = min(inner / product.width, inner / product.height)
    product = product.resize(
        (max(1, int(product.width * scale)), max(1, int(product.height * scale))),
        Image.LANCZOS,
    )

    canvas = _background((size, size), palette).convert("RGBA")
    x = (size - product.width) // 2
    y = int(size * 0.52) - product.height // 2
    canvas.alpha_composite(_shadow(product, offset=(0, max(8, size // 60))), (x, y))
    canvas.alpha_composite(product, (x, y))

    # vignette
    vig = Image.new("L", (size, size), 0)
    ImageDraw.Draw(vig).ellipse(
        (-size * 0.25, -size * 0.25, size * 1.25, size * 1.25), fill=255
    )
    vig = vig.filter(ImageFilter.GaussianBlur(size // 12))
    dark = Image.new("RGBA", (size, size), (0, 0, 0, 42))
    canvas = Image.composite(canvas, Image.alpha_composite(canvas, dark), vig)
    return canvas.convert("RGB")


def main():
    p = argparse.ArgumentParser(description="Turn a product photo into an ad-ready square visual.")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--bg", default="warm", choices=sorted(PALETTES))
    p.add_argument("--size", type=int, default=1080)
    p.add_argument("--margin", type=float, default=0.14)
    p.add_argument("--tol", type=int, default=28, help="background colour tolerance")
    p.add_argument("--cutout", default=None, help="optional transparent PNG to skip auto cutout")
    a = p.parse_args()
    img = Image.open(a.input)
    if a.cutout:
        out = compose(img, a.size, a.bg, a.margin, cutout_png=a.cutout)
    else:
        out = compose(img, a.size, a.bg, a.margin)
    out.save(a.output, quality=92)
    print(f"wrote {a.output} ({out.width}x{out.height})")


if __name__ == "__main__":
    main()
