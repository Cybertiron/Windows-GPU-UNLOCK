@echo off
REM Tik skaitymas: GPU atrakinimo selektoriai SS0/SS1 Windows aplinkoje (read_selectors.py).
REM Pats paprašo administratoriaus teisių. Rezultatas: selectors-windows.txt.
net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -NoProfile -Command "Start-Process -Verb RunAs -FilePath '%~f0'"
    exit /b
)
cd /d "%~dp0"
py -3.11 -X utf8 "%~dp0read_selectors.py"
echo.
pause
