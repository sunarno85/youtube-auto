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
                 "hook": pkg.scenes[0] if pkg.scenes else "",
                 "closing": pkg.scenes[-1] if pkg.scenes else "",
                 "video_id": video_id})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(hist[-200:], indent=2, ensure_ascii=False), encoding="utf-8")


import re as _re

_RISKY_PATTERNS = [
    (r"\b(pasti kaya|kaya mendadak|garansi 100|uang instan|cepat kaya|dijamin berhasil)\b", "janji hasil instan"),
    (r"\b(menyembuhkan|sembuh total|obat mujarab|tanpa minum obat)\b", "klaim penyembuhan medis"),
    (r"\b(anjir|anjing|bangsat|bajingan|kampret|sialan|tolol|fuck|shit|bitch)\b", "kata kasar"),
]


def safety_violations(pkg) -> list:
    """Deteksi konten berisiko demonetisasi/pelanggaran pada judul+naskah."""
    text = (pkg.title + " " + pkg.description + " " + " ".join(pkg.scenes)).lower()
    out = []
    for pat, label in _RISKY_PATTERNS:
        if _re.search(pat, text):
            out.append(label)
    if pkg.title.count("!") > 2:
        out.append("tanda seru berlebihan di judul")
    words = [w for w in _re.findall(r"[A-Za-z]+", pkg.title) if len(w) > 2]
    if len(words) >= 4 and sum(1 for w in words if w.isupper()) / len(words) > 0.6:
        out.append("judul huruf besar berlebihan")
    return out


def _append_credits(pkg, folder) -> None:
    """Sertakan kredit lisensi aset (CC-BY) ke deskripsi sebelum upload."""
    f = Path(folder) / "assets_used.json"
    if not f.exists():
        return
    try:
        credits = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return
    if credits:
        pkg.description = (pkg.description.rstrip()
                           + "\n\nIlustrasi (Openverse):\n"
                           + "\n".join(f"- {c}" for c in credits))[:5000]


