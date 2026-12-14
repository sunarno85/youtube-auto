"""Aset foto bebas lisensi dari Openverse (CC0 diutamakan, lalu CC-BY).

Setiap foto yang dipakai disimpan di assets/stock/ beserta metadata
lisensi/pencipta (file .json pendamping) agar atribusi tercatat benar.
Hasil dicache: render berikutnya tidak mengunduh ulang.
"""
import hashlib
import json
import os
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
    "mosque": ["mosque architecture", "islamic mosque sunset", "mosque dome minaret"],
    "pray": ["person praying hands", "muslim praying mosque"],
    "dates": ["dates fruit food", "ramadan dates food"],
    "giraffe": ["giraffe neck savanna", "giraffe portrait wildlife", "giraffe head portrait", "giraffe herd africa"],
    "cells": ["cells microscope biology", "human cells science", "blood cells microscope", "plant cells microscope"],
    "bones": ["skeleton bones anatomy", "human skeleton"],
    "flowers": ["colorful flowers garden", "wildflowers meadow"],
}


def _cache_paths(query: str):
    key = hashlib.md5(query.encode("utf-8")).hexdigest()[:16]
    return CACHE / f"{key}.jpg", CACHE / f"{key}.json"


def _search(query: str, license_filter: str) -> list:
    import requests

    r = requests.get(
        API,
        params={"q": query, "license": license_filter, "filter_dead": "false",
                "page_size": 20, "fields": "id,title,url,license,license_version,creator,width,height,foreign_landing_url"},
        timeout=20,
    )
    r.raise_for_status()
    return r.json().get("results", [])


def _download(url: str, timeout: int = 25) -> bytes:
    import requests

    r = requests.get(url, timeout=timeout, headers={"User-Agent": "YouTubeAuto/1.0"})
    r.raise_for_status()
    return r.content


def _title_relevant(title: str, query: str) -> bool:
    """Judul aset wajib mengandung minimal satu kata kunci kueri (cegah hasil meleset)."""
    import re as _re

    title_low = (title or "").lower()
    if len(title_low.strip()) < 3:
        return True  # tanpa judul tidak bisa dinilai; terima apa adanya
    tokens = [w for w in _re.split(r"[^a-z0-9]+", query.lower()) if len(w) > 2]
    if not tokens:
        return True
    matched = [tok for tok in tokens if tok in title_low]
    # Kata pertama kueri = subjek utama, wajib cocok; atau minimal 2 kata kueri cocok.
    # (cegah "hourglass sand time" lolos hanya dari kata "sand" pada klip pantai)
    return tokens[0] in matched or len(matched) >= 2


def _valid_image(data: bytes) -> bool:
    from PIL import Image
    import io

    try:
        im = Image.open(io.BytesIO(data))
        im.verify()
        return min(im.size) >= 300 and max(im.size) >= 600
    except Exception:
        return False


USED_FILE = CACHE / "used-assets.json"
_used_assets: set[str] | None = None


def _keys_of(meta: dict) -> list[str]:
    """Kunci identitas aset (URL langsung, URL sumber, judul) untuk registre anti-ulang."""
    out = []
    for f in ("image_url", "source_url"):
        v = (meta.get(f) or "").strip().lower()
        if v:
            out.append(v)
    t = (meta.get("title") or "").strip().lower()
    if t:
        out.append("judul:" + t)
    return out


def _load_used() -> set[str]:
    """Registre aset yang sudah pernah dipakai video manapun.

    Pertama kali dibuat: seed dari assets_used.json semua render lama + metadata cache,
    supaya aset yang sudah terbit tidak pernah dipakai ulang di video berikutnya.
    """
    global _used_assets
    if _used_assets is not None:
        return _used_assets
    _used_assets = set()
    if USED_FILE.exists():
        try:
            _used_assets = {str(x) for x in json.loads(USED_FILE.read_text(encoding="utf-8"))}
        except Exception:
            pass
    else:
        try:
            for f in (ROOT / "output").glob("*/assets_used.json"):
                for line in json.loads(f.read_text(encoding="utf-8")):
                    parts = line.rsplit(" — ", 1)
                    if len(parts) == 2 and parts[1].strip():
                        _used_assets.add(parts[1].strip().lower())
                    judul = parts[0].split(" oleh ")[0].strip().lower()
                    if judul:
                        _used_assets.add("judul:" + judul)
        except Exception:
            pass
        try:
            for f in CACHE.glob("*.json"):
                if f.name == USED_FILE.name:
                    continue
                try:
                    m = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    continue
                _used_assets.update(_keys_of(m))
        except Exception:
            pass
        _save_used()
        print(f"[stock] registre aset-terpakai dibuat: {len(_used_assets)} kunci")
    return _used_assets


