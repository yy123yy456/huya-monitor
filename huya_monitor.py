#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
虎牙直播开播提醒器
----------------------------------
轮询虎牙公开接口，监测指定主播是否开播；开播瞬间触发：
  1) Windows 10/11 桌面通知（Toast）
  2) 弹窗提示（可自动关闭）
  3) 提示音
  4) 可选：自动打开浏览器进入直播间
  5) 可选：Server 酱微信推送（人不在电脑前也能收到）

用法：
  python huya_monitor.py                      # 默认监测 DANK1NG(10188)，60 秒一次
  python huya_monitor.py --room 10188 -i 30   # 30 秒一次
  python huya_monitor.py --once               # 只查一次当前状态
  python huya_monitor.py --test               # 测试提醒效果（发一条假通知）
  python huya_monitor.py --no-browser         # 开播时不自动打开浏览器
  python huya_monitor.py --sckey XXXX         # 开播时微信推送（Server酱）
"""

import argparse
import atexit
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ---------------------------------------------------------------- 配置
API_URL = "https://mp.huya.com/cache.php?m=Live&do=profileRoom&roomid={room}"
ROOM_URL = "https://www.huya.com/{room}"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "logs", "monitor.log")
STATE_FILE = os.path.join(BASE_DIR, "state.json")
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
PID_FILE = os.path.join(BASE_DIR, "monitor.pid")
LOCK_FILE = os.path.join(BASE_DIR, "monitor.lock")

DEFAULT_ROOM = "10188"          # DANK1NG
DEFAULT_INTERVAL = 60           # 秒


# ---------------------------------------------------------------- 基础工具
def log(msg, quiet=False):
    line = "[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    if not quiet:
        print(line, flush=True)
    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 2 * 1024 * 1024:
            os.replace(LOG_FILE, LOG_FILE + ".old")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def run_powershell(ps_script, wait=False):
    """用 -EncodedCommand 传参，避免中文/引号转义问题。"""
    encoded = base64.b64encode(ps_script.encode("utf-16-le")).decode("ascii")
    cmd = ["powershell", "-NoProfile", "-NonInteractive",
           "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded]
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,
                             creationflags=0x08000000)  # CREATE_NO_WINDOW
        if wait:
            p.wait(timeout=30)
        return True
    except Exception as e:
        log("调用 PowerShell 失败: %s" % e)
        return False


def _pid_alive(pid):
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, int(pid))
        if h:
            ctypes.windll.kernel32.CloseHandle(h)
            return True
        return False
    except Exception:
        try:
            os.kill(int(pid), 0)
            return True
        except Exception:
            return False


_lock_handle = None


def acquire_single_instance():
    """
    用文件独占锁做单实例保护。
    比"读 pid 判断存活"可靠：进程一死，系统立刻释放锁；也不会被 PID 复用骗到。
    """
    global _lock_handle
    fh = None
    try:
        import msvcrt
        fh = open(LOCK_FILE, "a+b")
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            try:
                fh.close()
            except Exception:
                pass
            return False
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()).encode("ascii"))
        fh.flush()
        _lock_handle = fh
    except Exception:
        try:
            if fh:
                fh.close()
        except Exception:
            pass
        return False
    try:
        with open(PID_FILE, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except Exception:
        pass
    return True


def release_pid():
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            if int(f.read().strip()) == os.getpid():
                os.remove(PID_FILE)
    except Exception:
        pass


# ---------------------------------------------------------------- 查询状态
def query_room(room):
    req = urllib.request.Request(
        API_URL.format(room=room),
        headers={"User-Agent": UA, "Referer": ROOM_URL.format(room=room)},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8", "replace"))

    if payload.get("status") != 200:
        raise RuntimeError("接口返回 status=%s" % payload.get("status"))

    data = payload.get("data") or {}
    live = data.get("liveData") or {}
    profile = data.get("profileInfo") or {}
    return {
        "status": (data.get("realLiveStatus") or data.get("liveStatus") or "").upper(),
        "nick": live.get("nick") or profile.get("nick") or room,
        "title": live.get("introduction") or "",
        "game": live.get("gameFullName") or "",
        "live_id": str(live.get("liveId") or ""),
        "attendee": live.get("attendeeCount") or 0,
        "start_time": live.get("startTime"),
    }


# ---------------------------------------------------------------- 提醒方式
def toast(title, lines):
    body = "   ".join(l.replace("\n", " ") for l in lines)
    ps = r'''
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
$xml = @"
<toast scenario="reminder" duration="long">
  <visual>
    <binding template="ToastGeneric">
      <text><![CDATA[__TITLE__]]></text>
      <text><![CDATA[__BODY__]]></text>
    </binding>
  </visual>
  <audio src="ms-winsoundevent:Notification.Reminder"/>
</toast>
"@
$doc = New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml($xml)
$appId = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($doc)
'''
    ps = ps.replace("__TITLE__", title.replace("]]>", "")).replace("__BODY__", body.replace("]]>", ""))
    return run_powershell(ps)


def popup(title, message, seconds=60):
    ps = r'''
$ws = New-Object -ComObject WScript.Shell
$null = $ws.Popup("__MSG__", __SEC__, "__TITLE__", 64 + 4096)
'''
    ps = (ps.replace("__MSG__", message.replace('"', "'").replace("\n", "`n"))
            .replace("__TITLE__", title.replace('"', "'"))
            .replace("__SEC__", str(int(seconds))))
    return run_powershell(ps)


def beep(times=3):
    try:
        import winsound
        for _ in range(times):
            winsound.MessageBeep(winsound.MB_ICONHAND)
            time.sleep(0.35)
    except Exception:
        pass


def open_browser(url):
    try:
        os.startfile(url)
    except Exception:
        try:
            subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)
        except Exception:
            pass


def push_serverchan(sckey, title, desp):
    if not sckey:
        return False
    try:
        url = "https://sctapi.ftqq.com/%s.send" % sckey
        data = urllib.parse.urlencode({"title": title, "desp": desp}).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
        return True
    except Exception as e:
        log("微信推送失败: %s" % e)
        return False


def alert(info, room, args):
    title = "%s 开播了！" % info["nick"]
    lines = [
        "房间号：%s" % room,
        "分区：%s" % (info["game"] or "-"),
        "标题：%s" % (info["title"] or "-"),
        "时间：%s" % datetime.now().strftime("%H:%M:%S"),
    ]
    url = ROOM_URL.format(room=room)
    log("★ 开播提醒触发 → %s | %s | %s" % (info["nick"], info["game"], info["title"]))

    if not args.no_sound:
        beep()
    if not args.no_toast:
        toast(title, lines)
    if not args.no_popup:
        popup(title, "\n".join(lines + ["", url]), seconds=args.popup_seconds)
    if not args.no_browser:
        open_browser(url)
    if args.sckey:
        push_serverchan(args.sckey, title, "\n\n".join(lines + ["直播间：" + url]))


# ---------------------------------------------------------------- 主流程
def parse_args():
    p = argparse.ArgumentParser(description="虎牙直播开播提醒器")
    p.add_argument("--room", "-r", default=None, help="房间号（默认 %s）" % DEFAULT_ROOM)
    p.add_argument("--interval", "-i", type=int, default=None,
                   help="检测间隔秒数（默认 %d）" % DEFAULT_INTERVAL)
    p.add_argument("--once", action="store_true", help="只查询一次当前状态")
    p.add_argument("--test", action="store_true", help="发送一次测试提醒")
    p.add_argument("--no-browser", action="store_true", help="开播时不自动打开浏览器")
    p.add_argument("--no-sound", action="store_true", help="关闭提示音")
    p.add_argument("--no-toast", action="store_true", help="关闭桌面通知")
    p.add_argument("--no-popup", action="store_true", help="关闭弹窗")
    p.add_argument("--popup-seconds", type=int, default=60, help="弹窗自动关闭秒数，0=不自动关闭")
    p.add_argument("--sckey", default=None, help="Server酱 SendKey，用于微信推送")
    p.add_argument("--quiet", "-q", action="store_true", help="减少控制台输出")
    return p.parse_args()


def main():
    args = parse_args()
    cfg = load_json(CONFIG_FILE, {})
    room = str(args.room or cfg.get("room") or DEFAULT_ROOM)
    interval = args.interval or int(cfg.get("interval") or DEFAULT_INTERVAL)
    if not args.sckey:
        args.sckey = cfg.get("sckey") or os.environ.get("SERVERCHAN_KEY") or ""

    if args.test:
        log("发送测试提醒…")
        fake = {"nick": "DANK1NG(测试)", "title": "这是一条测试提醒",
                "game": "CS2", "live_id": "test"}
        saved_browser, args.no_browser = args.no_browser, True
        alert(fake, room, args)
        args.no_browser = saved_browser
        log("测试完成。若没看到通知，请检查 Windows 通知设置（勿扰模式/专注助手）。")
        return 0

    if not args.once:
        if not acquire_single_instance():
            log("检测到已有监测进程在运行，本进程退出（避免重复提醒）。")
            return 0
        atexit.register(release_pid)

    state = load_json(STATE_FILE, {})
    last_status = state.get("status")
    notified_id = state.get("notified_live_id")

    log("=" * 56)
    log("虎牙开播提醒已启动 | 房间 %s | 每 %d 秒检测一次" % (room, interval))
    log("退出请按 Ctrl+C 或直接关闭窗口")
    log("=" * 56)

    fail_streak = 0
    try:
        while True:
            try:
                info = query_room(room)
                fail_streak = 0
                status = info["status"]
                prev_status = last_status

                if args.once:
                    print(json.dumps(info, ensure_ascii=False, indent=2))
                    print("开播状态：%s" % ("直播中" if status == "ON" else
                                        ("回放中" if status == "REPLAY" else "未开播")))
                    return 0

                if status != last_status:
                    log("状态变化：%s → %s（%s）" % (last_status or "-", status, info["nick"]))
                    last_status = status
                    save_json(STATE_FILE, {"status": status,
                                           "notified_live_id": notified_id,
                                           "last_update": datetime.now().isoformat()})

                if status == "ON" and (prev_status != "ON" or info["live_id"] != notified_id):
                    alert(info, room, args)
                    notified_id = info["live_id"]
                    save_json(STATE_FILE, {"status": status,
                                           "notified_live_id": notified_id,
                                           "last_update": datetime.now().isoformat()})
                elif status == "ON":
                    if not args.quiet:
                        log("直播中（已提醒过本场，liveId=%s），继续监测…" % info["live_id"][:12])
                else:
                    if not args.quiet:
                        log("未开播（%s），%d 秒后复查…" % (status or "OFF", interval))

            except KeyboardInterrupt:
                raise
            except Exception as e:
                fail_streak += 1
                wait = min(interval * fail_streak, 300)
                log("检测失败(%d)：%s → %d 秒后重试" % (fail_streak, e, wait))
                time.sleep(wait)
                continue

            time.sleep(interval)
    except KeyboardInterrupt:
        log("已停止监测。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
