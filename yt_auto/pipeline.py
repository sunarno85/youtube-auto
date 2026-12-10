"""Orkestrasi: skrip -> video -> thumbnail -> (opsional) upload. Dipakai CLI & GUI."""
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from .config import ROOT, load_config
from .script_gen import generate_script
from .uploader import upload_video
from .video_maker import render_video
from .visuals import make_thumbnail

OUTPUT = ROOT / "output"


def run_one(niche=None, mode=None, topic=None, voice=None, privacy=None,
            do_upload=False, log=print) -> dict:
    cfg = load_config()
    niche = niche or cfg["niche"]
    mode = mode or cfg["mode"]
    voice = voice or cfg["voice"]
    privacy = privacy or cfg["privacy"]

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = OUTPUT / f"{niche}_{mode}_{stamp}"

    log(f"[1/4] Membuat skrip niche={niche} mode={mode} topik={topic or '(acak)'}")
    pkg = generate_script(niche, mode, topic, cfg)
    (out_dir).mkdir(parents=True, exist_ok=True)
    (out_dir / "script.json").write_text(
        json.dumps(pkg.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"      Judul: {pkg.title}")

    log("[2/4] Merender video (TTS + visual + subtitle)...")
    video = render_video(pkg, voice, out_dir, float(cfg.get("music_volume", 0.12)))
    log(f"      Video: {video}")

    log("[3/4] Membuat thumbnail...")
    thumb = make_thumbnail(pkg.thumbnail_text or pkg.topic, pkg.topic,
                             out_dir / "thumbnail.jpg", cfg.get("channel_name", ""))

    result = {"video": str(video), "thumbnail": str(thumb), "script": pkg.to_dict(),
              "video_id": None}
    if do_upload:
        log(f"[4/4] Mengunggah ke YouTube (privasi={privacy})...")
        result["video_id"] = upload_video(video, pkg, privacy, thumb, log=log)
    else:
        log("[4/4] Upload dilewati. Video siap di folder output/.")
    return result


def run_loop(times: list[str], niche=None, mode=None, voice=None, privacy="private",
             log=print, should_stop=None):
    """Scheduler sederhana: buat+upload 1 video pada tiap jam di daftar `times` (HH:MM)."""
    log(f"[scheduler] Aktif pukul: {', '.join(times)} (privasi={privacy})")
    done_today = set()
    while True:
        if should_stop and should_stop():
            log("[scheduler] Berhenti.")
            return
        now = datetime.now()
        hhmm = now.strftime("%H:%M")
        key = f"{now.date()}_{hhmm}"
        if hhmm in times and key not in done_today:
            done_today.add(key)
            try:
                run_one(niche=niche, mode=mode, voice=voice, privacy=privacy,
                        do_upload=True, log=log)
            except Exception as exc:
                log(f"[scheduler] Gagal: {exc}")
        # bersihkan penanda kemarin
        done_today = {k for k in done_today if k.startswith(str(now.date()))}
        time.sleep(15)