def _save_used() -> None:
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        USED_FILE.write_text(json.dumps(sorted(_used_assets or []), indent=1), encoding="utf-8")
    except Exception:
        pass


def _is_used(meta: dict) -> bool:
    used = _load_used()
    return any(k in used for k in _keys_of(meta))


def _mark_used(meta: dict) -> None:
    used = _load_used()
    baru = [k for k in _keys_of(meta) if k not in used]
    if baru:
        used.update(baru)
        _save_used()  # langsung simpan: adegan/video berikutnya tidak boleh memakai aset yang sama


def fetch_photo(query: str, variant: int = 0) -> tuple[Path, dict] | tuple[None, None]:
    """Cari 1 foto untuk kueri. variant memilih kandidat berbeda (anti repetisi antar-video)."""
    if not query.strip():
        return None, None
    CACHE.mkdir(parents=True, exist_ok=True)
    img_path, meta_path = _cache_paths(f"{query}#{variant}" if variant else query)
    if img_path.exists() and meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            _t = (meta.get("title") or "").lower()
            if (_title_relevant(meta.get("title", ""), query) and "clipart" not in _t
                    and "transparent" not in _t and not _is_used(meta)):
                return img_path, meta
            img_path.unlink(missing_ok=True)  # cache lama tidak relevan -> buang
            meta_path.unlink(missing_ok=True)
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
        results = sorted(results, key=lambda it: int(it.get("width") or 0), reverse=True)
        if results and variant:
            rot = variant % len(results)
            results = results[rot:] + results[:rot]
        for item in results:
            url = item.get("url")
            if not url:
                continue
            width = int(item.get("width") or 0)
            if width and width < 700:
                continue
            if not _title_relevant(item.get("title") or "", query):
                continue
            if any(w in (item.get("title") or "").lower() for w in ("clipart", "transparent")):
                continue  # grafis transparan ber-checkerboard, bukan foto realistis
            if _is_used({"image_url": url, "source_url": item.get("foreign_landing_url") or "",
                         "title": item.get("title") or ""}):
                continue  # sudah dipakai video lain -> cari aset segar dari sumber lain
            for attempt in range(4):
                try:
                    data = _download(url)
                    break
                except Exception as exc:
                    last_exc = exc
                    time.sleep(2 * (attempt + 1))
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
            _mark_used(meta)
            print(f"[stock] {query!r} -> {meta['title'][:50]!r} ({meta['license']}) oleh {meta['creator']}")
            return img_path, meta
    print(f"[stock] tidak ada foto cocok untuk {query!r} ({last_exc})")
    return None, None


VIDEO_API = "https://api.openverse.org/v1/videos/"

