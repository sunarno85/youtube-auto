@echo off
chcp 65001 >nul
title Setup YouTube - Google Cloud + Upload Pertama
cd /d "%~dp0"
set "PATH=%PATH%;C:\Program Files\GitHub CLI"

echo =====================================================================
echo  SETUP YOUTUBE (sekali saja, +/-10 menit, semua lewat browser Anda)
echo  Penting: pakai SATU akun Google yang sama di semua tahap -
echo  akun pemilik channel YouTube Anda.
echo =====================================================================
echo.
echo --- TAHAP 0: Buat channel YouTube (bila belum punya) ---
echo Buka halaman buat channel, nama default: FaktaPintarID (bebas ganti).
start "" "https://www.youtube.com/create_channel"
pause

echo.
echo --- TAHAP 1: Buat project Google Cloud ---
echo Login dengan akun Google yang sama, beri nama project: youtube-auto, Create.
start "" "https://console.cloud.google.com/projectcreate"
pause

echo.
echo --- TAHAP 2: Aktifkan YouTube Data API v3 ---
echo Pastikan project "youtube-auto" terpilih di atas, klik ENABLE.
start "" "https://console.cloud.google.com/apis/library/youtube.googleapis.com"
pause

echo.
echo --- TAHAP 3: OAuth consent screen ---
echo Isi persis seperti ini:
echo   User Type : External
echo   App name  : Auto Video Maker
echo   User support email : email Google Anda
echo   Developer contact email : email Google Anda
echo Lalu di langkah Scopes tambahkan scope ini:
echo   https://www.googleapis.com/auth/youtube.upload
echo Di langkah Test users tambahkan email Google Anda sendiri, lalu Save.
start "" "https://console.cloud.google.com/apis/credentials/consent"
pause

echo.
echo --- TAHAP 4: Buat kredensial Desktop app + download JSON ---
echo Klik: Create Credentials - OAuth client ID
echo   Application type : Desktop app
echo   Name             : Auto Video Maker
echo Klik Create, lalu ikon DOWNLOAD pada kredensial yang dibuat.
echo File .json akan turun ke folder Downloads.
start "" "https://console.cloud.google.com/apis/credentials"
pause

echo.
echo --- TAHAP 5: Wizard menyalin file JSON untuk Anda ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "$f = Get-ChildItem $env:USERPROFILE\Downloads\*.json | Sort-Object LastWriteTime -Descending | Where-Object { (Get-Content $_.FullName -Raw) -match 'client_secret' } | Select-Object -First 1; if ($f) { Copy-Item $f.FullName .\client_secrets.json -Force; Write-Host ('OK disalin dari: ' + $f.Name) } else { Write-Host 'File JSON tidak ditemukan - salin manual file download ke folder aplikasi, rename client_secrets.json' }"
if not exist "client_secrets.json" goto :gagal

py -c "import json; d=json.load(open('client_secrets.json')); c=d.get('installed') or d.get('web'); assert c and c.get('client_id'), 'format tidak dikenal'; print('client_secrets.json VALID')"
if errorlevel 1 goto :gagal

echo.
echo --- TAHAP 6: Upload tes PRIVATE pertama ---
echo Browser akan terbuka untuk LOGIN Google + izinkan akses YouTube upload.
echo Pilih akun yang sama dengan pemilik channel, klik Allow/Continue.
echo Video contoh akan dibuat lalu terunggah sebagai PRIVATE (aman, belum publik).
py cli.py upload --privacy private
if errorlevel 1 goto :gagal

echo.
echo =====================================================================
echo  SELESAI. Cek https://studio.youtube.com - video tes ada di Content
echo  dengan status Private. Tonton/review dulu sebelum dibuat publik.
echo  Status token: token.json tersimpan otomatis untuk upload berikutnya.
echo =====================================================================
pause
exit /b 0

:gagal
echo.
echo Berhenti di tengah. Jalankan ulang wizard ini (setup-youtube.bat)
echo atau baca README.md bagian "Aktifkan Auto-Upload".
pause
exit /b 1
