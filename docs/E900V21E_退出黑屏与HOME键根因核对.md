# E900V21E v6k「退出应用黑屏 + HOME 键无反应/异常」根因核对与修复方案

> 2026-12-25。对象：v6k 固件（`repack/E900V21E_v6k_final.img`），盒子 192.168.1.136。
> 起因：喵喵影视开发对「退出喵喵影视后黑屏」的分析，我逐条在盒子与镜像上核对，并落在实机验证了修复。

---

## 1. 核对结论（对照喵喵影视开发的分析）

| 开发的说法 | 核对结果 | 证据 |
|---|---|---|
| 退出 App 后系统 `startHomeActivityLocked` 去拉未安装的 `tv.icntv.ott/.icntv`（百视通桌面）→ `No home screen found` → 黑屏 | **属实，且比"默认 HOME 配置"更硬**：是创维/百视通**魔改的 AMS 字节码里写死的 component**，不走 `CATEGORY_HOME` 解析，也不读任何 launcher 属性 | `services.vdex` 反汇编 `ActivityManagerService.startHomeActivityLocked(int,String)`（codeOff=0x10df40）：`new Intent(MAIN); setComponent(new ComponentName("tv.icntv.ott","tv.icntv.ott.icntv")); resolveActivityInfo(intent,0x400,userId)`，null 则 `Slog.wtf("ActivityManager","No home screen found for "+intent)` |
| 按 HOME 键时 `PhoneWindowManager.isStartLauncher` 空列表 `.get(0)` 抛 `IndexOutOfBoundsException` | **属实（但属于第二症状）**：`isStartLauncher(Context)` 无条件 `getRunningTasks(1).get(0)`，系统里一个 task 都没有时必炸 | 反汇编 `PhoneWindowManager.isStartLauncher` codeOff=0x33487a：`ActivityManager.getRunningTasks(1)` → `List.get(0)`；崩溃栈 `PhoneWindowManager.isStartLauncher(9144)` 吻合 |
| 修固件（改桌面返回链路） | 方向正确；但 HOME 键还有一条**独立的死路**（见 §2.3），只修 icntv 一个点不够 | 见 §2.3 |

## 2. 反汇编核实出来的完整机理（`services.vdex` 019 版 / cdex）

工具链：`vdexExtractor`（自行编译，去 `-Werror`）抽出 cdex → `--dis` 反汇编 127MB 日志 → 定位 5 处 `tv.icntv.ott` 引用。

### 2.1 AMS 的 home 选择被整段替换（真凶）

`ActivityManagerService.startHomeActivityLocked(int userId, String reason)` 原版应按 `CATEGORY_HOME` 解析；此 ROM 整段改写为：

```
serial = SystemProperties.get("ro.serialno","")
verify = SystemProperties.get("ro.verify","")
auto   = SystemProperties.get("ro.auto.factorytest","0")
Slog.i("ActivityManager","get sn, sSerialId: "+serial+" get verify: "+verify+" get autotest:"+auto)
flag = serial 为空 ? 1 : (auto!="1" ? 0 : (verify=="pass" ? 0 : 1))
if (flag != 0) intent = new Intent("com.mipt.autotestfora8.intent.action.AUTOTEST")   // 工厂测试
else { intent = new Intent(ACTION_MAIN); intent.setComponent(new ComponentName("tv.icntv.ott","tv.icntv.ott.icntv")); }  // 正常开机/退出应用
aInfo = resolveActivityInfo(intent, 0x400 /*MATCH_DEFAULT_ONLY*/, userId)
if (aInfo != null) ... startHomeActivity(intent, aInfo, reason)
else Slog.wtf("ActivityManager", "No home screen found for "+intent, new Throwable())
```

- 没有任何走 `CATEGORY_HOME` / 属性的兜底分支；v6 删掉运营商 APK（含百视通 `tv.icntv.ott`）后，**正常路径永远解析失败**。
- `tv.icntv.ott` 其余 2 处引用无关：`applyOomAdjLocked` 里与 chinamobile guide/bestv 一起做线程优先级特判；`interceptKeyBeforeDispatching` 里菜单键组合触发工厂测试时 `forceStopPackage("tv.icntv.ott")`；`checkPackageStartable` 跳过加密检查——都不影响。