# Kueri video per tema (gerak asli, bukan foto diam)
THEME_VIDEO_QUERIES = {
    "brain": ["brain neurons visualization", "human brain", "brain scan neurology", "brain neurons firing"],
    "bolt": ["lightning storm electricity", "light bulb glowing", "electric sparks lightning"],
    "heart": ["heart beating", "red heart love", "human heart beating"],
    "eye": ["eye close up macro", "human eye", "eye blinking macro"],
    "moon": ["person sleeping night", "moon night sky", "moon stars night timelapse"],
    "sun": ["sunrise sunlight sky", "sun rays clouds", "sunset sky clouds timelapse"],
    "book": ["person reading book", "reading book hands closeup", "open book pages flipping"],
    "money": ["money coins saving", "cash money counting", "coins jar saving money"],
    "tree": ["forest wind leaves", "green forest nature", "tree leaves wind sway"],
    "drop": ["rain water drops", "ocean waves water", "rain drops window"],
    "star": ["night sky stars timelapse", "milky way stars", "stars timelapse sky"],
    "phone": ["using smartphone", "mobile phone hand", "smartphone screen hand scrolling"],
    "music": ["musician guitar playing", "concert stage music", "piano playing hands"],
    "apple": ["fresh fruit vegetables", "apple picking orchard", "vegetables market fresh"],
    "clock": ["clock ticking", "hourglass sand time", "wall clock seconds ticking"],
    "run": ["athlete running race", "runner training sport", "running sunrise athlete"],
    "wind": ["wind blowing grass leaves", "breeze nature", "grass field wind blowing"],
    "palette": ["colorful paint abstract", "rainbow colors flowing", "paint colors mixing"],
    "mosque": ["mosque prayer", "islamic mosque architecture", "mosque aerial view", "mosque sunset timelapse"],
    "pray": ["person praying", "hands praying", "person praying sunset"],
    "dates": ["dates fruit", "ramadan food", "dates palm harvest"],
    "giraffe": ["giraffe savanna wildlife", "giraffe eating leaves", "giraffe walking savanna"],
    "cells": ["cells microscope", "bacteria cells animation", "cells dividing timelapse"],
    "bones": ["skeleton anatomy", "human bones xray", "skeleton museum bones"],
    "flowers": ["flowers blooming garden", "wildflowers meadow wind", "flowers swaying wind"],
}


def _video_cache_paths(query: str):
    key = hashlib.md5(("video:" + query).encode("utf-8")).hexdigest()[:16]
    return CACHE / f"video_{key}.mp4", CACHE / f"video_{key}.json"


def _video_duration(path: Path) -> float:
    import shutil
    import subprocess

    if not shutil.which("ffprobe"):
        return 0.0
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30, check=True)
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception:
        return 0.0


def _search_commons_videos(query: str) -> list:
    """Cari video di Wikimedia Commons; kembalikan item ternormalisasi + derivatives MP4/WebM.

    Pencarian frasa penuh di Commons bersifat AND dan sering menghasilkan 0 hasil
    (mis. "giraffe savanna wildlife"), jadi bila frasa sepi, lebar ke kata benda utama.
    Relevansi akhir tetap disaring oleh _title_relevant terhadap kueri asli di fetch_video.
    """
    import re

    import requests

    def _once(term: str) -> list:
        r = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query", "format": "json", "formatversion": "2",
                "generator": "search", "gsrsearch": f"{term} filetype:video",
                "gsrnamespace": 6, "gsrlimit": 20,
                "prop": "imageinfo|videoinfo",
                "iiprop": "url|size|mime|extmetadata|duration",
                "viprop": "url|size|mime|duration|derivatives",
            },
            headers={"User-Agent": "YouTubeAuto/1.0 (stock footage fetcher)"},
            timeout=25,
        )
        r.raise_for_status()
        pages = (r.json().get("query") or {}).get("pages") or []
        out = []
        for p in pages:
            ii = (p.get("imageinfo") or [{}])[0]
            vi = (p.get("videoinfo") or [{}])[0]
            ext = ii.get("extmetadata") or {}
            lic = ((ext.get("License") or {}).get("value") or "").strip()
            artist = re.sub(r"<[^>]+>", "", ((ext.get("Artist") or {}).get("value") or "")).strip()
            files = []
            for d in vi.get("derivatives") or []:
                if d.get("src"):
                    files.append({"url": d["src"], "width": d.get("width"),
                                  "height": d.get("height"), "size": d.get("size")})
            if not files and vi.get("url") and str(vi.get("mime", "")).startswith("video/"):
                files.append({"url": vi["url"], "width": vi.get("width"), "height": vi.get("height"),
                              "size": ii.get("size")})
            if not files:
                continue
            out.append({
                "id": p.get("pageid"), "title": p.get("title", ""),
                "creator": artist or "unknown", "license": lic,
                "license_version": "", "source_url": ii.get("descriptionurl", ""),
                "width": vi.get("width"), "height": vi.get("height"),
                "duration": vi.get("duration"), "files": files,
            })
        return out

    out = _once(query)
    if len(out) < 10:
        first = next((w for w in re.split(r"[^a-z0-9]+", query.lower()) if len(w) > 2), "")
        if first and first != query.strip().lower():
            seen = {x.get("title") for x in out}
            for item in _once(first):
                if item.get("title") not in seen:
                    out.append(item)
                    seen.add(item.get("title"))
    return out[:30]


