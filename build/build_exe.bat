@echo off
REM ══════════════ بناء G29Pro.exe ══════════════
cd /d "%~dp0\..\src"

echo [1/3] تنظيف مخرجات سابقة...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo [2/3] بناء التطبيق...
pyinstaller ^
  --noconfirm ^
  --onedir ^
  --windowed ^
  --name G29Pro ^
  --icon "ressources\icon.ico" ^
  --add-data "web;web" ^
  --add-data "ressources;ressources" ^
  --hidden-import=webview ^
  --hidden-import=webview.platforms.winforms ^
  --hidden-import=webview.platforms.edgechromium ^
  --hidden-import=bidi ^
  --collect-all reportlab ^
  --collect-all arabic_reshaper ^
  --collect-all pandas ^
  --collect-all openpyxl ^
  main.py

if errorlevel 1 (
  echo ❌ فشل البناء
  pause
  exit /b 1
)

echo [3/3] ✅ اكتمل البناء.
echo المسار: %CD%\dist\G29Pro\G29Pro.exe
pause