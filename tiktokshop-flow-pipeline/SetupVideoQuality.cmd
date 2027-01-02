@echo off
setlocal
set "PYTHONUTF8=1"
python -m pip install -r "%~dp0requirements-quality.txt"
if errorlevel 1 goto failed
python "%~dp0scripts\setup_product_vision.py"
if errorlevel 1 goto failed
python "%~dp0scripts\setup_video_quality.py"
if errorlevel 1 goto failed
python "%~dp0scripts\video_checks.py"
if errorlevel 1 goto failed
echo Da cai CLIP va YuNet. Mo lai FlowDashboard.cmd --quality.
pause
exit /b 0
:failed
echo Kiem tra Python 3.11+, FFmpeg va ket noi mang khi cai dat.
pause
exit /b 1
