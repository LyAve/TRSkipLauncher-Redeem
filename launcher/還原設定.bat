@REM "@//author/ 落羽<vae.ave7@gmail.com>"
@echo off
REM ============================================================
REM  ASCII-ONLY. Manually restore the official config files.
REM  Use this if the tool was interrupted before auto-restore.
REM ============================================================
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
"%~dp0runtime\python.exe" "%~dp0tr_launch.py" restore
"%~dp0runtime\python.exe" "%~dp0tr_launch.py" hold
exit /b 0
