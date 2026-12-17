@REM "@//author/ 落羽<vae.ave7@gmail.com>"
@echo off
REM ============================================================
REM  Portable launcher - ASCII ONLY.
REM  Uses the bundled Python runtime; no system Python needed.
REM  All user-facing text (Traditional Chinese) comes from tr_launch.py.
REM  Safe under any "Language for non-Unicode programs" (936/950/etc).
REM  You may DRAG the game folder onto this .bat to set its path.
REM ============================================================
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
"%~dp0runtime\python.exe" "%~dp0tr_launch.py" menu %1
set "RC=%errorlevel%"
if not "%RC%"=="0" "%~dp0runtime\python.exe" "%~dp0tr_launch.py" error %RC%
if not "%RC%"=="0" pause >nul
exit /b %RC%
