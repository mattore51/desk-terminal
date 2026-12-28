@echo off
setlocal
title Desk Terminal phone setup
cd /d "%~dp0"
set "BASE=%LOCALAPPDATA%\DeskTerminal"
set "PY=%BASE%\env\Scripts\python.exe"
set "DESK_DATA=%BASE%\data"
set "PYTHONUTF8=1"
set "PYTHONHOME="
set "PYTHONPATH="
if exist "%PY%" goto run
echo Start INSTALL APP.bat first, then this file.
pause
exit /b 1

:run
"%PY%" windows\setup_phone.py
echo.
pause
