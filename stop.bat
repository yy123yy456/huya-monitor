@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*huya_monitor.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('已结束进程 PID ' + $_.ProcessId) }"
echo.
echo 如果没有看到 "已结束进程"，说明监测脚本本来就没在运行。
pause
