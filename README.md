# YouTube Auto — Auto Video Maker + Auto Upload

Aplikasi Python (Windows) untuk membuat video YouTube faceless otomatis:
**skrip → voice Indonesia → video + subtitle → thumbnail → upload otomatis.**
Ditambah strategi channel yang aman monetisasi di [`PANDUAN_CHANNEL.md`](PANDUAN_CHANNEL.md).

> Tidak ada jaminan viral/penghasilan. Aplikasi mempercepat produksi; hasil tetap
> bergantung pada kualitas topik, konsistensi, dan kepatuhan pada kebijakan YouTube.

## Fitur

- 4 niche aman advertiser-friendly: Fakta Unik & Psikologi, Motivasi/Inspiratif,
  Cerita Islami, Self-Improvement (80 topik bawaan + hook terbukti formatnya).
- 2 mode: **Shorts** vertikal 1080×1920 (target ≤60 detik) dan **Long** 16:9.
- Voice Bahasa Indonesia gratis tanpa API key: `id-ID-ArdiNeural` / `id-ID-GadisNeural` (edge-tts).
- Visual orisinal digambar sendiri per adegan (gradasi + Ken Burns zoom) — bukan reupload video orang.
- Subtitle tertanam (ASS dibakar dengan FFmpeg), thumbnail 1280×720 otomatis.
- Musik latar opsional: taruh `.mp3` bebas royalti di `assets/music/`.
- Skrip AI opsional: isi `OPENAI_API_KEY` atau `GEMINI_API_KEY` di `.env`
  (salin dari `.env.example`); tanpa key, generator template bawaan tetap jalan.
- Upload via YouTube Data API v3 (OAuth2) dengan upload resumable, thumbnail,
  tag, kategori, dan deklarasi `containsSyntheticMedia`.
- Scheduler harian: otomatis buat + upload pada jam tertentu (mis. 07:00, 12:00, 19:00 WIB).

## Persyaratan

- Python 3.11+ (di Windows gunakan launcher `py`)
- FFmpeg terpasang dan ada di PATH (`ffmpeg -version`)
- Koneksi internet (TTS + upload)

## Instalasi

```powershell
cd E:\youtubeauto
py -m pip install -r requirements.txt
```

## Cara Pakai

### GUI (paling mudah)

```powershell
py main.py
```

atau double-click `start.bat`. Pilih niche/mode/suara, klik
**Buat Video Saja** untuk tes, lalu **Buat + Upload Otomatis**.

### CLI

```powershell
py cli.py niches                       # lihat niche & topik
py cli.py generate --niche fakta_unik --mode shorts
py cli.py generate --niche motivasi --mode long --topic "penjual gorengan menyekolahkan anaknya"
py cli.py upload  --niche islami --mode shorts --privacy private
py cli.py auto    --niche fakta_unik --mode shorts --count 3 --privacy private
py cli.py schedule --times 07:00,12:00,19:00 --privacy private
```

Hasil video, `thumbnail.jpg`, dan `script.json` tersimpan di `output/<timestamp>/`.

## Aktifkan Auto-Upload (sekali saja, ±10 menit)

Upload memakai akun Google Anda sendiri lewat API resmi — bukan bot/scraper.

1. Buka [Google Cloud Console](https://console.cloud.google.com) → buat project baru.
2. **API & Services → Library** → aktifkan **YouTube Data API v3**.
3. **API & Services → OAuth consent screen** → tipe *External*, isi nama aplikasi
   (jangan pakai kata "YouTube" — ditolak Google; contoh: `Auto Video Maker`),
   tambahkan email Anda sebagai *Test user*. Project yang sudah ada (mis. project
   bawaan akun) boleh dipakai; project khusus baru bersifat opsional.
4. **Credentials → Create Credentials → OAuth client ID** → tipe **Desktop app**
   → **Download JSON**.
5. Rename file hasil download menjadi `client_secrets.json` dan taruh di folder
   aplikasi ini (file ini sudah masuk `.gitignore`, tidak akan ter-upload ke GitHub).
6. Jalankan upload pertama (`py cli.py upload --privacy private`). Browser terbuka
   untuk login Google → `token.json` tersimpan; upload berikutnya otomatis tanpa login.

Tips keamanan: mulai dengan `--privacy private`, tonton hasilnya, baru ubah ke
`public` begitu yakin kontennya rapi. **Jangan pernah membagikan `token.json`
atau `client_secrets.json` ke siapa pun.**

## Menuju Monetisasi (YPP)

Syarat YouTube Partner Program: **1.000 subscriber** + salah satu dari
**4.000 jam waktu tayang publik (12 bulan)** untuk video panjang, atau
**10 juta views Shorts valid (90 hari)**. Detail, strategi 30 hari, dan
aturan konten aman ada di [`PANDUAN_CHANNEL.md`](PANDUAN_CHANNEL.md).

## Project di GitHub

Repo ini memakai Git + GitHub CLI (`gh`) dan GitHub Actions untuk cek sintaks
otomatis setiap push (`.github/workflows/ci.yml`).

Pertama kali menghubungkan GitHub di mesin ini:

```powershell
gh auth login          # pilih GitHub.com -> HTTPS -> Login with a web browser
git init
git add .
git commit -m "feat: YouTube Auto - auto video maker + upload"
gh repo create youtube-auto --public --source=. --remote=origin --push
```

Update berikutnya cukup:

```powershell
git add .
git commit -m "deskripsi perubahan"
git push
```

File rahasia (`client_secrets.json`, `token.json`, `.env`) dan hasil render
(`output/`) sudah diabaikan oleh `.gitignore`.

## Struktur

```
main.py                  GUI Tkinter
cli.py                   CLI (generate / upload / auto / schedule)
config.json              pengaturan default (bisa diubah dari GUI)
yt_auto/
  niches.py              niche, bank topik, hook, penutup
  script_gen.py          generator skrip (template + AI opsional)
  tts.py                 text-to-speech Bahasa Indonesia
  visuals.py             background orisinal + thumbnail (Pillow)
  video_maker.py         render FFmpeg + subtitle ASS
  uploader.py            YouTube Data API v3 (OAuth2 desktop)
  pipeline.py            orkestrasi + scheduler
assets/music/            taruh musik bebas royalti di sini (opsional)
output/                  hasil video (tidak ikut Git)
```

## Lisensi

MIT — lihat [`LICENSE`](LICENSE).
