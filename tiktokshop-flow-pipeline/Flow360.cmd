@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
where python.exe >nul 2>&1
if errorlevel 1 goto pylauncher
python.exe "%~dp0scripts\flow_finish.py" --gui %1
goto done
:pylauncher
py.exe -3 "%~dp0scripts\flow_finish.py" --gui %1
:done
if errorlevel 1 pause
