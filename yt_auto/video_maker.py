"""Render video dengan FFmpeg: gambar latar bergerak (Ken Burns) + voice + subtitle ASS.

Alur per adegan: 1 kalimat -> TTS mp3 -> durasi via ffprobe -> klip video zoompan.
Semua klip digabung, subtitle dibakar (burn-in) agar aman tanpa file terpisah.
Bila ada file musik di assets/music/*.mp3, musik diputar pelan di bawah suara.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

from .config import ROOT
from .script_gen import ScriptPackage
from .tts import synthesize
from .visuals import make_background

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


def _make_ass(scenes: list, timings: list, mode: str, out: Path) -> Path:
    play_res = "1080x1920" if mode == "shorts" else "1920x1080"
    font_size = 54 if mode == "shorts" else 42
    margin_v = 130 if mode == "shorts" else 60
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res.split('x')[0]}
PlayResY: {play_res.split('x')[1]}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{font_size},&H00FFFFFF,&H0000FFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for text, (start, end) in zip(scenes, timings):
        clean = text.replace("\n", " ").strip()
        lines.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{{\\b1}}{_wrap(clean)}")
    out.write_text(header + "\n".join(lines), encoding="utf-8")
    return out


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
    work = out_dir / "_work"
    work.mkdir(parents=True, exist_ok=True)

    clips, timings, cursor = [], [], 0.0
    keywords = [re.findall(r"[A-Za-z]{4,}", s) for s in pkg.scenes]

    for i, sentence in enumerate(pkg.scenes):
        audio = synthesize(sentence, voice, work / f"scene_{i:03d}.mp3")
        dur = _duration_seconds(audio)
        timings.append((cursor, cursor + dur))
        cursor += dur

        kw = keywords[i][0].upper() if keywords[i] else ""
        bg = make_background(width, height, f"{pkg.topic}-{i}", kw, work / f"bg_{i:03d}.jpg")

        clip = work / f"clip_{i:03d}.mp4"
        total_frames = max(int(dur * 30), 1)
        vf = (
            f"scale={width*2}:{height*2},"
            f"zoompan=z='min(zoom+0.0012,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={total_frames}:s={width}x{height}:fps=30,"
            f"fade=t=in:st=0:d=0.25,fade=t=out:st={max(dur-0.3, 0)}:d=0.3,format=yuv420p"
        )
        _run(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(bg), "-i", str(audio),
             "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=44100[a]",
             "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
             "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "160k",
             "-ar", "44100", "-ac", "2", str(clip)],
            f"adegan {i+1}/{len(pkg.scenes)}",
        )
        clips.append(clip)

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
             "[voice][mus]amix=inputs=2:duration=first:dropout_transition=0[a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)],
            "subtitle + musik latar",
        )
    else:
        _run(
            ["ffmpeg", "-y", "-i", str(joined),
             "-vf", vf_sub, "-c:v", "libx264", "-preset", "medium",
             "-c:a", "copy", "-movflags", "+faststart", str(final)],
            "membakar subtitle",
        )
    return final
