"""Generator judul, deskripsi, tag, thumbnail text, dan skrip adegan.

Prioritas: AI (OpenAI/Gemini bila API key ada) -> template orisinal bawaan.
Hasil selalu berupa narasi orisinal, bukan menyalin video orang lain.
"""
import json
import os
import random
import re
from dataclasses import asdict, dataclass, field

from .niches import NICHES


@dataclass
class ScriptPackage:
    niche: str
    mode: str
    topic: str
    title: str
    description: str
    tags: list = field(default_factory=list)
    scenes: list = field(default_factory=list)  # list[str] satu kalimat per adegan
    thumbnail_text: str = ""

    def to_dict(self):
        return asdict(self)


def _cap(s: str) -> str:
    return s[0].upper() + s[1:] if s else s


_TITLE_TEMPLATES = {
    "fakta_unik": [
        "Fakta Mengejutkan: {T}",
        "Kamu Baru Tahu Ini! {T}",
        "99% Orang Belum Tahu: {T}",
        "Sains Membuktikan: {T}",
        "Mitos atau Fakta? {T}",
        "Kenapa Bisa Begini? {T}",
        "Fakta Unik Hari Ini: {T}",
        "Ternyata... {T}",
        "Hal yang Jarang Diketahui: {T}",
        "{T} — Kamu Pasti Kaget",
    ],
    "motivasi": [
        "Kisah Inspiratif yang Mengubah Hidup: {T}",
        "Jangan Menyerah Sebelum Dengar Ini: {T}",
        "Dia Berhasil dari Nol: {T}",
        "Motivasi Pagi Ini: {T}",
        "Dari Nol Sampai Berhasil: {T}",
        "Pernah Diremehkan, Kini Bersinar: {T}",
        "Kisah {T} yang Menginspirasi",
        "Kisah Inspiratif: {T}",
        "Kalau Dia Bisa, Kamu Juga Bisa: {T}",
        "Perjalanan {T}",
    ],
    "islami": [
        "Kisah Penuh Hikmah: {T}",
        "Pelajaran Hidup dari {T}",
        "Masya Allah, Ini yang Terjadi pada {T}",
        "Renungan Hati: {T}",
        "Hikmah {T} yang Menenangkan",
        "Kisah {T} dan Pelajaran untuk Kita",
        "Ada Hikmah Besar di Balik {T}",
        "Cerita {T} yang Menggetarkan Hati",
        "Simak {T} Sampai Selesai",
        "Renungan: {T}",
    ],
    "self_improvement": [
        "1 Kebiasaan Kecil, Perubahan Besar: {T}",
        "Mulai Hari Ini: {T}",
        "Cara Praktis yang Benar-Benar Berhasil: {T}",
        "Versi Terbaik Dirimu Dimulai dari {T}",
        "Kebiasaan Kecil, Hasil Besar: {T}",
        "Berhenti Menunda, Mulai dari {T}",
        "Cara Simpel {T} yang Benar-Benar Berjalan",
        "Tips Praktis: {T}",
        "Ubah Hidupmu dengan {T}",
        "Rahasia Konsisten: {T}",
    ],
}


def _title_key(template: str) -> str:
    pre = template.split("{T}")[0].strip()
    return pre.lower() if pre else "__suffix__"


def _recent_title_keys(recent_titles, templates, topic: str) -> set:
    keys = set()
    for title in recent_titles or []:
        low = title.lower()
        for tpl in templates:
            pre = tpl.split("{T}")[0].strip()
            if pre and low.startswith(pre.lower()):
                keys.add(_title_key(tpl))
            elif not pre and low.startswith(topic.lower()[:20]):
                keys.add("__suffix__")
    return keys


def _cut100(s: str) -> str:
    s = (s or "").strip()
    if len(s) <= 100:
        return s
    return s[:100].rsplit(" ", 1)[0].rstrip(" :,-")


def _title_from_topic(topic: str, niche: str, recent_titles=None) -> str:
    templates = _TITLE_TEMPLATES.get(niche, _TITLE_TEMPLATES["fakta_unik"])
    avoid = _recent_title_keys(recent_titles, templates, topic)
    pool = [t for t in templates if _title_key(t) not in avoid] or templates
    t = random.choice(pool)
    return _cut100(t.format(T=_cap(topic)))


def _thumbnail_text(topic: str) -> str:
    words = re.sub(r"[^a-zA-Z0-9 ]", "", topic).split()
    keep = words[:4] if len(words) > 4 else words
    return " ".join(keep).upper()[:36]


