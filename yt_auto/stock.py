"""Aset foto bebas lisensi dari Openverse (CC0 diutamakan, lalu CC-BY).

Setiap foto yang dipakai disimpan di assets/stock/ beserta metadata
lisensi/pencipta (file .json pendamping) agar atribusi tercatat benar.
Hasil dicache: render berikutnya tidak mengunduh ulang.
"""
import hashlib
import json
import time
from pathlib import Path

from .config import ROOT

CACHE = ROOT / "assets" / "stock"
API = "https://api.openverse.org/v1/images/"

# Tema (dari visuals._detect_theme) -> kueri pencarian Bahasa Inggris.
# Tema tanpa kueri berarti tidak ada padanan stok yang wajar -> pakai ikon gambar sendiri.
THEME_QUERIES = {
    "brain": ["human brain science", "brain neurons electricity"],
    "bolt": ["electricity light bulb sparks", "lightning bolt sky"],
    "heart": ["human heart anatomy", "red heart love"],
    "eye": ["human eye close up", "eye iris macro"],
    "moon": ["sleeping night moon", "person sleeping peacefully"],
    "sun": ["sunrise sunlight", "bright sun sky"],
    "book": ["person reading book", "open book study"],
    "money": ["saving money jar", "coins money plant growth"],
    "tree": ["forest trees nature", "green tree leaves"],
    "drop": ["water raindrops nature", "rain water splash"],
    "star": ["night sky stars milky way", "starry sky"],
    "phone": ["smartphone hand", "person using smartphone"],
    "music": ["musician playing guitar", "concert music crowd"],
    "apple": ["fresh red apple fruit", "healthy food vegetables"],
    "clock": ["wall clock time", "hourglass time passing"],
    "run": ["athlete running race", "runner sunrise sport"],
    "wind": ["wind blowing leaves", "fresh air nature breeze"],
    "palette": ["colorful paint colors", "rainbow colors abstract"],
}


def _cache_paths(query: str):
    key = hashlib.md5(query.encode("utf-8")).hexdigest()[:16]
    return CACHE / f"{key}.jpg", CACHE / f"{key}.json"


def _search(query: str, license_filter: str) -> list:
    import requests

    r = requests.get(
        API,
        params={"q": query, "license": license_filter, "filter_dead": "false",
                "page_size": 6, "fields": "id,title,url,license,license_version,creator,width,height,foreign_landing_url"},
        timeout=20,
    )
    r.raise_for_status()
    return r.json().get("results", [])


def _download(url: str, timeout: int = 25) -> bytes:
    import requests

    r = requests.get(url, timeout=timeout, headers={"User-Agent": "YouTubeAuto/1.0"})
    r.raise_for_status()
    return r.content


def _valid_image(data: bytes) -> bool:
    from PIL import Image
    import io

    try:
        im = Image.open(io.BytesIO(data))
        im.verify()
        return min(im.size) >= 300 and max(im.size) >= 600
    except Exception:
        return False


def fetch_photo(query: str) -> tuple[Path, dict] | tuple[None, None]:
    """Cari 1 foto untuk kueri. Mengembalikan (path_cache, metadata) atau (None, None)."""
    if not query.strip():
        return None, None
    CACHE.mkdir(parents=True, exist_ok=True)
    img_path, meta_path = _cache_paths(query)
    if img_path.exists() and meta_path.exists():
        try:
            return img_path, json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    last_exc = None
    for license_filter in ("cc0", "by"):
        try:
            results = _search(query, license_filter)
        except Exception as exc:  # jaringan tidak stabil -> retry sekali
            last_exc = exc
            time.sleep(2)
            try:
                results = _search(query, license_filter)
            except Exception as exc2:
                last_exc = exc2
                continue
        for item in results:
            url = item.get("url")
            if not url:
                continue
            width = int(item.get("width") or 0)
            if width and width < 700:
                continue
            for attempt in range(2):
                try:
                    data = _download(url)
                    break
                except Exception as exc:
                    last_exc = exc
                    time.sleep(1)
            else:
                continue
            if not _valid_image(data):
                continue
            img_path.write_bytes(data)
            meta = {
                "query": query,
                "title": item.get("title") or "",
                "creator": item.get("creator") or "unknown",
                "license": f"{item.get('license', '')} {item.get('license_version', '')}".strip(),
                "source_url": item.get("foreign_landing_url") or "",
                "image_url": url,
            }
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[stock] {query!r} -> {meta['title'][:50]!r} ({meta['license']}) oleh {meta['creator']}")
            return img_path, meta
    print(f"[stock] tidak ada foto cocok untuk {query!r} ({last_exc})")
    return None, None


def photo_for_theme(theme: str | None, color_name: str | None) -> tuple[Path, dict] | tuple[None, None]:
    """Pilih foto berdasarkan tema terdeteksi."""
    if theme == "color" and color_name:
        return fetch_photo(f"{color_name} color background")
    queries = THEME_QUERIES.get(theme or "", [])
    for q in queries:
        path, meta = fetch_photo(q)
        if path:
            return path, meta
    return None, None
