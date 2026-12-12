"""Film kartun cerita orisinal 2D: digambar Pillow per frame, dianimasikan, lalu FFmpeg.

Spesifikasi cerita (JSON/dict):
{
  "title": "...", "thumbnail": "JUDUL PENDEK",
  "scenes": [
    {"narasi": "kalimat...", "speaker": "narator|Bimo|Sari|Nenek",
     "bg": "desa|hutan|kamar", "waktu": "siang|malam",
     "chars": [{"nama": "Bimo", "x": 0.5, "expr": "senang|sedih|kaget|normal",
                "aksi": "jalan|bicara|diam", "baju": [220,38,38], "rambut": "pendek"}],
     "prop": "lampu|buku", "kamera": "statis|pan"}
  ]
}
Karakter sepenuhnya orisinal (desain chibi lingkaran) — jangan pakai tokoh berhak cipta.
"""
import asyncio
import hashlib
import json
import math
import random
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .config import ROOT
from .video_maker import _make_ass, _run
from .visuals import _font, _round_rect, make_thumbnail

W, H = 1080, 1920  # render native 1080x1920 (tanpa upscale blur)
FPS = 24  # halus seperti animasi TV (sebelumnya 12 fps)

WARNA = {
    "merah": (220, 38, 38), "biru": (59, 130, 246), "hijau": (34, 197, 94),
    "ungu": (147, 51, 234), "kuning": (234, 179, 8), "pink": (236, 72, 153),
    "oranye": (249, 115, 22), "toska": (20, 184, 166),
}

PRESETS = {
    "bimo": {"baju": (220, 38, 38), "rambut": "peci", "motif": "batik", "kulit": (205, 160, 110)},
    "sari": {"baju": (59, 130, 246), "rambut": "hijab", "hijab_warna": (218, 130, 170), "kulit": (255, 213, 170)},
    "nenek": {"baju": (147, 51, 234), "rambut": "sanggul", "dress": True, "motif": "batik", "kulit": (190, 140, 100)},
}

VOICES = {  # speaker -> (voice, pitch, rate)
    "narator": ("id-ID-ArdiNeural", "+0Hz", "+0%"),
    "bimo": ("id-ID-ArdiNeural", "+18Hz", "+6%"),
    "sari": ("id-ID-GadisNeural", "+8Hz", "+4%"),
    "nenek": ("id-ID-GadisNeural", "-14Hz", "-12%"),
}

_STARS = [(int((i * 137.5) % W), int((i * 89.3) % (H * 0.45))) for i in range(60)]
_FLIES = [(int((i * 173.3) % W), int(H * 0.45 + (i * 61.7) % (H * 0.35)), i * 1.7) for i in range(14)]


def _color(v, default):
    if isinstance(v, (list, tuple)) and len(v) == 3:
        return tuple(int(x) for x in v)
    if isinstance(v, str) and v.lower() in WARNA:
        return WARNA[v.lower()]
    return default