def _search_pexels_videos(query: str) -> list:
    """Sumber video Pexels (lisensi Pexels: bebas pakai). Aktif bila PEXELS_API_KEY ada di .env."""
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return []
    import requests

    try:
        r = requests.get("https://api.pexels.com/videos/v1/search",
                         params={"query": query, "per_page": 12},
                         headers={"Authorization": key}, timeout=25)
        r.raise_for_status()
        vids = r.json().get("videos") or []
    except Exception as exc:
        print(f"[stock-pexels] pencarian gagal ({exc.__class__.__name__})")
        return []
    out = []
    for v in vids:
        files = [{"url": f.get("link"), "width": f.get("width"), "height": f.get("height"), "size": 0}
                 for f in (v.get("video_files") or [])
                 if f.get("link") and "mp4" in str(f.get("file_type", "")).lower()]
        if not files:
            continue
        out.append({
            "id": v.get("id"), "title": f"Pexels video untuk '{query}' #{v.get('id')}",
            "creator": (v.get("user") or {}).get("name") or "Pexels", "license": "pexels",
            "foreign_landing_url": v.get("url") or "", "source_url": v.get("url") or "",
            "files": files, "duration": v.get("duration"),
        })
    return out


def _search_extra_videos(query: str) -> list:
    """Sumber video cadangan setelah Commons: Pexels (bila ada kunci), lalu Internet Archive."""
    r = _search_pexels_videos(query)
    return r if r else _search_archive_videos(query)


def _search_archive_videos(query: str) -> list:
    """Sumber video kedua: Internet Archive (host berbeda dari Wikimedia yang sering 429).

    Hanya item dengan lisensi eksplisit CC-BY (non-SA/ND) atau domain publik yang
    dikembalikan, dan hanya yang judulnya relevan dengan kueri asli.
    """
    import requests

    out = []
    try:
        r = requests.get("https://archive.org/advancedsearch.php",
                         params={"q": f"({query}) AND mediatype:movies",
                                 "fl[]": ["identifier", "title"], "rows": 12, "output": "json"},
                         timeout=25)
        r.raise_for_status()
        docs = r.json()["response"]["docs"]
    except Exception as exc:
        print(f"[stock-ia] pencarian gagal ({exc.__class__.__name__})")
        return out
    for d in docs[:10]:
        ident = d.get("identifier") or ""
        title = d.get("title") or ""
        if not ident or not _title_relevant(title, query):
            continue
        try:
            mr = requests.get(f"https://archive.org/metadata/{ident}", timeout=25)
            mr.raise_for_status()
            payload = mr.json()
            md = payload.get("metadata") or {}
            files = payload.get("files") or []
        except Exception:
            continue
        lic_raw = (md.get("license") or "").lower()
        if "creativecommons.org/licenses/by/" in lic_raw and "/sa/" not in lic_raw and "/nd/" not in lic_raw:
            lic = "cc-by-" + lic_raw.rstrip("/").rsplit("/", 1)[-1]
        elif "creativecommons.org/publicdomain" in lic_raw or lic_raw.strip() == "publicdomain":
            lic = "pd"
        else:
            continue  # tanpa lisensi eksplisit yang aman -> lewati
        vfiles = []
        for f in files:
            nm = f.get("name") or ""
            if nm.lower().endswith((".mp4", ".webm")):
                try:
                    size = int(f.get("size") or 0)
                except (TypeError, ValueError):
                    size = 0
                if size > 30 * 1024 * 1024:
                    continue
                vfiles.append({"url": f"https://archive.org/download/{ident}/{nm}",
                               "width": f.get("width"), "height": f.get("height"),
                               "size": size, "_pref": 0 if "_512kb" in nm.lower() else 1})
        if not vfiles:
            continue
        vfiles.sort(key=lambda x: (x.get("_pref", 1), x.get("size") or 10 ** 12))
        creator = md.get("creator") or "unknown"
        if isinstance(creator, list):
            creator = "; ".join(str(c) for c in creator)
        out.append({
            "id": ident, "title": md.get("title") or title,
            "creator": str(creator), "license": lic,
            "foreign_landing_url": f"https://archive.org/details/{ident}",
            "source_url": f"https://archive.org/details/{ident}",
            "files": [{k: v for k, v in x.items() if not k.startswith("_")} for x in vfiles],
        })
    return out


