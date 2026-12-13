@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo Building PharmaDesk Windows application
echo ==========================================
python -m pip install --upgrade pip
if errorlevel 1 goto failed
python -m pip install -r requirements.txt
if errorlevel 1 goto failed
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PharmaDesk --icon "assets\pharmadesk.ico" --add-data "templates;templates" --add-data "static;static" --add-data "assets;assets" --collect-all PySide6 --collect-all shiboken6 --collect-all flask --collect-all waitress app.py
if errorlevel 1 goto failed
echo.
echo BUILD COMPLETE: dist\PharmaDesk.exe
echo The database is created separately in the current Windows user's LocalAppData\PharmaDesk folder.
pause
exit /b 0
:failed
echo.
echo BUILD FAILED. Please copy the full error above.
pause
exit /b 1
