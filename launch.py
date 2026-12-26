#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
在后台静默启动 / 重启开播监测进程（Windows）。
双击「restart.bat」等价于运行本脚本。

用 DETACHED_PROCESS 让子进程完全脱离当前控制台：关掉窗口 / 结束父进程都不会
把监测一起带走。

结束旧实例时按「命令行含 huya_monitor.py」精确匹配，绝不使用裸 PID ——
Windows 的 PID 会被复用，按 PID 杀有误杀无关程序的风险。
"""
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
CONSOLE_LOG = os.path.join(BASE, "logs", "console.log")

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000


def say(msg):
    """pythonw 下没有 stdout，静默失败即可。"""
    try:
        print(msg)
    except Exception:
        pass


def find_pythonw():
    cands = []
    exe = sys.executable or ""
    if exe.lower().endswith("python.exe"):
        cands.append(exe[:-len("python.exe")] + "pythonw.exe")
    cands += [
        r"C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe",
        r"D:\python3\pythonw.exe",
        r"C:\Python313\pythonw.exe",
    ]
    for c in cands:
        if c and os.path.exists(c):
            return c
    return exe


def stop_old():
    ps = (
        "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' or Name='python.exe'\" | "
        "Where-Object { $_.CommandLine -like '*huya_monitor.py*' } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; "
        "Write-Output $_.ProcessId }"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            capture_output=True, timeout=30,
            creationflags=CREATE_NO_WINDOW,
        )
        text = (r.stdout or b"").decode("utf-8", "replace")
        return [x.strip() for x in text.splitlines() if x.strip().isdigit()]
    except Exception as e:
        say("结束旧进程时出错（忽略）：%s" % e)
        return []


def main():
    old = stop_old()
    if old:
        say("已结束旧实例 PID: %s" % ", ".join(old))

    pyw = find_pythonw()
    script = os.path.join(BASE, "huya_monitor.py")
    if not os.path.exists(script):
        say("找不到 huya_monitor.py，启动失败")
        return 1

    os.makedirs(os.path.dirname(CONSOLE_LOG), exist_ok=True)
    out = open(CONSOLE_LOG, "ab")
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    p = subprocess.Popen(
        [pyw, script],
        cwd=BASE,
        stdin=subprocess.DEVNULL,
        stdout=out,
        stderr=out,
        env=env,
        creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
        close_fds=True,
    )

    say("已在后台启动监测，PID=%s" % p.pid)
    say("日志：%s" % os.path.join(BASE, "logs", "monitor.log"))
    say("停止：双击 stop.bat")

    import time
    time.sleep(2.5)
    rc = p.poll()
    if rc is not None:
        say("注意：进程启动后立刻退出了（返回码 %s），请看 logs\\console.log" % rc)
        return 1
    say("确认存活。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
