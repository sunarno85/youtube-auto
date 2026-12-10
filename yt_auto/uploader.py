"""Upload otomatis ke YouTube via YouTube Data API v3 (OAuth2 desktop).

Persiapan sekali saja (detail di README.md):
1. Buat project di Google Cloud Console, aktifkan "YouTube Data API v3".
2. Buat kredensial OAuth 2.0 tipe "Desktop app" -> unduh client_secrets.json.
3. Taruh client_secrets.json di folder aplikasi, jalankan upload pertama.
   Browser akan terbuka untuk login & izinkan akses -> token.json tersimpan,
   upload berikutnya tidak perlu login lagi.
"""
from pathlib import Path

from .config import ROOT
from .niches import NICHES
from .script_gen import ScriptPackage

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CLIENT_SECRETS = ROOT / "client_secrets.json"
TOKEN = ROOT / "token.json"


def _install_token_retry() -> None:
    """Retry otomatis khusus POST oauth2.googleapis.com/token.

    Jaringan pengguna tidak stabil: connect ke endpoint token sering timeout
    padahal permintaan belum sampai server, jadi kode otorisasi aman diulang
    (kode baru terpakai setelah server benar-benar menerimanya).
    """
    import time

    import requests

    if getattr(requests.Session.request, "_yt_retry", False):
        return
    orig = requests.Session.request

    def patched(self, *args, **kwargs):
        url = kwargs.get("url", "")
        if not url and len(args) >= 2:
            url = args[1]
        if "oauth2.googleapis.com/token" not in str(url):
            return orig(self, *args, **kwargs)
        kwargs.setdefault("timeout", 20)
        for attempt in range(6):
            try:
                return orig(self, *args, **kwargs)
            except (requests.exceptions.ConnectTimeout,
                    requests.exceptions.ConnectionError,
                    requests.exceptions.ReadTimeout):
                if attempt == 5:
                    raise
                print("[auth] endpoint token timeout, retry...")
                time.sleep(1)

    patched._yt_retry = True  # type: ignore[attr-defined]
    requests.Session.request = patched


def _youtube_service():
    _install_token_retry()
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as e:
        raise RuntimeError("Dependency Google belum terpasang. Jalankan: py -m pip install -r requirements.txt") from e

    creds = None
    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception:
            creds = None  # token kedaluwarsa (umum di mode Testing) -> login ulang di bawah
    if not creds or not creds.valid:
        if not CLIENT_SECRETS.exists():
            raise FileNotFoundError(
                "client_secrets.json tidak ditemukan. Ikuti langkah Google Cloud "
                "di README.md bagian 'Aktifkan Auto-Upload'."
            )
        # Jaringan tidak stabil: tukar kode->token bisa timeout. Ulangi login s.d. 3x.
        last_exc = None
        for attempt in range(3):
            try:
                flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
                creds = flow.run_local_server(port=0)
                break
            except Exception as exc:
                last_exc = exc
                if attempt < 2:
                    print(f"[auth] login gagal ({exc.__class__.__name__}), coba lagi...")
        if creds is None:
            raise RuntimeError(f"Login Google gagal setelah 3x coba: {last_exc}") from last_exc
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def upload_video(video_path: Path, pkg: ScriptPackage, privacy: str = "private",
                 thumbnail_path: Path | None = None, log=print) -> str:
    """Upload satu video. Mengembalikan video_id."""
    from googleapiclient.http import MediaFileUpload

    category = NICHES[pkg.niche]["category_id"] if pkg.niche in NICHES else "27"
    body = {
        "snippet": {
            "title": pkg.title[:100],
            "description": pkg.description[:5000],
            "tags": pkg.tags[:15],
            "categoryId": category,
            "defaultLanguage": "id",
        },
        "status": {
            "privacyStatus": privacy,  # private = aman untuk review dulu
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,  # deklarasi konten AI/sintetis sesuai aturan YouTube
        },
    }
    youtube = _youtube_service()
    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            log(f"[upload] {int(status.progress() * 100)}%")

    video_id = response["id"]
    if thumbnail_path and Path(thumbnail_path).exists():
        try:
            youtube.thumbnails().set(videoId=video_id,
                                     media_body=MediaFileUpload(str(thumbnail_path))).execute()
            log("[upload] Thumbnail terpasang.")
        except Exception as exc:  # thumbnail gagal bukan masalah fatal
            log(f"[upload] Thumbnail gagal (abaikan): {exc}")
    log(f"[upload] Selesai: https://youtu.be/{video_id}")
    return video_id
