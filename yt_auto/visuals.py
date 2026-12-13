"""Visual orisinal yang digambar sendiri dengan Pillow (tanpa ambil gambar orang).

- Background gradasi + lingkaran abstrak + pola titik, palet acak per adegan.
- Kata kunci besar di latar agar tiap adegan terlihat berbeda (anti reused-content).
- Thumbnail 1280x720 dengan teks besar kontras tinggi.
"""
import hashlib
import math
import random
import re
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


# ---------------------------------------------------------------------------
# Ilustrasi tematik: ikon digambar sendiri (Pillow) sesuai materi narasi,
# terdeteksi dari kata kunci dalam kalimat/topik (Bahasa Indonesia).
# ---------------------------------------------------------------------------

_THEME_WORDS = [
    ("masjid", "mosque"), ("ramadan", "mosque"),
    ("salat", "pray"), ("sholat", "pray"), ("shalat", "pray"),
    ("doa", "pray"), ("berdoa", "pray"), ("sembahyang", "pray"),
    ("kurma", "dates"), ("ngaji", "book"), ("quran", "book"), ("alquran", "book"),
    ("matahari", "sun"), ("bulan", "moon"), ("tidur", "moon"), ("mimpi", "moon"),
    ("otak", "brain"), ("jantung", "heart"),
    ("mata", "eye"), ("penglihatan", "eye"), ("melihat", "eye"),
    ("telinga", "ear"), ("pendengaran", "ear"), ("mendengar", "ear"),
    ("hidung", "wind"), ("bau", "wind"), ("udara", "wind"), ("napas", "wind"),
    ("lidah", "tongue"), ("pengecap", "tongue"),
    ("listrik", "bolt"), ("energi", "bolt"), ("petir", "bolt"),
    ("buku", "book"), ("belajar", "book"), ("membaca", "book"), ("baca", "book"),
    ("uang", "money"), ("rupiah", "money"), ("menabung", "money"), ("gaji", "money"),
    ("pohon", "tree"), ("tanaman", "tree"), ("hutan", "tree"), ("alam", "tree"),
    ("air", "drop"), ("hujan", "drop"), ("minum", "drop"), ("laut", "drop"),
    ("olahraga", "run"), ("lari", "run"), ("maraton", "run"), ("atlet", "run"),
    ("musik", "music"), ("lagu", "music"), ("nyanyi", "music"),
    ("ponsel", "phone"), ("telepon", "phone"), ("handphone", "phone"),
    ("komputer", "phone"), ("gawai", "phone"),
    ("makanan", "apple"), ("buah", "apple"), ("apel", "apple"), ("makan", "apple"),
    ("jam", "clock"), ("waktu", "clock"), ("menunda", "clock"),
    ("bintang", "star"), ("langit", "star"),
    ("jerapah", "giraffe"), ("sel", "cells"), ("tulang", "bones"), ("bunga", "flowers"),
]

_COLORS_ID = {
    "biru": (37, 99, 235), "merah": (220, 38, 38), "kuning": (234, 179, 8),
    "hijau": (22, 163, 74), "ungu": (147, 51, 234), "oranye": (249, 115, 22),
    "hitam": (23, 23, 23), "putih": (245, 245, 245), "pink": (236, 72, 153),
}


_THEME_PALETTES = {
    "brain": 0, "heart": 7, "eye": 1, "ear": 2, "moon": 5, "sun": 2, "bolt": 5,
    "book": 1, "money": 3, "tree": 3, "drop": 1, "star": 5, "phone": 4,
    "music": 4, "apple": 7, "clock": 5, "run": 2, "wind": 1, "tongue": 4,
    "mosque": 3, "pray": 3, "dates": 2,
    "giraffe": 2, "cells": 1, "bones": 6, "flowers": 4,
}
_COLOR_PALETTES = {
    "biru": 1, "merah": 7, "kuning": 5, "hijau": 3, "ungu": 0,
    "oranye": 2, "hitam": 5, "putih": 1, "pink": 4,
}
_STOPWORDS = {
    "yang", "dan", "ini", "itu", "dengan", "untuk", "adalah", "pada", "dalam",
    "juga", "atau", "tidak", "akan", "bisa", "dapat", "lebih", "sangat",
    "karena", "saat", "ketika", "orang", "kita", "kamu", "dia", "mereka",
    "saya", "anda", "telah", "sudah", "belum", "pernah", "hanya", "cukup",
}


def pick_keyword(scene_text: str, topic: str) -> str:
    """Pilih kata paling representatif dari kalimat untuk ditampilkan besar."""
    import re as _re

    theme_words = {kw for kw, _ in _THEME_WORDS} | set(_COLORS_ID)
    topic_low = (topic or "").lower()
    best, best_score = "", -1.0
    for raw in _re.findall(r"[A-Za-z]{4,}", scene_text or ""):
        w = raw.lower()
        stem = w
        for suf in ("nya", "lah", "kah"):
            if stem.endswith(suf) and len(stem) > len(suf) + 3:
                stem = stem[: -len(suf)]
                break
        if stem in _STOPWORDS:
            continue
        score = min(len(stem), 10) / 5.0
        if stem in topic_low:
            score += 3
        if any(stem == tw or tw in stem for tw in theme_words):
            score += 4
        if score > best_score:
            best, best_score = raw, score
    return best.upper()


