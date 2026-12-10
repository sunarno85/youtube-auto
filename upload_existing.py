"""Upload video yang SUDAH ter-render (folder output/<...> berisi .mp4 + script.json).

Contoh:
  py upload_existing.py output/fakta_unik_shorts_20261210_120119 --privacy private
Tanpa argumen folder: memakai folder output terbaru yang berisi script.json.
"""
import argparse
from pathlib import Path

from yt_auto.config import ROOT
from yt_auto.pipeline import upload_existing as _upload_existing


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

    vid = _upload_existing(folder, privacy=args.privacy)
    print(f"SELESAI: https://youtu.be/{vid}")


if __name__ == "__main__":
    main()
