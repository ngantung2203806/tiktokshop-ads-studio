@echo off
setlocal
set "PYTHONUTF8=1"
python -m pip install -r "%~dp0requirements-voice.txt"
if errorlevel 1 goto failed
python "%~dp0scripts\setup_voice_vi.py"
if errorlevel 1 goto failed
python "%~dp0scripts\voice_vi.py"
if errorlevel 1 goto failed
echo Da cai giong doc. Mo FlowDashboard.cmd --voice de su dung.
pause
exit /b 0
:failed
echo Khong the cai dat. Kiem tra Python 3.11+, FFmpeg va ket noi mang.
pause
exit /b 1
