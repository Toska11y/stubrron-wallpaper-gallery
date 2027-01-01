@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if /i "%~1"=="--source" goto setup_source

if exist "%~dp0RemWallpaper.exe" (
  echo 检测到免安装桌面程序 RemWallpaper.exe，正在解除安全锁定并直接启动...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Unblock-File -Path '%~dp0RemWallpaper.exe' -ErrorAction SilentlyContinue } catch {}" >nul 2>&1
  start "" "%~dp0RemWallpaper.exe"
  exit /b 0
)

:setup_source
echo 正在检测本机 Python 环境...
set "PY_CMD="
where py >nul 2>&1
if not errorlevel 1 (
  py -3 --version >nul 2>&1
  if not errorlevel 1 set "PY_CMD=py -3"
)
if not defined PY_CMD (
  where python >nul 2>&1
  if not errorlevel 1 (
    python --version >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
  )
)
if not defined PY_CMD goto no_python

if not exist ".venv\Scripts\python.exe" (
  echo 正在创建虚拟环境 .venv ...
  %PY_CMD% -m venv .venv
  if errorlevel 1 goto failed
)

echo 正在安装依赖（Pillow / pywebview / Send2Trash）...
set "ALL_PROXY="
set "all_proxy="
".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn
if errorlevel 1 (
  echo 镜像源安装失败，尝试默认源重试...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)

echo 依赖安装完成，正在启动蕾姆壁纸馆...
start "" ".venv\Scripts\pythonw.exe" "%~dp0desktop.py"
exit /b 0

:no_python
echo.
echo [提示] 未检测到 RemWallpaper.exe，且本机未安装 Python 3.11+。
echo 请先完整解压压缩包（确认 RemWallpaper.exe 未被杀毒软件误删），或安装 Python 后重试。
echo.
pause
exit /b 1

:failed
echo.
echo [错误] 依赖安装或虚拟环境创建失败。
echo 请确认已安装 Python 3.11 或更高版本、检查网络连接，或直接双击 RemWallpaper.exe 启动。
echo.
pause
exit /b 1
