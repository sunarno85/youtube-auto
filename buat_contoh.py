"""Buat beberapa contoh video beragam tema, upload, lalu publikasikan.

Jalankan:  py buat_contoh.py
Hasil (link video) dicatat di output/contoh-hasil.json dan bisa dilanjutkan
(dilewati otomatis bila topik yang sama sudah ada di catatan).
"""
import json
from datetime import datetime
from pathlib import Path

from yt_auto.config import ROOT
from yt_auto.pipeline import OUTPUT, run_one, upload_existing
from yt_auto.uploader import publish_video

CONTOH = [
    ("fakta_unik", "shorts", "otak manusia bisa menghasilkan listrik cukup untuk menyalakan lampu kecil"),
    ("fakta_unik", "shorts", "otakmu lebih aktif saat tidur daripada saat terjaga"),
    ("fakta_unik", "shorts", "warna biru membuat orang merasa lebih tenang dan percaya"),
    ("motivasi", "shorts", "pedagang kaki lima yang menabung receh lalu membuka warungnya sendiri"),
]

HASIL = OUTPUT / "contoh-hasil.json"


def _load_hasil() -> list:
    try:
        return json.loads(HASIL.read_text(encoding="utf-8"))
    except Exception:
        return []


def _find_existing(topic: str) -> Path | None:
    """Folder render terbaru dengan topik sama yang sudah lengkap (mp4 + aset tercatat)."""
    if not OUTPUT.exists():
        return None
    candidates = sorted(
        (p for p in OUTPUT.iterdir() if p.is_dir() and (p / "script.json").exists()
         and (p / "assets_used.json").exists() and list(p.glob("*.mp4"))),
        key=lambda p: p.stat().st_mtime, reverse=True)
    for folder in candidates:
        try:
            data = json.loads((folder / "script.json").read_text(encoding="utf-8"))
        except Exception:
            continue
        if data.get("topic") == topic:
            return folder
    return None


def main():
    hasil = _load_hasil()
    done_topics = {h["topic"] for h in hasil if h.get("video_id")}
    for niche, mode, topic in CONTOH:
        if topic in done_topics:
            print(f"[lewati] sudah ada: {topic[:50]}")
            continue
        print(f"\n===== CONTOH: {topic} =====")
        try:
            existing = _find_existing(topic)
            if existing:
                print(f"[pakai render yang ada] {existing}")
                folder = existing
            else:
                res = run_one(niche=niche, mode=mode, topic=topic, do_upload=False)
                folder = Path(res["video"]).parent
            vid = upload_existing(folder, privacy="private")
            publish_video(vid, "public")
            hasil.append({
                "ts": datetime.now().isoformat(timespec="seconds"),
                "niche": niche, "mode": mode, "topic": topic,
                "video_id": vid, "url": f"https://youtu.be/{vid}",
                "folder": str(folder.relative_to(ROOT)) if folder.is_relative_to(ROOT) else str(folder),
            })
            OUTPUT.mkdir(parents=True, exist_ok=True)
            HASIL.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"SELESAI: https://youtu.be/{vid}")
        except Exception as exc:
            print(f"GAGAL {topic[:50]}: {exc}")
            hasil.append({"ts": datetime.now().isoformat(timespec="seconds"),
                          "topic": topic, "error": str(exc)})
            OUTPUT.mkdir(parents=True, exist_ok=True)
            HASIL.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n===== RINGKASAN =====")
    for h in hasil:
        print(" -", h.get("url") or f"GAGAL: {h.get('error', '')[:80]}", "|", h.get("topic", "")[:60])


if __name__ == "__main__":
    main()