### 2.2 为什么开机还能看到 Aerial 桌面

Aerial（`app.orchard.tv`，/system/app/Aerial/Aerial.apk，Aerial 2.12，launchMode=singleTask）自带 `app.orchard.tv.guard.BootReceiver`（BOOT_COMPLETED + LOCKED_BOOT_COMPLETED，directBootAware）自启。
所以：**开机 = Aerial 自己把自己拉起来（普通任务，不是 home）**；一旦离开它、由系统来"回家"就失败 → 黑屏。

### 2.3 HOME 键的第二条死路：`epg.launcher.packagename`

`PhoneWindowManager.startDockOrHome(ZZ)`（codeOff=0x340c1a）：

```
pkg = SystemProperties.get("epg.launcher.packagename","")
if (!isStartLauncher(ctx)) return
startWithExtra:  Intent i = pm.getLaunchIntentForPackage(pkg)
                i.putExtra("GoHome","true")            // pkg 没装 → i==null → NPE（line 9168）
                startActivityAsUser(i, CURRENT)
else:           dock / mHomeIntent 兜底
```

- vendor build.prop 里 `epg.launcher.packagename=com.tvpusher.gklauncher`（同样被 v6 删掉）。HOME 键一路走到 `i.putExtra` 抛 NPE，被 InputManager-JNI 吞掉只打日志 → **HOME 键整条路断掉**（NPE 在 try 块之外，连 `mHomeIntent` 兜底都走不到）。
- 两个症状叠加：无 task 时先死在 `isStartLauncher` 的 `.get(0)`；有 task 时死在 `startDockOrHome` 的 NPE。两者共同根源都是"运营商桌面被删光，而 framework 魔改代码只认它们"。

## 3. 修复方案（均为最小、可逆、不碰 framework）

| 层 | 改动 | 作用 |
|---|---|---|
| A. system 加兼容壳 APK | `tv.icntv.ott`（8.6KB，activity `.icntv`，无 HOME/LAUNCHER category、Theme.Translucent、noHistory，onCreate 直接显式拉起 `app.orchard.tv/.MainActivity` 后 finish） | 让魔改 AMS 写死的 `tv.icntv.ott/.icntv` 能解析成功；退出应用/回收任务后系统通过它回到 Aerial |
| B. vendor build.prop | `epg.launcher.packagename=app.orchard.tv`（顺带 `epg.launcher.classname=app.orchard.tv.MainActivity`、`sys.deflauncher.pkg=app.orchard.tv`、`sys.deflauncher.cls=app.orchard.tv.MainActivity`、`persist.sys.launcher/deflauncher*`、`ro.hotkey.homepage`、`ro.default.launcher.activity` 指向 Aerial） | HOME 键走 `getLaunchIntentForPackage("app.orchard.tv")` 直达 Aerial；`sys.deflauncher.pkg` 还能让 AMS `applyOomAdjLocked` 把 Aerial 当 launcher 保活（1G 盒有利） |

不选 `CATEGORY_HOME`：壳 APK 不声明 HOME，避免系统出现"选择主屏幕应用"弹窗，`resolve-activity HOME` 仍唯一指向 Aerial。

## 4. 实机验证（已在 192.168.1.136 执行，可逆）

1. 壳 APK 先 `adb install` 到 /data 测试（非刷机、可 `pm uninstall tv.icntv.ott` 撤销）：
   - `am force-stop app.orchard.tv` 清空 home 任务后 → 5s 内 Aerial 被拉起，`dumpsys` 显示 `mCallingPackage=tv.icntv.ott`、`launchedFromPackage=tv.icntv.ott`，无 `No home screen found`。
   - 复现用户操作：启动 `com.catmovie.tv` → BACK → 点「确认退出」→ 直接回到 Aerial（`mResumedActivity=app.orchard.tv/.MainActivity`），日志无异常。
2. `setprop epg.launcher.packagename app.orchard.tv`（临时到下次重启）后，在喵喵影视内按 HOME 键 → 立即回 Aerial，原 NPE 消失。
3. 清理了 `/data/local/tmp/services*.cdex` 调试文件。

当前盒子状态：shim 已装（/data，重启仍在；双清/格机才消失），epg 属性是运行时值（重启会回到 vendor build.prop 的旧值 → HOME 键失效会复现，退出黑屏不会复现）。