USED_CREDITS: list[str] = []  # kredit foto stok yang dipakai render berjalan


def _photo_base(path, width: int, height: int):
    """Foto stok -> cover-crop sesuai kanvas, poles warna, gelapkan untuk subtitle."""
    from PIL import ImageEnhance

    src = Image.open(path)
    if src.mode in ("RGBA", "LA") or (src.mode == "P" and "transparency" in src.info):
        # PNG transparan/clipart: tempel obyek di atas gradien kanvas (bukan checkerboard)
        src = src.convert("RGBA")
        grad = Image.new("RGB", (1, height))
        gp = grad.load()
        top_c, bot_c = (30, 27, 70), (90, 50, 140)
        for y in range(height):
            t = y / max(height - 1, 1)
            gp[0, y] = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * t) for i in range(3))
        canvas = grad.resize((width, height)).convert("RGBA")
        bbox = src.getbbox()
        if bbox:
            src = src.crop(bbox)
        scale = min((width * 0.92) / max(src.width, 1), (height * 0.62) / max(src.height, 1))
        nw, nh = max(int(src.width * scale), 1), max(int(src.height * scale), 1)
        src = src.resize((nw, nh), Image.LANCZOS)
        canvas.alpha_composite(src, ((width - nw) // 2, (height - nh) // 2))
        im = canvas.convert("RGB")
        target = width / height
        iw, ih = im.size
        # lewati cover-crop: langsung poles + gelapkan di bawah
        im = im.resize((width, height), Image.LANCZOS)
        from PIL import ImageEnhance as _IE
        im = _IE.Color(im).enhance(1.15)
        im = _IE.Contrast(im).enhance(1.08)
        im = _IE.Sharpness(im).enhance(1.25)
        im = _IE.Brightness(im).enhance(0.85)
        grad2 = Image.new("L", (1, height))
        g2 = grad2.load()
        for y in range(height):
            t = y / max(height - 1, 1)
            g2[0, y] = min(int(165 * max(0.0, (t - 0.45) / 0.55) ** 1.5)
                           + int(55 * max(0.0, (0.25 - t) / 0.25)), 210)
        black = Image.new("RGBA", (width, height), (0, 0, 0, 255))
        black.putalpha(grad2.resize((width, height)))
        return Image.alpha_composite(im.convert("RGBA"), black).convert("RGB")
    im = src.convert("RGB")
    target = width / height
    iw, ih = im.size
    if iw / ih > target:
        nw = int(ih * target)
        x0 = (iw - nw) // 2
        im = im.crop((x0, 0, x0 + nw, ih))
    else:
        nh = int(iw / target)
        y0 = max((ih - nh) // 2 - ih // 8, 0)  # sedikit ke atas (wajah/obyek utama)
        im = im.crop((0, y0, iw, y0 + nh))
    im = im.resize((width, height), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(1.15)
    im = ImageEnhance.Contrast(im).enhance(1.08)
    im = ImageEnhance.Sharpness(im).enhance(1.25)
    im = ImageEnhance.Brightness(im).enhance(0.78)
    grad = Image.new("L", (1, height))
    gp = grad.load()
    for y in range(height):
        t = y / max(height - 1, 1)
        a = int(165 * max(0.0, (t - 0.45) / 0.55) ** 1.5) + int(55 * max(0.0, (0.25 - t) / 0.25))
        gp[0, y] = min(a, 210)
    black = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    black.putalpha(grad.resize((width, height)))
    return Image.alpha_composite(im.convert("RGBA"), black).convert("RGB")


def _palette_for(theme, color_name, seed: str):
    if theme == "color" and color_name in _COLOR_PALETTES:
        return PALETTES[_COLOR_PALETTES[color_name]]
    if theme in _THEME_PALETTES:
        return PALETTES[_THEME_PALETTES[theme]]
    return _palette(seed)


def _word_hit(kw: str, low: str) -> bool:
    """Cocok kata utuh (+ akhiran -nya/-mu/-ku/-lah/-kah), bukan substring di tengah kata lain."""
    return re.search(rf"\b{re.escape(kw)}(?:nya|lah|kah|mu|ku)?\b", low) is not None


def _detect_theme(text: str):
    low = (text or "").lower()
    # "warna biru/merah/..." eksplisit menang atas kata tema lain (mis. "merasa" mengandung "rasa")
    if "warna" in low:
        for name in _COLORS_ID:
            if _word_hit(name, low):
                return "color", name
    for kw, theme in _THEME_WORDS:
        if _word_hit(kw, low):
            return theme, None
    for name in _COLORS_ID:
        if _word_hit(name, low):
            return "color", name
    if "warna" in low:
        return "palette", None
    return None, None


def _ill_brain(d, s):
    pink, dark = (244, 114, 182, 255), (219, 39, 119, 255)
    w = max(3, s // 28)
    d.ellipse([s*0.20, s*0.32, s*0.80, s*0.76], fill=pink, outline=dark, width=w)
    for cx, cy, r in [(0.35, 0.36, 0.13), (0.50, 0.30, 0.15), (0.65, 0.36, 0.13)]:
        d.ellipse([(cx-r)*s, (cy-r)*s, (cx+r)*s, (cy+r)*s], fill=pink)
    d.rectangle([s*0.45, s*0.72, s*0.55, s*0.84], fill=pink, outline=dark, width=w)
    for box in [(0.30, 0.40, 0.46, 0.56), (0.54, 0.36, 0.70, 0.52), (0.38, 0.54, 0.54, 0.68)]:
        d.arc([box[0]*s, box[1]*s, box[2]*s, box[3]*s], 20, 290, fill=dark, width=max(2, s//36))


def _ill_heart(d, s):
    pts = []
    for deg in range(0, 361, 4):
        t = math.radians(deg)
        x = 16 * math.sin(t) ** 3
        y = 13*math.cos(t) - 5*math.cos(2*t) - 2*math.cos(3*t) - math.cos(4*t)
        pts.append((s/2 + x*s/36, s/2 - y*s/36 + s*0.03))
    d.polygon(pts, fill=(239, 68, 68, 255), outline=(185, 28, 28, 255), width=max(3, s//30))
    d.ellipse([s*0.30, s*0.26, s*0.42, s*0.40], fill=(255, 255, 255, 150))


def _ill_eye(d, s):
    d.ellipse([s*0.10, s*0.32, s*0.90, s*0.68], fill=(255, 255, 255, 255),
              outline=(100, 116, 139, 255), width=max(3, s//26))
    c = s/2
    d.ellipse([c-s*0.17, c-s*0.17, c+s*0.17, c+s*0.17], fill=(37, 99, 235, 255))
    d.ellipse([c-s*0.08, c-s*0.08, c+s*0.08, c+s*0.08], fill=(15, 23, 42, 255))
    d.ellipse([c+s*0.04, c-s*0.11, c+s*0.10, c-s*0.05], fill=(255, 255, 255, 255))


def _ill_ear(d, s):
    d.arc([s*0.28, s*0.14, s*0.76, s*0.86], 55, 305, fill=(240, 180, 140, 255), width=max(4, s//9))
    d.arc([s*0.40, s*0.30, s*0.64, s*0.70], 30, 270, fill=(205, 135, 95, 255), width=max(3, s//14))


def _ill_moon(d, s):
    d.ellipse([s*0.10, s*0.10, s*0.90, s*0.90], fill=(250, 204, 21, 255))
    d.ellipse([s*0.42, s*0.02, s*1.22, s*0.82], fill=(0, 0, 0, 0))


def _ill_sun(d, s):
    c = s/2
    for k in range(8):
        a = k * math.pi / 4
        tip = (c + math.cos(a)*s*0.47, c + math.sin(a)*s*0.47)
        b1 = (c + math.cos(a-0.30)*s*0.27, c + math.sin(a-0.30)*s*0.27)
        b2 = (c + math.cos(a+0.30)*s*0.27, c + math.sin(a+0.30)*s*0.27)
        d.polygon([tip, b1, b2], fill=(251, 191, 36, 255))
    d.ellipse([c-s*0.24, c-s*0.24, c+s*0.24, c+s*0.24], fill=(253, 224, 71, 255),
              outline=(217, 119, 6, 255), width=max(3, s//26))


def _ill_bolt(d, s):
    frac = [(0.58, 0.04), (0.28, 0.52), (0.46, 0.52), (0.36, 0.97), (0.74, 0.42), (0.52, 0.42)]
    d.polygon([(x*s, y*s) for x, y in frac], fill=(250, 204, 21, 255),
              outline=(217, 119, 6, 255), width=max(3, s//30))


def _ill_book(d, s):
    _round_rect(d, [s*0.16, s*0.20, s*0.84, s*0.72], radius=s//16, fill=(59, 130, 246, 255))
    d.polygon([(s*0.5, s*0.30), (s*0.27, s*0.25), (s*0.27, s*0.74), (s*0.5, s*0.80)], fill=(255, 255, 255, 255))
    d.polygon([(s*0.5, s*0.30), (s*0.73, s*0.25), (s*0.73, s*0.74), (s*0.5, s*0.80)], fill=(241, 245, 249, 255))
    d.line([(s*0.5, s*0.30), (s*0.5, s*0.80)], fill=(148, 163, 184, 255), width=max(2, s//36))
    for yy in (0.40, 0.50, 0.60):
        d.rectangle([s*0.33, s*yy, s*0.46, s*yy + s*0.035], fill=(148, 163, 184, 255))
        d.rectangle([s*0.54, s*yy, s*0.67, s*yy + s*0.035], fill=(148, 163, 184, 255))


def _ill_money(d, s):
    _round_rect(d, [s*0.12, s*0.30, s*0.88, s*0.70], radius=s//12,
                fill=(34, 197, 94, 255), outline=(21, 128, 61, 255), width=max(3, s//26))
    c = s/2
    d.ellipse([c-s*0.15, c-s*0.15, c+s*0.15, c+s*0.15], fill=(220, 252, 231, 255))
    f = _font(int(s*0.17))
    txt = "Rp"
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((c-(bb[2]-bb[0])/2, c-(bb[3]-bb[1])/2-bb[1]), txt, font=f, fill=(21, 128, 61, 255))


def _ill_tree(d, s):
    d.ellipse([s*0.16, s*0.80, s*0.84, s*0.91], fill=(21, 128, 61, 255))
    d.polygon([(s*0.45, s*0.84), (s*0.55, s*0.84), (s*0.52, s*0.46), (s*0.48, s*0.46)], fill=(146, 64, 14, 255))
    for cx, cy, r, col in [(0.50, 0.32, 0.21, (22, 163, 74, 255)), (0.33, 0.47, 0.15, (34, 197, 94, 255)),
                           (0.67, 0.47, 0.15, (74, 222, 128, 255))]:
        d.ellipse([(cx-r)*s, (cy-r)*s, (cx+r)*s, (cy+r)*s], fill=col)


def _ill_drop(d, s):
    blue = (59, 130, 246, 255)
    d.polygon([(s*0.5, s*0.08), (s*0.23, s*0.58), (s*0.77, s*0.58)], fill=blue)
    d.ellipse([s*0.22, s*0.44, s*0.78, s*0.92], fill=blue)
    d.ellipse([s*0.36, s*0.56, s*0.48, s*0.72], fill=(255, 255, 255, 150))


def _ill_star(d, s):
    pts = []
    for k in range(10):
        r = s*0.44 if k % 2 == 0 else s*0.19
        a = -math.pi/2 + k*math.pi/5
        pts.append((s/2 + math.cos(a)*r, s/2 + math.sin(a)*r))
    d.polygon(pts, fill=(250, 204, 21, 255), outline=(217, 119, 6, 255), width=max(3, s//30))


def _ill_phone(d, s):
    _round_rect(d, [s*0.30, s*0.10, s*0.70, s*0.90], radius=s//14,
                fill=(17, 24, 39, 255), outline=(100, 116, 139, 255), width=max(3, s//28))
    d.rectangle([s*0.36, s*0.21, s*0.64, s*0.75], fill=(125, 211, 252, 255))
    d.line([(s*0.44, s*0.155), (s*0.56, s*0.155)], fill=(148, 163, 184, 255), width=max(2, s//30))
    c = s/2
    d.ellipse([c-s*0.035, s*0.79, c+s*0.035, s*0.86], fill=(255, 255, 255, 255))


def _ill_music(d, s):
    white = (255, 255, 255, 255)
    dark = (30, 41, 59, 255)
    w = max(3, s//26)
    d.rectangle([s*0.44, s*0.20, s*0.48, s*0.74], fill=white)
    d.rectangle([s*0.78, s*0.14, s*0.82, s*0.68], fill=white)
    d.polygon([(s*0.44, s*0.20), (s*0.82, s*0.14), (s*0.82, s*0.30), (s*0.44, s*0.37)], fill=white)
    d.ellipse([s*0.24, s*0.66, s*0.48, s*0.86], fill=white, outline=dark, width=w)
    d.ellipse([s*0.58, s*0.60, s*0.82, s*0.80], fill=white, outline=dark, width=w)


def _ill_apple(d, s):
    red = (220, 38, 38, 255)
    d.ellipse([s*0.26, s*0.38, s*0.74, s*0.88], fill=red)
    for cx in (0.38, 0.62):
        d.ellipse([(cx-0.12)*s, s*0.28, (cx+0.12)*s, s*0.52], fill=red)
    d.line([(s*0.5, s*0.38), (s*0.55, s*0.20)], fill=(146, 64, 14, 255), width=max(3, s//22))
    d.ellipse([s*0.54, s*0.13, s*0.78, s*0.30], fill=(34, 197, 94, 255))
    d.ellipse([s*0.36, s*0.52, s*0.46, s*0.70], fill=(255, 255, 255, 150))


def _ill_clock(d, s):
    c = s/2
    d.ellipse([c-s*0.38, c-s*0.38, c+s*0.38, c+s*0.38], fill=(255, 255, 255, 255),
              outline=(71, 85, 105, 255), width=max(4, s//18))
    for k in range(12):
        a = k * math.pi / 6
        d.line([(c+math.cos(a)*s*0.30, c+math.sin(a)*s*0.30),
                (c+math.cos(a)*s*0.34, c+math.sin(a)*s*0.34)], fill=(71, 85, 105, 255), width=max(2, s//36))
    dark = (30, 41, 59, 255)
    d.line([(c, c), (c+math.cos(-2.1)*s*0.20, c+math.sin(-2.1)*s*0.20)], fill=dark, width=max(3, s//16))
    d.line([(c, c), (c+math.cos(1.05)*s*0.28, c+math.sin(1.05)*s*0.28)], fill=dark, width=max(3, s//20))
    d.ellipse([c-s*0.035, c-s*0.035, c+s*0.035, c+s*0.035], fill=(220, 38, 38, 255))


def _ill_run(d, s):
    def fig(dx, dy, fill):
        w = max(4, s//11)
        d.ellipse([s*0.54+dx-s*0.085, s*0.24+dy-s*0.085, s*0.54+dx+s*0.085, s*0.24+dy+s*0.085], fill=fill)
        neck, hip = (s*0.56+dx, s*0.34+dy), (s*0.50+dx, s*0.54+dy)
        d.line([neck, hip], fill=fill, width=w)
        d.line([neck, (s*0.70+dx, s*0.44+dy), (s*0.60+dx, s*0.56+dy)], fill=fill, width=w, joint="curve")
        d.line([neck, (s*0.40+dx, s*0.46+dy), (s*0.34+dx, s*0.58+dy)], fill=fill, width=w, joint="curve")
        d.line([hip, (s*0.70+dx, s*0.64+dy), (s*0.80+dx, s*0.58+dy)], fill=fill, width=w, joint="curve")
        d.line([hip, (s*0.34+dx, s*0.70+dy), (s*0.26+dx, s*0.86+dy)], fill=fill, width=w, joint="curve")
    fig(s*0.012, s*0.012, (15, 23, 42, 160))
    fig(0, 0, (255, 255, 255, 255))


def _ill_wind(d, s):
    col = (125, 211, 252, 255)
    for box, wd in [((0.14, 0.32, 0.54, 0.72), s//11), ((0.34, 0.20, 0.86, 0.82), s//13),
                    ((0.54, 0.40, 0.78, 0.64), s//12)]:
        d.arc([box[0]*s, box[1]*s, box[2]*s, box[3]*s], 15, 300, fill=col, width=max(3, wd))


def _ill_tongue(d, s):
    pink, dark = (244, 114, 182, 255), (219, 39, 119, 255)
    d.ellipse([s*0.24, s*0.42, s*0.76, s*0.78], fill=pink, outline=dark, width=max(3, s//26))
    d.line([(s*0.5, s*0.48), (s*0.5, s*0.72)], fill=dark, width=max(2, s//24))
    for cx, cy in [(0.38, 0.55), (0.62, 0.55), (0.5, 0.65), (0.42, 0.68), (0.58, 0.68)]:
        d.ellipse([(cx-0.03)*s, (cy-0.03)*s, (cx+0.03)*s, (cy+0.03)*s], fill=dark)


def _ill_mosque(d, s):
    white, dark, gold = (248, 250, 252, 255), (15, 23, 42, 255), (250, 204, 21, 255)
    w = max(3, s // 26)
    # menara samping
    for x0 in (0.10, 0.84):
        d.rectangle([s*x0, s*0.34, s*(x0+0.06), s*0.86], fill=white, outline=dark, width=w)
        d.ellipse([s*(x0-0.015), s*0.24, s*(x0+0.075), s*0.40], fill=white, outline=dark, width=w)
    # bangunan utama + kubah
    d.rectangle([s*0.20, s*0.60, s*0.80, s*0.86], fill=white, outline=dark, width=w)
    d.ellipse([s*0.32, s*0.20, s*0.68, s*0.64], fill=white, outline=dark, width=w)
    d.rectangle([s*0.30, s*0.58, s*0.70, s*0.86], fill=white)
    # bulan sabit emas di puncak
    d.line([(s*0.5, s*0.20), (s*0.5, s*0.10)], fill=gold, width=max(3, s//22))
    d.ellipse([s*0.455, s*0.03, s*0.545, s*0.13], fill=gold)
    d.ellipse([s*0.485, s*0.015, s*0.575, s*0.115], fill=(0, 0, 0, 0))
    # pintu melengkung
    d.pieslice([s*0.44, s*0.62, s*0.56, s*0.86], 180, 360, fill=dark)
    d.rectangle([s*0.44, s*0.74, s*0.56, s*0.86], fill=dark)


def _ill_pray(d, s):
    skin, dark = (240, 180, 140, 255), (120, 70, 40, 255)
    w = max(3, s // 24)
    # dua telapak terlipat (ikon doa sederhana)
    d.ellipse([s*0.28, s*0.30, s*0.52, s*0.80], fill=skin, outline=dark, width=w)
    d.ellipse([s*0.48, s*0.30, s*0.72, s*0.80], fill=skin, outline=dark, width=w)
    for fx in (0.56, 0.62, 0.68):
        d.line([(s*fx, s*0.36), (s*(fx-0.03), s*0.66)], fill=dark, width=max(2, s//34))
    # lengan baju
    d.rectangle([s*0.26, s*0.76, s*0.44, s*0.90], fill=(255, 255, 255, 255), outline=dark, width=w)
    d.rectangle([s*0.56, s*0.76, s*0.74, s*0.90], fill=(255, 255, 255, 255), outline=dark, width=w)


def _ill_dates(d, s):
    brown, dark = (146, 64, 14, 255), (69, 26, 3, 255)
    d.line([(s*0.5, s*0.06), (s*0.5, s*0.34)], fill=(101, 67, 33, 255), width=max(4, s//16))
    d.line([(s*0.5, s*0.16), (s*0.24, s*0.26)], fill=(22, 163, 74, 255), width=max(3, s//22))
    d.line([(s*0.5, s*0.16), (s*0.76, s*0.26)], fill=(22, 163, 74, 255), width=max(3, s//22))
    w = max(2, s // 30)
    for cx, cy in [(0.37, 0.42), (0.50, 0.46), (0.63, 0.42), (0.43, 0.60), (0.57, 0.60), (0.50, 0.74)]:
        d.ellipse([(cx-0.07)*s, (cy-0.11)*s, (cx+0.07)*s, (cy+0.11)*s], fill=brown, outline=dark, width=w)


def _ill_giraffe(d, s):
    body, dark = (232, 176, 90, 255), (160, 100, 40, 255)
    w = max(3, s // 26)
    d.polygon([(s*0.40, s*0.92), (s*0.56, s*0.92), (s*0.68, s*0.30), (s*0.52, s*0.26)], fill=body, outline=dark, width=w)
    d.ellipse([s*0.46, s*0.06, s*0.78, s*0.36], fill=body, outline=dark, width=w)
    d.ellipse([s*0.68, s*0.18, s*0.86, s*0.34], fill=body, outline=dark, width=w)
    for bx in (0.54, 0.66):
        d.line([(s*bx, s*0.10), (s*bx, s*0.015)], fill=dark, width=max(3, s//22))
        d.ellipse([(bx-0.03)*s, s*0.005, (bx+0.03)*s, s*0.065], fill=dark)
    for bx, by, br in [(0.52, 0.45, 0.055), (0.58, 0.62, 0.065), (0.47, 0.72, 0.05), (0.60, 0.82, 0.055)]:
        d.ellipse([(bx-br)*s, (by-br)*s, (bx+br)*s, (by+br)*s], fill=(176, 110, 46, 255))
    d.ellipse([s*0.60, s*0.19, s*0.645, s*0.235], fill=(30, 20, 12, 255))


def _ill_cells(d, s):
    for cx, cy, r in [(0.38, 0.42, 0.20), (0.62, 0.36, 0.16), (0.55, 0.62, 0.22), (0.30, 0.66, 0.14)]:
        d.ellipse([(cx-r)*s, (cy-r)*s, (cx+r)*s, (cy+r)*s], fill=(125, 211, 252, 215),
                  outline=(37, 99, 235, 255), width=max(3, s//26))
        d.ellipse([(cx-r*0.35)*s, (cy-r*0.35)*s, (cx+r*0.35)*s, (cy+r*0.35)*s], fill=(239, 68, 68, 255))
    for bx, by in [(0.22, 0.30), (0.78, 0.58), (0.70, 0.22)]:
        d.ellipse([(bx-0.045)*s, (by-0.045)*s, (bx+0.045)*s, (by+0.045)*s], fill=(52, 211, 153, 255))


def _ill_bones(d, s):
    bone, ol = (248, 250, 252, 255), (148, 163, 184, 255)
    w = max(3, s // 24)
    d.rectangle([s*0.16, s*0.42, s*0.84, s*0.58], fill=bone, outline=ol, width=w)
    for cx, cy in [(0.16, 0.36), (0.16, 0.64), (0.84, 0.36), (0.84, 0.64)]:
        d.ellipse([(cx-0.11)*s, (cy-0.11)*s, (cx+0.11)*s, (cy+0.11)*s], fill=bone, outline=ol, width=w)


def _ill_flowers(d, s):
    green = (22, 101, 52, 255)
    d.line([(s*0.5, s*0.95), (s*0.5, s*0.45)], fill=green, width=max(4, s//18))
    d.line([(s*0.5, s*0.62), (s*0.34, s*0.50)], fill=green, width=max(3, s//22))
    d.line([(s*0.5, s*0.58), (s*0.66, s*0.44)], fill=green, width=max(3, s//22))
    for cx, cy, col in [(0.5, 0.36, (236, 72, 153, 255)), (0.33, 0.45, (249, 115, 22, 255)), (0.67, 0.39, (250, 204, 21, 255))]:
        for k in range(5):
            ang = k * 1.2566
            d.ellipse([(cx+math.cos(ang)*0.11-0.07)*s, (cy+math.sin(ang)*0.11-0.07)*s,
                       (cx+math.cos(ang)*0.11+0.07)*s, (cy+math.sin(ang)*0.11+0.07)*s], fill=col)
        d.ellipse([(cx-0.055)*s, (cy-0.055)*s, (cx+0.055)*s, (cy+0.055)*s], fill=(255, 255, 255, 255))


def _ill_palette(d, s):
    cols = [(239, 68, 68, 255), (249, 115, 22, 255), (234, 179, 8, 255),
            (34, 197, 94, 255), (59, 130, 246, 255), (147, 51, 234, 255)]
    r = s*0.10
    for i, col in enumerate(cols):
        cx = s*(0.18 + i*0.128)
        d.ellipse([cx*s*0 + cx - r, s/2 - r, cx + r, s/2 + r], fill=col,
                  outline=(255, 255, 255, 255), width=max(2, s//40))


def _ill_color(d, s, rgb):
    c = s/2
    col = rgb + (255,)
    d.ellipse([c-s*0.36, c-s*0.36, c+s*0.36, c+s*0.36], fill=col,
              outline=(255, 255, 255, 255), width=max(3, s//16))
    d.ellipse([c-s*0.20, c-s*0.24, c-s*0.06, c-s*0.10], fill=(255, 255, 255, 140))


_PAINTERS = {
    "brain": _ill_brain, "heart": _ill_heart, "eye": _ill_eye, "ear": _ill_ear,
    "moon": _ill_moon, "sun": _ill_sun, "bolt": _ill_bolt, "book": _ill_book,
    "money": _ill_money, "tree": _ill_tree, "drop": _ill_drop, "star": _ill_star,
    "phone": _ill_phone, "music": _ill_music, "apple": _ill_apple, "clock": _ill_clock,
    "run": _ill_run, "wind": _ill_wind, "tongue": _ill_tongue, "palette": _ill_palette,
    "mosque": _ill_mosque, "pray": _ill_pray, "dates": _ill_dates,
    "giraffe": _ill_giraffe, "cells": _ill_cells, "bones": _ill_bones, "flowers": _ill_flowers,
}


def _draw_illustration(img, theme: str, color_name: str | None, cx: int, cy: int, r: int):
    size = int(r * 2)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if theme == "color":
        _ill_color(d, size, _COLORS_ID.get(color_name or "", (59, 130, 246)))
    else:
        painter = _PAINTERS.get(theme)
        if painter:
            painter(d, size)
    img.paste(layer, (cx - r, cy - r), layer)


def _round_rect(draw: ImageDraw.ImageDraw, box, radius: int, **kw):
    try:
        draw.rounded_rectangle(box, radius=radius, **kw)
    except AttributeError:  # Pillow lama
        draw.rectangle(box, **kw)


def make_background(width: int, height: int, seed: str, keyword: str, out_path: str | Path,
                    label: str = "", layout: str | None = None, scene_text: str = "",
                    prefer_icon: bool = False) -> Path:
    # tema terdeteksi dari kalimat/topik -> palet warna latar mengikuti tema
    theme, color_name = (None, None)
    if layout != "plain":
        theme, color_name = _detect_theme(scene_text) if scene_text.strip() else (None, None)
        if theme is None:
            theme, color_name = _detect_theme(seed)
    top, bottom = _palette_for(theme, color_name, seed)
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

    # Aset utama: foto stok bebas lisensi sesuai tema materi (fallback ikon gambar sendiri)
    photo_mode = False
    if layout != "plain" and not prefer_icon:
        try:
            from .stock import fetch_photo, photo_for_theme, query_from_text

            variant = int(hashlib.md5(seed.encode("utf-8")).hexdigest(), 16) % 4
            if theme is not None:
                photo_path, meta = photo_for_theme(theme, color_name, variant)
            else:
                gq = query_from_text(f"{seed} {scene_text}")
                photo_path, meta = fetch_photo(gq, variant) if gq else (None, None)
        except Exception as exc:
            print(f"[stock] gagal mengambil foto tema {theme}: {exc}")
            photo_path, meta = None, None
        if photo_path:
            try:
                img = _photo_base(photo_path, width, height)
                photo_mode = True
                credit = (f"{meta.get('title', '')} oleh {meta.get('creator', '')} "
                          f"({meta.get('license', '')}) — {meta.get('source_url', '')}").strip()
                if credit and credit not in USED_CREDITS:
                    USED_CREDITS.append(credit)
            except Exception as exc:
                print(f"[stock] foto tidak bisa diproses ({exc}), pakai ilustrasi gambar sendiri")

    # Ilustrasi ikon hanya bila tidak ada foto stok yang cocok
    has_ill = theme is not None and not photo_mode
    if has_ill:
        r = int(min(width, height * 0.55) * 0.20)
        cx, cy = width // 2, int(height * 0.30)
        bd_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bd_layer)
        bd.ellipse([cx - r*1.18, cy - r*1.18, cx + r*1.18, cy + r*1.18],
                   fill=(255, 255, 255, 26), outline=(255, 255, 255, 64), width=max(3, width // 140))
        img = Image.alpha_composite(img.convert("RGBA"), bd_layer).convert("RGB")
        _draw_illustration(img, theme, color_name, cx, cy, r)

    draw = ImageDraw.Draw(img, "RGBA")
    accent = bottom + (255,)
    layout = layout or ["keyword", "card", "stat", "quote"][
        int(hashlib.md5(seed.encode("utf-8")).hexdigest(), 16) % 4
    ]
    if photo_mode and layout != "card":
        layout = "keyword"  # di atas foto: teks besar samar, tidak menghalangi gambar
    kw = (keyword or "").strip()

    def _centered(text: str, y: int, font, fill, stroke_width: int = 0, stroke_fill=(0, 0, 0)):
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, y), text, font=font, fill=fill,
                  stroke_width=stroke_width, stroke_fill=stroke_fill)
        return tw

    if kw and layout == "keyword":
        # kata kunci besar transparan di tengah (gaya asli)
        size = max(60, width // 9)
        font = _font(size)
        lines = textwrap.wrap(kw.upper(), width=14)[:3]
        total_h = len(lines) * int(size * 1.18)
        y0 = height // 2 - total_h // 2
        for i, line in enumerate(lines):
            _centered(line, y0 + i * int(size * 1.18), font, (255, 255, 255, 52),
                      stroke_width=2, stroke_fill=(255, 255, 255, 52))
    elif kw and layout == "card":
        # panel kartu di tengah dengan kata kunci tebal
        size = max(54, width // 11)
        font = _font(size)
        lines = textwrap.wrap(kw.upper(), width=16)[:3]
        panel_w = int(width * 0.76)
        panel_h = int(len(lines) * size * 1.25 + size * 1.1)
        center_y = int(height * 0.64) if has_ill else height // 2
        x0, y0 = (width - panel_w) // 2, center_y - panel_h // 2
        _round_rect(draw, [x0, y0, x0 + panel_w, y0 + panel_h], radius=width // 18,
                    fill=(0, 0, 0, 118), outline=(255, 255, 255, 70), width=3)
        ty = y0 + int(size * 0.45)
        for line in lines:
            _centered(line, ty, font, (255, 255, 255, 235), stroke_width=3, stroke_fill=(0, 0, 0, 200))
            ty += int(size * 1.25)
        bar_w = int(panel_w * 0.34)
        draw.rectangle([(width - bar_w) // 2, y0 + panel_h - int(size * 0.5),
                        (width + bar_w) // 2, y0 + panel_h - int(size * 0.5) + max(8, width // 90)], fill=accent)
    elif kw and layout == "stat":
        # kata pertama raksasa ala kartu statistik
        words = kw.upper().split()
        first, rest = words[0], " ".join(words[1:])
        big_font = _font(max(90, width // 5))
        while big_font.size > 44:  # pastikan kata muat di lebar kanvas (zona aman zoom)
            bb = draw.textbbox((0, 0), first, font=big_font, stroke_width=4)
            if bb[2] - bb[0] <= width * 0.86:
                break
            big_font = _font(big_font.size - 12)
        ring_r = int(width * 0.30)
        cx, cy = width // 2, int(height * (0.64 if has_ill else 0.42))
        draw.ellipse([cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r],
                     outline=accent, width=max(6, width // 110))
        bbox = draw.textbbox((0, 0), first, font=big_font, stroke_width=4)
        draw.text((cx - (bbox[2] - bbox[0]) // 2, cy - (bbox[3] - bbox[1]) // 2),
                  first, font=big_font, fill=(255, 255, 255, 240), stroke_width=4, stroke_fill=(0, 0, 0, 210))
        if rest:
            _centered(rest[:42], cy + ring_r + int(height * 0.03), _font(max(40, width // 16)),
                      (255, 255, 255, 215), stroke_width=2, stroke_fill=(0, 0, 0, 180))
    elif kw and layout == "quote":
        # gaya kutipan: tanda petik raksasa + teks (di zona aman tengah untuk zoom/pan)
        qsize = max(120, width // 4)
        draw.text((int(width * 0.16), int(height * (0.47 if has_ill else 0.32))), "“", font=_font(qsize), fill=accent)
        size = max(44, width // 15)
        font = _font(size)
        lines = textwrap.wrap(kw, width=16)[:4]
        ty = int(height * (0.60 if has_ill else 0.46))
        for line in lines:
            draw.text((int(width * 0.17), ty), line, font=font, fill=(255, 255, 255, 235),
                      stroke_width=3, stroke_fill=(0, 0, 0, 190))
            ty += int(size * 1.22)

    # label pil kecil di kiri atas (nomor/jenis adegan)
    if label:
        lf = _font(max(36, width // 20))
        bbox = draw.textbbox((0, 0), label, font=lf)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad_x, pad_y = width // 36, width // 60
        x0, y0 = int(width * 0.13), int(height * 0.13)  # di dalam zona aman crop zoom/pan
        _round_rect(draw, [x0, y0, x0 + tw + pad_x * 2, y0 + th + pad_y * 2],
                    radius=(th + pad_y * 2) // 2, fill=(0, 0, 0, 165), outline=accent, width=3)
        draw.text((x0 + pad_x, y0 + pad_y - bbox[1]), label, font=lf, fill=(255, 255, 255, 245))

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(str(out), quality=92)
    return out


def make_thumbnail(text: str, seed: str, out_path: str | Path, channel_name: str = "",
                   use_photo: bool = False) -> Path:
    width, height = 1280, 720
    img = None
    if use_photo:
        # thumbnail memakai foto stok sesuai topik (klik lebih kuat), fallback gradien
        try:
            from .stock import photo_for_theme

            theme, color_name = _detect_theme(f"{seed} {text}")
            if theme is None:
                theme, color_name = _detect_theme(seed)
            if theme is not None:
                variant = int(hashlib.md5(seed.encode("utf-8")).hexdigest(), 16) % 4
                photo_path, _meta = photo_for_theme(theme, color_name, variant)
                if photo_path:
                    img = _photo_base(photo_path, width, height)
        except Exception:
            img = None
    if img is None:
        path = make_background(width, height, seed, "", out_path, layout="plain")
        img = Image.open(path).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    # panel aksen
    draw.rectangle([0, height - 130, width, height], fill=(0, 0, 0, 120))
    font = _font(88)
    lines = textwrap.wrap(text.upper(), width=16)[:3]
    while font.size > 40:  # auto-fit: baris terpanjang wajib muat 92% lebar kanvas
        widest = max(draw.textbbox((0, 0), ln, font=font, stroke_width=4)[2] for ln in lines) if lines else 0
        if widest <= width * 0.92:
            break
        font = _font(font.size - 8)
    y = 90
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font, stroke_width=4)
        tw = bbox[2] - bbox[0]
        x = max(40, (width - tw) // 2)
        draw.text((x, y), line, font=font, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
        y += 104
    # aksen: lingkaran sudut + garis bawah warna palet
    _, bottom = _palette(seed)
    draw.ellipse([width - 330, -150, width - 10, 170], outline=bottom + (255,), width=14)
    draw.ellipse([width - 280, -100, width - 60, 120], outline=(255, 255, 255, 90), width=6)
    draw.rectangle([70, min(y + 16, height - 170), width - 70, min(y + 16, height - 170) + 12], fill=bottom + (255,))
    if channel_name:
        small = _font(44)
        bbox = draw.textbbox((0, 0), channel_name, font=small)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, height - 96), channel_name, font=small, fill=(255, 235, 150))
    out = Path(out_path)
    img.save(str(out))
    return out