def _probe_duration(path) -> float:
    import subprocess

    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=60, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def _qa_frame(video_path: Path) -> float:
    """Gerbang kualitas: frame di detik ke-1 tidak boleh hitam/putih kosong."""
    import subprocess

    from PIL import Image

    qa = video_path.parent / "_qa.jpg"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", str(video_path),
                    "-frames:v", "1", str(qa)], check=True, capture_output=True, timeout=60)
    px = list(Image.open(qa).convert("L").resize((72, 128)).getdata())
    mean = sum(px) / len(px)
    if mean < 4 or mean > 252:
        raise RuntimeError(f"QA frame gagal (luminance {mean:.0f}): video gelap/terang kosong, upload dibatalkan")
    return mean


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
    recent = _load_history()[-30:]
    recent_topics = {h.get("topic") for h in recent} if not topic else None
    pkg = generate_script(niche, mode, topic, cfg, avoid_topics=recent_topics,
                          recent_titles=[h.get("title", "") for h in recent],
                          recent_hooks=[h.get("hook", "") for h in recent],
                          recent_closings=[h.get("closing", "") for h in recent])
    (out_dir).mkdir(parents=True, exist_ok=True)
    (out_dir / "script.json").write_text(
        json.dumps(pkg.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"      Judul: {pkg.title}")
    violations = safety_violations(pkg)
    if violations:
        log(f"      [SAFETY] pelanggaran terdeteksi: {violations} -> paksa private, publish otomatis dibatalkan")
        if privacy == "public":
            privacy = "private"

    log("[2/4] Merender video (TTS + visual + subtitle)...")
    video = render_video(pkg, voice, out_dir, float(cfg.get("music_volume", 0.12)))
    log(f"      Video: {video}")
    log(f"      QA frame: luminance {_qa_frame(Path(video)):.0f} (OK)")
    dur = _probe_duration(Path(video))
    if dur < 30:
        if do_upload:
            raise RuntimeError(f"Durasi video {dur:.0f}s < 30 detik - upload dibatalkan")
        log(f"      [DURASI] {dur:.0f}s <30s (hanya generate, tidak diupload)")

    log("[3/4] Membuat thumbnail...")
    thumb = make_thumbnail(pkg.thumbnail_text or pkg.topic, pkg.topic,
                             out_dir / "thumbnail.jpg", cfg.get("channel_name", ""), use_photo=True)

    result = {"video": str(video), "thumbnail": str(thumb), "script": pkg.to_dict(),
              "video_id": None, "safety_violations": violations, "duration": round(dur, 1)}
    if do_upload:
        _append_credits(pkg, out_dir)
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
    _append_credits(pkg, folder)
    videos = sorted(folder.glob("*.mp4"))
    if not videos:
        raise RuntimeError(f"Tidak ada .mp4 di {folder}")
    dur = _probe_duration(videos[0])
    if dur < 30:
        raise RuntimeError(f"Durasi video {dur:.0f}s < 30 detik - upload ditolak")
    thumb = folder / "thumbnail.jpg"
    vid = upload_video(videos[0], pkg, privacy or load_config()["privacy"],
                       thumb if thumb.exists() else None, log=log)
    _record_history(pkg, vid)
    return vid


def run_loop(times: list[str], niche=None, mode=None, voice=None, privacy="private",
             log=print, should_stop=None, publish_after: bool = False, calendar_file=None):
    """Scheduler: buat+upload 1 video pada tiap slot.

    Bila ada kalender (output/konten-30-hari.json dari buat_kalender.py), slot
    memakai niche+topik dari kalender pada menit yang tepat; slot lain memakai
    niche default. publish_after=True: upload private itu langsung dipublikasikan.
    """
    cal_path = Path(calendar_file) if calendar_file else OUTPUT / "konten-30-hari.json"
    calendar: list = []
    if cal_path.exists():
        try:
            calendar = json.loads(cal_path.read_text(encoding="utf-8"))
        except Exception:
            calendar = []
    log(f"[scheduler] Aktif pukul: {', '.join(times)} (privasi={privacy}, publish_otomatis={publish_after})")
    if calendar:
        log(f"[scheduler] Kalender aktif: {len(calendar)} slot "
            f"{calendar[0].get('datetime')} s.d. {calendar[-1].get('datetime')}")
    done_today = set()
    while True:
        if should_stop and should_stop():
            log("[scheduler] Berhenti.")
            return
        now = datetime.now()
        hhmm = now.strftime("%H:%M")
        now_str = now.strftime("%Y-%m-%d %H:%M")
        due = next((e for e in calendar if e.get("datetime") == now_str), None)
        slot_key = due["datetime"] if due else f"{now.date()}_{hhmm}"
        if (due or hhmm in times) and slot_key not in done_today:
            done_today.add(slot_key)
            # Klaim slot secara atomik: cegah dobel bila beberapa proses scheduler menyala
            claim_dir = OUTPUT / "slot-claims"
            claim_dir.mkdir(parents=True, exist_ok=True)
            claim = claim_dir / (slot_key.replace(":", "").replace(" ", "_") + ".claim")
            try:
                with open(claim, "x", encoding="utf-8") as f:
                    f.write(datetime.now().isoformat(timespec="seconds"))
            except FileExistsError:
                log(f"[scheduler] Slot {slot_key} sudah diklaim proses lain, lewati.")
                time.sleep(15)
                continue
            try:
                res = run_one(niche=(due or {}).get("niche") or niche,
                              mode=(due or {}).get("mode") or mode,
                              topic=(due or {}).get("topic"),
                              voice=voice, privacy=privacy,
                              do_upload=True, log=log)
                if publish_after and res.get("video_id") and not res.get("safety_violations"):
                    publish_video(res["video_id"], "public", log=log)
                elif res.get("safety_violations"):
                    log(f"[scheduler] Publish otomatis DIBATALKAN (safety) untuk {res.get('video_id')}")
            except Exception as exc:
                log(f"[scheduler] Gagal: {exc}")
        # bersihkan penanda kemarin
        done_today = {k for k in done_today if k.startswith(str(now.date()))}
        time.sleep(15)
