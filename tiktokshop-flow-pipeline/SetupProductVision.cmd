@echo off
setlocal
set "PYTHONUTF8=1"
python -m pip install -r "%~dp0requirements-vision.txt"
if errorlevel 1 goto failed
python "%~dp0scripts\setup_product_vision.py"
if errorlevel 1 goto failed
python "%~dp0scripts\product_vision.py"
if errorlevel 1 goto failed
echo Da cai AI. Mo lai FlowDashboard.cmd de su dung.
pause
exit /b 0
:failed
echo Khong the cai dat. Kiem tra Python 3.11+ va ket noi mang.
pause
exit /b 1
