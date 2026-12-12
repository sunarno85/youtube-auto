"""Buat kalender konten 30 hari ke depan (90 slot) untuk scheduler.

Jalankan:  py buat_kalender.py
Keluaran:  output/konten-30-hari.json — dibaca otomatis oleh
           `py cli.py schedule --privacy private --publish` (pipeline.run_loop).
Topik diambil dari bank niche (yt_auto/niches.py), diacak per niche dan
didaur ulang bila habis (tanpa pengulangan langsung berurutan).
"""
import json
import random
from datetime import date, timedelta

from yt_auto.niches import NICHES
from yt_auto.pipeline import OUTPUT

TIMES = ["07:00", "12:00", "19:00"]
# Pola 10 slot berulang (fakta 40%, islami/motivasi/self-improvement 20% masing-masing)
PATTERN = ["fakta_unik", "fakta_unik", "islami", "motivasi", "self_improvement",
           "fakta_unik", "motivasi", "islami", "fakta_unik", "self_improvement"]


def main():
    rng = random.Random(42)
    decks: dict[str, list] = {}
    last_used: dict[str, str] = {}

    from yt_auto.pipeline import _load_history

    recent = {h.get("topic") for h in _load_history()[-30:]}

    def next_topic(niche: str) -> str:
        deck = decks.get(niche) or []
        if not deck:
            pool = [t for t in NICHES[niche]["topics"] if t not in recent] or list(NICHES[niche]["topics"])
            deck = list(pool)
            rng.shuffle(deck)
            if deck and deck[0] == last_used.get(niche):
                deck = deck[1:] + deck[:1]
        topic = deck.pop()
        decks[niche] = deck
        last_used[niche] = topic
        return topic

    start = date.today() + timedelta(days=1)
    calendar = []
    for d in range(30):
        day = start + timedelta(days=d)
        for slot in TIMES:
            i = len(calendar)
            niche = PATTERN[i % len(PATTERN)]
            calendar.append({
                "datetime": f"{day.isoformat()} {slot}",
                "niche": niche,
                "mode": "shorts",
                "topic": next_topic(niche),
            })

    OUTPUT.mkdir(parents=True, exist_ok=True)
    out = OUTPUT / "konten-30-hari.json"
    out.write_text(json.dumps(calendar, indent=2, ensure_ascii=False), encoding="utf-8")

    from collections import Counter

    counts = Counter(e["niche"] for e in calendar)
    print(f"Kalender dibuat: {out}")
    print(f"Periode: {calendar[0]['datetime']} s.d. {calendar[-1]['datetime']} ({len(calendar)} slot)")
    for niche, n in sorted(counts.items()):
        print(f"  {niche}: {n} video")
    print("6 slot pertama:")
    for e in calendar[:6]:
        print(f"  {e['datetime']}  {e['niche']:<18} {e['topic'][:55]}")


if __name__ == "__main__":
    main()
