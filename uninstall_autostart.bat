@echo off
chcp 65001 >nul
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
del /F /Q "%STARTUP%\HuyaMonitor.vbs" >nul 2>&1
echo 已取消开机自启。
pause
