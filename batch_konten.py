"""Batch konten konsep awal: footage animasi/video stok sesuai materi per adegan.

Jalankan:  py batch_konten.py
Tiap topik: generate -> upload private -> publish. Hasil di output/batch-hasil.json
(topik yang sudah berhasil di catatan dilewati bila skrip dijalankan ulang).
"""
import json
from datetime import datetime
from pathlib import Path

from yt_auto.config import ROOT
from yt_auto.pipeline import OUTPUT, run_one
from yt_auto.uploader import publish_video

BATCH = [
    ("fakta_unik", "shorts", "jantungmu berdetak sekitar 100.000 kali dalam sehari"),
    ("fakta_unik", "shorts", "hidung manusia bisa membedakan lebih dari satu triliun bau"),
    ("self_improvement", "shorts", "teknik pomodoro yang membuat belajar terasa ringan"),
    ("islami", "shorts", "keindahan salat malam yang menenangkan hati"),
]

HASIL = OUTPUT / "batch-hasil.json"


def main():
    try:
        hasil = json.loads(HASIL.read_text(encoding="utf-8"))
    except Exception:
        hasil = []
    done = {h["topic"] for h in hasil if h.get("video_id")}
    for niche, mode, topic in BATCH:
        if topic in done:
            print(f"[lewati] {topic[:50]}")
            continue
        print(f"\n===== {topic} =====")
        try:
            res = run_one(niche=niche, mode=mode, topic=topic, do_upload=True, privacy="private")
            vid = res["video_id"]
            publish_video(vid, "public")
            folder = Path(res["video"]).parent
            hasil.append({
                "ts": datetime.now().isoformat(timespec="seconds"),
                "niche": niche, "topic": topic, "video_id": vid,
                "url": f"https://youtu.be/{vid}",
                "folder": str(folder.relative_to(ROOT)) if folder.is_relative_to(ROOT) else str(folder),
            })
            print(f"SELESAI: https://youtu.be/{vid}")
        except Exception as exc:
            print(f"GAGAL {topic[:50]}: {exc}")
            hasil.append({"ts": datetime.now().isoformat(timespec="seconds"),
                          "topic": topic, "error": str(exc)[:300]})
        OUTPUT.mkdir(parents=True, exist_ok=True)
        HASIL.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n===== RINGKASAN =====")
    for h in hasil:
        print(" -", h.get("url") or f"GAGAL: {h.get('error', '')[:80]}", "|", h.get("topic", "")[:55])


if __name__ == "__main__":
    main()