_last_video_dl = [0.0]  # throttle unduhan video (hindari 429 Wikimedia)


def fetch_video(query: str, max_bytes: int = 30 * 1024 * 1024, variant: int = 0) -> tuple[Path, dict] | tuple[None, None]:
    """Cari 1 klip video bebas lisensi untuk kueri. (path_cache, metadata) atau (None, None)."""
    import requests

    if not query.strip():
        return None, None
    CACHE.mkdir(parents=True, exist_ok=True)
    vid_path, meta_path = _video_cache_paths(f"{query}#{variant}" if variant else query)
    if vid_path.exists() and meta_path.exists() and vid_path.stat().st_size > 100_000:
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if _title_relevant(meta.get("title", ""), query) and not _is_used(meta):
                return vid_path, meta
            vid_path.unlink(missing_ok=True)  # cache lama tidak relevan -> buang
            meta_path.unlink(missing_ok=True)
        except Exception:
            pass

    deadline = time.time() + 150  # anggaran total per kueri (429 Wikimedia: beri ruang backoff)
    results = []
    for attempt in range(2):
        try:
            results = _search_commons_videos(query)
            break
        except Exception as exc:
            print(f"[stock-video] pencarian commons {query!r} gagal ({exc.__class__.__name__})")
            time.sleep(2)
    if results and variant:
        rot = variant % len(results)
        results = results[rot:] + results[:rot]
    if True:  # Commons: tanpa filter lisensi di server, saring di sini (hindari ShareAlike)
        for item in results[:10]:
            if time.time() > deadline:
                break
            lic_n = (item.get("license") or "").lower().replace(" ", "").replace("-", "")
            if "bysa" in lic_n:
                continue
            if not (lic_n.startswith("cc0") or "ccby" in lic_n
                    or "publicdomain" in lic_n or lic_n == "pd"):
                continue
            if not _title_relevant(item.get("title") or "", query):
                continue
            if _is_used({"title": item.get("title") or "",
                         "source_url": item.get("source_url") or ""}):
                continue  # klip ini sudah dipakai video lain -> lanjut ke klip segar berikutnya
            files = [f for f in (item.get("files") or []) if f.get("url")]
            files.sort(key=lambda f: (0 if str(f.get("url", "")).lower().endswith(".mp4") else 1,
                                      0 if int(f.get("height") or 0) >= 360 else 1,
                                      f.get("size") or 10 ** 12))
            for f in files[:5]:
                if time.time() > deadline:
                    break
                size = int(f.get("size") or 0)
                if size and size > max_bytes:
                    continue
                # unduh streaming dengan batas ukuran (retry jaringan tidak stabil)
                downloaded = False
                tmp = vid_path.with_name(vid_path.stem + f".{os.getpid()}.part")
                for attempt in range(5):
                    if time.time() > deadline:
                        break
                    # Jeda antar-unduhan: Wikimedia memberi 429 bila unduhan video terlalu beruntun
                    gap = 12 - (time.time() - _last_video_dl[0])
                    if gap > 0:
                        time.sleep(gap)
                    _last_video_dl[0] = time.time()
                    try:
                        with requests.get(f["url"], timeout=25, stream=True,
                                          headers={"User-Agent": "YouTubeAuto/1.0"}) as resp:
                            resp.raise_for_status()
                            n = 0
                            with open(tmp, "wb") as fh:
                                for chunk in resp.iter_content(1024 * 256):
                                    n += len(chunk)
                                    if n > max_bytes:
                                        raise ValueError("file terlalu besar")
                                    fh.write(chunk)
                        downloaded = True
                        break
                    except Exception as exc:
                        status = getattr(getattr(exc, "response", None), "status_code", None)
                        print(f"[stock-video] unduh gagal #{attempt + 1} ({exc.__class__.__name__} {status})")
                        if status in (429, 503):
                            retry_after = getattr(getattr(exc, "response", None), "headers", {}).get("Retry-After")
                            try:
                                wait = min(int(retry_after), 90) if retry_after else min(15 * (attempt + 1), 60)
                            except (TypeError, ValueError):
                                wait = min(15 * (attempt + 1), 60)
                        else:
                            wait = 2 * (attempt + 1)
                        time.sleep(wait)
                if not downloaded:
                    continue
                if _video_duration(tmp) < 3:
                    tmp.unlink(missing_ok=True)
                    continue
                tmp.replace(vid_path)
                meta = {
                    "query": query,
                    "title": item.get("title") or "",
                    "creator": item.get("creator") or "unknown",
                    "license": f"{item.get('license', '')} {item.get('license_version', '')}".strip(),
                    "source_url": item.get("foreign_landing_url") or "",
                    "image_url": f["url"],
                    "duration": round(_video_duration(vid_path), 1),
                    "width": f.get("width") or item.get("width"),
                    "height": f.get("height") or item.get("height"),
                }
                meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
                _mark_used(meta)
                print(f"[stock-video] {query!r} -> {meta['title'][:50]!r} ({meta['license']}) {meta['duration']}s")
                return vid_path, meta
    # Sumber cadangan: Pexels (bila ada kunci) / Internet Archive (host berbeda, anti-429)
    deadline = time.time() + 150
    try:
        ia_results = _search_extra_videos(query)
    except Exception:
        ia_results = []
    if ia_results and variant:
        rot = variant % len(ia_results)
        ia_results = ia_results[rot:] + ia_results[:rot]
    for item in ia_results[:6]:
        if time.time() > deadline:
            break
        lic_n = (item.get("license") or "").lower().replace(" ", "").replace("-", "")
        if "bysa" in lic_n:
            continue
        if not (lic_n.startswith("cc0") or "ccby" in lic_n or lic_n.startswith("pexels")
                or "publicdomain" in lic_n or lic_n == "pd"):
            continue
        if not _title_relevant(item.get("title") or "", query):
            continue
        if _is_used({"title": item.get("title") or "",
                     "source_url": item.get("source_url") or ""}):
            continue
        files = [f for f in (item.get("files") or []) if f.get("url")]
        files.sort(key=lambda f: (0 if str(f.get("url", "")).lower().endswith(".mp4") else 1,
                                  0 if int(f.get("height") or 0) >= 360 else 1,
                                  f.get("size") or 10 ** 12))
        for f in files[:5]:
            if time.time() > deadline:
                break
            size = int(f.get("size") or 0)
            if size and size > max_bytes:
                continue
            downloaded = False
            tmp = vid_path.with_name(vid_path.stem + f".{os.getpid()}.part")
            for attempt in range(5):
                if time.time() > deadline:
                    break
                gap = 12 - (time.time() - _last_video_dl[0])
                if gap > 0:
                    time.sleep(gap)
                _last_video_dl[0] = time.time()
                try:
                    with requests.get(f["url"], timeout=25, stream=True,
                                      headers={"User-Agent": "YouTubeAuto/1.0"}) as resp:
                        resp.raise_for_status()
                        n = 0
                        with open(tmp, "wb") as fh:
                            for chunk in resp.iter_content(1024 * 256):
                                n += len(chunk)
                                if n > max_bytes:
                                    raise ValueError("file terlalu besar")
                                fh.write(chunk)
                    downloaded = True
                    break
                except Exception as exc:
                    status = getattr(getattr(exc, "response", None), "status_code", None)
                    print(f"[stock-ia] unduh gagal #{attempt + 1} ({exc.__class__.__name__} {status})")
                    if status in (429, 503):
                        retry_after = getattr(getattr(exc, "response", None), "headers", {}).get("Retry-After")
                        try:
                            wait = min(int(retry_after), 90) if retry_after else min(15 * (attempt + 1), 60)
                        except (TypeError, ValueError):
                            wait = min(15 * (attempt + 1), 60)
                    else:
                        wait = 2 * (attempt + 1)
                    time.sleep(wait)
            if not downloaded:
                continue
            if _video_duration(tmp) < 3:
                tmp.unlink(missing_ok=True)
                continue
            tmp.replace(vid_path)
            meta = {
                "query": query,
                "title": item.get("title") or "",
                "creator": item.get("creator") or "unknown",
                "license": f"{item.get('license', '')} {item.get('license_version', '')}".strip(),
                "source_url": item.get("foreign_landing_url") or "",
                "image_url": f["url"],
                "duration": round(_video_duration(vid_path), 1),
                "width": f.get("width") or item.get("width"),
                "height": f.get("height") or item.get("height"),
            }
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
            _mark_used(meta)
            print(f"[stock-ia] {query!r} -> {meta['title'][:50]!r} ({meta['license']}) {meta['duration']}s")
            return vid_path, meta
    print(f"[stock-video] tidak ada klip cocok untuk {query!r}")
    return None, None


