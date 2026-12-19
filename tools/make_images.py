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


EDGE_EXE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
_master = None


def master():
    """Render web/img/logo.svg at 1024 px with headless Edge, so every icon matches the SVG exactly."""
    global _master
    if _master is None:
        import shutil, subprocess, tempfile
        exe = next((e for e in EDGE_EXE if Path(e).exists()), None) or shutil.which("msedge") or shutil.which("chromium")
        if not exe:
            raise SystemExit("Needs Microsoft Edge or Chromium to render the logo.")
        tmp = Path(tempfile.mkdtemp())
        (tmp / "logo.svg").write_bytes((OUT / "logo.svg").read_bytes())
        (tmp / "r.html").write_text('<!doctype html><style>html,body{margin:0;background:transparent;overflow:hidden}'
                                    'img{display:block;width:1024px;height:1024px}</style><img src="logo.svg">')
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp / 'p'}",
                        "--default-background-color=00000000", "--window-size=1024,1024",
                        f"--screenshot={tmp / 'logo.png'}", (tmp / "r.html").as_uri()], check=True, timeout=120)
        import time
        for _ in range(120):  # Edge's launcher can return before the screenshot is written
            if (tmp / "logo.png").exists() and (tmp / "logo.png").stat().st_size > 0:
                time.sleep(1)
                break
            time.sleep(.5)
        _master = Image.open(tmp / "logo.png").convert("RGBA")
        shutil.rmtree(tmp, ignore_errors=True)
    return _master


def logo(size):
    """LinkBox mark: a glossy 3D box with a chrome chain link on the lid (see web/img/logo.svg)."""
    return master().resize((size, size), Image.LANCZOS)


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
    d.text((222 + d.textlength("Link", font=bold) + 5, 98), "Box", font=bold, fill=B)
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
