"""Build three 1280x720 YouTube thumbnails around our own studio renders.

Run: python3 make_thumbnails.py
Subject: a studio render we generate ourselves (no client photo, no third-party image).
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np, os

W, H = 1280, 720
FD = "/usr/share/fonts/truetype/liberation"
BLACK = f"{FD}/LiberationSans-Black.ttf"
BOLD = f"{FD}/LiberationSans-Bold.ttf"


def font(p, s):
    try:
        return ImageFont.truetype(p, s)
    except Exception:
        return ImageFont.truetype(BOLD, s)


def vgrad(size, top, bottom):
    w, h = size
    strip = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        strip.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return strip.resize((w, h), Image.BILINEAR)


def radial_glow(size, center, radius, colour, strength=255):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - center[0]) ** 2 + (yy - center[1]) ** 2) / radius
    a = np.clip(1 - d, 0, 1) ** 2 * strength
    layer = np.zeros((h, w, 4), dtype=np.uint8)
    layer[..., 0], layer[..., 1], layer[..., 2] = colour
    layer[..., 3] = a.astype(np.uint8)
    return Image.fromarray(layer, "RGBA")


def studio_subject(height, rim=(255, 238, 205), label_rgb=(18, 64, 50)):
    """A bottle rendered with cylindrical shading: tapered shoulders, glass rim light,
    a label band that follows the curve. Our own render, no photograph used."""
    bw, bh = 420, 900
    yy, xx = np.mgrid[0:bh, 0:bw]
    cx = bw / 2.0

    def half_width(y):
        t = y / bh
        if t < 0.055:            # cap
            return 62 - 8 * (t / 0.055)
        if t < 0.20:             # neck
            return 58 + 12 * ((t - 0.055) / 0.145)
        if t < 0.30:             # shoulder curve
            u = (t - 0.20) / 0.10
            return 70 + 140 * (u ** 0.55)
        return 210 - 6 * ((t - 0.30) / 0.70)   # body, very slight taper

    hw = np.array([half_width(y) for y in range(bh)])
    inside = np.abs(xx - cx) <= hw[:, None]

    # cylindrical shading: brightest a bit left of centre, dark at both edges
    nx = np.clip((xx - cx) / np.maximum(hw[:, None], 1), -1, 1)
    lam = np.clip(1 - np.abs(nx - (-0.35)) ** 1.7, 0, 1)
    spec = np.exp(-((nx + 0.42) ** 2) / 0.012) * 0.9 + np.exp(-((nx - 0.72) ** 2) / 0.02) * 0.35

    base = 22 + 26 * lam
    img = np.zeros((bh, bw, 3), dtype=np.float32)
    for c in range(3):
        img[..., c] = base * (1.0 if c < 2 else 1.06)
    img += (spec[..., None] * np.array([235, 232, 225]) * 0.55)

    # label band on the body, following the curve
    band = (yy > bh * 0.44) & (yy < bh * 0.63)
    lab = np.zeros_like(img)
    lab[..., 0], lab[..., 1], lab[..., 2] = label_rgb
    lab_shade = (0.55 + 0.75 * lam)[..., None]
    img = np.where(band[..., None], lab * lab_shade, img)
    # label text lines
    lines = (((yy > bh * 0.505) & (yy < bh * 0.525) & (np.abs(xx - cx + 14) < hw[:, None] * 0.52)) |
             ((yy > bh * 0.552) & (yy < bh * 0.566) & (np.abs(xx - cx + 14) < hw[:, None] * 0.36)))
    img = np.where(lines[..., None], np.array([232, 228, 214]) * (0.6 + 0.6 * lam)[..., None], img)

    # glass edge highlight: thin bright rim just inside the silhouette
    edge = inside & ~np.roll(inside, 1, axis=1) | inside & ~np.roll(inside, -1, axis=1)
    img = np.where(edge[..., None], np.array(rim) * 0.75, img)

    alpha = (inside * 255).astype(np.uint8)
    rgba = np.dstack([np.clip(img, 0, 255).astype(np.uint8), alpha])
    obj = Image.fromarray(rgba, "RGBA")
    obj = obj.filter(ImageFilter.GaussianBlur(0.7))
    scale = height / bh
    return obj.resize((max(1, int(bw * scale)), height), Image.LANCZOS)


def floor_reflection(base, subject, xy, fade=0.45):
    """Mirror the subject under itself on a glossy floor, faded and blurred."""
    flipped = subject.transpose(Image.FLIP_TOP_BOTTOM)
    h = flipped.height
    mask = Image.new("L", flipped.size, 0)
    md = ImageDraw.Draw(mask)
    for y in range(h):
        md.line([(0, y), (flipped.width, y)], fill=int(255 * fade * (1 - y / h) ** 1.6))
    flipped.putalpha(Image.composite(mask, Image.new("L", flipped.size, 0), flipped.split()[3]))
    flipped = flipped.filter(ImageFilter.GaussianBlur(3))
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer.paste(flipped, (xy[0], xy[1] + subject.height - 6), flipped)
    return Image.alpha_composite(base, layer)


def grain(img, amount=6):
    a = np.array(img).astype(np.int16)
    a += np.random.default_rng(3).normal(0, amount, a.shape).astype(np.int16)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def place_with_shadow(base, subject, xy, blur=26, opacity=190, offset=(18, 26)):
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    a = subject.split()[3]
    black = Image.new("RGBA", subject.size, (0, 0, 0, opacity))
    sh.paste(black, (xy[0] + offset[0], xy[1] + offset[1]), a)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(Image.alpha_composite(base, sh), Image.alpha_composite(Image.new("RGBA", base.size, (0, 0, 0, 0)), subject, ) if False else base.copy()) if False else Image.alpha_composite(Image.alpha_composite(base, sh), paste(base.size, subject, xy))


def paste(size, subject, xy):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    layer.paste(subject, xy, subject)
    return layer


def t(draw, xy, s, f, fill, stroke=(0, 0, 0), w=7, anchor="la"):
    draw.text(xy, s, font=f, fill=fill, stroke_width=w, stroke_fill=stroke, anchor=anchor)


def thumb_one():
    """'NO STUDIO' - hero product, hard rim light, single focal point."""
    img = vgrad((W, H), (10, 12, 16), (34, 30, 26)).convert("RGBA")
    img = Image.alpha_composite(img, radial_glow((W, H), (940, 300), 520, (255, 196, 120), 120))
    subj = studio_subject(620)
    img = place_with_shadow(img, subj, (770, 60), blur=30, opacity=200, offset=(10, 14))
    img = floor_reflection(img, subj, (770, 60), fade=0.38)
    img = Image.alpha_composite(img, radial_glow((W, H), (940, 690), 420, (255, 170, 90), 60))
    d = ImageDraw.Draw(img)
    t(d, (66, 150), "NO", font(BLACK, 150), (255, 255, 255), w=9)
    t(d, (66, 288), "STUDIO", font(BLACK, 150), (255, 214, 0), w=9)
    t(d, (72, 452), "one phone photo", font(BOLD, 56), (240, 238, 232), w=6)
    t(d, (72, 528), "one shot like this", font(BOLD, 56), (240, 238, 232), w=6)
    return grain(img.convert("RGB"), 5)


def thumb_two():
    """'SAME PHOTO' - tight crop comparison, hard divider, high contrast."""
    img = vgrad((W, H), (8, 8, 10), (20, 18, 16)).convert("RGBA")
    left = vgrad((W // 2, H), (214, 208, 198), (188, 180, 168)).convert("RGBA")
    left = Image.alpha_composite(left, paste((W // 2, H), studio_subject(520), (150, 150)))
    right = vgrad((W // 2, H), (12, 14, 18), (40, 34, 28)).convert("RGBA")
    right = Image.alpha_composite(right, radial_glow((W // 2, H), (300, 330), 360, (255, 190, 110), 140))
    rs = studio_subject(660)
    right = place_with_shadow(right, rs, (110, 40), blur=30, opacity=200, offset=(8, 12))
    right = floor_reflection(right, rs, (110, 40), fade=0.32)
    img.paste(left.convert("RGB"), (0, 0))
    img.paste(right.convert("RGB"), (W // 2, 0))
    img = img.convert("RGBA")
    d = ImageDraw.Draw(img)
    d.rectangle((W // 2 - 6, 0, W // 2 + 6, H), fill=(255, 214, 0))
    for x, s, c in ((26, "PHONE", (30, 30, 30)), (W // 2 + 26, "OURS", (255, 214, 0))):
        f = font(BOLD, 40)
        box = d.textbbox((0, 0), s, font=f)
        d.rounded_rectangle((x - 14, 22, x + box[2] + 14, 22 + box[3] + 22), radius=10, fill=(0, 0, 0) if c != (30, 30, 30) else (245, 245, 245))
        d.text((x, 32), s, font=f, fill=c)
    scrim = Image.new("RGBA", (W, 210), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(210):
        sd.line([(0, y), (W, y)], fill=(0, 0, 0, int(200 * (y / 209) ** 1.3)))
    img = Image.alpha_composite(img, paste((W, H), scrim, (0, H - 210)))
    d = ImageDraw.Draw(img)
    t(d, (46, H - 190), "SAME PHOTO.", font(BLACK, 84), (255, 255, 255), w=9)
    t(d, (46, H - 92), "NEW SHOT.", font(BLACK, 84), (255, 214, 0), w=9)
    return grain(img.convert("RGB"), 5)


def thumb_three():
    """'THIS IS AI' - single subject, question mark, tight type, dark room."""
    img = vgrad((W, H), (8, 10, 14), (26, 22, 30)).convert("RGBA")
    img = Image.alpha_composite(img, radial_glow((W, H), (620, 260), 620, (110, 120, 255), 90))
    subj = studio_subject(600)
    img = place_with_shadow(img, subj, (620, 70), blur=34, opacity=210, offset=(12, 16))
    img = floor_reflection(img, subj, (620, 70), fade=0.34)
    d = ImageDraw.Draw(img)
    t(d, (60, 70), "THIS IS", font(BLACK, 116), (255, 255, 255), w=8)
    t(d, (60, 190), "AI?", font(BLACK, 190), (255, 90, 60), w=10)
    t(d, (64, 420), "no camera. no studio.", font(BOLD, 50), (236, 234, 228), w=6)
    d.rounded_rectangle((60, 500, 470, 586), radius=14, fill=(255, 214, 0))
    d.text((86, 516), "2 MINUTES", font=font(BLACK, 54), fill=(20, 20, 20))
    return grain(img.convert("RGB"), 5)


if __name__ == "__main__":
    os.makedirs("thumbs", exist_ok=True)
    for name, fn in (("01_no_studio.jpg", thumb_one),
                     ("02_same_photo.jpg", thumb_two),
                     ("03_this_is_ai.jpg", thumb_three)):
        fn().save(f"thumbs/{name}", quality=92)
        print("wrote", name)
