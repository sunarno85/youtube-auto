"""CLI YouTube Auto.

Contoh:
  py cli.py niches
  py cli.py generate --niche fakta_unik --mode shorts
  py cli.py generate --niche motivasi --mode long --topic "penjual gorengan menyekolahkan anak"
  py cli.py upload  --niche fakta_unik --mode shorts --privacy private
  py cli.py auto    --niche islami --mode shorts --count 3 --privacy private
  py cli.py schedule --times 07:00,12:00,19:00 --privacy private
"""
import argparse
import sys

try:  # konsol Windows: paksa UTF-8 agar tanda — dll. tampil benar
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from yt_auto.config import VOICES, load_config
from yt_auto.niches import NICHES
from yt_auto.pipeline import run_loop, run_one


def main():
    p = argparse.ArgumentParser(description="YouTube Auto - Auto Video Maker + Auto Upload")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("niches", help="Lihat daftar niche + contoh topik")

    for name in ("generate", "upload", "auto"):
        sp = sub.add_parser(name, help=f"{name}: buat (dan upload) video")
        sp.add_argument("--niche", choices=list(NICHES))
        sp.add_argument("--mode", choices=["shorts", "long"])
        sp.add_argument("--topic", help="Topik spesifik (kosong = acak)")
        sp.add_argument("--voice", choices=list(VOICES.values()))
        sp.add_argument("--privacy", choices=["private", "unlisted", "public"],
                        help="Default dari config.json (disarankan private dulu untuk review)")
        sp.add_argument("--count", type=int, default=1, help="Jumlah video (khusus auto)")

    sched = sub.add_parser("schedule", help="Jadwalkan upload otomatis tiap hari")
    sched.add_argument("--niche", choices=list(NICHES))
    sched.add_argument("--mode", choices=["shorts", "long"])
    sched.add_argument("--voice", choices=list(VOICES.values()))
    sched.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    sched.add_argument("--times", help="Jam upload, pisah koma. Contoh: 07:00,12:00,19:00")

    args = p.parse_args()
    cfg = load_config()

    if args.cmd == "niches":
        for key, n in NICHES.items():
            print(f"\n== {key} — {n['label']} (kategori {n['category_id']})")
            print(f"   Nama channel: {', '.join(n['channel_names'])}")
            for t in n["topics"][:5]:
                print(f"   - {t}")
            print(f"   ...total {len(n['topics'])} topik bawaan")
        return

    if args.cmd == "schedule":
        times = [t.strip() for t in (args.times or ",".join(cfg["schedule"])).split(",") if t.strip()]
        run_loop(times, niche=args.niche, mode=args.mode, voice=args.voice,
                 privacy=args.privacy)
        return

    count = args.count if args.cmd == "auto" else 1
    for i in range(count):
        if count > 1:
            print(f"\n===== VIDEO {i+1}/{count} =====")
        run_one(niche=args.niche, mode=args.mode, topic=args.topic, voice=args.voice,
                privacy=args.privacy, do_upload=args.cmd in ("upload", "auto"))


if __name__ == "__main__":
    main()
