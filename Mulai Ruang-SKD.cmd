@echo off
chcp 65001 >nul
title Ruang-SKD — Latihan & Simulasi CAT CPNS
cd /d "%~dp0"

echo ============================================================
echo   RUANG-SKD — Menyiapkan Aplikasi Latihan CPNS...
echo ============================================================
echo.

if not exist "data\cpns.db" (
    echo [ERROR] File database "data\cpns.db" tidak ditemukan!
    echo Pastikan folder "data" berada di dalam folder yang sama dengan file ini.
    echo.
    pause
    exit /b 1
)

if not exist "static\index.html" (
    echo [ERROR] Folder tampilan "static" tidak ditemukan!
    echo Pastikan seluruh isi folder proyek sudah diekstrak dengan lengkap.
    echo.
    pause
    exit /b 1
)

set "APP_EXE="
if exist "ruang-skd.exe" (
    set "APP_EXE=ruang-skd.exe"
) else if exist "target\release\belajar-cpns.exe" (
    set "APP_EXE=target\release\belajar-cpns.exe"
) else if exist "target\debug\belajar-cpns.exe" (
    set "APP_EXE=target\debug\belajar-cpns.exe"
)

if defined APP_EXE (
    echo Membuka browser secara otomatis ke http://127.0.0.1:3000 ...
    echo.
    start "" /b cmd /c "timeout /t 2 /nobreak >nul && start "" "http://127.0.0.1:3000""
    "%APP_EXE%"
    if errorlevel 1 (
        echo.
        echo [INFO] Aplikasi berhenti dengan kesalahan.
        echo Jika muncul pesan port 3000 sedang digunakan, kemungkinan Ruang-SKD sudah berjalan di jendela lain.
        pause
    )
    exit /b 0
)

where cargo >nul 2>&1
if %errorlevel%==0 (
    echo File ruang-skd.exe belum tersedia, membangun otomatis dari Rust...
    echo.
    start "" /b cmd /c "timeout /t 4 /nobreak >nul && start "" "http://127.0.0.1:3000""
    cargo run --release
    if errorlevel 1 pause
    exit /b 0
)

echo [ERROR] File "ruang-skd.exe" tidak ditemukan dan Rust belum terpasang.
echo Unduh paket rilis yang sudah menyertakan ruang-skd.exe.
echo.
pause
exit /b 1
