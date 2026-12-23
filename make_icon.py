"""Generates assets/icon.ico and assets/icon.png (run once: python make_icon.py)."""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = Path(__file__).parent / "assets"
S = 1024  # supersampled master


def gradient(size: int) -> Image.Image:
    # diagonal indigo -> violet
    c1, c2 = (38, 40, 45), (20, 21, 24)
    v = Image.linear_gradient("L").resize((size, size))
    h = v.rotate(90, expand=True)
    g = Image.blend(v, h, 0.5)
    top = Image.new("RGB", (size, size), c1)
    bot = Image.new("RGB", (size, size), c2)
    return Image.composite(bot, top, g)


def star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    k = 0.2  # waist of the 4-point sparkle
    pts = []
    for i in range(8):
        import math
        ang = math.pi / 4 * i - math.pi / 2
        rad = r if i % 2 == 0 else r * k
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    draw.polygon(pts, fill=fill)


def build() -> Image.Image:
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((40, 40, S - 40, S - 40), radius=230, fill=255)
    bg = gradient(S).convert("RGBA")

    # soft highlight in the upper-left
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((-200, -300, 700, 500), fill=(255, 255, 255, 22))
    bg = Image.alpha_composite(bg, glow.filter(ImageFilter.GaussianBlur(90)))

    # main sparkle + small one
    mark = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(mark)
    star(d, 500, 520, 330, (233, 180, 76, 255))
    star(d, 760, 280, 105, (233, 180, 76, 230))
    shadow = mark.filter(ImageFilter.GaussianBlur(26))
    shadow = ImageChops.multiply(shadow, Image.new("RGBA", (S, S), (0, 0, 0, 170)))
    bg = Image.alpha_composite(bg, shadow)
    bg = Image.alpha_composite(bg, mark)

    base.paste(bg, (0, 0), mask)
    return base


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    img = build()
    img.resize((512, 512), Image.LANCZOS).save(OUT / "icon.png")
    img.save(OUT / "icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("ok")
