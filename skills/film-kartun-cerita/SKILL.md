# film-kartun-cerita

Buat **film kartun cerita pendek orisinal** (vertikal 1080x1920, gaya Shorts) dengan engine
2D bawaan repo ini (`yt_auto/cartoon.py`): karakter chibi digambar Pillow per frame
(12 fps), dianimasikan berjalan/berbicara/berekspresi mengikuti naskah, dengan latar
desa/hutan/kamar, properti (lampu/buku), subtitle karaoke, lalu di-upload & diterbitkan.

Gunakan skill ini bila diminta: "film kartun", "video cerita kartun", "animasi cerita",
"kartun pendek", "ceritakan ... dalam bentuk animasi/kartun", atau video berkarakter
berdialog. Untuk video fakta/motivasi non-cerita, pakai skill `video-animasi`.

## Aturan cerita (wajib)

- **Karakter & cerita 100% orisinal.** Jangan memakai tokoh/logo/lagu dari kartun berhak
  cipta (Doraemon, Woody, tokoh Disney, dsb.) dan jangan meniru gaya seniman tertentu.
- Struktur Shorts (±20–45 detik): 4–6 adegan, satu kalimat per adegan.
  Alur: pembuka (siapa+tempat) → keinginan/masalah → usaha/ketakutan → penyelesaian →
  penutup hangat + ajakan komentar.
- Setiap adegan: satu pembicara (narator atau nama karakter), ekspresi sesuai isi kalimat
  (`senang|sedih|kaget|normal`), aksi (`jalan|bicara|diam`), latar+ waktu (siang/malam)
  yang konsisten, properti hanya bila disebut di kalimatnya.
- Nama karakter pendek (Bimo, Sari, Nenek, ...). Warna baju per karakter tetap sama di
  semua adegan agar penonton mengenali tokohnya.

## Format JSON cerita

```json
{
  "title": "Bimo dan Lampu Kecil",
  "thumbnail": "BIMO DAN LAMPU KECIL",
  "scenes": [
    {"narasi": "Di sebuah desa kecil, tinggal Bimo yang suka menolong.",
     "speaker": "narator", "bg": "desa", "waktu": "siang",
     "chars": [{"nama": "Bimo", "x": 0.42, "expr": "senang", "aksi": "diam"}]},
    {"narasi": "Malam ini aku mau membantu Ibu!",
     "speaker": "Bimo", "bg": "desa", "waktu": "malam",
     "chars": [{"nama": "Bimo", "x": 0.5, "expr": "senang", "aksi": "bicara"}],
     "prop": "lampu", "kamera": "statis"}
  ]
}
```

- `bg`: `desa|hutan|kamar` · `waktu`: `siang|malam` · `kamera`: `statis|pan`
- `chars[].x`: posisi horizontal 0–1 · `chars[].baju`: `[r,g,b]` atau nama warna
  (`merah|biru|hijau|ungu|kuning|pink|oranye|toska`) · `chars[].rambut`: `pendek|poni|sanggul`
- `prop`: `lampu` (digenggam, menyala berdenyut) | `buku` (dipegang di depan dada)
- Suara: narator = Ardi, Bimo = Ardi pitch naik, Sari = Gadis, Nenek = Gadis pitch turun + pelan.

## Perintah

```powershell
py cartoon.py demo                                   # render cerita contoh bawaan
py cartoon.py demo --upload --publish-after          # render + upload + terbit
py cartoon.py buat story.json --upload --publish-after
```

Render mengeluarkan MP4 + `thumbnail.jpg` + `story.json` di
`output/kartun_<judul>_<timestamp>/`. Upload memakai `ScriptPackage` kategori
People & Blogs dengan kredit deskripsi otomatis.

## Animasi yang terjadi otomatis per adegan

- Berjalan: kaki & lengan mengayun bergantian + badan naik-turun (bob).
- Berbicara: mulut membuka menutup mengikuti waktu + satu lengan melambai kecil.
- Ekspresi: senang (mata ^ ^ + senyum + pipi merona), sedih (alis miring + cemberut),
  kaget (mata bulat + mulut O), normal (bicara: mulut flap).
- Kamera `pan`: latar bergeser mengikuti arah jalan (parallax dua lapis).
- Malam: bintang berkelip, bulan sabit, kunang-kunang beterbangan di hutan.
- Subtitle karaoke per kata (dari `video_maker`) menyorot mengikuti voiceover.

## QA sebelum publish (wajib)

1. Ekstrak frame tiap adegan: `ffmpeg -ss <t> -i <mp4> -frames:v 1 out.jpg`, lalu lihat:
   karakter tidak terpotong tepi, ekspresi cocok isi kalimat, properti terlihat.
2. Baca `story.json` hasil render — pastikan tidak ada klaim berbahaya/hoaks.
3. Upload **private** dulu → publish hanya bila frame lolos periksa.
4. Judul ≤100 karakter (CLI otomatis menambah `#shorts` bila ≤65 detik).

## Batasan jujur engine ini

- Animasi 2D sederhana (bone-less): tidak ada gerakan jari/wajah halus atau bibir sinkron
  per fonem; mulut flap berbasis waktu bicaralah yang dipakai.
- Fisika terbatas: karakter berjalan di tempat dengan latar bergerak (treadmill),
  tabrakan antar-objek tidak disimulasikan.
- Bila diminta gaya 3D/Remotion/three.js (kamera orbit, rig tulang), jelaskan bahwa engine
  bawaan adalah 2D Pillow dan tawarkan itu sebagai proyek terpisah — jangan mengklaim
  output 3D dari engine ini.
