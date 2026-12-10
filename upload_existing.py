"""Upload video yang SUDAH ter-render (folder output/<...> berisi .mp4 + script.json).

Contoh:
  py upload_existing.py output/fakta_unik_shorts_20261210_120119 --privacy private
Tanpa argumen folder: memakai folder output terbaru yang berisi script.json.
"""
import argparse
import json
from pathlib import Path

from yt_auto.config import ROOT
from yt_auto.script_gen import ScriptPackage
from yt_auto.uploader import upload_video


def main():
    ap = argparse.ArgumentParser(description="Upload videoexisting ke YouTube")
    ap.add_argument("folder", nargs="?", help="Folder hasil render (default: terbaru)")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    args = ap.parse_args()

    if args.folder:
        folder = Path(args.folder)
        if not folder.is_absolute():
            folder = ROOT / folder
    else:
        candidates = sorted(
            (p for p in (ROOT / "output").iterdir() if (p / "script.json").exists()),
            key=lambda p: p.stat().st_mtime,
        )
        if not candidates:
            raise SystemExit("Tidak ada folder output dengan script.json.")
        folder = candidates[-1]

    pkg = ScriptPackage(**json.loads((folder / "script.json").read_text(encoding="utf-8")))
    videos = [p for p in folder.glob("*.mp4")]
    if not videos:
        raise SystemExit(f"Tidak ada .mp4 di {folder}")
    thumb = folder / "thumbnail.jpg"
    print(f"Upload: {videos[0]}")
    print(f"Judul : {pkg.title}")
    vid = upload_video(videos[0], pkg, args.privacy, thumb if thumb.exists() else None)
    print(f"SELESAI: https://youtu.be/{vid}")


if __name__ == "__main__":
    main()