def _gradient(top, bottom):
    grad = Image.new("RGB", (1, H))
    gp = grad.load()
    for y in range(H):
        t = y / (H - 1)
        gp[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return grad.resize((W, H)).filter(ImageFilter.GaussianBlur(0.5))


def _house(d, x, y_base, w, wall, roof):
    h_body = int(w * 0.62)
    d.rectangle([x, y_base - h_body, x + w, y_base], fill=wall, outline=(71, 85, 105), width=3)
    d.polygon([(x - w*0.08, y_base - h_body), (x + w/2, y_base - h_body - w*0.42), (x + w*1.08, y_base - h_body)], fill=roof)
    d.rectangle([x + w*0.42, y_base - h_body*0.52, x + w*0.58, y_base], fill=(120, 72, 20))
    d.rectangle([x + w*0.12, y_base - h_body*0.72, x + w*0.30, y_base - h_body*0.48], fill=(253, 224, 71))


def _tree(d, x, y_base, s, dark=False):
    trunk = (52, 32, 20) if dark else (101, 67, 33)
    leaf = (20, 60, 40) if dark else (34, 160, 90)
    leaf2 = (27, 85, 55) if dark else (74, 222, 128)
    d.rectangle([x - s*0.05, y_base - s*0.42, x + s*0.05, y_base], fill=trunk)
    for cx, cy, r, col in [(0, -0.58, 0.30, leaf), (-0.20, -0.44, 0.22, leaf2), (0.20, -0.44, 0.22, leaf)]:
        d.ellipse([x + (cx-r)*s, y_base + (cy-r)*s, x + (cx+r)*s, y_base + (cy+r)*s], fill=col)


def draw_background(kind: str, waktu: str, cam_x: float, t: float) -> Image.Image:
    malam = waktu == "malam"
    if kind == "kamar":
        img = _gradient((32, 28, 52), (60, 44, 40)) if malam else _gradient((186, 220, 250), (250, 240, 214))
        d = ImageDraw.Draw(img, "RGBA")
        # dinding + lantai + jendela
        d.rectangle([0, H*0.62, W, H], fill=(120, 80, 50) if not malam else (74, 52, 38))
        for fx in range(0, W, 90):
            d.line([(fx - cam_x*0.3, H*0.62), (fx - cam_x*0.3 - 40, H)], fill=(90, 58, 36), width=4)
        wx = W*0.62 - cam_x*0.3
        d.rectangle([wx, H*0.16, wx + W*0.26, H*0.44], fill=(15, 23, 42) if malam else (125, 211, 252),
                    outline=(255, 255, 255, 230), width=8)
        d.line([(wx + W*0.13, H*0.16), (wx + W*0.13, H*0.44)], fill=(255, 255, 255, 230), width=6)
        d.line([(wx, H*0.30), (wx + W*0.26, H*0.30)], fill=(255, 255, 255, 230), width=6)
        if malam:
            for sx, sy in _STARS[:14]:
                d.ellipse([wx + sx % int(W*0.24), H*0.18 + sy % int(H*0.22), wx + sx % int(W*0.24) + 5,
                           H*0.18 + sy % int(H*0.22) + 5], fill=(255, 255, 255, 220))
        # karpet
        d.ellipse([W*0.18 - cam_x*0.3, H*0.80, W*0.82 - cam_x*0.3, H*0.92], fill=(180, 60, 70) if not malam else (130, 45, 60))
        # lampu lantai menyala hangat di kanan
        lx = W*0.86 - cam_x*0.3
        d.ellipse([lx-110, H*0.30, lx+110, H*0.30+220], fill=(255, 214, 120, 52))
        d.rectangle([lx-6, H*0.44, lx+6, H*0.82], fill=(71, 85, 105))
        d.ellipse([lx-42, H*0.80, lx+42, H*0.85], fill=(71, 85, 105))
        d.polygon([(lx-52, H*0.44), (lx+52, H*0.44), (lx+34, H*0.32), (lx-34, H*0.32)], fill=(253, 224, 71, 255))
        return img

    if malam:
        img = _gradient((8, 15, 48), (23, 37, 84))
    else:
        img = _gradient((56, 150, 248), (168, 220, 252))
    d = ImageDraw.Draw(img, "RGBA")
    ground_y = H * 0.80
    if malam:
        for sx, sy in _STARS:
            tw = 2 + int(2 * abs(math.sin(t * 1.5 + sx)))
            d.ellipse([sx - cam_x*0.2 % W, sy, sx - cam_x*0.2 % W + tw, sy + tw], fill=(255, 255, 255, 210))
        # bulan sabit (layer terpisah)
        layer = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([10, 10, 170, 170], fill=(253, 224, 71, 255))
        ld.ellipse([70, 0, 210, 140], fill=(0, 0, 0, 0))
        img.paste(layer, (int(W*0.68), int(H*0.08)), layer)
        d = ImageDraw.Draw(img, "RGBA")
    else:
        sx, sy = W*0.78 - cam_x*0.2, H*0.10
        for k in range(8):
            a = k * math.pi / 4 + t * 0.05
            d.polygon([(sx + math.cos(a)*105, sy + math.sin(a)*105),
                       (sx + math.cos(a+0.3)*62, sy + math.sin(a+0.3)*62),
                       (sx + math.cos(a-0.3)*62, sy + math.sin(a-0.3)*62)], fill=(253, 224, 71, 255))
        d.ellipse([sx-58, sy-58, sx+58, sy+58], fill=(253, 224, 71, 255), outline=(251, 146, 60, 255), width=5)
        for i, (cx, cy, r) in enumerate([(0.18, 0.12, 46), (0.42, 0.18, 36), (0.60, 0.09, 40)]):
            x = (cx * W - cam_x*0.3 + t*6) % (W + 220) - 110
            d.ellipse([x-r*1.5, cy*H-r*0.55, x, cy*H+r*0.55], fill=(255, 255, 255, 235))
            d.ellipse([x-r*0.4, cy*H-r*0.75, x+r*0.9, cy*H+r*0.6], fill=(255, 255, 255, 235))
            d.ellipse([x+r*0.5, cy*H-r*0.5, x+r*1.7, cy*H+r*0.55], fill=(255, 255, 255, 235))

    if kind == "hutan":
        d.rectangle([0, ground_y, W, H], fill=(14, 48, 34) if malam else (34, 110, 62))
        for i, fx in enumerate([0.06, 0.24, 0.46, 0.68, 0.88]):
            _tree(d, fx*W - cam_x*0.6, ground_y + 14, W*0.34, dark=malam)
        for i, fx in enumerate([0.16, 0.36, 0.58, 0.80]):
            _tree(d, fx*W - cam_x*0.9, ground_y + 22, W*0.26, dark=malam)
        # kabut tipis melayang di antara pepohonan
        for my, mw, ma in [(0.60, 1.15, 30), (0.70, 1.25, 42)]:
            d.ellipse([-W*0.07 - cam_x*0.4, H*my, W*mw - cam_x*0.4, H*my + H*0.07], fill=(255, 255, 255, ma))
        if malam:  # kunang-kunang berkelip
            for fx, fy, ph in _FLIES:
                x = (fx - cam_x*0.5 + math.sin(t*0.9 + ph)*26) % W
                y = fy + math.cos(t*1.3 + ph)*16
                glow = 0.45 + 0.55 * abs(math.sin(t*2 + ph))
                r = 3 + glow*4
                d.ellipse([x-r*2.6, y-r*2.6, x+r*2.6, y+r*2.6], fill=(250, 204, 21, int(60*glow)))
                d.ellipse([x-r, y-r, x+r, y+r], fill=(254, 240, 138, int(230*glow)))
    else:  # desa
        d.ellipse([-W*0.25 - cam_x*0.3, ground_y - H*0.16, W*0.55 - cam_x*0.3, ground_y + H*0.05],
                  fill=(52, 120, 66) if malam else (86, 190, 96))
        d.rectangle([0, ground_y, W, H], fill=(24, 68, 40) if malam else (74, 190, 96))
        # jalan tanah
        for row in range(6):
            t0 = row / 6
            y0 = ground_y + (H - ground_y) * t0
            w0 = W * (0.16 + 0.30 * t0)
            cx = W*0.52 - cam_x
            d.polygon([(cx-w0/2, y0), (cx+w0/2, y0),
                       (cx+w0*0.72, y0 + (H-ground_y)/6 + 2), (cx-w0*0.72, y0 + (H-ground_y)/6 + 2)],
                      fill=(196, 154, 96) if not malam else (110, 86, 58))
        _house(d, W*0.05 - cam_x*0.7, ground_y + 6, W*0.30, (250, 240, 214) if not malam else (120, 104, 84), (185, 60, 50))
        _house(d, W*0.66 - cam_x*0.7, ground_y + 6, W*0.26, (255, 226, 190) if not malam else (128, 110, 88), (59, 130, 246))
        _tree(d, W*0.38 - cam_x*0.6, ground_y + 8, W*0.24, dark=malam)
        _frng = random.Random(7)
        for _ in range(36):
            fx = _frng.uniform(20, W - 20)
            fy = _frng.uniform(ground_y + 26, H - 26)
            if abs(fx - (W*0.52 - cam_x)) < W*0.16 and fy > ground_y + 70:
                continue
            col = [(249, 115, 22), (236, 72, 153), (250, 204, 21)][_frng.randrange(3)]
            d.line([(fx, fy + 11), (fx, fy)], fill=(22, 101, 52), width=3)
            for _a in range(5):
                ang = _a * 1.2566
                d.ellipse([fx+math.cos(ang)*7-5, fy+math.sin(ang)*7-5,
                           fx+math.cos(ang)*7+5, fy+math.sin(ang)*7+5], fill=col + (255,))
            d.ellipse([fx-3, fy-3, fx+3, fy+3], fill=(255, 255, 255, 255))
    return img


def draw_character(d, cx, ground_y, s, char: dict, expr: str, aksi: str, speaking: bool, t: float):
    """Gambar satu karakter chibi orisinal. s = skala (tinggi total kira-kira)."""
    skin = _color(char.get("kulit"), (255, 213, 170))
    dark = (51, 41, 36)
    baju = _color(char.get("baju") or char.get("warna"), (220, 38, 38))
    celana = (30, 58, 138)
    walk = aksi == "jalan"
    phase = t * 7.0
    bob = abs(math.sin(phase)) * s * 0.035 if walk else math.sin(t * 2.2) * s * 0.012
    gy = ground_y - bob
    hip_y = gy - s * 0.30
    shoulder_y = gy - s * 0.62
    head_r = s * 0.27  # kepala besar = makin chibi/imut
    head_cy = shoulder_y - head_r * 0.82

    swing = math.sin(phase) * s * 0.10 if walk else 0.0
    leg_w = max(7, int(s * 0.068))  # kaki lebih tembam
    # bayangan kontak di tanah (menempel, tidak ikut bob)
    d.ellipse([cx - s*0.20, ground_y - s*0.030, cx + s*0.20, ground_y + s*0.030], fill=(0, 0, 0, 70))
    # kaki dua ruas (paha + betis + lutut menekuk saat melangkah)
    for side, ph in ((-1, swing), (1, -swing)):
        fx = cx + side * s * 0.08 + ph
        kx = cx + side * s * 0.08 + ph * 0.55
        ky = hip_y + (gy - hip_y) * 0.52 - (abs(ph) * 0.35 if walk else 0)
        d.line([(cx + side*s*0.08, hip_y), (kx, ky)], fill=celana, width=leg_w)
        d.line([(kx, ky), (fx, gy - s*0.04)], fill=celana, width=leg_w)
        d.ellipse([fx - s*0.06, gy - s*0.085, fx + s*0.085, gy - s*0.015], fill=(255, 255, 255),
                  outline=(71, 85, 105), width=max(2, int(s*0.008)))
    # badan: kemeja biasa atau dress/kebaya (Nenek)
    dress = bool(char.get("dress"))
    if dress:
        d.polygon([(cx-s*0.155, shoulder_y+s*0.04), (cx+s*0.155, shoulder_y+s*0.04),
                   (cx+s*0.22, gy-s*0.15), (cx-s*0.22, gy-s*0.15)], fill=baju + (255,))
        d.polygon([(cx-s*0.06, shoulder_y+s*0.04), (cx, shoulder_y+s*0.13), (cx+s*0.06, shoulder_y+s*0.04)],
                  fill=(255, 255, 255, 255))
        d.ellipse([cx-5, shoulder_y+s*0.10, cx+5, shoulder_y+s*0.10+11], fill=(250, 204, 21, 255))
    else:
        _round_rect(d, [cx - s*0.155, shoulder_y, cx + s*0.155, hip_y + s*0.05], radius=int(s*0.08), fill=baju + (255,))
        d.rectangle([cx - s*0.155, hip_y - s*0.02, cx + s*0.155, hip_y + s*0.05], fill=celana)
    if char.get("motif") == "batik":
        light = tuple(int(c + (255-c)*0.45) for c in baju)
        darkc = tuple(int(c*0.55) for c in baju)
        top_p = shoulder_y + s*0.08
        bot_p = (gy - s*0.17) if dress else hip_y
        step = max(10, int(s*0.09))
        row, yy = 0, int(top_p)
        while yy < bot_p:
            frac = (yy - top_p) / max(bot_p - top_p, 1)
            half = s*0.20*(0.82+0.36*frac) if dress else s*0.145
            xx = int(cx - half) + (step//2 if row % 2 else 0)
            while xx < cx + half:
                col = light if (((xx//step) + (yy//step)) % 2 == 0) else darkc
                d.ellipse([xx, yy, xx+step//3, yy+step//3], outline=col + (210,), width=max(2, int(s*0.012)))
                xx += step
            yy += step
            row += 1
    # lengan + tangan (lingkaran kulit di ujung lengan)
    arm_w = max(6, int(s * 0.062))  # lengan tembam
    if aksi == "bicara":
        wave = math.sin(t * 8) * s * 0.05
        hand_l = (cx - s*0.25, shoulder_y + s*0.24)
        hand_r = (cx + s*0.27, shoulder_y - s*0.06 + wave)
        d.line([(cx - s*0.145, shoulder_y + s*0.05), hand_l], fill=baju, width=arm_w)
        d.line([(cx + s*0.145, shoulder_y + s*0.05), hand_r], fill=baju, width=arm_w)
    else:
        sw = swing * 0.7
        hand_l = (cx - s*0.22 - sw, hip_y - s*0.02)
        hand_r = (cx + s*0.22 + sw, hip_y - s*0.02)
        d.line([(cx - s*0.145, shoulder_y + s*0.05), hand_l], fill=baju, width=arm_w)
        d.line([(cx + s*0.145, shoulder_y + s*0.05), hand_r], fill=baju, width=arm_w)
    for hx, hy in (hand_l, hand_r):
        hr = s * 0.062  # tangan/bantal mungil lebih besar
        d.ellipse([hx-hr, hy-hr, hx+hr, hy+hr], fill=skin + (255,), outline=dark, width=max(2, int(s*0.01)))
    # kepala + rambut gaya anime / penutup kepala khas Indonesia
    if expr in ("kaget", "sedih"):
        head_r = head_r * (1 + 0.09 * math.exp(-6 * t) * math.sin(18 * t))  # reaksi memantul di awal adegan
    rambut = str(char.get("rambut") or PRESETS.get(str(char.get("nama", "")).lower(), {}).get("rambut", "pendek"))
    hair_col = (120, 120, 128) if rambut == "sanggul" else (38, 30, 28)
    hijab_col = _color(char.get("hijab_warna"), (218, 130, 170))
    # leher (di bawah kepala, di belakang drape hijab)
    neck_col = tuple(int(c*0.88) for c in skin)
    d.rectangle([cx-head_r*0.28, head_cy+head_r*0.70, cx+head_r*0.28, shoulder_y+s*0.08], fill=neck_col + (255,))
    if rambut == "hijab":
        # drape belakang hijab (sebelum kepala)
        d.ellipse([cx-head_r*1.22, head_cy-head_r*0.95, cx+head_r*1.22, head_cy+head_r*1.55], fill=hijab_col + (255,))
        d.polygon([(cx-head_r*1.22, head_cy+head_r*0.35), (cx-head_r*0.95, head_cy+head_r*1.55),
                   (cx+head_r*0.95, head_cy+head_r*1.55), (cx+head_r*1.22, head_cy+head_r*0.35)], fill=hijab_col + (255,))
    # wajah oval anime (sedikit lebih tinggi dari lebar)
    d.ellipse([cx-head_r*0.92, head_cy-head_r*1.04, cx+head_r*0.92, head_cy+head_r*1.04],
              fill=skin + (255,), outline=dark, width=max(2, int(s*0.012)))
    for sx in (-1, 1):  # telinga
        d.ellipse([cx+sx*head_r*0.94-head_r*0.13, head_cy-head_r*0.04, cx+sx*head_r*0.94+head_r*0.13, head_cy+head_r*0.26],
                  fill=skin + (255,), outline=dark, width=max(2, int(s*0.008)))

    def _fringe(spiky=False):
        pts = []
        for k in range(9):
            a = math.pi - k * math.pi / 8
            rr = head_r * (1.10 if (spiky and k % 2 == 0) else 0.97)
            pts.append((cx + math.cos(a)*rr, head_cy - math.sin(a)*rr*0.98))
        for k in range(8, -1, -1):
            fx = cx - head_r + k * (2 * head_r / 8)
            fy = head_cy - head_r * (0.28 if k % 2 == 0 else 0.52)
            pts.append((fx, fy))
        d.polygon(pts, fill=hair_col + (255,))

    if rambut == "peci":
        d.pieslice([cx-head_r*0.94, head_cy-head_r*1.30, cx+head_r*0.94, head_cy+head_r*0.28], 180, 360, fill=(24, 24, 27, 255))
        d.rectangle([cx-head_r*0.94, head_cy-head_r*0.40, cx+head_r*0.94, head_cy-head_r*0.16], fill=(24, 24, 27, 255))
    elif rambut == "hijab":
        d.pieslice([cx-head_r*1.10, head_cy-head_r*1.20, cx+head_r*1.10, head_cy+head_r*0.70], 180, 360, fill=hijab_col + (255,))
    elif rambut == "poni":
        _fringe(spiky=False)
        swing = math.sin(t * 7 - 0.9) * s * 0.03 if walk else math.sin(t * 2) * s * 0.015
        d.ellipse([cx+head_r*0.78+swing, head_cy-head_r*0.55, cx+head_r*1.30+swing, head_cy+head_r*0.45], fill=hair_col + (255,))
        _bx, _by = cx+head_r*0.94+swing, head_cy-head_r*0.45
        for _sgn in (-1, 1):
            d.ellipse([_bx+_sgn*head_r*0.30-head_r*0.26, _by-head_r*0.13,
                       _bx+_sgn*head_r*0.30+head_r*0.26, _by+head_r*0.13],
                      fill=(220, 38, 38, 255), outline=(146, 18, 18, 255), width=max(2, int(s*0.010)))
        d.ellipse([_bx-head_r*0.09, _by-head_r*0.09, _bx+head_r*0.09, _by+head_r*0.09], fill=(250, 204, 21, 255))
    elif rambut == "sanggul":
        d.pieslice([cx-head_r, head_cy-head_r, cx+head_r, head_cy+head_r*1.05], 180, 360, fill=hair_col + (255,))
        d.ellipse([cx-head_r*0.38, head_cy-head_r*1.5, cx+head_r*0.38, head_cy-head_r*0.75], fill=hair_col + (255,))
    else:  # pendek spiky anime + ahoge (sehelai rambut nakal)
        _fringe(spiky=True)
        d.arc([cx-head_r*0.22, head_cy-head_r*1.42, cx+head_r*0.34, head_cy-head_r*0.80], 200, 340,
              fill=hair_col + (255,), width=max(3, int(s*0.018)))
    # kilau rambut / lipatan hijab (cel-shading ringan)
    if rambut == "peci":
        d.arc([cx-head_r*0.62, head_cy-head_r*1.10, cx+head_r*0.30, head_cy-head_r*0.32], 200, 320,
              fill=(255, 255, 255, 110), width=max(3, int(s*0.016)))
    elif rambut == "hijab":
        dark_h = tuple(int(c*0.82) for c in hijab_col)
        d.arc([cx-head_r*0.88, head_cy-head_r*1.00, cx+head_r*0.88, head_cy+head_r*0.60], 180, 360,
              fill=dark_h + (255,), width=max(3, int(s*0.014)))
    elif rambut == "sanggul":
        d.arc([cx-head_r*0.60, head_cy-head_r*1.06, cx+head_r*0.40, head_cy-head_r*0.18], 190, 320,
              fill=(190, 190, 198, 255), width=max(3, int(s*0.016)))
    else:
        light_h = tuple(int(c + (255-c)*0.45) for c in hair_col)
        d.arc([cx-head_r*0.72, head_cy-head_r*1.06, cx+head_r*0.45, head_cy-head_r*0.15], 190, 320,
              fill=light_h + (255,), width=max(3, int(s*0.018)))

    # wajah gaya anime: mata besar berkilau + kedip periodik (seed per karakter)
    eye_y = head_cy + head_r * 0.10
    _seed = sum(ord(c) for c in str(char.get("nama", ""))) or 7
    blink = expr != "kaget" and ((t + (_seed % 7) * 0.31) % ((38 + (_seed * 17) % 31) / 30.0)) < 0.12
    iris_col = _color(char.get("mata"), (101, 67, 33))

    def _anime_eye(ex):
        exx = cx + ex * head_r
        if blink:
            d.line([(exx-head_r*0.17, eye_y), (exx+head_r*0.17, eye_y)], fill=dark + (255,), width=max(3, int(s*0.016)))
            return
        ew, eh = head_r*0.20, head_r*0.40
        d.ellipse([exx-ew, eye_y-eh, exx+ew, eye_y+eh*0.78], fill=(255, 255, 255, 255),
                  outline=dark + (255,), width=max(2, int(s*0.010)))
        d.ellipse([exx-ew*0.62, eye_y-eh*0.28, exx+ew*0.62, eye_y+eh*0.78], fill=iris_col + (255,))
        d.ellipse([exx-ew*0.30, eye_y+eh*0.06, exx+ew*0.30, eye_y+eh*0.56], fill=(15, 15, 15, 255))
        d.ellipse([exx-ew*0.52, eye_y-eh*0.52, exx-ew*0.04, eye_y-eh*0.04], fill=(255, 255, 255, 255))
        d.ellipse([exx+ew*0.14, eye_y+eh*0.30, exx+ew*0.38, eye_y+eh*0.52], fill=(255, 255, 255, 200))
        d.arc([exx-ew, eye_y-eh, exx+ew, eye_y+eh*0.78], 180, 360, fill=dark + (255,), width=max(4, int(s*0.020)))

    if expr == "senang":
        if blink:
            _anime_eye(-0.42)
            _anime_eye(0.42)
        else:
            for ex in (-0.42, 0.42):
                d.arc([cx+ex*head_r-head_r*0.22, eye_y-head_r*0.10, cx+ex*head_r+head_r*0.22, eye_y+head_r*0.14],
                      180, 360, fill=dark + (255,), width=max(4, int(s*0.018)))
        d.arc([cx-head_r*0.32, head_cy+head_r*0.10, cx+head_r*0.32, head_cy+head_r*0.50], 20, 160,
              fill=dark + (255,), width=max(3, int(s*0.014)))
        for bx in (-0.62, 0.62):
            d.ellipse([cx+bx*head_r-head_r*0.24, head_cy+head_r*0.26, cx+bx*head_r+head_r*0.24, head_cy+head_r*0.52],
                      fill=(251, 150, 150, 170))
    elif expr == "sedih":
        _anime_eye(-0.42)
        _anime_eye(0.42)
        for ex, sgn in ((-0.42, -1), (0.42, 1)):
            d.line([(cx+ex*head_r-head_r*0.26, eye_y-head_r*0.38), (cx+ex*head_r-head_r*0.02*sgn, eye_y-head_r*0.24)],
                   fill=dark + (255,), width=max(3, int(s*0.014)))
        d.arc([cx-head_r*0.34, head_cy+head_r*0.30, cx+head_r*0.34, head_cy+head_r*0.72], 200, 340,
              fill=dark + (255,), width=max(3, int(s*0.014)))
    elif expr == "kaget":
        _anime_eye(-0.42)
        _anime_eye(0.42)
        for ex in (-0.42, 0.42):
            d.line([(cx+ex*head_r-head_r*0.20, eye_y-head_r*0.44), (cx+ex*head_r+head_r*0.20, eye_y-head_r*0.44)],
                   fill=dark + (255,), width=max(3, int(s*0.014)))
        d.ellipse([cx-head_r*0.18, head_cy+head_r*0.30, cx+head_r*0.18, head_cy+head_r*0.58], fill=dark + (255,))
    else:  # normal
        _anime_eye(-0.42)
        _anime_eye(0.42)
        for ex in (-0.42, 0.42):
            d.arc([cx+ex*head_r-head_r*0.20, eye_y-head_r*0.54, cx+ex*head_r+head_r*0.20, eye_y-head_r*0.20],
                  200, 340, fill=dark + (255,), width=max(3, int(s*0.012)))
    if char.get("kacamata") or str(char.get("nama", "")).lower() == "nenek":
        for ex in (-0.42, 0.42):
            gr = head_r * 0.30
            d.ellipse([cx+ex*head_r-gr, eye_y-gr, cx+ex*head_r+gr, eye_y+gr],
                      outline=(51, 41, 36, 255), width=max(3, int(s*0.014)))
        d.line([(cx-head_r*0.12, eye_y-head_r*0.05), (cx+head_r*0.12, eye_y-head_r*0.05)],
               fill=dark + (255,), width=max(3, int(s*0.014)))
    if expr == "senang":
        for dx, dy, ph in [(-1.3, -0.95, 0.0), (1.3, -0.6, 2.1), (1.15, 0.8, 4.0)]:
            sx = cx + dx*head_r + math.sin(t*3 + ph) * 6
            sy = head_cy + dy*head_r + math.cos(t*2.6 + ph) * 5
            sr = head_r * (0.10 + 0.045 * math.sin(t*5 + ph))
            pts = []
            for k in range(8):
                ang = k * math.pi / 4
                rr = sr if k % 2 == 0 else sr * 0.38
                pts.append((sx + math.cos(ang) * rr, sy + math.sin(ang) * rr))
            d.polygon(pts, fill=(250, 204, 21, 225))
    d.line([(cx, eye_y+head_r*0.16), (cx+head_r*0.06, eye_y+head_r*0.27)], fill=dark + (255,), width=max(2, int(s*0.010)))
    if speaking:
        mouth_top = head_cy + head_r * 0.30
        open_h = head_r * (0.16 + 0.20 * abs(math.sin(t * 11)))
        d.ellipse([cx-head_r*0.14, mouth_top, cx+head_r*0.14, mouth_top + open_h], fill=(140, 40, 40, 255))
        d.ellipse([cx-head_r*0.08, mouth_top + open_h*0.55, cx+head_r*0.08, mouth_top + open_h], fill=(244, 114, 182, 255))
    elif expr == "normal":
        d.arc([cx-head_r*0.24, head_cy+head_r*0.16, cx+head_r*0.24, head_cy+head_r*0.46], 30, 150,
              fill=dark + (255,), width=max(3, int(s*0.012)))
    return {"head_cy": head_cy, "shoulder_y": shoulder_y, "hip_y": hip_y, "gy": gy}


def _draw_prop(d, prop: str, cx_ground, char_pos, t: float):
    if prop == "lampu" and char_pos:
        hx = cx_ground + 26
        hy = char_pos["shoulder_y"] + 40 + math.sin(t * 2.2) * 4
        pulse = 0.85 + 0.15 * math.sin(t * 5)
        r = int(95 * pulse)
        d.ellipse([hx-r, hy-r, hx+r, hy+r], fill=(253, 224, 71, 46))
        r2 = int(48 * pulse)
        d.ellipse([hx-r2, hy-r2, hx+r2, hy+r2], fill=(253, 224, 71, 90))
        d.rectangle([hx-16, hy-4, hx+16, hy+30], fill=(253, 224, 71, 255), outline=(146, 64, 14, 255), width=3)
        d.rectangle([hx-7, hy-14, hx+7, hy-4], fill=(71, 85, 105, 255))
    elif prop == "buku" and char_pos:
        bx = cx_ground - 42
        by = char_pos["shoulder_y"] + 26
        d.polygon([(bx+42, by), (bx, by+10), (bx, by+52), (bx+42, by+42)], fill=(255, 255, 255, 255), outline=(100, 116, 139, 255))
        d.polygon([(bx+42, by), (bx+84, by+10), (bx+84, by+52), (bx+42, by+42)], fill=(241, 245, 249, 255), outline=(100, 116, 139, 255))


async def _synth(text: str, speaker: str, out: Path):
    import edge_tts

    voice, pitch, rate = VOICES.get(str(speaker).lower(), VOICES["narator"])
    await edge_tts.Communicate(text, voice, pitch=pitch, rate=rate).save(str(out))


def synthesize_line(text: str, speaker: str, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(4):
        try:
            asyncio.run(_synth(text, speaker, out_path))
            if out_path.exists() and out_path.stat().st_size >= 1024:
                return out_path
        except Exception as exc:
            last = exc
            import time as _t
            _t.sleep(3 * (attempt + 1))
    raise RuntimeError(f"TTS kartun gagal: {last}")


def _audio_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


DEMO_STORY = {
    "title": "Bimo dan Lampu Kecil",
    "thumbnail": "BIMO DAN LAMPU KECIL",
    "scenes": [
        {"narasi": "Di sebuah desa kecil, tinggal Bimo yang suka menolong.",
         "speaker": "narator", "bg": "desa", "waktu": "siang",
         "chars": [{"nama": "Bimo", "x": 0.42, "expr": "senang", "aksi": "diam"}], "kamera": "statis"},
        {"narasi": "Malam ini aku mau membantu Ibu membawa lampu ke rumah Nenek!",
         "speaker": "Bimo", "bg": "desa", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.50, "expr": "senang", "aksi": "bicara"}], "prop": "lampu", "kamera": "statis"},
        {"narasi": "Tetapi jalan menuju rumah Nenek melewati hutan yang gelap.",
         "speaker": "narator", "bg": "hutan", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.45, "expr": "kaget", "aksi": "jalan"}],
         "prop": "lampu", "kamera": "pan"},
        {"narasi": "Jangan takut, Bimo. Lampu kecil ini akan menemaniku.",
         "speaker": "Bimo", "bg": "hutan", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.50, "expr": "senang", "aksi": "bicara"}],
         "prop": "lampu", "kamera": "statis"},
        {"narasi": "Dan sejak malam itu, Bimo tidak pernah takut gelap lagi.",
         "speaker": "narator", "bg": "desa", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.42, "expr": "senang", "aksi": "diam"},
                   {"nama": "Nenek", "x": 0.68, "expr": "senang", "aksi": "diam"}],
         "prop": "lampu", "kamera": "statis"},
    ],
}