## 5. v6l 固化打包（2026-12-26 00:05~00:15 已完成）

产出：`repack/E900V21E_v6l_final.img`
- 大小 **939,034,080 B**（约 895.5 MiB），md5 `0aad0bac83c21d3491929446357aafb0`，头 CRC `cf732731`
- 相对 v6k（947,537,456 B / md5 `6246b49aba8d5337c0301c7a2f4690be`）只改 2 个分区条目：
  - system 664,859,512 B（+12,236）：`/system/app/IcntvHomeShim/IcntvHomeShim.apk`（8,611B，mode 644 root:root）
  - vendor 210,584,400 B（−8,515,608，稀疏更紧凑）：`/vendor/build.prop` 9 行桌面属性全部指向 Aerial（见下）
- 打包方式：`tools/aml_image.py repack v6k_final.img v6l_final.img --set system=… vendor=…`（已修正对齐规则：普通条目按头部 align=8 对齐、VERIFY 条目只做 4 字节对齐；无改动重打包与 v6k 仅差头部 CRC 4 字节，逐字节可复现）
- 附带发现：**v6k 镜像头部 CRC 是陈旧的**（存 `d8bc115e`，按格式算应为 `f0208ef9`；槽位手术时没更新头 CRC，实测刷机/开机不受影响）；v6l 的 CRC 与 12 个 VERIFY sha1 全部校验 OK。
- 附带修复：v6k 的 system/vendor ext4 原带 fsck 隐患（system：resize inode 无效、inode 7 i_blocks 偏差、`/app/CtsShimPrebuilt` 与 `/app/SecureElement` 有重复 dirent；vendor：inode bitmap 尾部 padding 未置位），v6l 先 `e2fsck -fy` 修净再改（重复项被改名为 `*~0`，不影响功能）；回读校验两份 ext4 均 fsck 干净。

vendor/build.prop 改动（原值均为 com.tvpusher.gklauncher / …WelcomeActivity）：
```
epg.launcher.packagename=app.orchard.tv
epg.launcher.classname=app.orchard.tv.MainActivity
ro.default.launcher.activity=app.orchard.tv.MainActivity
persist.sys.launcher=app.orchard.tv
sys.deflauncher.pkg=app.orchard.tv
sys.deflauncher.cls=app.orchard.tv.MainActivity
persist.sys.deflauncherpkg=app.orchard.tv
persist.sys.deflauncherclass=app.orchard.tv.MainActivity
ro.hotkey.homepage=app.orchard.tv
```
（`epg.launcher.packagename` → PhoneWindowManager HOME 键；`sys.deflauncher.pkg` → AMS applyOomAdjLocked 的 launcher 保活；其余为防其它创维组件读旧包名的同类兜底。）

校验结果：
| 项 | 结果 |
|---|---|
| `aml_image.py check v6l` | CRC OK + boot/bootloader/dtbo/logo/odm/product/recovery/skmac/skparam/system/vbmeta/vendor 12 项 sha1 全 OK |
| 回读 system/vendor sparse | md5 与输入 `work/v6l/*_new.PARTITION` 一致；simg2img 后 `e2fsck -fn` 均干净 |
| 回读 shim APK | md5 `2618fa9c…` = `work/shim/IcntvHomeShim.apk`；权限 644 root:root，路径 `/app/IcntvHomeShim` |
| 回读 services.vdex / Aerial.apk | md5 与 v6k 原件一致（framework 未动） |
| boot / skmac / skparam | 与 v6k 逐字节一致（三码、引导链零改动） |
| vendor build.prop | 9 行已全部为 app.orchard.tv / MainActivity，xattr `u:object_r:vendor_file:s0` 保留，mode 0600 |

中间产物：`work/v6l/`（旧/新 PARTITION、raw ext4、build.prop 原/新、debugfs 命令文件）。

