import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"

DEFAULTS = {
    "channel_name": "FaktaPintarID",
    "niche": "fakta_unik",
    "mode": "shorts",
    "voice": "id-ID-ArdiNeural",
    "privacy": "private",
    "category_id": "27",
    "language": "id",
    "openai_model": "gpt-4o-mini",
    "gemini_model": "gemini-2.0-flash",
    "music_volume": 0.12,
    "schedule": ["07:00", "12:00", "19:00"],
}

VOICES = {
    "Pria - Ardi": "id-ID-ArdiNeural",
    "Wanita - Gadis": "id-ID-GadisNeural",
}


def load_env() -> None:
    """Baca file .env sederhana (KEY=VALUE) tanpa dependency tambahan."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_config() -> dict:
    load_env()
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
