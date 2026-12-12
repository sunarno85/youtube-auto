"""Upload video salat v3 yang tertunda kuota, publikasikan, lalu hapus versi lama.

Dijalankan otomatis oleh proses terjadwal pukul 15:05 WIB (setelah reset
kuota upload harian 00:00 Pacific). Log: output/salat-upload.log
"""
from yt_auto.pipeline import upload_existing
from yt_auto.uploader import _with_retry, publish_video

FOLDER = r"output\islami_shorts_20261212_122126"
OLD_ID = "aW1jY4q4hr0"


def main():
    vid = upload_existing(FOLDER, privacy="private")
    print(f"[salat] terunggah (private): https://youtu.be/{vid}")
    publish_video(vid, "public")
    print(f"[salat] terbit: https://youtu.be/{vid}")

    def _del(yt):
        yt.videos().delete(id=OLD_ID).execute()
        print(f"[salat] versi lama {OLD_ID} terhapus")

    _with_retry(_del)


if __name__ == "__main__":
    main()
