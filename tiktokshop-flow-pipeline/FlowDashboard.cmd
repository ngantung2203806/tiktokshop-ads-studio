@echo off
setlocal
set "PYTHONUTF8=1"
python "%~dp0scripts\dashboard.py" %*
if errorlevel 1 pause