def _fit_shorts_title(title: str) -> str:
    """Tambah #shorts tanpa memotong kata di tengah."""
    if "#shorts" in title.lower():
        return title[:100]
    base = title.strip()
    if len(base) + 8 <= 100:
        return base + " #shorts"
    cut = base[:91].rsplit(" ", 1)[0].rstrip(" :,-")
    return (cut + " #shorts")[:100]


def _first_key(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", (s or "").lower()).strip()[:25]


_ELABORATIONS = [
    "Bayangkan bagaimana rasanya mempraktikkan hal ini dalam keseharianmu sendiri.",
    "Hal kecil yang dilakukan berulang-ulang lama-lama memberi hasil yang berbeda.",
    "Tidak perlu terburu-buru; yang terpenting arahnya jelas dan langkahnya konsisten.",
    "Banyak orang meremehkan prosesnya di awal, padahal di situlah perubahan terjadi.",
    "Kalau hari ini belum terasa hasilnya, bukan berarti usahamu sia-sia.",
    "Tapi tunggu — bagian terakhirnya justru yang paling menarik.",
    "Nah, ini yang bikin banyak orang terkejut di bagian akhir.",
]

_DISCLAIMERS = {
    "fakta_unik": "Catatan: ringkasan edukasi umum dari berbagai sumber terpercaya, bukan nasihat medis atau profesional khusus.",
    "motivasi": "Catatan: kisah inspiratif untuk motivasi; detail setiap kisah dapat berbeda menurut versi yang beredar.",
    "islami": "Catatan: renungan keagamaan umum; untuk kepastian dalil, rujuk Al-Qur'an, hadis sahih, dan ustadz setempat.",
    "self_improvement": "Catatan: tips edukasi umum; sesuaikan dengan kondisi pribadi dan konsultasikan ke profesional bila diperlukan.",
}


def template_script(niche: str, mode: str, topic: str | None = None,
                    avoid_topics: set[str] | None = None,
                    recent_titles=None, recent_hooks=None, recent_closings=None) -> ScriptPackage:
    data = NICHES[niche]
    if not topic:
        pool = [t for t in data["topics"] if t not in (avoid_topics or set())] or data["topics"]
        topic = random.choice(pool)
    # Hook wajib menyebut topik agar visual adegan pertama relevan dengan materi,
    # dan hindari pembuka/penutup yang sama dengan video-video terakhir (anti repetitif)
    hooks_pool = [h for h in data["hooks"] if "{topic" in h] or data["hooks"]
    rendered_hooks = [h.format(topic=topic, topic_cap=_cap(topic)) for h in hooks_pool]
    recent_hk = {_first_key(h) for h in (recent_hooks or [])}
    fresh_hooks = [h for h in rendered_hooks if _first_key(h) not in recent_hk] or rendered_hooks
    hook = random.choice(fresh_hooks)
    def _fmt(s: str) -> str:
        return s.format(topic=topic, topic_cap=_cap(topic)) if "{topic" in s else s

    shuffled = random.sample([_fmt(m) for m in data["middles"]], k=len(data["middles"]))
    recent_cl = {_first_key(c) for c in (recent_closings or [])}
    fresh_closings = [c for c in data["closings"] if _first_key(c) not in recent_cl] or data["closings"]
    closing = random.choice(fresh_closings)

    if mode == "shorts":
        # Target ±40-48 detik (≥30 detik wajib; zona retensi terbaik Shorts 30-45s):
        # isi adegan sampai ~90-115 kata (TTS terukur ±2,2 kata/detik).
        scenes = [hook]
        words = len(hook.split())
        for m in shuffled:
            mw = len(m.split())
            if words >= 92:
                break
            if words + mw > 118 and words >= 72:
                continue
            scenes.append(m)
            words += mw
        elab = random.sample(_ELABORATIONS, k=len(_ELABORATIONS))
        ei = 0
        while words < 80 and ei < len(elab):
            scenes.append(elab[ei])
            words += len(elab[ei].split())
            ei += 1
        scenes.append(closing)
    else:
        scenes = [
            hook,
            f"Hari ini kita bahas tentang {topic}. Duduk yang nyaman, karena ceritanya menarik banget.",
            *shuffled[:10],
        ]
        words = sum(len(s.split()) for s in scenes)
        elab = random.sample(_ELABORATIONS, k=len(_ELABORATIONS))
        ei = 0
        while words < 210 and ei < len(elab):
            scenes.append(elab[ei])
            words += len(elab[ei].split())
            ei += 1
        scenes += [
            "Intinya sederhana tapi dalam: konsistensi dan niat baik selalu mengalahkan bakat yang malas.",
            closing,
        ]

    title = _title_from_topic(topic, niche, recent_titles=recent_titles)
    if mode == "shorts":
        title = _fit_shorts_title(title)

    desc_lines = [
        scenes[0],
        "",
        f"Topik: {_cap(topic)}",
        "",
        "Video ini dibuat dengan narasi orisinal untuk tujuan edukasi dan inspirasi.",
        "Tonton sampai habis dan tulis pendapatmu di komentar.",
        _DISCLAIMERS.get(niche, ""),
        "",
        " ".join(data["hashtags"]),
    ]
    tags = [w.strip("#") for w in data["hashtags"]] + [
        t for t in re.findall(r"[a-zA-Z]{4,}", topic.lower())[:6]
    ]

    return ScriptPackage(
        niche=niche,
        mode=mode,
        topic=topic,
        title=title,
        description="\n".join(desc_lines),
        tags=list(dict.fromkeys(tags)),
        scenes=scenes,
        thumbnail_text=_thumbnail_text(topic),
    )


# ---------------------------------------------------------------- AI opsional
def _ai_script(niche: str, mode: str, topic: str | None, cfg: dict) -> ScriptPackage | None:
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not openai_key and not gemini_key:
        return None

    data = NICHES[niche]
    topic_hint = topic or random.choice(data["topics"])
    dur = "35-48 detik (6-8 kalimat, total 90-115 kata)" if mode == "shorts" else "3-6 menit (12-20 kalimat)"
    prompt = (
        f"Buat skrip YouTube Bahasa Indonesia yang AMAN advertiser-friendly dan orisinal "
        f"untuk niche {data['label']}, topik: {topic_hint}. Durasi target {dur}. "
        "Kembalikan HANYA JSON valid dengan kunci: title (maks 90 karakter, tanpa clickbait menipu), "
        "description (120-200 kata + 3-5 hashtag relevan), tags (array 8-12 string), "
        "thumbnail_text (maks 4 kata besar), scenes (array kalimat narasi, satu kalimat per adegan, "
        "kalimat pertama HARUS hook kuat 3 detik pertama, kalimat terakhir ajakan komentar yang sopan). "
        "Jangan menyalin teks dari sumber manapun; tulis ulang dengan kata-kata sendiri. "
        "Hindari klaim medis berlebihan, hoaks, dan janji palsu."
    )

    try:
        import requests

        if openai_key:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                json={
                    "model": cfg.get("openai_model", "gpt-4o-mini"),
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.85,
                },
                timeout=90,
            )
            resp.raise_for_status()
            payload = json.loads(resp.json()["choices"][0]["message"]["content"])
        else:
            resp = requests.post(
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{cfg.get('gemini_model', 'gemini-2.0-flash')}:generateContent?key={gemini_key}",
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=90,
            )
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            payload = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    except Exception as exc:  # API gagal -> fallback template, jangan crash
        print(f"[script_gen] AI gagal ({exc}), memakai template bawaan.")
        return None

    scenes = [str(s).strip() for s in payload.get("scenes", []) if str(s).strip()]
    if len(scenes) < 3:
        return None
    title = _cut100(str(payload.get("title", "")))
    if mode == "shorts" and "#shorts" not in title.lower():
        title = _fit_shorts_title(title)
    return ScriptPackage(
        niche=niche,
        mode=mode,
        topic=topic_hint,
        title=title,
        description=(str(payload.get("description", "")).rstrip()
                     + "\n\nCatatan: " + _DISCLAIMERS.get(niche, ""))[:1000],
        tags=[str(t) for t in payload.get("tags", [])][:15],
        scenes=scenes,
        thumbnail_text=str(payload.get("thumbnail_text", ""))[:40].upper(),
    )


def generate_script(niche: str, mode: str, topic: str | None = None, cfg: dict | None = None,
                    avoid_topics: set[str] | None = None,
                    recent_titles=None, recent_hooks=None, recent_closings=None) -> ScriptPackage:
    if niche not in NICHES:
        raise ValueError(f"Niche tidak dikenal: {niche}. Pilihan: {', '.join(NICHES)}")
    cfg = cfg or {}
    pkg = _ai_script(niche, mode, topic, cfg)
    return pkg or template_script(niche, mode, topic, avoid_topics=avoid_topics,
                                   recent_titles=recent_titles, recent_hooks=recent_hooks,
                                   recent_closings=recent_closings)
