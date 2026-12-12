# film-kartun-cerita

Buat **film kartun cerita pendek orisinal** (vertikal 1080x1920, gaya Shorts) dengan engine
2D bawaan repo ini (`yt_auto/cartoon.py`): karakter chibi digambar Pillow per frame
(24 fps, halus), dianimasikan berjalan/berbicara/berekspresi mengikuti naskah, dengan latar
desa/hutan/kamar, properti (lampu/buku), subtitle karaoke, lalu di-upload & diterbitkan.

Gunakan skill ini bila diminta: "film kartun", "video cerita kartun", "animasi cerita",
"kartun pendek", "ceritakan ... dalam bentuk animasi/kartun", atau video berkarakter
berdialog. Untuk video fakta/motivasi non-cerita, pakai skill `video-animasi`.

## Aturan cerita (wajib)

- **Karakter & cerita 100% orisinal.** Jangan memakai tokoh/logo/lagu dari kartun berhak
  cipta (Doraemon, Woody, tokoh Disney, dsb.) dan jangan meniru gaya seniman tertentu.
- Struktur Shorts: versi pendek 4–6 adegan (±20 detik) atau versi penuh **±60 detik
  (11–13 adegan, ±5 detik per adegan)** — pilihan default yang paling disukai penonton.
  Satu kalimat per adegan; periksa durasi total dari log render (`[kartun] adegan selesai`).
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

## Gaya anime khas Indonesia & kehalusan gerak (bawaan engine)

- **Anime**: mata besar berkilau (iris cokelat + 2 highlight + bulu mata tebal), wajah oval,
  rambut bergerigi + kilau rambut, kedip alami tiap ±3,4 detik, ayunan kuncir mengikuti
  langkah (secondary motion), kaki dua ruas (paha+betis+lutut menekuk), tangan lingkaran
  di ujung lengan, alis sesuai emosi, hidung mini.
- **Render native 1080x1920 @24fps** (frame JPG q92) — jangan turunkan ke 720p upscale;
  latar kini ada bunga desa, kabut hutan, dan lampu kamar sebagai detail pendukung.
- **Khas Indonesia** via field karakter: `rambut: "peci"` (Bimo), `"hijab"` (+ `hijab_warna`,
  Sari/Ibu), `"sanggul"` + `dress: true` (Nenek berkebaya), `motif: "batik"` (pola batik di
  baju/dress), `kulit`: ragam sawo matang/kuning langsat/cokelat, `mata`: warna iris.
  Preset nama (Bimo/Sari/Nenek) sudah membawa kombinasi ini — cukup pakai nama di JSON.
- **Halus**: 24 fps, kamera pan pakai easing smoothstep, fade in/out 0,15–0,25 dtk
  antar-adegan, bob langkah sinusoidal. Jangan pakai `pan` linear mendadak.

## QA sebelum publish (wajib)

1. Ekstrak frame tiap adegan: `ffmpeg -ss <t> -i <mp4> -frames:v 1 out.jpg`, lalu lihat:
   karakter tidak terpotong tepi, ekspresi cocok isi kalimat, properti terlihat.
2. Baca `story.json` hasil render — pastikan tidak ada klaim berbahaya/hoaks.
3. Upload **private** dulu → publish hanya bila frame lolos periksa.
4. Judul ≤100 karakter (CLI otomatis menambah `#shorts` bila ≤65 detik).

## Jalur 3D gaya Pixar-like (three.js, opsional)

Bila diminta "seperti Pixar/Disney" (3D, bukan kartun 2D), pakai jalur ini — jujur
di awal: hasil akhir Pixar asli butuh rig wajah, pencahayaan filmik penuh, dan
render farm GPU berjam-jam per adegan; yang bisa dicapai di PC biasa adalah
**3D stylized yang sangat mirip rasanya** untuk Shorts-length:

```powershell
py render3d.py --upload --publish-after   # scene: skills/pixar3d/scene.html
```

- Scene three.js orisinal (primitif capsule/sphere): kepala besar, peci glossy, kain
  batik tekstur kanvas, mata berkilau, bayangan lembut (PCFSoft), tone mapping ACES,
  fog untuk kedalaman, lampu titik emissive. Animasi deterministik dari parameter
  `?t=` (jalan 0–2,5 dtk → berhenti → lambaian + mulut flap saat bicara 2,6 dtk+).
- Render frame-per-frame via Chrome headless **SwiftShader** (tanpa GPU pun jalan,
  ±1–2 dtk/frame pada 720×1280; screenshot ditulis async — tunggu file-nya muncul).
  three.js diunduh sekali ke `assets/pixar3d/` (ter-gitignore, bersama profil Chrome).
- Blender adalah jalur alternatif yang sah, tetapi di mesin tanpa GPU (hanya basic
  display adapter) Eevee/Cycles tidak praktis — jangan janjikan render Blender
  cepat di mesin seperti ini. Jangan meniru karakter/gaya spesifik film berhak cipta;
  "gaya 3D modern" yang generik + karakter orisinal selalu aman.

## Batasan jujur engine ini

- Animasi 2D sederhana (bone-less): tidak ada gerakan jari/wajah halus atau bibir sinkron
  per fonem; mulut flap berbasis waktu bicaralah yang dipakai.
- Fisika terbatas: karakter berjalan di tempat dengan latar bergerak (treadmill),
  tabrakan antar-objek tidak disimulasikan.
- Bila diminta gaya 3D/Remotion/three.js (kamera orbit, rig tulang), jelaskan bahwa engine
  bawaan adalah 2D Pillow dan tawarkan itu sebagai proyek terpisah — jangan mengklaim
  output 3D dari engine ini.
