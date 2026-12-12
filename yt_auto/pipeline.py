"""Orkestrasi: skrip -> video -> thumbnail -> (opsional) upload. Dipakai CLI & GUI."""
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from .config import ROOT, load_config
from .script_gen import ScriptPackage, generate_script
from .uploader import publish_video, upload_video
from .video_maker import render_video
from .visuals import make_thumbnail

OUTPUT = ROOT / "output"
HISTORY_FILE = OUTPUT / "history.json"


def _load_history() -> list:
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _record_history(pkg, video_id=None) -> None:
    """Catat topik terpakai agar video berikutnya tidak mengulang (anti massal-identik)."""
    hist = _load_history()
    hist.append({"ts": datetime.now().isoformat(timespec="seconds"),
                 "niche": pkg.niche, "topic": pkg.topic, "title": pkg.title,
                 "video_id": video_id})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(hist[-200:], indent=2, ensure_ascii=False), encoding="utf-8")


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
    recent_topics = {h.get("topic") for h in _load_history()[-30:]} if not topic else None
    pkg = generate_script(niche, mode, topic, cfg, avoid_topics=recent_topics)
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
    _record_history(pkg, result.get("video_id"))
    return result


def upload_existing(folder: str | Path, privacy: str | None = None, log=print) -> str:
    """Upload video yang sudah dirender di folder output (tanpa render ulang)."""
    folder = Path(folder)
    if not folder.is_absolute():
        folder = ROOT / folder
    pkg = ScriptPackage(**json.loads((folder / "script.json").read_text(encoding="utf-8")))
    credits_file = folder / "assets_used.json"
    if credits_file.exists():
        try:
            credits = json.loads(credits_file.read_text(encoding="utf-8"))
            if credits:
                pkg.description = (pkg.description.rstrip()
                                   + "\n\nIlustrasi (Openverse):\n"
                                   + "\n".join(f"- {c}" for c in credits))[:5000]
        except Exception:
            pass
    videos = sorted(folder.glob("*.mp4"))
    if not videos:
        raise RuntimeError(f"Tidak ada .mp4 di {folder}")
    thumb = folder / "thumbnail.jpg"
    vid = upload_video(videos[0], pkg, privacy or load_config()["privacy"],
                       thumb if thumb.exists() else None, log=log)
    _record_history(pkg, vid)
    return vid


def run_loop(times: list[str], niche=None, mode=None, voice=None, privacy="private",
             log=print, should_stop=None, publish_after: bool = False):
    """Scheduler sederhana: buat+upload 1 video pada tiap jam di daftar `times` (HH:MM).

    publish_after=True: setelah upload private berhasil, video langsung
    dipublikasikan (mode publik penuh untuk jadwal harian).
    """
    log(f"[scheduler] Aktif pukul: {', '.join(times)} (privasi={privacy}, publish_otomatis={publish_after})")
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
                res = run_one(niche=niche, mode=mode, voice=voice, privacy=privacy,
                              do_upload=True, log=log)
                if publish_after and res.get("video_id"):
                    publish_video(res["video_id"], "public", log=log)
            except Exception as exc:
                log(f"[scheduler] Gagal: {exc}")
        # bersihkan penanda kemarin
        done_today = {k for k in done_today if k.startswith(str(now.date()))}
        time.sleep(15)
