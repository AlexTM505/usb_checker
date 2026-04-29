@echo off
echo ============================================
echo USB Barlaýjy EXE faýlyny düzýärin...
echo ============================================

REM PyInstaller bar-ýok diýip barla
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo PyInstaller oraňlanylýar...
    pip install pyinstaller
)

REM EXE faýlyny düz
pyinstaller --onefile --console --name "USB_Howpsuzlyk_Barlayjy" --icon=NONE usb_checker.py

echo ============================================
echo Düzmek tamamlandy!
echo EXE faýlynyň ornı: dist\USB_Howpsuzlyk_Barlayjy.exe
echo ============================================
pause