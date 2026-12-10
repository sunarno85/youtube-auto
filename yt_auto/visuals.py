"""Visual orisinal yang digambar sendiri dengan Pillow (tanpa ambil gambar orang).

- Background gradasi + lingkaran abstrak + pola titik, palet acak per adegan.
- Kata kunci besar di latar agar tiap adegan terlihat berbeda (anti reused-content).
- Thumbnail 1280x720 dengan teks besar kontras tinggi.
"""
import hashlib
import random
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\arialblack.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
FONT_REG_CANDIDATES = [
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]

PALETTES = [
    ((24, 16, 66), (124, 58, 237)),
    ((8, 47, 73), (14, 165, 233)),
    ((69, 26, 3), (249, 115, 22)),
    ((5, 46, 22), (34, 197, 94)),
    ((80, 7, 36), (236, 72, 153)),
    ((15, 23, 42), (234, 179, 8)),
    ((49, 46, 129), (6, 182, 212)),
    ((66, 26, 26), (248, 113, 113)),
]


def _font(size: int, bold: bool = True):
    for p in FONT_BOLD_CANDIDATES if bold else FONT_REG_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _palette(seed: str):
    idx = int(hashlib.md5(seed.encode("utf-8")).hexdigest(), 16) % len(PALETTES)
    return PALETTES[idx]


def make_background(width: int, height: int, seed: str, keyword: str, out_path: str | Path) -> Path:
    top, bottom = _palette(seed)
    rng = random.Random(seed)
    # gradasi vertikal: gambar 1 x height lalu diperbesar (jauh lebih cepat)
    grad = Image.new("RGB", (1, height))
    gp = grad.load()
    for y in range(height):
        t = y / max(height - 1, 1)
        gp[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    img = grad.resize((width, height)).filter(ImageFilter.GaussianBlur(0.6))

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    # lingkaran abstrak
    for _ in range(10):
        cx, cy = rng.randint(0, width), rng.randint(0, height)
        rad = rng.randint(width // 12, width // 3)
        color = (255, 255, 255, rng.randint(8, 26))
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=color)
    # pola titik
    for x in range(40, width, 90):
        for y in range(40, height, 90):
            d.ellipse([x, y, x + 7, y + 7], fill=(255, 255, 255, 38))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    draw = ImageDraw.Draw(img, "RGBA")
    # kata kunci besar transparan di tengah
    if keyword:
        size = max(60, width // 9)
        font = _font(size)
        lines = textwrap.wrap(keyword.upper(), width=14)[:3]
        total_h = len(lines) * int(size * 1.18)
        y0 = height // 2 - total_h // 2
        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=2)
            tw = bbox[2] - bbox[0]
            x = (width - tw) // 2
            y = y0 + i * int(size * 1.18)
            draw.text((x, y), line, font=font, fill=(255, 255, 255, 46), stroke_width=2, stroke_fill=(255, 255, 255, 46))

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out), quality=92)
    return out


def make_thumbnail(text: str, seed: str, out_path: str | Path, channel_name: str = "") -> Path:
    width, height = 1280, 720
    path = make_background(width, height, seed, "", out_path)
    img = Image.open(path).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    # panel aksen
    draw.rectangle([0, height - 130, width, height], fill=(0, 0, 0, 120))
    font = _font(88)
    lines = textwrap.wrap(text.upper(), width=16)[:3]
    y = 90
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font, stroke_width=4)
        tw = bbox[2] - bbox[0]
        x = max(40, (width - tw) // 2)
        draw.text((x, y), line, font=font, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
        y += 104
    if channel_name:
        small = _font(44)
        bbox = draw.textbbox((0, 0), channel_name, font=small)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, height - 96), channel_name, font=small, fill=(255, 235, 150))
    out = Path(out_path)
    img.save(str(out))
    return out
