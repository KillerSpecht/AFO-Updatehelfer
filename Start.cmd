@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 "%~dp0AFO.py"
if errorlevel 1 goto info
exit /b
:python
python "%~dp0AFO.py"
if not errorlevel 1 exit /b
:info
echo Python 3.10 oder neuer mit Tk erforderlich. https://www.python.org/downloads/windows/
pause
