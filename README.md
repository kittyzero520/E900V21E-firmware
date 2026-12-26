# 创维 E900V21E（S905L3-B）精简 ATV 固件与修复（免费分享）

> **免费分享，谢绝倒卖。** 本仓库提供适用于创维 **E900V21E** 电信定制机顶盒（晶晨 Amlogic S905L3-B、1GB 内存、Android 9）的精简定制固件、问题根因分析、可复现离线打包脚本与运维文档。固件镜像通过 GitHub **Releases** 免费发布，所有修改点均公开在仓库源码与脚本中，任何人都可以审计、校验或自行重新打包。
>
> **刷机有风险，操作需谨慎。** 刷机前请确认你的盒子型号、存储介质（eMMC / NAND）和 Wi-Fi 芯片与本固件匹配，并了解双清会清除用户数据。因刷机操作不当、型号不匹配或硬件差异造成的后果由操作者自行承担。

---

## 目录

1. [适用机型与硬件规格](#1-适用机型与硬件规格)
2. [当前推荐固件：v6n](#2-当前推荐固件v6n)
3. [版本演进与基线说明（为什么严格基于 v6j）](#3-版本演进与基线说明为什么严格基于-v6j)
4. [固件下载与完整性校验](#4-固件下载与完整性校验)
5. [三大问题根因与修复详解](#5-三大问题根因与修复详解)
6. [未改动的部分与分区级回归保证](#6-未改动的部分与分区级回归保证)
7. [仓库目录结构说明](#7-仓库目录结构说明)
8. [刷机教程（USB Burning Tool 与“双选/双钩”详解）](#8-刷机教程usb-burning-tool-与双选双钩详解)
9. [刷机后验证清单与通过标准](#9-刷机后验证清单与通过标准)
10. [日常运维通道与故障自愈](#10-日常运维通道与故障自愈)
11. [在 Mac 上离线复现固件（无需 Linux 服务器）](#11-在-mac-上离线复现固件无需-linux-服务器)
12. [已知限制与注意事项](#12-已知限制与注意事项)
13. [常见问题 FAQ](#13-常见问题-faq)
14. [详细技术文档索引](#14-详细技术文档索引)
15. [免责声明与安全提示](#15-免责声明与安全提示)

---

## 1. 适用机型与硬件规格

### 1.1 适用硬件基准（实测参数）

| 项目 | 参数 |
|---|---|
| 产品型号 | 创维 E900V21E（中国电信 IPTV 定制机顶盒） |
| 设备代号（`ro.product.device`） | `p291_iptv` |
| 出厂固件指纹 | `E900V21E/E900V21E/E900V21E:9/PPR1.180610.011/20220825:userdebug/test-keys` |
| SoC | Amlogic S905L3-B（晶晨 p291 平台衍生） |
| CPU | 4 × ARM Cortex-A53，1.2 GHz，**armeabi-v7a（32 位用户态运行）**，支持 NEON/VFPv4 |
| GPU / 解码 | Mali-450；硬解 H.264 / H.265（4K），支持 Dolby Vision 标识 |
| 内存（RAM） | **1 GB DDR**（`MemTotal` 约 1,012,112 kB ≈ 988 MB） |
| 存储（eMMC） | **约 7 GB eMMC**（实测 `14598144` 扇区 × 512 B ≈ 6.97 GB，含 RPMB；`/data` 约 2.7 GB，`/cache` 约 976 MB） |
| Wi-Fi / 蓝牙 | **展锐 UWE5621DS**（SDIO 接口，内核外挂 `.ko` 驱动加载；兼容以往型号 Wi-Fi 驱动） |
| 有线网络 | 板载以太网（`eth0`） |
| 视频/外设 | HDMI（默认 1080p60，支持 CEC）、AV 输出、USB（functionfs adb）、SD 卡槽、红外遥控（IR）、蓝牙遥控 |
| 系统版本 | Android 9（API 28，`PPR1.180610.011`） |
| 内核版本 | Linux 4.9.113（2022-08-25 编译） |
| SELinux | Permissive（`ro.boot.selinux=disabled`），userdebug / test-keys |
| 桌面（Launcher） | **Aerial TV 桌面**（`app.orchard.tv` v2.12，Apple TV 风格，`/system/app/Aerial/Aerial.apk` 系统级内置） |

### 1.2 哪些盒子不要直接刷

- **不是创维 E900V21E / `p291_iptv` 板型**的机器（例如其他型号的 S905L3A / S905L3B 盒子，主板供电、DDR 时序、设备树和 Wi-Fi 模组可能不同）。
- **NAND 闪存版**主板（本固件针对约 7 GB eMMC 版本制作与验证，分区布局不同）。
- 无法确认硬件时，可先开机执行以下命令核对：

```bash
getprop ro.product.device          # 期望输出：p291_iptv
cat /proc/cpuinfo | grep -i model  # 核对 SoC / Hardware
df -h /data                        # 核对 data 分区约 2.7G（eMMC 版特征）
getprop ro.hardware                # 核对 p291 平台标识
```

---

## 2. 当前推荐固件：v6n

- **固件名称**：`E900V21E_v6n_final.img`
- **严格基线**：`E900V21E_v6j_final.img`（实机原本刷入的版本，md5 `ae3afb7069423ef35f8cee9d4a45b5b5`）
- **解决问题**（仅限以下 3 项针对性修复，不夹带任何其他改动）：
  1. **ADB 进程异常终止 / 掉线**（过一段时间后 `adb connect` 断开或端口拒绝连接）；
  2. **遥控器 HOME 键功能异常**（按 HOME 回不到桌面、无效或报错）；
  3. **喵喵影视返回 / 退出异常**（在喵喵影视里按返回键提示退出，确认后黑屏）。
- **下载地址**：<https://github.com/kittyzero520/E900V21E-firmware/releases/tag/v6n>
- **已作废、请勿再刷**：`v6l`、`v6m` 两个中间包。它们误基于 `v6k` 制作，会额外带入 `zz_stopdaemons` 开机停守护钩子。如果你手里有 `v6l` / `v6m` 的镜像文件，请删除或弃用，改用 `v6n`。

---

## 3. 版本演进与基线说明（为什么严格基于 v6j）

在排查过程中发现一个重要事实：实机刷的是 **`v6j`**，而不是早前以为的 `v6k`。通过对两个原始镜像容器和文件系统的逐字节比对，确认差异如下：

### 3.1 `v6j` 与 `v6k` 的精确差异（实测，非猜测）

- 容器内共 30 个条目，**只有 `system.PARTITION` 和 `system.VERIFY` 两项不同**；`boot`、`bootloader`、`dtbo`、`logo`、`product`、`recovery`、`vbmeta`、`skmac`、`skparam`、`vendor` 等其余 **28 项逐字节一致**。
- 解开 `system` 后全树对比：原有 **2420 个文件**的 md5、权限（mode）、属主/属组（uid/gid）**全部一致**；`/system/etc/init/` 下 `iptvd.rc` 和 `screencontrol.rc` 在两者中都存在。
- `v6k` 相比 `v6j` **仅多出 2 个文件**：
  - `/bin/stop_daemons.sh`（0755）
  - `/etc/init/zz_stopdaemons.rc`（0644）——该脚本在 `sys.boot_completed=1` 后启动 `zzstop` 服务，执行 `stop skyworth_tr069`、`stop iptvd`、`stop skparamd`、`stop skfactory`、`stop screencontrol`、`stop perfprofd`、`stop miracast_hdcp2`，并 `pkill -f libpcapcmcc`。

### 3.2 为什么 v6n 不采用 v6k 的停守护方案

1. 该平台有明确实证教训：**物理删除或粗暴干预 native 守护进程（`tr069` / `iptvd` / `skparamd` / `skfactory` / `screencontrol` 等）会引入开机循环重启风险**（v6g 等早期版本曾因此翻车）。`v6j` 保留这些守护进程原样运行，是实测最稳定的现网基线。
2. ADB 掉线的元凶 `softdetector` 三件套（`startsoftdetector.sh`、`libpcapcmcc.so`、SoftDetector APK）在 `v6j` 中**本来就已经物理删除**了，不需要靠停守护脚本来压制它。`v6n` 只需解决 `v6j` 剩余的 ADB 自愈与桌面/HOME 链路问题即可，不动系统守护模型。

---

## 4. 固件下载与完整性校验

### 4.1 为什么 Release 里是 3 个 7z 分卷

GitHub 单个 Release 附件虽允许最大 2 GB，但在实际上传 `939 MB` 单文件镜像时，跨境上传链路在约 250~295 MB 处多次出现 TCP 流量归零。改用 `7z` 高压缩并切成 160 MB 分卷后，总体积压缩到约 **350 MB**，分卷上传稳定完成。下载方只需下齐 3 个分卷解压一次即可。

### 4.2 Release `v6n` 附件与解压后镜像哈希对照表

下载页面：<https://github.com/kittyzero520/E900V21E-firmware/releases/tag/v6n>

| 文件名 | 大小（字节） | SHA-256 |
|---|---:|---|
| `E900V21E_v6n_final.7z.001` | 167,772,160 | `be887c8f8b87addef05c7b5e9610d2ba395c1fbd58bb92cf7e64068e92159050` |
| `E900V21E_v6n_final.7z.002` | 167,772,160 | `2a31c2700921fc7f1bba4c4aa89087951c8f7d39f50deabec64787f4dce6a98c` |
| `E900V21E_v6n_final.7z.003` | 14,689,197 | `9f403c511e8ff868250c205a88fb20c0d110b0ecb2a4a4c9debfc80e52b5ed2e` |
| `SHA256SUMS.txt` | 365 | 内含上述 3 卷与解压后 `.img` 的 sha256 清单 |

解压出来的完整镜像：

| 项目 | 值 |
|---|---|
| 文件名 | `E900V21E_v6n_final.img` |
| 文件大小 | **939,034,080 字节**（约 895.5 MiB） |
| MD5 | `2776284d0076d5ac4a90f8989d8979c0` |
| SHA-256 | `34c57f6128dba3467fdff1542ecf5819d174baf6781a38b909df5a3c103d702f` |
| 容器头 CRC32 | `1b78df6f`（晶晨 `aml_image_v2` 头部 CRC 自洽） |

### 4.3 解压与校验步骤

**Windows（推荐 7-Zip 或 WinRAR）**

1. 将 `E900V21E_v6n_final.7z.001`、`.002`、`.003` 三个文件放在**同一个文件夹**内，文件名不要改动。
2. 右键点击 `.001` → **7-Zip → 解压到当前位置**（WinRAR 同理：右键 `.001` 解压）。软件会自动合并后续分卷，得到 `E900V21E_v6n_final.img`。
3. 用命令提示符或 PowerShell 校验（任选其一）：

```powershell
certutil -hashfile E900V21E_v6n_final.img SHA256
certutil -hashfile E900V21E_v6n_final.img MD5
```

**macOS / Linux**

```bash
# 安装 7zip（macOS: brew install sevenzip；Ubuntu/Debian: sudo apt install p7zip-full）
7zz x E900V21E_v6n_final.7z.001    # 某些发行版命令名为 7z 或 7za

# 校验
shasum -a 256 E900V21E_v6n_final.img
md5sum E900V21E_v6n_final.img      # macOS 自带命令为 md5 -q E900V21E_v6n_final.img
```

> 如果只想用现成固件刷机，到这一步即可，**不需要克隆仓库、不需要安装 Python 或任何编译工具**。

### 4.4 三个关键文件的用途说明（`system_new.PARTITION`、`vendor_new.PARTITION`、`SHA256SUMS.txt`）

在打包和分发过程中会接触到大镜像文件之外的三个文件。本地构建目录 `work/` 中的临时中间产物清理掉也没关系，它们**没有丢失**，都可以从 Release 附件中提取或直接下载、或用脚本随时重新生成：

| 文件名 | 它是什么 | 大小 | 现在从哪里能拿到 |
|---|---|---:|---|
| `system_new.PARTITION` | 修改后的 **`/system` 分区镜像**（Android sparse ext4 稀疏格式） | 664,859,512 字节（约 634 MB） | ①已打包在 `E900V21E_v6n_final.img` 里（条目名 `system.PARTITION`），用 `aml_image.py extract` 提取；②用 `build_v6n.sh` 从 v6j 基线重新生成 |
| `vendor_new.PARTITION` | 修改后的 **`/vendor` 分区镜像**（Android sparse ext4 稀疏格式） | 210,584,400 字节（约 201 MB） | ①已打包在 `E900V21E_v6n_final.img` 里（条目名 `vendor.PARTITION`），用 `aml_image.py extract` 提取；②用 `build_v6n.sh` 重新生成 |
| `SHA256SUMS.txt` | **SHA-256 校验清单**纯文本（共 4 行，标准 `sha256sum` 格式） | 365 字节 | **直接作为独立附件挂在 [Release v6n 页面](https://github.com/kittyzero520/E900V21E-firmware/releases/tag/v6n)**，不用解压 7z 就能直接下载 |

#### 1. `system_new.PARTITION` 详细说明

- **干什么用**：它装的是修复后的整个 `/system` 分区内容（即加入了 `IcntvHomeShim.apk`、`zz_adb_watchdog.sh`、更新了 `zz_keepadb.rc` 之后的 system）。重打 `aml_image_v2` 固件包时，通过 `--set system=...` 把它替换进容器的 `system` 分区：
  ```bash
  python3 tools/aml_image.py repack 原始基线.img 新固件.img \
    --set system=system_new.PARTITION vendor=vendor_new.PARTITION
  ```
  重打时工具会自动为新的 `system` 生成 sha1 校验写入 `system.VERIFY` 并更新容器头 CRC32，其他分区原样保留。
- **为什么只有 634 MB（而 ext4 原始盘是 1.28 GB）**：它是 Android sparse 稀疏格式，不存储分区里全为 0 的空白块，刷机或 `simg2img` 解包时会还原成完整大小的分区。
- **怎么单独提取出来**（下载解压好 `E900V21E_v6n_final.img` 后执行）：
  ```bash
  python3 tools/aml_image.py extract E900V21E_v6n_final.img system.PARTITION system_new.PARTITION
  ```
  提取出来的文件与打包时用的 `system_new.PARTITION` 逐字节一致。
- **怎么从零重建**：`firmware/v6n/build_v6n.sh` 运行过程中会在其临时目录 `firmware/v6n/build_tmp/` 下生成同名等价物 `system.PARTITION`（重打前最后一步由 `img2simg` 产出）。

#### 2. `vendor_new.PARTITION` 详细说明

- **干什么用**：它装的是修复后的 `/vendor` 分区内容（仅把 `build.prop` 里 9 行桌面属性改为 `app.orchard.tv`，其余 1138 项与 v6j 完全相同）。通过上面的 `--set vendor=vendor_new.PARTITION` 参数替换进容器并自动更新 `vendor.VERIFY`。
- **怎么单独提取出来**：
  ```bash
  python3 tools/aml_image.py extract E900V21E_v6n_final.img vendor.PARTITION vendor_new.PARTITION
  ```
- **怎么从零重建**：同 `build_v6n.sh`，产出在 `firmware/v6n/build_tmp/vendor.PARTITION`。

#### 3. `SHA256SUMS.txt` 详细说明

- **内容格式**：共 4 行，每行是“64 位十六进制 SHA-256 + 两个空格 + 文件名”：

  ```text
  34c57f6128dba3467fdff1542ecf5819d174baf6781a38b909df5a3c103d702f  E900V21E_v6n_final.img
  be887c8f8b87addef05c7b5e9610d2ba395c1fbd58bb92cf7e64068e92159050  E900V21E_v6n_final.7z.001
  2a31c2700921fc7f1bba4c4aa89087951c8f7d39f50deabec64787f4dce6a98c  E900V21E_v6n_final.7z.002
  9f403c511e8ff868250c205a88fb20c0d110b0ecb2a4a4c9debfc80e52b5ed2e  E900V21E_v6n_final.7z.003
  ```

- **干什么用**：验证下载或转发过程中文件有没有被截断、损坏或被二次篡改。把 `SHA256SUMS.txt` 和这 4 个文件放在**同一个目录**下执行一条命令即可一次性全部核对：

  ```bash
  # macOS / Linux（macOS 若无 sha256sum 可用 brew install coreutils 或 gsha256sum）
  sha256sum -c SHA256SUMS.txt
  # macOS 自带 shasum 也可以：
  shasum -a 256 -c SHA256SUMS.txt
  ```

  每行显示 `OK` 即表示该文件与发布时完全一致；只下载了 3 个分卷、尚未解压出 `.img` 时，校验清单会提示 `E900V21E_v6n_final.img` 找不到，这是正常的，解压出 `.img` 后再跑一次或忽略该条提示即可。
- **为什么仓库 git 里不直接存 `*.PARTITION`**：仓库 `.gitignore` 已排除所有 `*.PARTITION` 等大体积二进制镜像，避免每次构建都在 git 历史里塞进几百 MB 的二进制文件导致仓库膨胀。需要它们时随时可以从 Release 提取或用脚本生成。

---

## 5. 三大问题根因与修复详解

### 5.1 修改总览表

| # | 问题 | 根因（framework / 属性级） | 修复方式 | 改动范围 |
|---|---|---|---|---|
| 1 | ADB 进程异常终止或掉线 | ① 出厂 `/data/property` 残留或外部逻辑把 `sys.usb.config` 写成 `none`，触发 init `stop adbd`（原 4 行守卫可拦截）；② **adbd 被直接 `stop adbd` 或 kill 掉，而 `sys.usb.config` 属性不变**时，没有任何机制把 adbd 拉起来。注：主动杀 ADB 的 `softdetector` 三件套在 `v6j` 已删除 | 保留原 `zz_keepadb.rc` 4 行属性守卫，追加 init 服务 `zz_adb_watchdog`，开机完成后每 10 秒巡检一次 adbd 状态并自动拉起 | 修改 `/etc/init/zz_keepadb.rc`；新增 `/bin/zz_adb_watchdog.sh` |
| 2 | HOME 键功能异常 | `PhoneWindowManager.startDockOrHome` 读取系统属性 `epg.launcher.packagename` 决定 HOME 目标，原值是未安装的 `com.tvpusher.gklauncher`（当贝桌面）。`getLaunchIntentForPackage` 返回 `null` → 后续 `putExtra` 触发空指针异常（反汇编偏移 `0x340c1a`）；另有 `isStartLauncher` 中 `getRunningTasks(1).get(0)` 在空任务列表时越界（`0x33487a`） | 将 `vendor/build.prop` 中 9 项桌面/Launcher 属性统一指向系统内置的 Aerial 桌面 `app.orchard.tv` | 仅改 `/vendor/build.prop` 中 9 行 |
| 3 | 喵喵影视退出后黑屏 | 创维固件的 `ActivityManagerService.startHomeActivityLocked` **硬编码**拉起 `tv.icntv.ott/.icntv`（已在 `services.vdex` md5 `a5205c300cbe41adefc48237931b1629` 反汇编核实，偏移 `0x10df40`）。该包未安装 → 日志 `No home screen found` → HOME 任务栈为空导致黑屏 | 新增极小的转发壳 `/system/app/IcntvHomeShim/IcntvHomeShim.apk`（包名 `tv.icntv.ott`、Activity `.icntv`，**不带 HOME/LAUNCHER category**），`onCreate` 显式把请求转发给 Aerial 桌面后立即 `finish()` | 新增 1 个 APK（8611 字节） |

完整的反汇编定位、实机日志和核对过程见：
[`docs/E900V21E_退出黑屏与HOME键根因核对.md`](docs/E900V21E_退出黑屏与HOME键根因核对.md)。

---

### 5.2 修复 1：ADB 掉线自愈（`zz_keepadb.rc` + `zz_adb_watchdog.sh`）

**文件 1**：`/system/etc/init/zz_keepadb.rc`（完整内容如下）

```rc
on property:sys.usb.config=none
    setprop persist.sys.usb.config adb
    setprop sys.usb.config adb
    start adbd

service zz_adb_watchdog /system/bin/sh /system/bin/zz_adb_watchdog.sh
    class late_start
    user root
    disabled
    seclabel u:r:shell:s0

on property:sys.boot_completed=1
    start zz_adb_watchdog
```

**文件 2**：`/system/bin/zz_adb_watchdog.sh` 工作原理

- 每 10 秒读取 `getprop init.svc.adbd`。
- 当状态既不是 `running` 也不是 `restarting` 时：
  1. 向日志 `/data/local/tmp/zz_adb_watchdog.log` 追加一行带时间戳的恢复记录；
  2. 强制 `persist.sys.usb.config=adb`；若 `sys.usb.config` 不是 `adb`，则设置 `sys.usb.config adb`（利用 init 属性触发器拉起 adbd），否则直接执行 `start adbd`；
  3. 等待 2 秒后若仍未运行，执行一次 `sys.usb.config none → 1s → adb` 回放并 `start adbd`，强制重新初始化 USB functionfs 绑定。
- **为什么不会死循环**：adbd 正常处于 `running` 时看门狗只做一次 `getprop` 然后 `sleep 10`，CPU 开销几乎为零；只有 adbd 真正异常退出时才介入。
- **日志很小吗**：日志只在发生掉线恢复时写一行，正常运行不会产生日志膨胀。若长期异常反复重启，可查看该日志定位。

---

### 5.3 修复 2：HOME 键桌面属性修正（`/vendor/build.prop`）

只改了以下 9 行（第 165~173 行），文件其余内容与 `v6j` 原文件完全一致：

| 属性名 | v6j 原值（未安装，导致 NPE） | v6n 新值（系统内置 Aerial） |
|---|---|---|
| `epg.launcher.packagename` | `com.tvpusher.gklauncher` | `app.orchard.tv` |
| `epg.launcher.classname` | `com.tvpusher.gklauncher.mvp.ui.activity.WelcomeActivity` | `app.orchard.tv.MainActivity` |
| `ro.default.launcher.activity` | `com.tvpusher.gklauncher.mvp.ui.activity.WelcomeActivity` | `app.orchard.tv.MainActivity` |
| `persist.sys.launcher` | `com.tvpusher.gklauncher` | `app.orchard.tv` |
| `sys.deflauncher.pkg` | `com.tvpusher.gklauncher` | `app.orchard.tv` |
| `sys.deflauncher.cls` | `com.tvpusher.gklauncher.mvp.ui.activity.WelcomeActivity` | `app.orchard.tv.MainActivity` |
| `persist.sys.deflauncherpkg` | `com.tvpusher.gklauncher` | `app.orchard.tv` |
| `persist.sys.deflauncherclass` | `com.tvpusher.gklauncher.mvp.ui.activity.WelcomeActivity` | `app.orchard.tv.MainActivity` |
| `ro.hotkey.homepage` | `com.tvpusher.gklauncher` | `app.orchard.tv` |

> 注意：`persist.*` 属性在首次开机时若 `/data/property` 已有旧持久化值，可能优先读旧值。因此**打双钩清 `/data`（或手动清除对应 `persist` 属性）能保证 9 项属性一次性全部生效**；不清 `/data` 时，由于 `epg.launcher.packagename` 非 `persist.*` 会直接生效，HOME 键依然能正常回桌面。

---

### 5.4 修复 3：HOME 硬编码转发壳（`IcntvHomeShim.apk`）

源码位于 `firmware/v6n/shim/`，核心逻辑非常透明：

- `AndroidManifest.xml`：
  - `package="tv.icntv.ott"`，`versionCode=1`，`minSdkVersion=21`，`targetSdkVersion=28`。
  - Activity 名为 `.icntv`（与硬编码全限定名 `tv.icntv.ott/.icntv` 完全吻合）。
  - Intent-filter 只有 `android.intent.action.MAIN` + `android.intent.category.DEFAULT`，**故意不加 `android.intent.category.HOME` 和 `android.intent.category.LAUNCHER`**。
    - 这样它**不会出现在系统桌面候选列表里**，也不会抢占 `resolve-activity` 对默认桌面的解析，只在系统 `startHomeActivityLocked` 显式按组件名拉起它时才运行。
  - `noHistory="true"`、`excludeFromRecents="true"`、透明无标题主题 `Theme.Translucent.NoTitleBar`：用户完全看不到它的界面，也不会在最近任务里留下卡片。
- `icntv.java` 的 `onCreate`：
  - 构造 `ACTION_MAIN` + `CATEGORY_HOME` 的 Intent，显式 `setComponent("app.orchard.tv", "app.orchard.tv.MainActivity")`；
  - 加上 `FLAG_ACTIVITY_NEW_TASK | FLAG_ACTIVITY_SINGLE_TOP` 启动 Aerial；
  - 立即调用 `finish()` 销毁自己，关闭跳板 Activity，避免它留在返回栈里造成二次黑屏。

### 5.5 写入镜像后的权限、属主与扩展属性

| 路径 | 权限 (mode) | uid:gid | SELinux xattr (`security.selinux`) | MD5 |
|---|---|---|---|---|
| `/system/etc/init/zz_keepadb.rc` | `0644` | `0:0` (root:root) | 继承 system 分区默认标签 | `678a7d7f56db7084c2d938adda35191e` |
| `/system/bin/zz_adb_watchdog.sh` | `0755` | `0:2000` (root:shell) | `u:object_r:system_file:s0` | `d4674ac168e890a75fd1e09c7348b253` |
| `/system/app/IcntvHomeShim/`（目录） | `0755` | `0:0` (root:root) | 继承默认标签 | — |
| `/system/app/IcntvHomeShim/IcntvHomeShim.apk` | `0644` | `0:0` (root:root) | 继承默认标签 | `2618fa9c9c3a0c129266da8bc128a548` |
| `/vendor/build.prop` | `0600` | `0:0` (root:root) | `u:object_r:vendor_file:s0` | `c37861b3eec3f050688490e4d28b03af` |

---

## 6. 未改动的部分与分区级回归保证

固件回读解包后做过全量回归比对，结论如下：

1. **除 `system` 和 `vendor` 外的所有分区**（`boot`、`bootloader`、`dtbo`、`logo`、`product`、`recovery`、`vbmeta`、`skmac`、`skparam` 等共 28 个容器条目）与原始 `v6j` **逐字节一致**，原始 `VERIFY`（sha1）串原样保留。
2. **`vendor` 分区**：全树 1139 项中，仅 `build.prop` 的上述 9 行发生变化，其余 1138 项文件内容、权限完全一致。
3. **`system` 分区**：原有 2420 个文件 0 差异；仅新增上述 2 个文件 + 1 个目录，重写 `zz_keepadb.rc`。
4. **明确不包含** `v6k` 的 `/bin/stop_daemons.sh` 和 `/etc/init/zz_stopdaemons.rc`。
5. **内核、设备树、Wi-Fi `.ko` 驱动、UWE5621DS 固件完全没动**，因此网络、Wi-Fi、蓝牙、遥控器红外/蓝牙、HDMI 输出等硬件行为与 `v6j` 保持一致。
6. 修改后的 `system` 与 `vendor` ext4 文件系统均通过 `e2fsck -fn` 干净性检查（无错误、无需修复），重打容器通过 `aml_image.py check`（头 CRC + 12 个分区的 sha1 `VERIFY` 全部通过）。

---

## 7. 仓库目录结构说明

镜像文件（`.img` / `.PARTITION` / `.raw`）和 SSH 私钥已通过 `.gitignore` 排除，仓库内只保留源码、脚本、文档与小型配置载荷：

```text
.
├── README.md                          # 本说明文档
├── tools/
│   ├── aml_image.py                   # 核心：Amlogic aml_image_v2 容器解包/重打包/校验（纯 Python）
│   ├── simg2img.py                    # 纯 Python Android sparse → raw ext4 转换工具
│   ├── build_partitions.py            # 早期 v6 系列用 debugfs 离线改 ext4 分区的构建脚本（含权限/xattr 恢复）
│   ├── build_atv_v2.py                # 历史 ATV v2 精简版构建脚本（存档参考）
│   ├── probe_firmware.py              # 固件硬件/封装特征探针（用于比对候选底包兼容性）
│   └── extract_reinject.sh            # 早期解包/回注辅助脚本
├── firmware/v6n/
│   ├── build_v6n.sh                   # 一键从 E900V21E_v6j_final.img 离线复现 v6n 的完整脚本
│   ├── vendor_build.prop.v6j.orig     # v6j 原始 vendor/build.prop 备份（供对比审计）
│   ├── payload/                       # 直接写入镜像的目标文件（与 Release 镜像内 md5 完全一致）
│   │   ├── system/app/IcntvHomeShim/IcntvHomeShim.apk
│   │   ├── system/bin/zz_adb_watchdog.sh
│   │   ├── system/etc/init/zz_keepadb.rc
│   │   └── vendor/build.prop
│   └── shim/
│       ├── AndroidManifest.xml        # 转发壳清单文件
│       ├── src/tv/icntv/ott/icntv.java # 转发壳 Java 源码
│       ├── build_shim.sh              # 从源码重新编译/签名 shim APK 的脚本
│       ├── shim.keystore              # 自签名测试密钥库（口令 android，别名自动读取）
│       └── IcntvHomeShim.apk          # 已编译好的测试签名版 APK
└── docs/                              # 硬件信息、调研报告、演进实录、排障指南与审计文档（见第 14 节）
```

---

## 8. 刷机教程（USB Burning Tool 与“双选/双钩”详解）

### 8.1 准备工具

- **电脑**：Windows 10 / 11 电脑一台（USB Burning Tool 为 Windows 软件）。
- **刷机软件**：晶晨 **USB Burning Tool**（建议 2.1.x ~ 2.2.x 稳定版本，安装时允许安装 USB 驱动）。
- **线材**：USB 2.0 **双公头数据线**一根（注意：只能充电的线不能用）。
- **其他**：显示器 + HDMI 线（观察开机画面）、盒子原装电源适配器。
- **进入刷机模式**：常见方式为用牙签/卡针按住盒子上的复位/刷机小孔按钮（或机身复位键）不放 → 插入 USB 双公头线连接电脑 USB 口 → 接通盒子电源，待 USB Burning Tool 右下角提示“连接成功”后松开按钮。
  - 如果按键方式进不去，部分批次主板需开壳短接 eMMC 时钟测试点（不熟悉短接者请勿盲目尝试，优先尝试不同 USB 口、换线或按住复位键多次冷启动）。

### 8.2 关于“刷机可以双选不”（打双钩问题）

很多人问的“打双钩 / 双选”，指的是 USB Burning Tool 右侧配置区里的两个擦除选项：

- **擦除 Flash**（Erase Flash）
- **擦除 bootloader**（Erase Bootloader）

**结论：可以打双钩，而且本包内置了与 `v6j` 完全相同的 `bootloader` 和 `skmac`/`skparam` 三码分区，双清后会从包内重新写回。** 但你要清楚打双钩的代价——**它会格式化 `/data` 用户数据分区**。

#### 打双钩（清 Flash）对 `/data` 的具体影响

经核实，这台盒子的以下两个关键东西**不在 `/system` 里，而是装在 `/data` 用户空间**：

1. **喵喵影视（`com.catmovie.tv`）**：装在 `/data/app` 下。擦除 Flash 后会被删掉，刷完机需重新安装 APK。
2. **WebView（Android System WebView）**：v6n 的 `/system` 内**没有预装 WebView 包**，机器上原本可用的 WebView 也是 `/data` 用户态安装的。擦除 Flash 后会被删掉。缺少 WebView 时，部分内嵌网页的应用、登录页或浏览器组件可能打不开或闪退，刷完机后需要重新安装与 **Android 9 + arm（32 位 armeabi-v7a）** 匹配的 WebView APK。

此外还会清除：

- Wi-Fi 连接密码（SSID 需重新连接）、有线静态 IP 设置；
- 蓝牙遥控器/蓝牙设备配对信息（蓝牙遥控断开后重新配对即可）；
- 所有用户已安装的应用及其账号登录状态；
- `/data/property` 中残留的持久化属性（这反而是好事，见下）。

#### 打双钩带来的好处

- 自动清掉 `/data` 下可能残留的旧版 **`tv.icntv.ott` 测试壳**。如果不清，Android 会优先运行 `/data/app` 里的同名包而不是 `/system/app` 里的正式版（刷后可用 `pm path tv.icntv.ott` 检查，见第 9 节）。
- 自动清掉 `/data/property` 中旧的 `persist.sys.usb.config` 等残留持久化属性，让 ADB 与桌面属性从干净状态初始化。

#### 三种刷机勾选策略对比

| 策略 | 勾选方式 | 优点 | 缺点 / 刷后要做的事 | 推荐场景 |
|---|---|---|---|---|
| **A. 保留数据刷** | **都不勾**（不勾擦除 Flash、不勾擦除 bootloader） | 喵喵影视、WebView、Wi-Fi 密码、应用全部保留 | `/data` 若存在旧 `tv.icntv.ott` 测试壳或旧 `persist` 属性，需手动清理（见下方命令） | 已在用 v6j、只想增量修复 3 个问题、不想重装软件的用户 |
| **B. 普通清数据** | 只勾 **擦除 Flash**（普通擦除，非强制），不勾擦除 bootloader | 最稳妥，清掉所有残留属性和旧壳；不动 bootloader 降低变砖风险 | 需重装喵喵影视与 WebView，重连 Wi-Fi / 蓝牙 | **推荐大多数用户** |
| **C. 打双钩（全擦）** | 同时勾 **擦除 Flash + 擦除 bootloader**（普通擦除） | 连 bootloader 一起恢复为包内原版，适合刷过第三方 bootloader 或启动异常的机器 | 同策略 B，另外多一次写 bootloader 的操作（烧录中途切勿断电） | 救砖、之前刷过不兼容底包、怀疑 bootloader 被改过的机器 |

> **重要提醒**：擦除方式下拉框请选 **普通擦除（Normal Erase）**，不要选“强制擦除（Force Erase）”。强制擦除在某些晶晨平台上会把关键底层分区一起抹掉，增加无法进入刷机模式的风险。
>
> **三码说明**：本固件包内自带 `skmac`（序列号/MAC）和 `skparam` 分区，MD5 分别为 `ea8636ffb1fcdae6bbaf26d227323909` 和 `c4afccacba932ab60ee5d2a07009dd65`（与 `v6j` 逐字节一致，属于“固定三码”包）。刷入后所有刷此包的机器会使用这套固定三码。**如果你介意三码被改成公共固定值、希望保留自己机器原有的三码**，请使用策略 A（不勾擦除），或者在刷机软件里取消勾选 `skmac` / `skparam` 分区（前提是工具支持单分区勾选），或者按第 11.4 节用 `aml_image.py repack --drop skmac skparam` 去掉这两个分区后再刷。

### 8.3 完整刷机操作步骤

1. 安装并打开 USB Burning Tool。
2. 点击左上角 **文件 → 导入烧录包**，选择解压出的 `E900V21E_v6n_final.img`。
   - 软件会自动解析 `aml_image_v2` 并验证校验和。如果导入时报校验错，请重新检查第 4.2 节的 SHA-256。
3. 右侧勾选策略：按上表选择 **A / B / C**（不确定就选 **B：只勾擦除 Flash（普通擦除）**）。
4. 确认盒子已进入刷机模式（工具右下角显示“连接成功”或设备名）。
5. 点击 **开始** 按钮。进度条走到 **100%** 并显示“烧录成功”前，**绝对不要断电、不要拔 USB 线**（正常约 2~5 分钟）。
6. 点击 **停止**，拔掉 USB 线，断开盒子电源。
7. 接好 HDMI 线和电源重新开机。首次开机 Android 需要对系统应用做 dexopt 预编译，**1~3 分钟停留在开机动画或黑屏一下属于正常现象**，请耐心等待进入 Aerial 桌面。

### 8.4 策略 A（不清数据）刷后手动清理命令

如果你没清 `/data`，建议刷完首次开机后执行一次（通过 adb 或 ssh）：

```bash
# 若存在 /data 下的旧版 tv.icntv.ott 测试壳，卸载 /data 版本（不会删掉 /system 正式版，会自动回落）
pm path tv.icntv.ott | grep -q '/data/app' && pm uninstall tv.icntv.ott

# 清掉旧的持久化 USB 配置，确保走新逻辑
setprop persist.sys.usb.config adb
setprop sys.usb.config adb
```

---

## 9. 刷机后验证清单与通过标准

盒子开机并连上网后，先找到它的局域网 IP（例如路由器 DHCP 列表里查看，下文用 `<盒子IP>` 代替）。

> **注意 ADB 端口**：创维这套固件的 adbd 监听端口是 **`60001`**，**不是**安卓默认的 5555！

### 9.1 连接 ADB

电脑装好 `adb`（Android platform-tools）后执行：

```bash
adb connect <盒子IP>:60001
adb devices
```

- **通过标准**：`adb devices` 列表中出现 `<盒子IP>:60001 device`，且连续执行 3 次 `adb shell getprop sys.boot_completed` 返回 `1`。

### 9.2 验证 ADB 看门狗与掉线自愈

```bash
# 1. 查看 adbd 和看门狗服务状态
adb shell getprop init.svc.adbd
adb shell getprop init.svc.zz_adb_watchdog

# 2. 确认配置文件存在且权限正确
adb shell ls -lZ /system/bin/zz_adb_watchdog.sh /system/etc/init/zz_keepadb.rc

# 3. 故障注入测试：手动停掉 adbd，观察是否能自动复活
adb shell stop adbd
# （注意：执行 stop adbd 后当前 adb 会话立即断开，这是预期现象！）
# 等待 15 秒后重新连接：
sleep 15
adb connect <盒子IP>:60001
adb shell getprop init.svc.adbd
```

- **通过标准**：
  - `init.svc.adbd` = `running`；`init.svc.zz_adb_watchdog` = `running`；
  - `zz_adb_watchdog.sh` 权限为 `-rwxr-xr-x`（0755），属主 `root shell`；
  - 手动 `stop adbd` 后 **15 秒内 adbd 自动恢复为 `running`**，无需插 USB 线或重启盒子；
  - 执行 `cat /data/local/tmp/zz_adb_watchdog.log` 能看到刚才那次恢复的时间戳记录。

### 9.3 验证 HOME 键与桌面属性

```bash
# 查看 9 项桌面属性
adb shell 'getprop | grep -E "epg.launcher|ro.default.launcher|persist.sys.launcher|sys.deflauncher|persist.sys.deflauncher|ro.hotkey.homepage"'

# 查看 IcntvHomeShim 生效位置
adb shell pm path tv.icntv.ott
```

- **通过标准**：
  - 9 项属性值均为 `app.orchard.tv` 或 `app.orchard.tv.MainActivity`（若个别 `persist.sys.*` 仍是旧值，执行一次 `adb shell setprop persist.sys.launcher app.orchard.tv` 或清 `/data` 后重启即可）；
  - `pm path tv.icntv.ott` 输出 `package:/system/app/IcntvHomeShim/IcntvHomeShim.apk`（如果输出 `/data/app/...`，说明有旧测试壳残留，按 8.4 节 `pm uninstall tv.icntv.ott` 清理一次即可）。

### 9.4 遥控器实测（最关键的人工验收）

1. 开机进入 Aerial 桌面后，随便打开一个应用（如设置），按遥控器 **HOME 键** → **应直接回到 Aerial 桌面**，不报错、不闪退回原应用。
2. 打开**喵喵影视**，进入播放页面或子页面，按 **返回键** → 出现“是否退出”提示 → 点击 **确认退出** → **应直接回到 Aerial 桌面，不再黑屏**。
3. 回到桌面后再按一次 **HOME 键** → 依然停留在 Aerial 桌面，无异常。

---

## 10. 日常运维通道与故障自愈

### 10.1 SSH root 通道（ADB 连不上时的保底通道）

固件自带 `dropbear` SSH 服务，开机自启：

| 项目 | 值 |
|---|---|
| 端口 | `22` |
| 用户名 | `root` |
| 密码 | `0123456789ABCDEF` |
| 公钥登录 | 不支持（dropbear 以 `-A -N root -C` 模式运行，只认固定密码码） |

macOS / Linux 连接命令（**两个老算法参数必须加**，否则新版 OpenSSH 拒绝握手）：

```bash
ssh -o "StrictHostKeyChecking no" \
    -o "KexAlgorithms +diffie-hellman-group1-sha1" \
    -o "HostKeyAlgorithms +ssh-rsa" \
    root@<盒子IP>
# 提示输入密码时输入：0123456789ABCDEF
```

- 偶发第一次密码被拒是 dropbear `-A` 模式的时序小毛病，**直接重试一次**即可。
- 电脑若装有 `sshpass`，可免交互：

```bash
sshpass -p "0123456789ABCDEF" ssh -o "StrictHostKeyChecking no" \
  -o "KexAlgorithms +diffie-hellman-group1-sha1" \
  -o "HostKeyAlgorithms +ssh-rsa" root@<盒子IP>
```

### 10.2 用 SSH 恢复 ADB（万能恢复命令）

如果极端情况下 adbd 和看门狗都没把 ADB 拉起来，SSH 登录后执行：

```bash
setprop persist.sys.usb.config adb
setprop sys.usb.config adb
stop adbd
start adbd
```

然后电脑上重新 `adb connect <盒子IP>:60001`。

### 10.3 开机后 IP 变了找不到盒子？

路由器 DHCP 可能给盒子分配新 IP。可以用局域网扫描工具（如 `arp -a` 或 Advanced IP Scanner）查找，或者事先在路由器后台给盒子 MAC 绑定固定 IP。

---

## 11. 在 Mac 上离线复现固件（无需 Linux 服务器）

本节面向想自己改包、审计或验证固件的开发者。普通刷机用户无需阅读。

### 11.1 为什么不需要 Linux 服务器、不需要挂载 ext4

- 修改 `.img` 本质上是**修改 ext4 镜像文件里的文件字节和元数据**，不是在 Mac 上运行 ARM 二进制代码。只要离线读写 ext4 块设备镜像的工具行为正确，产物与在 Linux 上用 loop 设备挂载修改是等价的。
- 整条链路全部在 macOS 本地离线完成：
  1. `tools/aml_image.py`（纯 Python）解析晶晨 `aml_image_v2` 容器（64 字节头 + 576 字节条目表 + `VERIFY` sha1 校验项），拆出 `system.PARTITION` / `vendor.PARTITION`（Android sparse 格式）；
  2. `simg2img` 把 sparse 转成 raw ext4；
  3. Homebrew 的 `e2fsprogs` 套件中的 **`debugfs`** 直接对 raw 文件做离线读写（`mkdir` / `write` / `rm`），并用 **`sif`** 显式恢复 `mode` / `uid` / `gid`、用 **`ea_set`** 显式设置 `security.selinux` 扩展属性；
  4. **`e2fsck -fy` + `e2fsck -fn`** 做文件系统一致性检查与终验，避免脏文件系统导致卡 logo；
  5. `img2simg` 转回 sparse（产出中间文件即 `system_new.PARTITION` / `vendor_new.PARTITION`，详见第 4.4 节），再用 `aml_image.py repack` 替换目标分区、重算分区 sha1 `VERIFY` 和容器头 CRC32（对齐规则：普通条目按头部 `align=8` 对齐，`VERIFY` 条目固定按 4 字节对齐；`bootloader` 作为 backup 条目与 `aml_sdc_burn.UBOOT` 共享数据偏移的特殊处理也已内置）。
- **为什么产物一致**：分区里每个文件的内容哈希、权限、属主、SELinux xattr、build.prop 文本都与脚本预期完全一致；未替换的分区直接拷贝原字节，因此内核、驱动、bootloader 不会有任何交叉污染。
- **与 Linux 打包的共同风险点**：真正的风险从来不是“在哪个操作系统打包”，而是①基线选错、②文件权限/SELinux 上下文丢失、③ext4 目录项损坏、④容器对齐或 sha1 写错。脚本通过“精确基线 + 显式权限/xattr + `e2fsck -fn` + 全量文件树 diff + 容器自检”把这四点全部锁死。

### 11.2 安装依赖（Apple Silicon / Intel Mac 通用）

```bash
# 1. Homebrew 安装 e2fsprogs 和 Android sparse 工具
brew install e2fsprogs simg2img python3

# 2. 确认路径（Apple Silicon 默认前缀 /opt/homebrew，Intel Mac 为 /usr/local）
ls /opt/homebrew/opt/e2fsprogs/sbin/debugfs
ls /opt/homebrew/bin/simg2img

# 如果是 Intel Mac（/usr/local），运行脚本时用环境变量覆盖路径：
# export DEBUGFS=/usr/local/opt/e2fsprogs/sbin/debugfs
# export E2FSCK=/usr/local/opt/e2fsprogs/sbin/e2fsck
# export SIMG2IMG=/usr/local/bin/simg2img
# export IMG2SIMG=/usr/local/bin/img2simg
```

如需重新编译 `IcntvHomeShim.apk`，还需安装 Android Studio 或 command-line tools，并通过 SDK Manager 安装：

- `platforms;android-30`
- `build-tools;33.0.2`

### 11.3 一键复现 v6n

先准备好原始基线包 **`E900V21E_v6j_final.img`**（仓库不分发基线原包，请使用你自己留存的 v6j 原包；其原始指纹为：大小 `947,537,456` 字节，MD5 `ae3afb7069423ef35f8cee9d4a45b5b5`）。

在仓库根目录执行：

```bash
chmod +x firmware/v6n/build_v6n.sh
firmware/v6n/build_v6n.sh /path/to/E900V21E_v6j_final.img /tmp/E900V21E_v6n_final.img
```

脚本自动执行以下步骤并带断言保护：

1. 校验并列出基线容器，提取 `system` 和 `vendor` 并转为 raw ext4；
2. `e2fsck -fy` 预处理基线文件系统，并清理 `CtsShimPrebuilt`、`SecureElement` 目录中因历史重复目录项被 fsck 改名出来的 `~0` 冗余副本（**已核实正本 APK 的 md5 不受影响**）；
3. 用 `debugfs` 写入 shim APK、`zz_adb_watchdog.sh`、`zz_keepadb.rc`，显式设置全部 mode/uid/gid/xattr；
4. 导出 vendor `build.prop` 做 `diff`，**强制断言差异行数恰好为 9 行**（`grep -c '^> '`），多改一行或少改一行都会直接报错退出，防止基线拿错；
5. `e2fsck -fn` 终验通过后 `img2simg` 回打 sparse；
6. 调用 `aml_image.py repack` 替换 `system` 与 `vendor` 两个分区（其余分区不动），最后运行 `aml_image.py check` 自检容器 CRC 与所有分区 sha1。

#### 为什么你自己复现出的整包 MD5 和 Release 里的不一样？

这是**正常现象，不影响使用**：

- `debugfs write` 在创建/重写文件时会把**当前电脑的墙钟时间**写入 ext4 inode 的 `ctime` / `mtime` / `crtime` 字段；文件时间戳不同 → ext4 块内容不同 → sparse 块分布与整包 `.img` 的 md5 自然不同。
- 只要你对比包内的 **文件内容 md5、权限、属主、SELinux 上下文、`build.prop` 文本**，它们与 Release 版是完全一致的；同时你本地生成的包自身 `aml_image.py check`（头 CRC + 分区 sha1）全部自洽。
- 只有直接下载 Release 附件时，才应该用第 4.2 节固定的 SHA-256 去核对文件是否在下载/传输中损坏。

### 11.4 `aml_image.py` 命令行工具用法

```bash
# 列出镜像所有分区条目
python3 tools/aml_image.py list image.img

# 完整校验容器头 CRC 与各分区 sha1 VERIFY
python3 tools/aml_image.py check image.img

# 解出指定分区（如 system.PARTITION）
python3 tools/aml_image.py extract image.img system.PARTITION out.simg

# 替换一个或多个分区（未指定的分区保持原字节不变）
python3 tools/aml_image.py repack in.img out.img --set system=new_system.simg vendor=new_vendor.simg

# 从包中剔除指定分区及其 VERIFY（例如不想刷入包内固定三码）：
python3 tools/aml_image.py repack E900V21E_v6n_final.img E900V21E_v6n_noskm.img --drop skmac skparam
```

> 注意：`--drop` 会修改包的分区表。部分 USB Burning Tool 版本对缺少某些条目的包兼容性不同，且刷机软件本地勾选跳过通常更直观。使用 `--drop skmac skparam` 前请自行确认刷机流程不会报“分区缺失”。

### 11.5 单独重新编译转发壳 `IcntvHomeShim.apk`

```bash
# 默认使用 ~/Library/Android/sdk，也可通过 ANDROID_HOME 指定
ANDROID_HOME=~/Library/Android/sdk firmware/v6n/shim/build_shim.sh
```

构建脚本内部流程（已处理 macOS/Android SDK 的坑）：

1. `javac -source 8 -target 8 -bootclasspath android.jar` 编译 Java 源码；
2. `d8 --lib android.jar --min-api 21` 转成 `classes.dex`（必须传 `--lib`，否则找不到 `android.app.Activity`）；
3. 先用 `aapt2 link` 生成只含资源的空壳 APK，再用 `zip -X` 把 `classes.dex` 注入 zip 根目录（**注意**：`aapt2 link` 不能直接接收 `.dex` 位置参数，否则会报 `magic value is 0x0a786564` 即 `"dex\n"` 的格式错误）；
4. `zipalign` 4 字节对齐 → `apksigner sign` 用 `shim.keystore`（密码 `android`）签名 → `apksigner verify --print-certs` 验证签名并清理 `.idsig`。

重新生成后，把 `firmware/v6n/shim/IcntvHomeShim.apk` 同步复制到 `firmware/v6n/payload/system/app/IcntvHomeShim/IcntvHomeShim.apk`，再跑 `build_v6n.sh` 即可。重新签名不影响它在 `v6n` 中的功能——系统只按组件名 `tv.icntv.ott/.icntv` 拉起它，不校验签名（前提是 `/data` 下没有签名冲突的旧版本；若旧测试壳签名不同，需先 `pm uninstall tv.icntv.ott` 卸载 `/data` 旧版）。**但包名 `tv.icntv.ott` 和 Activity 名 `.icntv` 不能改**，否则硬编码的组件名会找不到 Activity。

---

## 12. 已知限制与注意事项

1. **1 GB 内存的物理上限**：这套固件定位是轻量、纯净、稳定的电视桌面与视频播放环境。Aerial 桌面本身非常轻，但不要同时挂太多后台应用或运行重型安卓游戏。
2. **WebView 不在 `/system` 内**：如第 8.2 节所述，如果机器重刷清空了 `/data` 后某些应用提示 WebView 缺失或网页打不开，请自行安装一个兼容 **Android 9 / armeabi-v7a（32 位）** 的 WebView APK（例如 `com.google.android.webview` 或开源 `org.bromite.webview` / `org.mulch.webview` 的旧版 arm32 兼容包，具体以应用内能正常加载网页为准）。
3. **三码为包内固定三码**：`skmac` / `skparam` 沿用 `v6j` 自带的固定值。普通观看 IPTV 以外的网络视频/当贝类应用不受影响；若你依赖运营商 IPTV 专网认证或电信后台绑定唯一 MAC/序列号业务，请使用保留三码的刷法（见 8.2 节）。
4. **不要物理删除 native 守护二进制**：`skyworth_tr069`、`iptvd`、`skparamd`、`skfactory`、`screencontrol` 等文件请保留在 `/system/bin` 里。本固件保留它们的原样运行，以换取最稳的启动可靠性。
5. **SELinux 保持 Permissive**：沿用原固件设定（`u:r:shell:s0` 看门狗、`debugfs` 显式写入标签），没有额外收紧 SELinux 策略，避免引入未知权限拒绝。
6. **ADB 端口非标准**：始终是 `60001`。部分第三方 TV 工具箱默认扫描 `5555`，如果工具搜不到盒子，请手动填 `<IP>:60001`。

---

## 13. 常见问题 FAQ

**Q1：我现在的盒子刷的是 `v6j`，可以直接刷 `v6n` 吗？**
A：可以，两者只差 3 处针对性修复，基线完全相同。不想丢应用就选策略 A（不勾任何擦除），刷后按 8.4 节检查一次 `/data` 下有没有旧测试壳即可。

**Q2：刷完 `v6n` 后喵喵影视不见了 / 打不开网页（WebView 没了）？**
A：你刷机时勾了“擦除 Flash”（或打了双钩），`/data` 被清空了。这两个应用原本就装在 `/data` 里而不是系统分区里，重新安装它们的 APK 即可恢复。

**Q3：刷机双钩会不会把盒子的 MAC 地址永久弄丢？**
A：不会。`skmac` 和 `skparam` 都在固件包内，双清后刷机工具会把包里的三码数据写回这两个分区。只是写回的是包内那套固定三码。

**Q4：刷完后 `adb connect` 默认 5555 连不上？**
A：端口是 `60001`，请用 `adb connect <盒子IP>:60001`。

**Q5：执行 `adb shell stop adbd` 后 adb 立即掉了，是看门狗没生效吗？**
A：不是。`stop adbd` 命令本身就会把当前 adb 连接切断，所以命令窗口立刻断开是必然的。请等 15 秒后重新执行 `adb connect <盒子IP>:60001`，能连上且 `getprop init.svc.adbd` 为 `running` 就说明看门狗成功自愈了。

**Q6：为什么按 HOME 键有时回到的是别的桌面？**
A：检查是否装了多个第三方桌面并在系统设置里把别的桌面设成了默认 HOME（`resolve-activity` 优先级高于本固件修正的属性链）。另外确认 `getprop epg.launcher.packagename` 是否输出 `app.orchard.tv`。

**Q7：为什么固件只有约 939 MB，网上有些包 1.1 GB 或 1.5 GB？**
A：镜像里带的是 sparse（稀疏）格式的 `system` / `vendor` 分区，大量空白块不占文件体积。稀疏包越小不代表功能少，要看具体裁剪掉了什么；本包在 `v6j` 精简基础上只加了 8.6 KB 的修复组件，体积几乎不变。

**Q8：可以自己改桌面为其他桌面吗？**
A：可以。你可以装自己喜欢的桌面 APK，然后修改 `firmware/v6n/payload/vendor/build.prop` 中那 9 项属性为你的桌面包名和启动 Activity（同时 `firmware/v6n/shim/src/tv/icntv/ott/icntv.java` 里的 `setComponent` 目标也改成你的桌面），重新跑构建脚本即可。这样连 `startHomeActivityLocked` 硬编码跳转也能一起适配。

**Q9：卡 logo 或进不了系统怎么办？**
A：先断电静置 30 秒再冷启动试一次。若仍卡 logo：①确认刷入时没动 `boot` 分区（`v6n` 的 `boot` 与 `v6j` 一致）；②用 USB Burning Tool 打双钩（普通擦除）重刷一次完整包排除 `/data` 残留干扰；③更多排查步骤参考 [`docs/E900V21E_卡logo诊断指南.md`](docs/E900V21E_卡logo诊断指南.md)。

**Q10：能把固件转发到别的论坛或群里分享吗？**
A：欢迎免费转发分享！请附上本仓库地址和 Release 下载链接，并提醒其他用户**从原仓库下载或核对第 4.2 节的 SHA-256**，以防二次转发被塞入恶意软件或捆绑推广 APK。

---

## 14. 详细技术文档索引

仓库 `docs/` 目录收录了完整的调研、演进、审计与排障过程记录（部分历史文档记录的是当时的中间版本，涉及刷机请一律以本 README 推荐的 **`v6n`** 为准）：

| 文档 | 内容概要 |
|---|---|
| [E900V21E_硬件信息.md](docs/E900V21E_硬件信息.md) | 硬件基准参数、分区表、网络/ADB/SSH 运维凭据、`v6j` 精简清单全集与血泪教训 |
| [E900V21E_退出黑屏与HOME键根因核对.md](docs/E900V21E_退出黑屏与HOME键根因核对.md) | HOME 键 NPE、`startHomeActivityLocked` 硬编码黑屏的反汇编级核对，及 **§7 基线纠正与 v6n 完整验证数据** |
| [E900V21E_v6系列优化实录.md](docs/E900V21E_v6系列优化实录.md) | v6 ~ v6k 各版本的优化点、踩坑记录与演进时间线 |
| [E900V21E_固件优化与安全审计文档.md](docs/E900V21E_固件优化与安全审计文档.md) | 系统服务、运营商后台、预装应用与安全风险全面审计（约 112 KB 长文） |
| [E900V21E_ATV移植调研报告.md](docs/E900V21E_ATV移植调研报告.md) | Android TV（ATV）移植可行性调研：底包来源、驱动匹配、分区与打包方式分析 |
| [E900V21E_ATV底包对比分析.md](docs/E900V21E_ATV底包对比分析.md) | 不同 ATV 候选底包与本机硬件/驱动匹配度的对比分析 |
| [E900V21E_ATV_v1_固件说明.md](docs/E900V21E_ATV_v1_固件说明.md) | 历史 ATV v1 固件说明（存档参考） |
| [E900V21E_v18_精简优化说明.md](docs/E900V21E_v18_精简优化说明.md) | 历史 v18 精简版优化说明（存档参考） |
| [E900V21E_卡logo诊断指南.md](docs/E900V21E_卡logo诊断指南.md) | 卡 logo / 不开机的分级诊断流程与排查手段 |

---

## 15. 免责声明与安全提示

- 本项目基于公开流传的精简固件（`v6j`）进行二次修复与研究，仅供技术学习、交流和个人自用，**完全免费**。固件中涉及的商标（创维、中国电信、Amlogic、Android 等）归各自权利人所有。
- 固件内保留了原系统 root 权限、userdebug 与固定密码的 dropbear SSH（密码 `0123456789ABCDEF`）以及网络 ADB（端口 `60001`）。**请不要将机顶盒直接暴露到公网（不要做路由器公网端口映射）**，仅在可信的家庭局域网内使用这些调试通道。
- 刷机有风险，刷前请仔细阅读第 8 节关于擦除选项和 `/data` 数据清除的说明，备份好你需要的 APK 和配置。
