"""CLI Film Kartun Cerita — video cerita animasi 2D orisinal dari JSON cerita.

Contoh:
  py cartoon.py demo
  py cartoon.py demo --upload --publish-after
  py cartoon.py buat story.json --upload --publish-after
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from yt_auto.cartoon import DEMO_STORY_60 as DEMO_STORY, _audio_duration, render_story
from yt_auto.config import ROOT
from yt_auto.script_gen import ScriptPackage
from yt_auto.uploader import publish_video, upload_video


def _package_from_story(story: dict, final_mp4: Path) -> ScriptPackage:
    title = (story.get("title") or "Film Kartun").strip()
    try:
        dur = _audio_duration(final_mp4)
    except Exception:
        dur = 0
    if dur and dur <= 65 and "#shorts" not in title.lower():
        title = (title[:92].rstrip() + " #shorts")[:100]
    lines = [str(sc.get("narasi", "")) for sc in story.get("scenes", []) if sc.get("narasi")]
    desc = ("Film kartun cerita orisinal: " + str(story.get("title", "")) + "\n\n"
            + "\n".join(lines)
            + "\n\nDibuat dengan animasi gambar sendiri + voiceover. Cerita & karakter orisinal.\n"
            + "#shorts #kartun #ceritaanak #animasi")
    return ScriptPackage(
        niche="motivasi", mode="shorts", topic=story.get("title", ""),
        title=title[:100], description=desc[:5000],
        tags=["kartun", "animasi", "cerita anak", "shorts", "film kartun"],
        scenes=lines, thumbnail_text=(story.get("thumbnail") or story.get("title", ""))[:40].upper())


def main():
    ap = argparse.ArgumentParser(description="Film Kartun Cerita (animasi 2D orisinal)")
    ap.add_argument("mode", choices=["demo", "buat", "sheet"],
                    help="demo = cerita bawaan 60 dtk; buat = dari file JSON; sheet = lembar karakter QA")
    ap.add_argument("story_file", nargs="?", help="File JSON cerita (untuk mode buat)")
    ap.add_argument("--upload", action="store_true", help="Upload ke YouTube (private dulu)")
    ap.add_argument("--publish-after", action="store_true", help="Publikasikan setelah upload")
    args = ap.parse_args()

    if args.mode == "sheet":
        from PIL import Image, ImageDraw

        from yt_auto.cartoon import PRESETS, draw_character

        cols = list(PRESETS)
        exprs = ["normal", "senang", "sedih", "kaget"]
        cell_w, cell_h = 360, 480
        sheet = Image.new("RGB", (cell_w * len(cols), cell_h * len(exprs)), (240, 244, 248))
        d = ImageDraw.Draw(sheet, "RGBA")
        for r, expr in enumerate(exprs):
            for c, name in enumerate(cols):
                char = {**PRESETS.get(name.lower(), {}), "nama": name}
                cx = c * cell_w + cell_w // 2
                gy = r * cell_h + cell_h - 36
                bg = (52, 120, 66) if r % 2 == 0 else (30, 41, 84)
                d.rectangle([c*cell_w, r*cell_h, (c+1)*cell_w, (r+1)*cell_h], fill=bg)
                draw_character(d, cx, gy, int(cell_w * 0.86), char, expr, "diam", False, t=1.0)
        out = ROOT / "output" / "character_sheet.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out)
        print(f"[sheet] {out}")
        return

    if args.mode == "demo":
        story = DEMO_STORY
    else:
        if not args.story_file:
            ap.error("mode buat butuh file story.json")
        story = json.loads(Path(args.story_file).read_text(encoding="utf-8"))

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = "".join(c if c.isalnum() else "-" for c in story.get("title", "kartun").lower()).strip("-")[:30]
    out_dir = ROOT / "output" / f"kartun_{slug}_{stamp}"
    (out_dir).mkdir(parents=True, exist_ok=True)
    (out_dir / "story.json").write_text(json.dumps(story, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[kartun] Merender '{story.get('title')}' ({len(story.get('scenes', []))} adegan)...")
    final = render_story(story, out_dir)
    print(f"[kartun] Video: {final}")

    if args.upload:
        pkg = _package_from_story(story, final)
        thumb = out_dir / "thumbnail.jpg"
        vid = upload_video(final, pkg, "private", thumb if thumb.exists() else None)
        print(f"[kartun] Terunggah (private): https://youtu.be/{vid}")
        if args.publish_after:
            publish_video(vid, "public")
            print(f"[kartun] Terbit: https://youtu.be/{vid}")


if __name__ == "__main__":
    main()
