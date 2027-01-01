@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo .venv was not found. Run the dependency setup command first.
  pause
  exit /b 1
)
if not exist "app_icon.ico" (
  echo app_icon.ico was not found.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name RemWallpaperPortable --icon app_icon.ico --add-data "web;web" --add-data "app_icon.ico;." desktop.py
if errorlevel 1 (
  echo Build failed. See the error above.
  pause
  exit /b 1
)
copy /Y "dist\RemWallpaperPortable.exe" "RemWallpaper.exe" >nul
echo Build complete: RemWallpaper.exe
pause
