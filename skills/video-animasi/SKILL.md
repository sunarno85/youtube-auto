# video-animasi

Buat video animasi faceless (Shorts & video panjang) dengan aplikasi YouTube Auto di repo ini:
naskah → voice Indonesia → adegan beranimasi → subtitle karaoke → thumbnail → upload/publish.
Gunakan skill ini setiap kali diminta membuat, memperbaiki, atau mengunggah video animasi,
konten faceless, atau video edukasi/motivasi/islami otomatis.

## Pipeline inti (sudah terpasang, jangan tulis ulang dari nol)

```
py cli.py generate --niche fakta_unik --mode shorts --topic "<topik>"
py cli.py upload   --from output/<folder_hasil> --privacy private
py cli.py publish  <video_id> --privacy public
py cli.py stats
py buat_contoh.py            # batch contoh multi-niche
py main.py                   # GUI
```

Urutan kerja wajib: generate → ekstrak frame (`ffmpeg -ss t -frames:v 1`) → periksa tiap
adegan (visual harus mewakili kalimatnya) → upload **private** dulu → publish bila lolos
periksa. Jangan langsung public dari generate untuk konten baru tanpa melihat frame.

## Anatomi satu adegan `yt_auto/video_maker.py`

1. Satu kalimat = satu adegan. Durasi dari audio TTS (edge-tts, id-ID-Ardi/GadisNeural)
   yang di-probe dengan ffprobe.
2. Sumber visual per adegan (prioritas turun):
   - **Footage video stok asli/animasi** (`yt_auto/stock.py`): Wikimedia Commons (CC0/CC-BY/
     Public Domain, tanpa ShareAlike), klip dipotong dari ±25% durasi agar menghindari
     intro/logo, di-loop bila lebih pendek, cover-crop + poles `eq` saturasi/kontras.
   - **Foto stok** Openverse (CC0 diutamakan, lalu CC-BY): cover-crop, enhance
     warna/ketajaman, gradien gelap di bawah untuk keterbacaan subtitle.
   - **Ikon/illustrasi gambar sendiri** (`yt_auto/visuals.py`): 20+ tema digambar Pillow
     (otak, jantung, mata, bulan, listrik, buku, uang, masjid, doa, kurma, warna, ...)
     terdeteksi dari kata kunci kalimat/topik (Bahasa Indonesia + nama warna).
3. Gerak kamera pada gambar diam: Ken Burns bergantian per adegan
   (zoom-in / zoom-out / pan-kanan / pan-kiri via `zoompan`), fade in/out singkat.
   Konten penting wajib di zona aman tengah (zoom/pan memotong ±12% tepi).
4. Subtitle ASS karaoke per kata (`\kf`, warna sekunder kuning) berdurasi proporsional
   terhadap panjang kata; selalu periksa frame tengah tiap adegan.
5. Teks layar: label pil ("FAKTA 1", "RENUNGAN 2", ...) di zona aman + kata kunci terbesar
   yang dipilih dari kata paling representatif kalimatnya (`pick_keyword`), dengan palet
   warna latar mengikuti tema (tidur→navy-emas, uang→hijau, jantung→merah, biru→biru).

## Resep animasi lanjutan (bila diminta animasi lebih hidup)

- **Transisi antar-adegan (xfade)**: ganti concat-menyambung dengan
  `xfade=transition=fade:duration=0.4:offset=<durasi_kumulatif>` berantai di
  `filter_complex_dx` (input tiap klip adalah stream video; offset = total durasi
  sebelumnya dikurangi durasi transisi × indeks). Uji dengan 2 klip pendek dulu.
- **Animasi objek 2D**: gambar sprite PNG transparan (Pillow), gerakkan dengan
  `overlay=x='...':y='...'` berformula waktu (memantul = `abs(sin(t))`, masuk dari
  kanan = `x='(in_w)*(1-min(t/0.8,1))'`). Render tiap adegan sebagai lapisan di atas
  footage/foto dasar.
- **Teks pop**: tag ASS `\t` transformasi skala untuk judul per adegan, mis.
  `{\t(0,300,\fs58->64)}` pada kata kunci; kombinasikan dengan karaoke `\kf`.
- **Parallax**: gambar latar dipecah 2 layer (jauh/ dekat) lalu digeser beda kecepatan
  dengan `crop` berformula `t` — hati-hati zona aman.
- **Diagram tumbuh**: gambar bar/chart bertahap per frame (Pillow loop) → gabung
  `ffmpeg -framerate 30 -i frame_%03d.png`; pakai untuk statistik/topik angka.
- Selalu verifikasi: `ffprobe` (rasio/durasi/codec), ekstrak frame awal-tengah-akhir
  tiap adegan, baca naskah di `script.json` untuk klaim yang aman.

## Aturan aset (tidak boleh dilanggar)

- Hanya lisensi bebas: CC0 / CC-BY / Public Domain dari Openverse & Wikimedia Commons.
  Hindari ShareAlike untuk klip, hindari musik/film/video orang lain, hindari watermark.
- Setiap aset terpakai tercatat di `assets_used.json` per folder render dan otomatis
  ditulis sebagai kredit di deskripsi YouTube (`pipeline.upload_existing`).
- Cache aset di `assets/stock/` (termasuk `.part` bila unduhan terputus) tidak ikut Git.
- Judul game: jangan pakai kata merek platform ("YouTube") pada nama aplikasi OAuth —
  ditolak Google; contoh nama aman: "Auto Video Maker".

## Keamanan monetisasi & jaringan

- Konten orisinal (narasi + visual sendiri/stok berlisensi), judul jujur, deklarasi
  konten sintetis sudah diisi uploader, hindari topik berulang persis (riwayat topik
  di `output/history.json` menghindarkan 30 topik terakhir).
- Jaringan pengguna tidak stabil: TTS, token OAuth, panggilan API, dan chunk upload
  semuanya punya retry otomatis — bila gagal sekali, ulangi perintah yang sama.
- Scope token: upload + readonly + penuh (untuk update/publish & statistik).
  `token.json`/`client_secrets.json` rahasia: tidak pernah ditampilkan, dicetak
  isinya, atau di-commit (sudah di `.gitignore`).

## Rujukan di repo

- `README.md` — instalasi, Google Cloud, GitHub.
- `PANDUAN_CHANNEL.md` — strategi niche, YPP, rencana 30 hari, checklist publikasi.
- `yt_auto/niches.py` — bank topik & hook per niche; `yt_auto/stock.py` — peta tema→kueri.
