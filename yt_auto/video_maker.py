"""Render video dengan FFmpeg: gambar latar bergerak (Ken Burns) + voice + subtitle ASS.

Alur per adegan: 1 kalimat -> TTS mp3 -> durasi via ffprobe -> klip video zoompan.
Semua klip digabung, subtitle dibakar (burn-in) agar aman tanpa file terpisah.
Bila ada file musik di assets/music/*.mp3, musik diputar pelan di bawah suara.
"""
import json
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from .config import ROOT
from .script_gen import ScriptPackage
from .tts import synthesize
from .visuals import USED_CREDITS, _detect_theme, make_background, pick_keyword

CANVAS = {
    "shorts": (1080, 1920),
    "long": (1920, 1080),
}


def _run(cmd: list, label: str):
    print(f"[ffmpeg] {label}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg gagal ({label}):\n{r.stderr[-2000:]}")


def _duration_seconds(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(r.stdout)["format"]["duration"])


def _ass_time(t: float) -> str:
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _wrap(text: str, per_line: int = 34) -> str:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 > per_line and cur:
            lines.append(cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return "\\N".join(lines)


def _karaoke_wrap(text: str, duration_s: float, per_line: int = 34) -> str:
    """Bungkus teks + tag karaoke \\kf per kata (highlight mengikuti suara).

    Durasi tiap kata dibagi proporsional terhadap panjang kata (perkiraan
    yang cukup akurat untuk narasi TTS), totalnya = durasi adegan.
    """
    words = text.split()
    if not words:
        return ""
    weights = [max(len(w), 1) + 1 for w in words]
    total_w = sum(weights)
    total_cs = max(int(duration_s * 100), len(words) * 5)
    parts: list[str] = []
    line_len = 0
    for w, wt in zip(words, weights):
        cs = max(round(wt / total_w * total_cs), 5)
        if line_len + len(w) + 1 > per_line and line_len > 0:
            parts.append("\\N")
            line_len = 0
        elif parts:
            parts.append(" ")
        parts.append(f"{{\\kf{cs}}}{w}")
        line_len += len(w) + 1
    parts.append("{\\kf0}")  # tutup aman di akhir
    return "".join(parts)


def _make_ass(scenes: list, timings: list, mode: str, out: Path) -> Path:
    play_res = "1080x1920" if mode == "shorts" else "1920x1080"
    font_size = 58 if mode == "shorts" else 44
    margin_v = 320 if mode == "shorts" else 60  # hindari UI bawah Shorts (±20% bawah layar)
    per_line = 28 if mode == "shorts" else 42  # aman di dalam margin (anti off-screen)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res.split('x')[0]}
PlayResY: {play_res.split('x')[1]}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{font_size},&H00FFFFFF,&H0000FFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for text, (start, end) in zip(scenes, timings):
        clean = text.replace("\n", " ").strip()
        karaoke = _karaoke_wrap(clean, end - start, per_line)
        lines.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{{\\b1}}{karaoke}")
    out.write_text(header + "\n".join(lines), encoding="utf-8")
    return out


def _video_info(path: Path) -> tuple[float, int, int]:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-show_entries", "format=duration",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30, check=True)
        d = json.loads(r.stdout)
        st = (d.get("streams") or [{}])[0]
        return float(d["format"]["duration"]), int(st.get("width") or 0), int(st.get("height") or 0)
    except Exception:
        return 0.0, 0, 0


def _try_stock_video(sentence: str, topic: str, niche: str = "", variant: int = 0):
    """Footage video stok asli sesuai tema kalimat (fallback None -> foto/ikon)."""
    theme, color = _detect_theme(sentence)
    if theme is None:
        theme, color = _detect_theme(topic)
    if niche == "islami" and theme not in ("mosque", "pray", "dates"):
        # Islami: hanya footage masjid/doa/kurma yang judulnya relevan; sisanya foto/ikon
        return None
    try:
        path, meta = None, None
        if theme is not None:
            from .stock import video_for_theme

            path, meta = video_for_theme(theme, color, variant)
        if not path:
            # Fallback footage generik dari kata benda topik/kalimat (tetap wajib relevan judulnya)
            from .stock import fetch_video, query_from_text

            gq = query_from_text(f"{topic} {sentence}")
            if gq:
                path, meta = fetch_video(gq, variant=variant)
    except Exception as exc:
        print(f"[stock-video] gagal tema {theme}: {exc}")
        return None
    if not path:
        return None
    dur_v, vw, vh = _video_info(path)
    if dur_v < 2 or vw < 360:
        print(f"[stock-video] klip tidak layak ({dur_v:.1f}s {vw}x{vh}), skip")
        return None
    return path, meta, (dur_v, vw, vh)


def _find_music() -> Path | None:
    folder = ROOT / "assets" / "music"
    if folder.exists():
        for p in sorted(folder.glob("*.mp3")):
            return p
    return None


def render_video(pkg: ScriptPackage, voice: str, out_dir: Path, music_volume: float = 0.12) -> Path:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg belum terpasang. Install: https://ffmpeg.org/download.html "
                           "(Windows: winget install Gyan.FFmpeg)")
    width, height = CANVAS[pkg.mode]
    USED_CREDITS.clear()
    salt = uuid.uuid4().hex[:6]  # pola visual berbeda tiap render (anti repetitif)
    work = out_dir / "_work"
    work.mkdir(parents=True, exist_ok=True)

    clips, timings, cursor = [], [], 0.0
    moving_scenes = 0  # adegan dengan footage video asli (bukan foto statis)

    for i, sentence in enumerate(pkg.scenes):
        audio = synthesize(sentence, voice, work / f"scene_{i:03d}.mp3")
        dur = _duration_seconds(audio)
        timings.append((cursor, cursor + dur))
        cursor += dur

        kw = pick_keyword(sentence, pkg.topic)
        tag_map = {"fakta_unik": "FAKTA", "motivasi": "INSPIRASI",
                   "islami": "RENUNGAN", "self_improvement": "TIPS"}
        label = f"{tag_map.get(pkg.niche, 'VIDEO')} {i + 1}"
        clip = work / f"clip_{i:03d}.mp4"

        # Footage bergerak diutamakan: coba beberapa varian kandidat sebelum jatuh ke foto statis
        base_var = (int(salt, 16) + i) % 4
        stock_vid = None
        scene_start = time.monotonic()
        for off in (0, 1, 2):
            stock_vid = _try_stock_video(sentence, pkg.topic, pkg.niche, base_var + off)
            if stock_vid or time.monotonic() - scene_start > 180:
                break
            print(f"[stock-video] adegan {i + 1}: percobaan {off + 1} tanpa klip, coba varian kandidat lain")
        if stock_vid:
            # Footage video asli/animasi bergerak sesuai materi kalimat ini
            vpath, meta, (vdur, vw, vh) = stock_vid
            credit = (f"{meta.get('title', '')} oleh {meta.get('creator', '')} "
                      f"({meta.get('license', '')}) — {meta.get('source_url', '')}").strip()
            if credit and credit not in USED_CREDITS:
                USED_CREDITS.append(credit)
            moving_scenes += 1
            start = 0.0
            if vdur > dur + 4:
                span = vdur - dur - 1
                start = float(min(vdur * 0.25 + i * 4, span))  # hindari intro/logo di awal klip
            print(f"[stock-video] adegan {i + 1}: {str(meta.get('title', ''))[:45]!r} mulai {start:.0f}s")
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
                f"fps=30,eq=saturation=1.15:contrast=1.08:brightness=-0.06,"
                f"fade=t=in:st=0:d=0.18,fade=t=out:st={max(dur-0.3, 0)}:d=0.3,format=yuv420p"
            )
            _run(
                ["ffmpeg", "-y", "-stream_loop", "-1", "-ss", f"{start:.1f}", "-i", str(vpath),
                 "-i", str(audio),
                 "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=44100[a]",
                 "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
                 "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-c:a", "aac", "-b:a", "160k",
                 "-ar", "44100", "-ac", "2", str(clip)],
                f"adegan {i+1}/{len(pkg.scenes)} (video stok)",
            )
        else:
            print(f"[stock-video] PERINGATAN adegan {i + 1} jatuh ke foto statis (semua klip video gagal)")
            bg = make_background(width, height, f"{pkg.topic}-{i}-{salt}", kw, work / f"bg_{i:03d}.jpg",
                                 label=label, scene_text=sentence,
                                 prefer_icon=(pkg.niche == "islami"))
            total_frames = max(int(dur * 30), 1)
            # variasi gerak per adegan: zoom-in, zoom-out, pan-kanan, pan-kiri
            motions = [
                "z='min(zoom+0.0012,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
                "z='if(eq(on,1),1.3,max(zoom-0.0012,1))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
                f"z='1.12':x='(iw-iw/zoom)*on/{total_frames}':y='ih/2-(ih/zoom/2)'",
                f"z='1.12':x='(iw-iw/zoom)*(1-on/{total_frames})':y='ih/2-(ih/zoom/2)'",
            ]
            vf = (
                f"zoompan={motions[i % len(motions)]}:"
                f"d={total_frames}:s={width}x{height}:fps=30,"
                f"eq=saturation=1.08:contrast=1.05,"
                f"fade=t=in:st=0:d=0.18,fade=t=out:st={max(dur-0.3, 0)}:d=0.3,format=yuv420p"
            )
            _run(
                ["ffmpeg", "-y", "-loop", "1", "-i", str(bg), "-i", str(audio),
                 "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=44100[a]",
                 "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
                 "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-c:a", "aac", "-b:a", "160k",
                 "-ar", "44100", "-ac", "2", str(clip)],
                f"adegan {i+1}/{len(pkg.scenes)}",
            )
        clips.append(clip)

    print(f"[render] adegan bergerak (footage video asli): {moving_scenes}/{len(pkg.scenes)}")
    concat_list = work / "concat.txt"
    concat_list.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
    joined = work / "joined.mp4"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
          "-c", "copy", str(joined)], "menggabung adegan")

    ass = _make_ass(pkg.scenes, timings, pkg.mode, work / "subs.ass")
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_title = re.sub(r"[^\w\- ]+", "", pkg.title)[:60].strip() or "video"
    final = out_dir / f"{safe_title}.mp4"

    music = _find_music()
    ass_escaped = str(ass).replace("\\", "/").replace(":", "\\:")
    vf_sub = f"subtitles='{ass_escaped}'"
    if music:
        _run(
            ["ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", str(music),
             "-filter_complex",
             f"[0:v]{vf_sub}[v];[0:a]volume=1.0[voice];[1:a]volume={music_volume}[mus];"
             "[voice][mus]amix=inputs=2:duration=first:dropout_transition=0[mix];"
             "[mix]loudnorm=I=-14:TP=-1.5:LRA=11[a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)],
            "subtitle + musik latar",
        )
    else:
        _run(
            ["ffmpeg", "-y", "-i", str(joined),
             "-filter_complex", f"[0:v]{vf_sub}[v];[0:a]loudnorm=I=-14:TP=-1.5:LRA=11[a]",
             "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)],
            "subtitle + loudnorm",
        )
    if USED_CREDITS:
        (out_dir / "assets_used.json").write_text(
            json.dumps(USED_CREDITS, indent=2, ensure_ascii=False), encoding="utf-8")
    return final
