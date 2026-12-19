"""Generates the PNG icons and the social-share (Open Graph) image. Run once: python tools/make_images.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "web" / "img"
A, B = (47, 128, 255), (106, 168, 255)
BG, EDGE = (11, 13, 16), (38, 42, 49)


def gradient(w, h):
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            t = (x / w + y / h) / 2
            px[x, y] = tuple(int(A[i] + (B[i] - A[i]) * t) for i in range(3))
    return img


def _shade(img, poly, c1, c2, p1, p2):
    """Fill a polygon with a linear gradient from c1 at point p1 to c2 at point p2."""
    w, h = img.size
    grad = Image.new("RGBA", (w, h))
    px = grad.load()
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    n = dx * dx + dy * dy
    xs = [x for x, _ in poly]; ys = [y for _, y in poly]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        for x in range(int(min(xs)), int(max(xs)) + 1):
            t = max(0.0, min(1.0, ((x - p1[0]) * dx + (y - p1[1]) * dy) / n))
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)) + (255,)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    img.paste(grad, (0, 0), mask)


def logo(size):
    """LinkBox mark (same as web/img/logo.svg): an open box, light escaping, play button on the lid."""
    s = size * 4  # draw big, scale down = smooth edges
    u = s / 64
    P = lambda *pts: [(x * u, y * u) for x, y in pts]
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * .22), fill=BG + (255,), outline=(38, 42, 49), width=max(2, s // 40))
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(P((32, 20.5), (47, 28.4), (32, 36.3), (17, 28.4)), fill=(170, 205, 255, 235))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(3.2 * u)))
    _shade(img, P((14.7, 27.6), (31.2, 37.1), (31.2, 55.4), (14.7, 45.9)), (61, 139, 255), (32, 102, 224), (15 * u, 26 * u), (32 * u, 56 * u))
    _shade(img, P((49.3, 27.6), (32.8, 37.1), (32.8, 55.4), (49.3, 45.9)), (30, 87, 200), (18, 58, 140), (49 * u, 26 * u), (32 * u, 56 * u))
    _shade(img, P((32, 11.5), (49.3, 21.5), (32, 31.5), (14.7, 21.5)), (185, 214, 255), (106, 168, 255), (14 * u, 12 * u), (50 * u, 32 * u))
    d = ImageDraw.Draw(img)
    d.polygon(P((32.7, 17.2), (23.7, 22.4), (36.5, 24.6)), fill=BG, outline=BG, width=int(1.6 * u))
    return img.resize((size, size), Image.LANCZOS)


def font(name, size):
    for f in (name, "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def og():
    w, h = 1200, 630
    img = Image.new("RGB", (w, h), (8, 9, 10))
    glow = Image.new("RGB", (w, h), (8, 9, 10))
    ImageDraw.Draw(glow).ellipse((650, -300, 1350, 350), fill=(18, 50, 110))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(140)), 1.0)
    img.paste(logo(120), (80, 80), logo(120))
    d = ImageDraw.Draw(img)
    bold = font("C:/Windows/Fonts/segoeuib.ttf", 72)
    d.text((222, 98), "Link", font=bold, fill="white")
    d.text((222 + d.textlength("Link", font=bold), 98), "Box", font=bold, fill=B)
    d.text((80, 260), "Paste any video link.", font=font("C:/Windows/Fonts/segoeuib.ttf", 66), fill="white")
    d.text((80, 345), "Watch · Download · MP3 · Transcript", font=font("C:/Windows/Fonts/segoeuib.ttf", 50), fill=(140, 140, 150))
    d.line((80, 440, 200, 440), fill=A, width=3)
    d.text((80, 470), "YouTube · Instagram · TeraBox · X · Facebook · TikTok · 1,700+ sites",
           font=font("C:/Windows/Fonts/segoeui.ttf", 32), fill=(120, 120, 130))
    img.save(OUT / "og.png", optimize=True)


if __name__ == "__main__":
    for size, name in ((192, "icon-192.png"), (512, "icon-512.png"), (180, "apple-touch-icon.png")):
        logo(size).save(OUT / name, optimize=True)
    logo(64).save(OUT.parent / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    og()
    print("images written to", OUT)
