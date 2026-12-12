"""Text-to-Speech Bahasa Indonesia memakai edge-tts (gratis, tanpa API key)."""
import asyncio
from pathlib import Path


async def _synth(text: str, voice: str, out: Path) -> None:
    import edge_tts

    await edge_tts.Communicate(text, voice).save(str(out))


def synthesize(text: str, voice: str, out_path: str | Path, retries: int = 6) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            asyncio.run(_synth(text, voice, out))
            if out.exists() and out.stat().st_size >= 1024:
                return out
            raise RuntimeError(f"TTS menghasilkan audio kosong: {out}")
        except Exception as exc:  # koneksi edge-tts tidak stabil -> coba lagi
            last_exc = exc
            if attempt < retries:
                print(f"[tts] percobaan {attempt} gagal ({exc}), ulangi...")
                import time

                time.sleep(4 * attempt)
    raise RuntimeError(f"TTS gagal setelah {retries}x coba: {last_exc}")