DEMO_STORY_60 = {
    "title": "Bimo dan Lampu Kecil",
    "thumbnail": "BIMO DAN LAMPU KECIL",
    "scenes": [
        {"narasi": "Di sebuah desa kecil yang hijau, tinggal Bimo yang suka menolong sesama.",
         "speaker": "narator", "bg": "desa", "waktu": "siang",
         "chars": [{"nama": "Bimo", "x": 0.50, "expr": "senang", "aksi": "diam"}], "kamera": "statis"},
        {"narasi": "Bimo, tolong antarkan lampu ini ke rumah Nenek ya!",
         "speaker": "Ibu", "bg": "desa", "waktu": "siang",
         "chars": [{"nama": "Ibu", "rambut": "hijab", "baju": [20, 184, 166], "x": 0.42, "expr": "senang", "aksi": "bicara"},
                   {"nama": "Bimo", "x": 0.66, "expr": "normal", "aksi": "diam"}],
         "prop": "lampu", "kamera": "statis"},
        {"narasi": "Siap, Bu! Aku berangkat sekarang membawa lampu untuk Nenek.",
         "speaker": "Bimo", "bg": "desa", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.50, "expr": "senang", "aksi": "bicara"}], "prop": "lampu", "kamera": "statis"},
        {"narasi": "Jalan menuju rumah Nenek melewati hutan yang gelap dan sepi.",
         "speaker": "narator", "bg": "hutan", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.45, "expr": "kaget", "aksi": "jalan"}], "prop": "lampu", "kamera": "pan"},
        {"narasi": "Hutan ini gelap sekali... aku harus tetap berani melangkah.",
         "speaker": "Bimo", "bg": "hutan", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.50, "expr": "sedih", "aksi": "jalan"}], "prop": "lampu", "kamera": "pan"},
        {"narasi": "Di tengah jalan, kunang-kunang beterbangan menerangi langkah Bimo.",
         "speaker": "narator", "bg": "hutan", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.48, "expr": "normal", "aksi": "jalan"}], "prop": "lampu", "kamera": "pan"},
        {"narasi": "Terima kasih kunang-kunang, kalian membuatku tidak takut lagi!",
         "speaker": "Bimo", "bg": "hutan", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.50, "expr": "senang", "aksi": "bicara"}], "prop": "lampu", "kamera": "statis"},
        {"narasi": "Tidak lama kemudian, rumah Nenek pun terlihat dari kejauhan.",
         "speaker": "narator", "bg": "desa", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.45, "expr": "senang", "aksi": "jalan"}], "prop": "lampu", "kamera": "pan"},
        {"narasi": "Bimo datang! Kamu anak yang sangat pemberani dan baik hati.",
         "speaker": "Nenek", "bg": "desa", "waktu": "malam",
         "chars": [{"nama": "Nenek", "x": 0.38, "expr": "senang", "aksi": "bicara"},
                   {"nama": "Bimo", "x": 0.66, "expr": "senang", "aksi": "diam"}], "kamera": "statis"},
        {"narasi": "Aku tidak takut gelap lagi, Nek, karena ada cahaya yang menemaniku.",
         "speaker": "Bimo", "bg": "desa", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.50, "expr": "senang", "aksi": "bicara"},
                   {"nama": "Nenek", "x": 0.72, "expr": "senang", "aksi": "diam"}], "prop": "lampu", "kamera": "statis"},
        {"narasi": "Malam itu, Nenek membacakan cerita untuk Bimo sambil tersenyum hangat.",
         "speaker": "narator", "bg": "kamar", "waktu": "malam",
         "chars": [{"nama": "Nenek", "x": 0.42, "expr": "senang", "aksi": "bicara"},
                   {"nama": "Bimo", "x": 0.68, "expr": "senang", "aksi": "diam"}], "prop": "buku", "kamera": "statis"},
        {"narasi": "Dan sejak malam itu, Bimo tumbuh menjadi anak yang berani dan baik hati. Tamat.",
         "speaker": "narator", "bg": "desa", "waktu": "malam",
         "chars": [{"nama": "Bimo", "x": 0.42, "expr": "senang", "aksi": "diam"},
                   {"nama": "Nenek", "x": 0.68, "expr": "senang", "aksi": "diam"}], "prop": "lampu", "kamera": "statis"},
    ],
}


