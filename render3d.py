"""Render klip 3D gaya Pixar-like (three.js + Chrome headless SwiftShader).

Scene di skills/pixar3d/scene.html dirender frame-per-frame (24 fps) lewat
screenshot deterministik berdasarkan parameter ?t= waktu animasi, lalu
digabung FFmpeg dengan voiceover + subtitle karaoke. Tanpa GPU pun jalan
(SwiftShader), sekitar 1-2 detik per frame pada 720x1280.

Contoh:
  py render3d.py                 # render klip demo 6 detik ke output/
  py render3d.py --upload --publish-after
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from yt_auto.cartoon import synthesize_line
from yt_auto.config import ROOT
from yt_auto.video_maker import _make_ass, _run
from yt_auto.visuals import make_thumbnail

ASSET_DIR = ROOT / "assets" / "pixar3d"
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
FPS = 24
DUR = 6.0
W3D, H3D = 720, 1280
LINE = "Halo, aku Bimo! Aku suka menolong tetangga di desaku."
SPEECH_AT = 2.6


def _ensure_threejs() -> Path:
    dest = ASSET_DIR / "three.module.js"
    if dest.exists() and dest.stat().st_size > 500_000:
        return dest
    import requests

    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    url = "https://unpkg.com/three@0.160.0/build/three.module.js"
    for attempt in range(5):
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            dest.write_bytes(r.content)
            print(f"[3d] three.js terunduh ({len(r.content)} byte)")
            return dest
        except Exception as exc:
            print(f"[3d] unduh three.js gagal #{attempt + 1}: {exc.__class__.__name__}")
            time.sleep(3)
    raise RuntimeError("Gagal mengunduh three.module.js")


def _shot_ok(path: Path) -> bool:
    try:
        return path.exists() and path.stat().st_size > 8_000 and path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    except Exception:
        return False


def _render_frames(scene_html: Path, frames_dir: Path) -> None:
    frames_dir.mkdir(parents=True, exist_ok=True)
    n = int(DUR * FPS)
    for i in range(n):
        out = frames_dir / f"f_{i:04d}.png"
        if _shot_ok(out):
            continue
        t = i / FPS
        url = f"file:///{scene_html.as_posix()}?t={t:.3f}&dur={DUR}&w={W3D}&h={H3D}"
        cmd = [str(CHROME), "--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
               "--allow-file-access-from-files", "--use-angle=swiftshader",
               f"--user-data-dir={ASSET_DIR / 'profile-chrome'}",
               f"--window-size={W3D},{H3D}",
               "--hide-scrollbars", "--virtual-time-budget=6000",
               f"--screenshot={out.as_posix()}", url]
        ok = False
        for attempt in range(3):
            subprocess.run(cmd, capture_output=True, timeout=120)
            # Chrome menulis screenshot secara async setelah launcher keluar: tunggu file-nya
            for _ in range(30):
                if _shot_ok(out):
                    ok = True
                    break
                time.sleep(0.5)
            if ok:
                break
            time.sleep(1)
        if not ok:
            raise RuntimeError(f"Render frame {i} (t={t:.2f}s) gagal setelah 3x coba")
        if i % 24 == 0:
            print(f"[3d] frame {i}/{n} (t={t:.1f}s)")


def main():
    ap = argparse.ArgumentParser(description="Render klip 3D Pixar-like (three.js)")
    ap.add_argument("--upload", action="store_true", help="Upload ke YouTube setelah render")
    ap.add_argument("--publish-after", action="store_true", help="Publikasikan setelah upload")
    args = ap.parse_args()

    if not CHROME.exists():
        raise SystemExit(f"Chrome tidak ditemukan: {CHROME}")
    three = _ensure_threejs()
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    scene_html = ASSET_DIR / "scene.html"
    shutil.copyfile(ROOT / "skills" / "pixar3d" / "scene.html", scene_html)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "output" / f"pixar3d_bimo_{stamp}"
    work = out_dir / "_work"
    frames = work / "frames"
    _render_frames(scene_html, frames)

    voice_wav = work / "voice.wav"
    synthesize_line(LINE, "bimo", voice_wav)

    ass = _make_ass([LINE], [(SPEECH_AT, DUR)], "shorts", work / "subs.ass")
    ass_esc = str(ass).replace("\\", "/").replace(":", "\\:")
    final = out_dir / "Bimo 3D Halo dari Desa.mp4"
    _run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frames / "f_%04d.png"),
          "-i", str(voice_wav),
          "-filter_complex",
          f"[0:v]scale=1080:1920:flags=lanczos,fps=30,"
          f"fade=t=in:st=0:d=0.2,fade=t=out:st={DUR - 0.4:.2f}:d=0.4,"
          f"subtitles='{ass_esc}',format=yuv420p[v];"
          f"[1:a]adelay={int(SPEECH_AT * 1000)}:all=1,apad,atrim=0:{DUR}[a]",
          "-map", "[v]", "-map", "[a]",
          "-t", f"{DUR:.3f}", "-c:v", "libx264", "-preset", "medium",
          "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)],
         "gabung video 3D + voiceover + subtitle")
    make_thumbnail("BIMO 3D HALO DARI DESA", "Bimo 3D", out_dir / "thumbnail.jpg")
    (out_dir / "scene-info.json").write_text(json.dumps(
        {"engine": "three.js (WebGL/SwiftShader)", "three_module": str(three),
         "line": LINE, "duration": DUR, "fps": FPS}, indent=2), encoding="utf-8")
    print(f"[3d] Video: {final}")

    if args.upload:
        from yt_auto.script_gen import ScriptPackage
        from yt_auto.uploader import publish_video, upload_video

        pkg = ScriptPackage(
            niche="motivasi", mode="shorts", topic="Bimo 3D",
            title="Bimo 3D: Halo dari Desa #shorts",
            description=("Animasi 3D gaya Pixar-like (three.js) dengan karakter orisinal Bimo: "
                         "peci, baju batik, dan lampu kecil di jalan desa. "
                         "Dibuat dengan program — tanpa mengambil aset dari film manapun.\n"
                         "#shorts #animasi3d #kartun #bimo"),
            tags=["animasi 3d", "kartun", "bimo", "shorts", "three.js"],
            scenes=[LINE], thumbnail_text="BIMO 3D")
        vid = upload_video(final, pkg, "private", out_dir / "thumbnail.jpg")
        print(f"[3d] Terunggah (private): https://youtu.be/{vid}")
        if args.publish_after:
            publish_video(vid, "public")
            print(f"[3d] Terbit: https://youtu.be/{vid}")


if __name__ == "__main__":
    main()
