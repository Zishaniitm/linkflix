"""Generates the PNG icons and the social-share (Open Graph) image. Run once: python tools/make_images.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "web" / "img"
A, B = (255, 61, 90), (255, 138, 61)


def gradient(w, h):
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            t = (x / w + y / h) / 2
            px[x, y] = tuple(int(A[i] + (B[i] - A[i]) * t) for i in range(3))
    return img


def logo(size):
    s = size * 4  # draw big, scale down = smooth edges
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 4, fill=255)
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    img.paste(gradient(s, s), (0, 0), mask)
    d = ImageDraw.Draw(img)
    u = s / 64
    d.polygon([(25 * u, 18.5 * u), (25 * u, 45.5 * u), (47.5 * u, 32 * u)], fill="white")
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
    img = Image.new("RGB", (w, h), (11, 11, 16))
    glow = Image.new("RGB", (w, h), (11, 11, 16))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((700, -250, 1400, 450), fill=(120, 30, 50))
    gd.ellipse((-200, 380, 500, 900), fill=(90, 45, 20))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(120)), 1.0)
    img.paste(logo(120), (80, 80), logo(120))
    d = ImageDraw.Draw(img)
    d.text((222, 98), "Link", font=font("C:/Windows/Fonts/segoeuib.ttf", 72), fill="white")
    lw = d.textlength("Link", font=font("C:/Windows/Fonts/segoeuib.ttf", 72))
    d.text((222 + lw, 98), "Flix", font=font("C:/Windows/Fonts/segoeuib.ttf", 72), fill=B)
    d.text((80, 260), "Paste any video link.", font=font("C:/Windows/Fonts/segoeuib.ttf", 66), fill="white")
    d.text((80, 345), "Watch · Download · MP3 · Transcript", font=font("C:/Windows/Fonts/segoeuib.ttf", 50), fill=A)
    d.text((80, 470), "YouTube · Instagram · TeraBox · X · Facebook · TikTok · 1,700+ sites",
           font=font("C:/Windows/Fonts/segoeui.ttf", 32), fill=(170, 170, 185))
    img.save(OUT / "og.png", optimize=True)


if __name__ == "__main__":
    for size, name in ((192, "icon-192.png"), (512, "icon-512.png"), (180, "apple-touch-icon.png")):
        logo(size).save(OUT / name, optimize=True)
    logo(64).save(OUT.parent / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    og()
    print("images written to", OUT)
