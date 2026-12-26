@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
copy /Y "%~dp0start_silent.vbs" "%STARTUP%\HuyaMonitor.vbs" >nul
echo.
echo   已设置开机自启：%STARTUP%\HuyaMonitor.vbs
echo   取消自启：运行 uninstall_autostart.bat，或手动删除该文件。
echo.
pause
