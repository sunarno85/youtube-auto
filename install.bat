@echo off
chcp 65001 >nul
echo === Install dependency YouTube Auto ===
py -m pip install -r requirements.txt
echo.
echo Selesai. Jalankan GUI dengan: start.bat
pause