def _ease_out_back(tt: float, s_: float = 1.7) -> float:
    """Easing pop-in dengan overshoot kecil (dari motion.js referensi)."""
    tt = min(max(tt, 0.0), 1.0)
    return 1 + (s_ + 1) * (tt - 1) ** 3 + s_ * (tt - 1) ** 2


def render_story(story: dict, out_dir: Path, log=print) -> Path:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg belum terpasang.")
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "_work"
    work.mkdir(parents=True, exist_ok=True)
    scenes = story.get("scenes") or []
    if not scenes:
        raise RuntimeError("Cerita kosong: tidak ada scenes.")

    clips, timings, texts = [], [], []
    cursor = 0.0
    prev_waktu = None
    for i, sc in enumerate(scenes):
        text = (sc.get("narasi") or sc.get("text") or "").strip()
        if not text:
            continue
        speaker = sc.get("speaker") or "narator"
        audio = synthesize_line(text, speaker, work / f"scene_{i:03d}.mp3")
        dur = _audio_duration(audio)
        timings.append((cursor, cursor + dur))
        texts.append(text)
        cursor += dur

        sdir = work / f"frames_{i:03d}"
        sdir.mkdir(parents=True, exist_ok=True)
        n_frames = max(int(dur * FPS), 12)
        chars = sc.get("chars") or []
        for f in range(n_frames):
            t = f / FPS
            cam = 0.0
            if sc.get("kamera") == "pan" and n_frames > 1:
                p = f / (n_frames - 1)
                cam = W * 0.16 * (p * p * (3 - 2 * p))  # smoothstep: halus di awal & akhir
            img = draw_background(sc.get("bg", "desa"), sc.get("waktu", "siang"), cam, t)
            d = ImageDraw.Draw(img, "RGBA")
            positions = {}
            for ch in chars:
                preset = PRESETS.get(str(ch.get("nama", "")).lower(), {})
                merged = {**preset, **ch}
                cx = float(ch.get("x", 0.5)) * W - cam * 0.4
                s = max(W * 0.52 * _ease_out_back(min(t / 0.4, 1.0)), 40)  # pop-in adegan
                pos = draw_character(d, cx, H * 0.86, s, merged,
                                     str(ch.get("expr", "normal")), str(ch.get("aksi", "diam")),
                                     speaking=(str(speaker).lower() == str(ch.get("nama", "")).lower()),
                                     t=t)
                positions[str(ch.get("nama", "")).lower()] = (cx, pos)
            if chars and sc.get("prop"):
                nm = str(chars[0].get("nama", "")).lower()
                if nm in positions:
                    cx0, pos0 = positions[nm]
                    _draw_prop(d, str(sc["prop"]), cx0, pos0, t)
            img.save(sdir / f"f_{f:04d}.jpg", quality=92)
        clip = work / f"clip_{i:03d}.mp4"
        cur_waktu = str(sc.get("waktu", "siang"))
        flash = prev_waktu is not None and cur_waktu != prev_waktu  # lompatan waktu: flash putih
        prev_waktu = cur_waktu
        fade_in = "fade=t=in:st=0:d=0.22:color=white" if flash else "fade=t=in:st=0:d=0.15"
        vf = (f"scale=1296:2304:flags=lanczos,"
              f"zoompan=z='min(zoom+0.00045,1.07)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,"
              f"{fade_in},fade=t=out:st={max(dur-0.25, 0):.2f}:d=0.25,format=yuv420p")
        _run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", str(sdir / "f_%04d.jpg"),
              "-i", str(audio),
              "-vf", vf,
              "-map", "0:v", "-map", "1:a", "-t", f"{dur:.3f}",
              "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-c:a", "aac", "-b:a", "160k",
              "-ar", "44100", "-ac", "2", str(clip)],
             f"adegan kartun {i + 1}/{len(scenes)}")
        clips.append(clip)
        log(f"[kartun] adegan {i + 1} selesai ({dur:.1f}s, {n_frames} frame)")

    concat_list = work / "concat.txt"
    concat_list.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
    joined = work / "joined.mp4"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
          "-c", "copy", str(joined)], "menggabung adegan kartun")

    ass = _make_ass(texts, timings, "shorts", work / "subs.ass")
    safe_title = "".join(c if c.isalnum() or c in " -_" else "" for c in story.get("title", "film kartun"))[:60].strip() or "film kartun"
    final = out_dir / f"{safe_title}.mp4"
    subbed = work / "subbed.mp4"
    ass_esc = str(ass).replace("\\", "/").replace(":", "\\:")
    _run(["ffmpeg", "-y", "-i", str(joined), "-vf", f"subtitles='{ass_esc}'",
          "-c:v", "libx264", "-preset", "medium", "-c:a", "copy",
          "-movflags", "+faststart", str(subbed)], "subtitle kartun")

    # Musik latar (bila ada) ter-duck di bawah voiceover + SFX pop/sparkle sintetis
    from .video_maker import _find_music

    pop_wav = work / "pop.wav"
    sparkle_wav = work / "sparkle.wav"
    _run(["ffmpeg", "-y", "-f", "lavfi", "-i",
          "aevalsrc=0.7*sin(2*PI*(650-900*t)*t)*exp(-14*t):d=0.18:s=44100",
          "-c:a", "pcm_s16le", str(pop_wav)], "sfx pop")
    _run(["ffmpeg", "-y", "-f", "lavfi", "-i",
          "aevalsrc=0.32*sin(2*PI*1568*t)*exp(-6*t)+0.18*sin(2*PI*2093*t)*exp(-8*t):d=0.4:s=44100",
          "-c:a", "pcm_s16le", str(sparkle_wav)], "sfx sparkle")
    inputs = ["-i", str(subbed)]
    filters: list[str] = []
    labels: list[str] = []
    music = _find_music()
    idx = 1
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        filters.append("[0:a]asplit=2[voice][side]")
        filters.append(f"[{idx}:a]volume=0.55[mg];[mg][side]sidechaincompress=threshold=0.03:ratio=8:attack=200:release=1000:makeup=1[mus]")
        labels += ["[voice]", "[mus]"]
        idx += 1
    else:
        labels.append("[0:a]")
    for st, _en in timings[1:]:
        inputs += ["-i", str(pop_wav)]
        filters.append(f"[{idx}:a]adelay={int(st * 1000)}:all=1,volume=0.5[sf{idx}]")
        labels.append(f"[sf{idx}]")
        idx += 1
    prev_prop = None
    for si, sc in enumerate(scenes):
        cur_prop = sc.get("prop")
        if cur_prop == "lampu" and prev_prop != "lampu" and si < len(timings):
            inputs += ["-i", str(sparkle_wav)]
            filters.append(f"[{idx}:a]adelay={int((timings[si][0] + 0.8) * 1000)}:all=1,volume=0.4[sf{idx}]")
            labels.append(f"[sf{idx}]")
            idx += 1
        prev_prop = cur_prop
    fc = ";".join(filters) + (";" if filters else "") + "".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[aout]"
    _run(["ffmpeg", "-y", *inputs, "-filter_complex", fc,
          "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
          str(final)], "mix musik+SFX")
    make_thumbnail(story.get("thumbnail") or story.get("title", "film kartun"),
                   story.get("title", "kartun"), out_dir / "thumbnail.jpg")
    return final
