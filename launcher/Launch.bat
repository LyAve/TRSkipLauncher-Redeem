@REM "@//author/ 落羽<vae.ave7@gmail.com>"
@echo off
REM ============================================================
REM  ASCII-only alias of the Traditional-Chinese named launcher.
REM  Bundled Python runtime; no system Python required.
REM  Drag the game folder onto this .bat to set its path.
REM ============================================================
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
"%~dp0runtime\python.exe" "%~dp0tr_launch.py" menu %1
set "RC=%errorlevel%"
if not "%RC%"=="0" "%~dp0runtime\python.exe" "%~dp0tr_launch.py" error %RC%
if not "%RC%"=="0" pause >nul
exit /b %RC%