### 刷 v6l 的建议步骤与验证
1. USB Burning Tool 加载 `repack/E900V21E_v6l_final.img` 线刷（与 v6k 同法；无需解包改双钩）。
2. 刷完开机后检查（ADB 60001）：
   - `getprop epg.launcher.packagename` → `app.orchard.tv`
   - `pm path tv.icntv.ott` → `/system/app/IcntvHomeShim/IcntvHomeShim.apk`（若之前 adb 装过 /data 测试壳，会显示 /data/app 版本优先，执行一次 `pm uninstall tv.icntv.ott` 即回落到 /system 版；或双清）
   - 打开喵喵影视→返回→确认退出→应直接回 Aerial；喵喵影视内按 HOME 键→回 Aerial。

### 残余风险（已知、可接受）
- `isStartLauncher` 的 `getRunningTasks(1).get(0)` 未判空，理论"系统零 task"窗口还在；装了壳之后正常永远有 task，且此异常被 InputManager 捕获不会导致 system_server 崩溃。
- 工厂测试分支（`ro.auto.factorytest=1` 且 `ro.verify!=pass`）会走 AUTOTEST intent，与本修复无关；盒子现网 `ro.verify=pass`。

---

## 6. v6m：ADB 自愈加固（2026-12-26 00:16~00:20，处理 §5 残余风险）

用户追问"为何残余不处理"后补做。产物：`repack/E900V21E_v6m_final.img`，939,034,080 B，md5 `6815134cd4580d1ac6b64cc7b2b10e96`，CRC `4eb817b1`（check 全绿）。
相对 v6l 只改 system 分区（vendor 与 v6l 的 `vendor_new.PARTITION` md5 完全一致 `1965830c…`，所有 v6l 桌面修复原样保留）：

1. `/system/bin/zz_adb_watchdog.sh`（740 B，0755 root:shell=2000）：10s 轮询 `init.svc.adbd`，若非 running/restarting：
   `setprop persist.sys.usb.config adb`；`sys.usb.config≠adb` 则 setprop adb（触发标准 `on property:sys.usb.config=adb && configfs=1 → start adbd`），若已是 adb（无属性跳变）则直接 `start adbd`；2s 后仍非 running 则 `none→adb` 兜底回放。动作写 `/data/local/tmp/zz_adb_watchdog.log`。
2. `/system/etc/init/zz_keepadb.rc`（0644 root:root，322 B）：保留原 `on property:sys.usb.config=none` 守卫（setprop persist/sys adb + start adbd），新增
   ```
   service zz_adb_watchdog /system/bin/sh /system/bin/zz_adb_watchdog.sh
       class late_start
       user root
       disabled
       seclabel u:r:shell:s0
   on property:sys.boot_completed=1
       start zz_adb_watchdog
   ```

### 实机验证（192.168.1.136，v6k 现网、SSH 侧发起）
| 测试 | 结果 |
|---|---|
| 旧守卫：`setprop sys.usb.config none` | 5s 内自恢复：`sys=adb persist=adb state=running pid=6327 ffs=1` |
| 新脚本：后台跑脚本 → `stop adbd` | 立即 `state=stopped`、无 pid → 约 13s 后 `state=running pid=6306 sys=adb ffs=1`，日志有 `12-26 00:17:29 adbd=stopped -> recover`；宿主机 `adb connect 60001` 正常 |
| ADB 复连后清理 | 删除 `/data/local/tmp/zz_adb_watchdog.*` 测试文件，现网恢复原样（仅 v6k 原有守卫仍在） |

### 待刷机后首启确认（唯一未在现网验证的环节）
- `getprop init.svc.zz_adb_watchdog` 应为 `running`（证明 init 加载了新 rc 服务）
- `ps -A | grep zz_adb_watchdog` 有进程；再 `stop adbd`（SSH）看 10~15s 自愈并查看 `/data/local/tmp/zz_adb_watchdog.log`
- 注意：rc 中 service `seclabel u:r:shell:s0` 与现有 zzstop 服务同款；若盒子 SELinux 为 permissive（当前 `ro.boot.selinux=disabled`）无权限问题

---

## 7. 基线纠正与 v6n（2026-12-26 中午，唯一推荐刷入版）

