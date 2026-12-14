@echo off
REM ══════════════ بناء G29Pro.exe ══════════════
cd /d "%~dp0\..\src"

echo [1/4] تنظيف مخرجات سابقة...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo [2/4] توليد web/index.html إن لم يكن موجوداً...
if not exist "web\index.html" (
  if exist "..\tools\patch_html.py" (
    python "..\tools\patch_html.py"
  )
)

echo [3/4] بناء التطبيق...
pyinstaller ^
  --noconfirm ^
  --onedir ^
  --windowed ^
  --name G29Pro ^
  --icon "ressources\icon.ico" ^
  --add-data "web;web" ^
  --add-data "ressources;ressources" ^
  --collect-all numpy ^
  --collect-all pandas ^
  --collect-all openpyxl ^
  --collect-all reportlab ^
  --collect-all arabic_reshaper ^
  --collect-all webview ^
  --hidden-import=webview.platforms.winforms ^
  --hidden-import=webview.platforms.edgechromium ^
  --hidden-import=bidi ^
  main.py

if errorlevel 1 (
  echo ❌ فشل البناء
  pause
  exit /b 1
)

echo [4/4] ✅ اكتمل البناء.
echo المسار: %CD%\dist\G29Pro\G29Pro.exe
pause
