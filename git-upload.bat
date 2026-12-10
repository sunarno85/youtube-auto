@echo off
chcp 65001 >nul
title Upload ke GitHub - YouTube Auto
cd /d "%~dp0"
set "PATH=%PATH%;C:\Program Files\GitHub CLI"

echo === 1) Login GitHub (browser akan terbuka, ikuti instruksi) ===
gh auth login --hostname github.com --git-protocol https --web
if errorlevel 1 goto :gagal

echo.
echo === 1b) Atur identitas commit Git dari akun GitHub Anda ===
powershell -NoProfile -Command "$u = gh api user | ConvertFrom-Json; git config user.name $u.login; if ($u.email) { git config user.email $u.email } else { git config user.email ($u.login + '@users.noreply.github.com') }; Write-Host ('Identitas commit: ' + $u.login)"

echo.
echo === 2) Cek instalasi Git ===
git --version >nul 2>&1 || (echo Git belum terpasang: https://git-scm.com/downloads & goto :gagal)

echo.
echo === 3) Inisialisasi repo lokal bila belum ada ===
if not exist ".git" git init -b main

echo.
echo === 4) Commit perubahan ===
git add .
git status --short
set /p MSG= Pesan commit [feat: YouTube Auto - auto video maker + upload]:
if "%MSG%"=="" set MSG=feat: YouTube Auto - auto video maker + upload
git commit -m "%MSG%" || echo (tidak ada perubahan baru - lanjut push)

echo.
echo === 5) Buat repo di GitHub / push ===
git remote get-url origin >nul 2>&1
if errorlevel 1 (
    gh repo create youtube-auto --public --source=. --remote=origin --push
) else (
    git branch -M main
    git push -u origin main
)

echo.
echo === SELESAI. Buka https://github.com untuk melihat repo Anda. ===
pause
exit /b 0

:gagal
echo.
echo Terjadi kesalahan. Baca README.md bagian "Project di GitHub".
pause
exit /b 1
