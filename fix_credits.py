"""Audit + perbaikan video lama: kredit lisensi CC-BY di deskripsi & deklarasi sintetis.

Jalankan sekali (idempotent):  py fix_credits.py
"""
import json

from yt_auto.pipeline import OUTPUT, _load_history
from yt_auto.uploader import _with_retry, _youtube_service


def _folder_for(record: dict):
    for sf in sorted(OUTPUT.glob("*/script.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(sf.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data.get("title") == record.get("title"):
            return sf.parent
    return None


def main():
    records = [h for h in _load_history() if h.get("video_id")]
    seen = set()
    fixed = checked = 0
    for rec in records:
        vid = rec["video_id"]
        if vid in seen:
            continue
        seen.add(vid)
        checked += 1
        folder = _folder_for(rec)
        credits = []
        if folder and (folder / "assets_used.json").exists():
            try:
                credits = json.loads((folder / "assets_used.json").read_text(encoding="utf-8"))
            except Exception:
                credits = []
        by_credits = [c for c in credits if "(by" in c.lower()]

        def _do(yt, vid=vid, by_credits=by_credits):
            cur = yt.videos().list(part="snippet,status", id=vid).execute()
            if not cur.get("items"):
                return f"{vid}: TIDAK DITEMUKAN"
            item = cur["items"][0]
            sn, st = item["snippet"], item["status"]
            desc = sn.get("description", "")
            need_credits = bool(by_credits) and "Ilustrasi (Openverse)" not in desc
            need_synth = st.get("containsSyntheticMedia") is not True
            if not need_credits and not need_synth:
                return f"{vid}: OK (privacy={st.get('privacyStatus')}, sintetis={st.get('containsSyntheticMedia')})"
            new_desc = desc
            if need_credits:
                new_desc = (desc.rstrip() + "\n\nIlustrasi (Openverse):\n"
                            + "\n".join(f"- {c}" for c in by_credits))[:5000]
            body = {
                "id": vid,
                "snippet": {
                    "title": sn.get("title", ""),
                    "description": new_desc,
                    "tags": sn.get("tags", []),
                    "categoryId": sn.get("categoryId", "27"),
                    "defaultLanguage": sn.get("defaultLanguage", "id"),
                },
                "status": {
                    "privacyStatus": st.get("privacyStatus", "private"),
                    "selfDeclaredMadeForKids": bool(st.get("madeForKids", False)),
                    "containsSyntheticMedia": True,
                },
            }
            yt.videos().update(part="snippet,status", body=body).execute()
            return f"{vid}: DIPERBAIKI (kredit={need_credits}, sintetis={need_synth})"

        try:
            msg = _with_retry(_do)
            print(msg)
            if msg and "DIPERBAIKI" in msg:
                fixed += 1
        except Exception as exc:
            print(f"{vid}: GAGAL {exc.__class__.__name__} {str(exc)[:150]}")
    print(f"\nDiperiksa {checked} video, diperbaiki {fixed}.")


if __name__ == "__main__":
    main()
