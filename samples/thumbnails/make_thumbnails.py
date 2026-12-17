"""Build three 1280x720 YouTube thumbnails from our own generated images.

Run: python3 make_thumbnails.py
Inputs live in ../product-visual-pipeline/examples (our own renders).
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import os

W, H = 1280, 720
FONT_DIR = "/usr/share/fonts/truetype"
BOLD = f"{FONT_DIR}/liberation/LiberationSans-Bold.ttf"
BLACK = f"{FONT_DIR}/liberation/LiberationSans-Black.ttf"
REG = f"{FONT_DIR}/liberation/LiberationSans-Regular.ttf"
SRC = "../product-visual-pipeline/examples"


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.truetype(BOLD, size)


def gradient(size, top, bottom):
    w, h = size
    img = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        img.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return img.resize((w, h), Image.BILINEAR)


def text_with_stroke(draw, xy, text, f, fill, stroke=(0, 0, 0), width=6, anchor="la"):
    draw.text(xy, text, font=f, fill=fill, stroke_width=width, stroke_fill=stroke, anchor=anchor)


def badge(img, xy, text, f, bg, fg=(255, 255, 255), pad=(22, 12), radius=14):
    d = ImageDraw.Draw(img)
    box = d.textbbox((0, 0), text, font=f)
    w, h = box[2] - box[0], box[3] - box[1]
    x, y = xy
    d.rounded_rectangle((x, y, x + w + pad[0] * 2, y + h + pad[1] * 2), radius=radius, fill=bg)
    d.text((x + pad[0], y + pad[1] - box[1]), text, font=f, fill=fg)
    return w + pad[0] * 2, h + pad[1] * 2


def cutout(path, target_h):
    im = Image.open(path).convert("RGB")
    # the pipeline output has a flat warm gradient; key it out by distance from the corner colour
    from PIL import ImageChops
    bg = Image.new("RGB", im.size, im.getpixel((5, 5)))
    diff = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 26 else 0)
    mask = diff.filter(ImageFilter.GaussianBlur(1.2))
    obj = im.convert("RGBA")
    obj.putalpha(mask)
    bbox = mask.getbbox()
    obj = obj.crop(bbox)
    scale = target_h / obj.height
    return obj.resize((max(1, int(obj.width * scale)), target_h), Image.LANCZOS)



def photo_card(path, w, h, radius=26, angle=0):
    """A clean rounded card holding one of our renders, with a soft drop shadow."""
    im = Image.open(path).convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    im = im.crop(((im.width - w) // 2, (im.height - h) // 2,
                  (im.width - w) // 2 + w, (im.height - h) // 2 + h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    card.paste(im, (0, 0), mask)
    if angle:
        card = card.rotate(angle, resample=Image.BICUBIC, expand=True)
    pad = 100
    shadow = Image.new("RGBA", (card.width + pad * 2, card.height + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((pad, pad + 10, card.width + pad, card.height + pad + 10), radius=30, fill=(0, 0, 0, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    return card, shadow


def thumb_before_after():
    img = Image.new("RGB", (W, H), (12, 14, 18))
    left = Image.open(f"{SRC}/source/bottle_phone_photo.jpg").convert("RGB")
    right = Image.open(f"{SRC}/bottle_studio.jpg").convert("RGB")
    half = W // 2
    def fit(im):
        s = max(half / im.width, H / im.height)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        return im.crop(((im.width - half) // 2, (im.height - H) // 2,
                        (im.width - half) // 2 + half, (im.height - H) // 2 + H))
    img.paste(fit(left), (0, 0))
    img.paste(fit(right), (half, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((half - 4, 0, half + 4, H), fill=(255, 214, 0))
    for x0, label, col in ((0, "PHONE PHOTO", (255, 255, 255)), (half, "STUDIO SHOT", (255, 214, 0))):
        badge(img, (x0 + 26, 26), label, font(BOLD, 30), (0, 0, 0), col, radius=10)
    f_big = font(BLACK, 84)
    text_with_stroke(d, (W // 2, H - 150), "SAME BOTTLE", f_big, (255, 255, 255), (0, 0, 0), 8, anchor="mm")
    text_with_stroke(d, (W // 2, H - 70), "ONE PHONE PHOTO, ONE CLEAN SHOT", font(BOLD, 40), (255, 214, 0), (0, 0, 0), 6, anchor="mm")
    return img


def thumb_tools():
    img = gradient((W, H), (14, 18, 34), (44, 12, 40)).convert("RGBA")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((690, 90, 1290, 690), fill=(90, 70, 255, 90))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(90)))
    card, shadow = photo_card(f"{SRC}/bottle_studio.jpg", 420, 500, angle=-4)
    img.alpha_composite(shadow, (710, 0))
    img.alpha_composite(card, (810, 100))
    d = ImageDraw.Draw(img)
    text_with_stroke(d, (70, 120), "3 AI TOOLS", font(BLACK, 116), (255, 255, 255), (0, 0, 0), 8)
    text_with_stroke(d, (70, 250), "I ACTUALLY USE", font(BLACK, 84), (255, 214, 0), (0, 0, 0), 8)
    text_with_stroke(d, (74, 372), "for product visuals", font(BOLD, 46), (235, 235, 245), (0, 0, 0), 5)
    badge(img, (74, 470), "NO PAID SUBSCRIPTIONS", font(BOLD, 34), (214, 40, 40))
    badge(img, (74, 560), "FREE TIERS ONLY", font(BOLD, 30), (24, 160, 96))
    return img.convert("RGB")


def thumb_service():
    img = gradient((W, H), (250, 246, 238), (226, 214, 198)).convert("RGBA")
    card, shadow = photo_card(f"{SRC}/bottle_studio.jpg", 460, 540, angle=3)
    img.alpha_composite(shadow, (620, -20))
    img.alpha_composite(card, (720, 80))
    d = ImageDraw.Draw(img)
    text_with_stroke(d, (70, 96), "PRODUCT", font(BLACK, 104), (28, 30, 36), (255, 255, 255), 5)
    text_with_stroke(d, (70, 204), "VISUALS", font(BLACK, 104), (28, 30, 36), (255, 255, 255), 5)
    text_with_stroke(d, (70, 316), "from your own photos", font(BOLD, 44), (70, 74, 84), (255, 255, 255), 4)
    badge(img, (70, 420), "$10 per visual", font(BLACK, 52), (24, 58, 46), (255, 255, 255), radius=12)
    badge(img, (70, 530), "FIRST ONE FREE", font(BOLD, 34), (255, 214, 0), (24, 24, 24), radius=10)
    text_with_stroke(d, (70, 620), "24-hour delivery", font(REG, 34), (70, 74, 84), (255, 255, 255), 3)
    return img.convert("RGB")


if __name__ == "__main__":
    os.makedirs("thumbs", exist_ok=True)
    for name, fn in (("01_before_after.jpg", thumb_before_after),
                     ("02_ai_tools.jpg", thumb_tools),
                     ("03_product_visuals.jpg", thumb_service)):
        fn().save(f"thumbs/{name}", quality=92)
        print("wrote", name)
