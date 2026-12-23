@echo off
setlocal
cd /d "%~dp0"
if exist "dist\MechStudio\UserData" (
  echo Back up and move dist\MechStudio\UserData before rebuilding.
  exit /b 1
)
python desktop\build_host.py
if errorlevel 1 exit /b 1
python -m PyInstaller --noconfirm --clean --onedir --windowed --name MechStudio --icon desktop/bin/MechStudio.ico --add-data "index.html;." --add-data "style.css;." --add-data "app.js;." --add-data "live.js;." --add-data "live.css;." --add-data "memory.js;." --add-data "books.js;." --add-data "context.js;." --add-data "context.css;." --add-data "scene.html;." --add-data "machine.js;." --add-data "studio.js;." --add-data "studio.css;." --add-data "flow.js;." --add-data "flow.css;." --copy-metadata olefile --copy-metadata pypdfium2 --collect-all pypdfium2_raw --collect-data pypdfium2 --collect-data docx --collect-data pptx --exclude-module numpy --exclude-module tkinter --exclude-module matplotlib --exclude-module pandas --exclude-module scipy --exclude-module IPython app.py
if errorlevel 1 exit /b 1
mkdir dist\MechStudio\desktop
for %%F in (MechStudio.Window.exe MechStudio.ico Microsoft.Web.WebView2.Core.dll Microsoft.Web.WebView2.WinForms.dll WebView2Loader.dll LICENSE.txt NOTICE.txt) do copy /Y desktop\bin\%%F dist\MechStudio\desktop\ || exit /b 1
xcopy "bundled_skills" "dist\MechStudio\bundled_skills\" /E /I /Y /Q
if errorlevel 1 exit /b 1
copy /Y README.md dist\MechStudio\README.md
if errorlevel 1 exit /b 1
for %%F in (LICENSE THIRD_PARTY_NOTICES.md CHANGELOG.md SECURITY.md CONTRIBUTING.md) do copy /Y %%F dist\MechStudio\%%F || exit /b 1
xcopy "licenses" "dist\MechStudio\licenses\" /E /I /Y /Q
if errorlevel 1 exit /b 1
xcopy "docs" "dist\MechStudio\docs\" /E /I /Y /Q
if errorlevel 1 exit /b 1
xcopy "examples" "dist\MechStudio\examples\" /E /I /Y /Q
if errorlevel 1 exit /b 1
exit /b %errorlevel%
