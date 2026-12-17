@REM "@//author/ 落羽<vae.ave7@gmail.com>"
@echo off
REM ============================================================
REM  ASCII-ONLY. Set / change the game installation directory.
REM  Usage: double-click, or drag the game folder onto this file.
REM ============================================================
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
"%~dp0runtime\python.exe" "%~dp0tr_launch.py" set-path %1
"%~dp0runtime\python.exe" "%~dp0tr_launch.py" hold
exit /b 0