def video_for_theme(theme: str | None, color_name: str | None, variant: int = 0) -> tuple[Path, dict] | tuple[None, None]:
    """Pilih klip video berdasarkan tema terdeteksi (anggaran waktu maks ~100 dtk/tema)."""
    import time as _time

    deadline = _time.time() + 170
    if theme == "color" and color_name:
        return fetch_video(f"{_COLOR_EN.get(color_name, color_name)} abstract background", variant=variant)
    for q in THEME_VIDEO_QUERIES.get(theme or "", []):
        if _time.time() > deadline:
            break
        path, meta = fetch_video(q, variant=variant)
        if path:
            return path, meta
    return None, None


_COLOR_EN = {"biru": "blue", "merah": "red", "kuning": "yellow", "hijau": "green",
             "ungu": "purple", "oranye": "orange", "hitam": "black", "putih": "white",
             "pink": "pink"}


_TOPIC_EN = {
    "jerapah": "giraffe", "sel": "cells", "tulang": "bones skeleton", "otot": "muscle",
    "kulit": "skin", "darah": "blood", "gunung": "mountain", "pelangi": "rainbow",
    "bunga": "flowers", "pohon": "tree forest", "hujan": "rain", "laut": "ocean sea",
    "matahari": "sunrise sun", "bulan": "moon", "bintang": "stars night sky",
    "pesawat": "airplane sky", "kereta": "train railway", "mobil": "car driving",
    "rumah": "house home", "sekolah": "school students", "pasar": "market street",
    "masak": "cooking kitchen", "minum": "drinking water", "jalan": "street road",
    "kota": "city skyline", "desa": "village countryside", "pantai": "beach ocean",
    "suara": "voice sound", "pemuda": "young man", "perempuan": "woman", "lansia": "elderly senior",
    "sidik": "fingerprint", "jari": "fingers hand", "hewan": "animal wildlife",
    "jalanan": "busy street traffic", "pensil": "pencil writing", "karbon": "graphite pencil",
    "kembar": "identical twins", "gim": "gaming esports", "dosen": "lecturer classroom",
    "teknologi": "technology computer", "robot": "robot technology", "layar": "computer screen",
    "internet": "internet online", "daun": "leaves tree", "api": "fire flames",
    "sungai": "river stream", "emas": "gold jewelry", "telur": "eggs", "kopi": "coffee cup",
}


def query_from_text(text: str) -> str:
    """Bangun kueri pencarian realistis dari kata benda bermakna dalam teks (ID->EN)."""
    import re as _re

    out: list[str] = []
    for w in _re.findall(r"[a-z]+", (text or "").lower()):
        en = _TOPIC_EN.get(w)
        if en and en not in out:
            out.append(en)
        if len(out) >= 3:
            break
    return " ".join(out)


def photo_for_theme(theme: str | None, color_name: str | None, variant: int = 0) -> tuple[Path, dict] | tuple[None, None]:
    """Pilih foto berdasarkan tema terdeteksi."""
    if theme == "color" and color_name:
        return fetch_photo(f"{_COLOR_EN.get(color_name, color_name)} color background", variant)
    queries = THEME_QUERIES.get(theme or "", [])
    for q in queries:
        path, meta = fetch_photo(q, variant)
        if path:
            return path, meta
    return None, None
