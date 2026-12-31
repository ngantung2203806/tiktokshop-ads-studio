@echo off
setlocal
set "PYTHONUTF8=1"
python "%~dp0scripts\setup_scriptwriter.py"
if errorlevel 1 goto failed
echo Mo FlowDashboard.cmd --writer de viet loi ban hang.
pause
exit /b 0
:failed
echo Khong the cai dat. Kiem tra Python 3.11+, dung luong va ket noi mang.
pause
exit /b 1
