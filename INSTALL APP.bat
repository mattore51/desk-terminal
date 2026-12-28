@echo off
setlocal
title Desk Terminal setup
cd /d "%~dp0"
set "BASE=%LOCALAPPDATA%\DeskTerminal"
set "UV=%BASE%\uv.exe"
set "PY=%BASE%\env\Scripts\python.exe"
set "SYS=%SystemRoot%\System32"
set "UV_NO_CACHE=1"
set "UV_PYTHON_INSTALL_DIR=%BASE%\python"
set "UV_PYTHON_PREFERENCE=only-managed"
set "DESK_DATA=%BASE%\data"
set "PYTHONUTF8=1"
set "PYTHONHOME="
set "PYTHONPATH="
if not exist "%BASE%" mkdir "%BASE%"

if exist "%UV%" goto python
echo First start: downloading the installer. This happens only once.
"%SYS%\curl.exe" -L --fail -o "%BASE%\uv.zip" "https://github.com/astral-sh/uv/releases/download/0.11.32/uv-x86_64-pc-windows-msvc.zip"
if errorlevel 1 goto offline
"%SYS%\certutil.exe" -hashfile "%BASE%\uv.zip" SHA256 | "%SYS%\find.exe" /i "acfde570451cfdb8689fa159a138ee805ba4e241c466432750302c86254b0984" >nul
if errorlevel 1 goto damaged
"%SYS%\tar.exe" -xf "%BASE%\uv.zip" -C "%BASE%"
if errorlevel 1 goto damaged
del "%BASE%\uv.zip"

:python
if exist "%PY%" goto libraries
echo Installing a private copy of Python...
"%UV%" venv --python 3.12 "%BASE%\env"
if errorlevel 1 goto offline

:libraries
"%SYS%\fc.exe" /b requirements.txt "%BASE%\installed.txt" >nul 2>nul
if not errorlevel 1 goto run
echo Installing the data libraries. This can take several minutes...
"%UV%" pip install --python "%PY%" --require-hashes --only-binary :all: -r requirements.txt
if errorlevel 1 goto offline
copy /y requirements.txt "%BASE%\installed.txt" >nul

:run
echo Adding the window library...
"%UV%" pip install --python "%PY%" --no-deps --require-hashes --only-binary :all: -r app-requirements.txt
if errorlevel 1 goto offline
"%UV%" pip install --python "%PY%" --no-deps --offline "windows\vendor\proxy_tools-0.1.0-py3-none-any.whl"
if errorlevel 1 goto offline
"%PY%" windows\make_shortcut.py
if errorlevel 1 goto crashed
echo.
echo Done. Desk Terminal is now on the Desktop and in the Start menu.
echo Close the old black window, if it is open, then open the new icon.
pause
exit /b 0

:offline
echo.
echo The installation did not finish. Check the internet connection and start again.
pause
exit /b 1

:damaged
del "%BASE%\uv.zip" 2>nul
echo.
echo The downloaded file is not the expected one, so it was deleted. Start again.
pause
exit /b 1

:crashed
echo.
echo The icon could not be created. Send Claude a photo of this window.
pause
exit /b 1
