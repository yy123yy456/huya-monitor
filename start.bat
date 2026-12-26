@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 虎牙开播提醒 - DANK1NG(10188)

set "PY="
if exist "C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe" set "PY=C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe"
if not defined PY if exist "D:\python3\python.exe" set "PY=D:\python3\python.exe"
if not defined PY for /f "delims=" %%i in ('where python 2^>nul') do if not defined PY set "PY=%%i"

if not defined PY (
  echo.
  echo   [!] 没有找到 Python。请先安装 Python 3.9+ 并勾选 "Add python.exe to PATH"
  echo       下载地址：https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

echo 使用解释器：%PY%
"%PY%" huya_monitor.py %*
pause
