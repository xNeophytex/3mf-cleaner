@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 3MF Cleaner - Programm, portable ZIP und Installer bauen
echo.
where py >nul 2>nul && (py -3 tools\build.py %*) || (python tools\build.py %*)
echo.
pause
