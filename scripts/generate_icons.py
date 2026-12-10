#!/usr/bin/env python3
"""Generuje ikony PNG/ICO aplikacji z pliku static/icons/icon.svg.

Użycie (z katalogu głównego projektu):
    pip install -r requirements-dev.txt
    python scripts/generate_icons.py [ścieżka/do/ikony.svg]

Wymaga: cairosvg (renderowanie SVG; potrzebna systemowa biblioteka Cairo) oraz Pillow.
Wariant „maskable” powstaje przez pomniejszenie grupy <g id="fg"> do strefy bezpiecznej.
"""

import io
import re
import sys
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = ROOT / "static" / "icons"
MASKABLE_SCALE = 0.72  # treść mieści się w kole o średnicy 80% (wymóg ikon maskable)


def render(svg: str, size: int) -> Image.Image:
    png = cairosvg.svg2png(bytestring=svg.encode("utf-8"), output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def maskable_svg(svg: str) -> str:
    transform = f'transform="translate(256 256) scale({MASKABLE_SCALE}) translate(-256 -256)"'
    new_svg, count = re.subn(r'<g id="fg"', f'<g id="fg" {transform}', svg, count=1)
    if count == 0:
        print('Uwaga: brak <g id="fg"> w SVG – ikona maskable będzie taka sama jak zwykła.')
    return new_svg


def flatten(img: Image.Image) -> Image.Image:
    """Usuwa przezroczystość (iOS wymaga apple-touch-icon bez kanału alfa)."""
    background = Image.new("RGB", img.size, (30, 58, 138))
    background.paste(img, mask=img.split()[3])
    return background


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ICONS_DIR / "icon.svg"
    svg = source.read_text(encoding="utf-8")
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    outputs = {
        "icon-192.png": render(svg, 192),
        "icon-512.png": render(svg, 512),
        "icon-maskable-512.png": render(maskable_svg(svg), 512),
        "favicon-32.png": render(svg, 32),
    }
    for name, img in outputs.items():
        img.save(ICONS_DIR / name, optimize=True)

    flatten(render(svg, 180)).save(ICONS_DIR / "apple-touch-icon.png", optimize=True)
    render(svg, 256).save(ICONS_DIR / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])

    if source.resolve() != (ICONS_DIR / "icon.svg").resolve():
        (ICONS_DIR / "icon.svg").write_text(svg, encoding="utf-8")

    for path in sorted(ICONS_DIR.iterdir()):
        print(f"  {path.relative_to(ROOT)}  ({path.stat().st_size} B)")


if __name__ == "__main__":
    main()
