# 创维 E900V21E（S905L3-B）固件定制与修复（免费分享）

适用于创维 E900V21E 机顶盒（晶晨 S905L3-B、1GB 内存、Android 9）的精简定制固件与修复脚本，免费开放使用。固件镜像通过本仓库的 **Releases** 页面发布，文档与可复现打包脚本直接在本仓库维护。

## 当前推荐固件：v6n

- **基线**：`E900V21E_v6j_final.img`（盒子 192.168.1.136 实际刷入的版本，947,537,456 B，md5 `ae3afb7069423ef35f8cee9d4a45b5b5`）。
  - 已逐字节核实：`v6j` 与 `v6k` 仅 `system.PARTITION` 不同；`v6k` 的 system 只比 `v6j` 多 `/bin/stop_daemons.sh` 和 `/etc/init/zz_stopdaemons.rc` 两个文件，其余 2420 项完全相同，boot/vendor/product/skmac/skparam 全部一致。
- **产物**：`E900V21E_v6n_final.img`（939,034,080 B，md5 `2776284d0076d5ac4a90f8989d8979c0`，sha256 `34c57f6128dba3467fdff1542ecf5819d174baf6781a38b909df5a3c103d702f`，头 CRC `1b78df6f`），发布在本仓库 **Releases（tag: `v6n`）**。
  - Release 内以 7z 分卷提供：`E900V21E_v6n_final.7z.001/.002/.003`（共约 350 MB）。3 卷全部下载到同一目录，用 7-Zip / WinRAR 右键解压 `.001` 即可还原出 `E900V21E_v6n_final.img`，可用随附 `SHA256SUMS.txt` 校验。
- **已作废（勿刷）**：`v6l`、`v6m` 基于 `v6k` 制作，会多带 `zz_stopdaemons` 停守护钩子。

## 修改点（严格在 v6j 基础上 3 项修复，无其他夹带）

| 问题 | 根因（framework/属性级） | 针对性修复 |
|---|---|---|
| 1. ADB 异常终止/掉线 | v6j 的 `zz_keepadb.rc` 仅拦截 `sys.usb.config` 变为 `none` 的属性跳变；若 adbd 被直接 `stop adbd`/kill 而 `sys.usb.config` 不变，则无人拉起（softdetector 三件套在 v6j 已物理删除） | 保留原 4 行 none 守卫；新增 `/bin/zz_adb_watchdog.sh`（0755 root:2000）与 init service `zz_adb_watchdog`（`sys.boot_completed=1` 启动）：10s 轮询 `init.svc.adbd`，异常时恢复 `persist/sys.usb.config=adb` 并 `start adbd`，2s 未起做 `none→adb` 回放 |
| 2. HOME 键异常 | `PhoneWindowManager.startDockOrHome` 读 `epg.launcher.packagename`，原值为未安装的 `com.tvpusher.gklauncher` → `getLaunchIntentForPackage` 返回 null → `putExtra` NPE；另有 `isStartLauncher` 空任务列表 `.get(0)` 越界 | `vendor/build.prop` 9 项桌面属性持久改为 `app.orchard.tv` / `app.orchard.tv.MainActivity`（保留 0600、`vendor_file:s0`） |
| 3. 喵喵影视退出黑屏 | `ActivityManagerService.startHomeActivityLocked` 硬编码拉起 `tv.icntv.ott/.icntv`（已在 `services.vdex` md5 `a5205c30…` 反汇编核实）；系统未装该包 → `No home screen found` → home 栈空黑屏 | 内置 `/system/app/IcntvHomeShim/IcntvHomeShim.apk`（包 `tv.icntv.ott`、activity `.icntv`，无 HOME/LAUNCHER category），onCreate 显式转发到 Aerial 并 `finish()` |

完整根因与反汇编/实机核对过程见 [`docs/E900V21E_退出黑屏与HOME键根因核对.md`](docs/E900V21E_退出黑屏与HOME键根因核对.md)。

## 目录说明

- `tools/aml_image.py`：Amlogic `aml_image_v2` 纯 Python 解包/重打包/校验工具（支持 CRC32 重算、VERIFY sha1 重算、普通条目 8 字节与 VERIFY 4 字节对齐规则）。
- `firmware/v6n/`：
  - `payload/`：直接写入 system/vendor 的目标文件（APK、sh、rc、build.prop）。
  - `shim/`：shim APK 的 Java/manifest 源码、`build_shim.sh` 构建脚本与自签名测试密钥（口令 `android`）。
  - `build_v6n.sh`：从原始 v6j 包一键复现 `v6n` 的脚本（macOS 离线 debugfs 方式，不挂载 ext4、不引入 v6k 文件）。
- `docs/`：移植调研、v6 系列演进、硬件信息、卡 logo 诊断、黑屏根因核对与 v6n 记录。

## 一键复现 v6n

macOS 依赖：Homebrew `e2fsprogs`（`debugfs`/`e2fsck`）、`simg2img`/`img2simg`、Python 3。

```bash
firmware/v6n/build_v6n.sh /path/to/E900V21E_v6j_final.img /tmp/E900V21E_v6n_final.img
```

复现脚本已实测跑通且容器 CRC/sha1 自检全绿。注：`debugfs write` 写入新文件时会记录当前时间戳到 ext4 inode（ctime/mtime/crtime），因此不同时间重新生成的**整包 md5 不要求与 Release 附件逐字节相同**；包内文件内容 md5、权限/属主、build.prop 与 Release 版一致。下载 Release 附件时请用 Release 页 `SHA256SUMS.txt` 校验文件完整性。

shim APK 单独重建：

```bash
ANDROID_HOME=~/Library/Android/sdk firmware/v6n/shim/build_shim.sh
```

## 刷机要点（USB Burning Tool）

- 固件在 `.img` 内自带 `skmac`/`skparam`，与 v6j 逐字节一致（md5 `ea8636ff…` / `c4afccac…`）。
- **可以打双钩（双选：勾“擦除Flash”+“擦除bootloader”）**，擦除 Flash 选**普通擦除**，会自动按包内数据写回三码和 bootloader。
- **打双钩会清空 `/data` 的连带影响**：
  - 好处：自动清掉 `/data` 下的 `tv.icntv.ott` 测试壳（避免 `/data` 版优先于 `/system` 版）和 `/data/property` 残留的 `persist.sys.usb.config`。
  - 代价：**喵喵影视和 WebView 均为 `/data` 用户态安装，双清后会被擦掉，需重新安装**；Wi-Fi 密码、已装应用数据、蓝牙配对信息也需重配。若只勾“擦除Flash”同样会清 `/data`；不想丢应用可不勾擦除项（但需首启后手动 `pm uninstall tv.icntv.ott` 清理测试壳）。
- 盒子运维通道：SSH 端口 22（密码方式见 `docs/E900V21E_硬件信息.md`），ADB 监听 **60001**（非 5555）。