### 基线核实（铁证）
- 用户确认盒子实际刷入的是 `E900V21E_v6j_final.img`（947,537,456 B，md5 `ae3afb7069423ef35f8cee9d4a45b5b5`），而非 `repack/E900V21E_v6k_final.img`。
- 逐字节比对 v6j 与 v6k：**30 个条目中除 `system.PARTITION` 与 `system.VERIFY` 外全部逐字节一致**（boot、bootloader、dtbo、logo、product、recovery、skmac、skparam、vbmeta、vendor 全同；v6j 头 CRC `d8bc115e` 与内容自洽，`aml_image.py check` 全绿）。
- system 全量递归对比（2420 项同名文件 md5/mode/uid/gid 全比）：**0 内容差异、0 权限差异；v6k 仅多出 2 个文件** `/bin/stop_daemons.sh` 和 `/etc/init/zz_stopdaemons.rc`（开机自停 tr069/iptvd/skparamd/skfactory/screencontrol/perfprofd/miracast_hdcp2 并 pkill libpcapcmcc）。
- 因此：
  - 前面 §4/§6 在 136 上的实机测试实际运行在 v6j 上（shim `/data` 测试壳 + 运行时 setprop 结果有效）；v6j 的 `services.vdex` md5 同为 `a5205c300cbe41adefc48237931b1629`，反汇编结论 100% 适用。
  - v6l/v6m 以 v6k 为基线，刷到 v6j 盒子上会**多引入 `zz_stopdaemons` 停守护钩子**，不符合“基于 v6j 不引入回归”的要求，**v6l/v6m 作废，请勿刷入**。

### v6n 产物
- 文件：`repack/E900V21E_v6n_final.img`，939,034,080 B，md5 `2776284d0076d5ac4a90f8989d8979c0`，头 CRC `1b78df6f`。
- 打包：`tools/aml_image.py repack E900V21E_v6j_final.img repack/E900V21E_v6n_final.img --set system=… --set vendor=…`（严格从 v6j 解包制作，未带入 v6k 任何文件；不添加 `zz_stopdaemons.rc`/`stop_daemons.sh`）。
- 相对 v6j 的全部差异（已对成品回读做全量目录哈希 diff）：
  - system 新增 3 项：`/app/IcntvHomeShim/`（0755 root:root）、`/app/IcntvHomeShim/IcntvHomeShim.apk`（8611B，0644 root:root，md5 `2618fa9c…`）、`/bin/zz_adb_watchdog.sh`（740B，0755 root:2000，`system_file:s0`，md5 `d4674ac1…`）。
  - system 修改 1 个文件：`/etc/init/zz_keepadb.rc`（322B，0644 root:root，保留原 4 行 none 自愈 + 新增 `service zz_adb_watchdog` + `on property:sys.boot_completed=1` start，md5 `678a7d7f…`）。其余 2420 项内容/权限 0 差异。
  - vendor 修改 1 个文件：`/build.prop` 9 项桌面属性改为 `app.orchard.tv` / `app.orchard.tv.MainActivity`（5820B，0600 root:root，`vendor_file:s0` 保持；0 处 gklauncher），其余 1138 项 0 差异。
  - 顺带用 `e2fsck -fy` 修净 v6j 原带 ext4 隐患（resize inode 无效、inode7 i_blocks 偏差、`CtsShimPrebuilt`/`SecureElement` 重复 dirent——重复副本 md5 与正本完全相同，已去重，正本 md5 仍为 `97f088b3…`/`19a53ad5…`；回读 `e2fsck -fn` 两份全净）。
  - 未改分区与 v6j 逐字节一致（boot/skmac/skparam/product 等全部 SAME）。

### 刷入与刷后确认清单
1. 若线刷默认双清 `/data`：无需额外处理；若保留 `/data`，首启后执行 `pm uninstall tv.icntv.ott` 卸载此前的 `/data` 测试壳，再确认 `pm path tv.icntv.ott` 指向 `/system/app/IcntvHomeShim/IcntvHomeShim.apk`。
2. 桌面/HOME：`getprop epg.launcher.packagename` 等 9 项为 `app.orchard.tv`；喵喵影视返回确认退出回 Aerial；HOME 键回 Aerial；重启后复测保持。
3. ADB：`getprop init.svc.zz_adb_watchdog` = `running`；SSH 执行 `stop adbd` 应在 10~15s 内自愈（日志 `/data/local/tmp/zz_adb_watchdog.log` 出现 recover 行）；`setprop sys.usb.config none` 应在 5s 内恢复；`adb connect <IP>:60001` 可连。
