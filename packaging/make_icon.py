"""Erzeugt das App-Symbol (Dokument -> Schallwellen) in allen benötigten Größen + .ico."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "assets" / "icon"
OUT.mkdir(parents=True, exist_ok=True)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def render(size: int, simple: bool = False) -> Image.Image:
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # Hintergrund mit Verlauf
    import numpy as np

    c1, c2 = (67, 97, 238, 255), (18, 184, 166, 255)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    t = np.clip((0.35 * xx + 0.65 * yy) / S, 0, 1)[..., None]
    arr = (np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t).astype(np.uint8)
    grad = Image.fromarray(arr, "RGBA")
    mask = Image.new("L", (S, S), 0)
    margin = 40 if not simple else 16
    ImageDraw.Draw(mask).rounded_rectangle([margin, margin, S - margin, S - margin], radius=220, fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    # leichter Glanz oben
    gloss = Image.new("L", (S, S), 0)
    ImageDraw.Draw(gloss).ellipse([-200, -700, S + 200, 420], fill=40)
    gloss = gloss.filter(ImageFilter.GaussianBlur(40))
    white = Image.new("RGBA", (S, S), (255, 255, 255, 255))
    img.paste(white, (0, 0), Image.composite(gloss, Image.new("L", (S, S), 0), mask))

    # Dokument
    if simple:
        dx0, dy0, dx1, dy1 = 140, 190, 540, 834
    else:
        dx0, dy0, dx1, dy1 = 190, 210, 560, 814
    fold = 110
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([dx0 + 14, dy0 + 22, dx1 + 14, dy1 + 22], radius=48, fill=(0, 0, 0, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(shadow)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([dx0, dy0, dx1, dy1], radius=48, fill=(255, 255, 255, 255))
    # Eselsohr
    d.polygon([(dx1 - fold, dy0), (dx1, dy0 + fold), (dx1, dy0), ], fill=lerp(c1, c2, 0.15))
    d.polygon([(dx1 - fold, dy0), (dx1 - fold, dy0 + fold - 20), (dx1 - fold + 20, dy0 + fold), (dx1, dy0 + fold)], fill=(214, 224, 250, 255))
    # Textzeilen
    lc = (67, 97, 238, 255)
    lines = [(0.0, 0.62), (0.0, 0.9), (0.0, 0.78), (0.0, 0.55)] if not simple else [(0.0, 0.7), (0.0, 0.9), (0.0, 0.6)]
    lh = 46 if not simple else 70
    gap = 92 if not simple else 130
    y = dy0 + (175 if not simple else 210)
    for i, (_, w) in enumerate(lines):
        x1 = dx0 + 60 + (dx1 - dx0 - 120) * w
        d.rounded_rectangle([dx0 + 60, y, x1, y + lh], radius=lh // 2, fill=lc if i == 0 else (120, 140, 230, 255))
        y += gap
    # Schallwellen
    cx, cy = 560, 512
    widths = [58, 58, 58] if not simple else [120, 120]
    radii = [150, 260, 370] if not simple else [200, 370]
    for r, w in zip(radii, widths):
        d.arc([cx - r, cy - r, cx + r, cy + r], start=-48, end=48, fill=(255, 255, 255, 255), width=w)
    return img.resize((size, size), Image.LANCZOS)


big = render(1024)
big.save(OUT / "app_1024.png")
sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256, 512]
imgs = {}
for s in sizes:
    im = render(s, simple=s <= 32)
    im.save(OUT / f"app_{s}.png")
    imgs[s] = im
ico_sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
imgs[256].save(OUT / "app.ico", format="ICO", sizes=[(s, s) for s in ico_sizes], append_images=[imgs[s] for s in ico_sizes if s != 256])
print("ok", OUT)
