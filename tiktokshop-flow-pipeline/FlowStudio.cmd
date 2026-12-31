@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
where py.exe >nul 2>&1
if errorlevel 1 goto python
py.exe -3 "%~dp0scripts\flow_studio.py" "%~1"
goto done
:python
python.exe "%~dp0scripts\flow_studio.py" "%~1"
:done
if errorlevel 1 pause
