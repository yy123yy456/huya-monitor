# 虎牙开播提醒器 · DANK1NG（蛋总）

监测虎牙主播 **DANK1NG**（房间号 **10188**）是否开播，一开播立刻提醒你。

纯 Python 标准库实现，零第三方依赖，Windows 10/11 可用。换成别的主播只需改房间号（见下方命令）。

## 快速开始

```bat
:: 先看一眼当前是否在播（只查一次）
python huya_monitor.py --once

:: 测一下提醒效果（假通知）
python huya_monitor.py --test --popup-seconds 8

:: 开始监测（默认 10188，60 秒一次）
python huya_monitor.py
```

Windows 下想后台常驻 + 开机自启：双击 `install_autostart.bat`（取消用 `uninstall_autostart.bat`）。

> `--test` 如果什么反应都没有，大概率是 Windows 的「专注助手 / 勿扰模式」把通知拦了，去
> `设置 → 系统 → 通知` 里把「专注助手」关掉，并确保「允许通知」打开。

## 提醒方式（同时触发）

| 方式 | 说明 |
| --- | --- |
| 桌面通知 | Windows 10/11 右下角 Toast 弹窗，带提醒音 |
| 弹窗 | 屏幕中间的对话框，60 秒后自动关闭 |
| 提示音 | 系统提示音连响 3 声 |
| 自动进房 | 自动用默认浏览器打开 `https://www.huya.com/10188` |
| 微信推送 | 可选，需自己配 Server 酱 SendKey（人不在电脑前时用） |

## 怎么用

**日常：什么都不用管**，开机自动在后台跑，开播就提醒。

| 想做什么 | 双击哪个 |
| --- | --- |
| 重启监测（改完配置后） | `restart.bat` |
| 停掉监测 | `stop.bat` |
| 查看运行过程 | `logs\monitor.log` |
| 带窗口看着它跑 | `start.bat`（会打印每分钟状态，关窗即停） |
| 取消开机自启 | `uninstall_autostart.bat` |
| 重新开启自启 | `install_autostart.bat` |

## 常用命令

```bat
python huya_monitor.py                      :: 默认监测 10188，60 秒一次
python huya_monitor.py -i 30                :: 30 秒检测一次（更灵敏）
python huya_monitor.py --once               :: 只查一次，看当前是否在播
python huya_monitor.py --no-browser         :: 开播时不自动打开浏览器
python huya_monitor.py --no-popup           :: 不要弹窗，只要桌面通知
python huya_monitor.py --room 其他房间号     :: 换成别的主播
python huya_monitor.py --sckey SCTxxxx      :: 开播时同时微信推送
```

## 文件说明

| 文件 | 作用 |
| --- | --- |
| `huya_monitor.py` | 主程序，纯 Python 标准库，无需装任何第三方包 |
| `launch.py` | 脱离式后台启动器（关掉窗口也不会被一起带走） |
| `config.example.json` | 配置模板：`room` 房间号、`interval` 间隔秒数、`sckey` 微信推送密钥；复制为 `config.json` 后修改（`config.json` 不会被提交） |
| `start.bat` | 带窗口启动（能看到实时状态） |
| `restart.bat` | 后台重启（先杀旧进程再拉起新的） |
| `stop.bat` | 停止后台监测 |
| `start_silent.vbs` | 静默启动脚本，被复制到「启动」文件夹实现开机自启 |
| `install_autostart.bat` / `uninstall_autostart.bat` | 设置 / 取消开机自启 |
| `logs/monitor.log` | 运行日志（超过 2MB 自动滚动为 .old） |
| `logs/console.log` | 后台进程的原始输出（排查崩溃用） |
| `logs/startup.log` | 开机自启脚本的执行记录：等了多久磁盘、多久网络、是否启动成功 |
| `monitor.pid` | 当前进程 PID（仅用于查看） |
| `monitor.lock` | 单实例文件锁，进程一死自动释放 |
| `state.json` | 记录上次状态和已提醒过的场次，避免重复轰炸 |

## 原理

每隔 N 秒请求虎牙公开接口
`https://mp.huya.com/cache.php?m=Live&do=profileRoom&roomid=10188`，
读取 `realLiveStatus` 字段：

- `ON` → 正在直播（触发提醒）
- `OFF` → 未开播
- `REPLAY` → 未开播，房间在放录像

同一场直播只提醒一次（用 `liveId` 去重）；掉线重连、重新开播会再次提醒。
网络异常不会退出，会自动退避重试。

## 配微信推送（可选）

1. 打开 https://sct.ftqq.com 用微信扫码登录，拿到一个 `SCT` 开头的 SendKey
2. 把 `config.example.json` 复制为 `config.json`，把你的 key 填进 `"sckey"` 字段
3. 双击 `restart.bat` 生效。开播时手机微信会收到「服务号」消息

## 注意

- 本工具只是读取公开的直播状态接口，不登录、不改动你的账号
- `config.json`、`logs/`、`state.json` 等本机文件已写进 `.gitignore`，不会上传；**不要把 Server 酱 SendKey 提交进仓库**
- 电脑关机 / 休眠时无法监测（要 24 小时盯请配微信推送 + 让电脑不休眠）
- 长时间挂机建议把检测间隔设成 60~120 秒，别太频繁
- 文件夹可以整体搬到别处，但搬完要改 `start_silent.vbs` 里的回退路径，并重跑 `install_autostart.bat`
