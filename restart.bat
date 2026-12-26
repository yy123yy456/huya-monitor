@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY="
if exist "C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe" set "PY=C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe"
if not defined PY if exist "D:\python3\python.exe" set "PY=D:\python3\python.exe"
if not defined PY for /f "delims=" %%i in ('where python 2^>nul') do if not defined PY set "PY=%%i"

if not defined PY (
  echo   [!] 没有找到 Python
  pause
  exit /b 1
)

"%PY%" launch.py
echo.
pause
