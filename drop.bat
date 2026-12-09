@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (py -3 cleaner.py --no-pause %*) || (python cleaner.py --no-pause %*)
echo.
pause
