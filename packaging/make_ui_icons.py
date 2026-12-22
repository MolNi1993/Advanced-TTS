"""Erzeugt Haken und Pfeile für Kontrollkästchen, Auswahl- und Zahlenfelder (assets/ui, einfache bis dreifache Auflösung)."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "assets" / "ui"
OUT.mkdir(parents=True, exist_ok=True)
SHAPES = {"check": ([(2.6, 6.4), (5.0, 8.8), (9.6, 3.6)], 1.7), "down": ([(2.6, 4.4), (6.0, 7.8), (9.4, 4.4)], 1.4), "up": ([(2.6, 7.6), (6.0, 4.2), (9.4, 7.6)], 1.4)}
COLORS = {"check": {"": "#ffffff"}, "down": {"-light": "#5b6169", "-dark": "#c3c7cd"}, "up": {"-light": "#5b6169", "-dark": "#c3c7cd"}}
for name, (pts, width) in SHAPES.items():
    for suffix, color in COLORS[name].items():
        for k in (1, 2, 3):
            s = 8 * k  # achtfach zeichnen, dann verkleinern
            im = Image.new("RGBA", (12 * s, 12 * s), color + "00")
            d = ImageDraw.Draw(im)
            p = [(x * s, y * s) for x, y in pts]
            d.line(p, fill=color, width=round(width * s), joint="curve")
            r = width * s / 2
            for x, y in (p[0], p[-1]):
                d.ellipse([x - r, y - r, x + r, y + r], fill=color)
            im.resize((12 * k, 12 * k), Image.LANCZOS).save(OUT / f"{name}{suffix}{'' if k == 1 else f'@{k}x'}.png")
