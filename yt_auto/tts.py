"""Text-to-Speech Bahasa Indonesia memakai edge-tts (gratis, tanpa API key)."""
import asyncio
from pathlib import Path


async def _synth(text: str, voice: str, out: Path) -> None:
    import edge_tts

    await edge_tts.Communicate(text, voice).save(str(out))


def synthesize(text: str, voice: str, out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_synth(text, voice, out))
    if not out.exists() or out.stat().st_size < 1024:
        raise RuntimeError(f"TTS gagal menghasilkan audio: {out}")
    return out
