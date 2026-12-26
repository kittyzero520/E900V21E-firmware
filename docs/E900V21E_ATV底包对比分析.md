# E900V21E ATV 底包对比分析报告

> 日期：2026-11-16 ｜ 状态：**仅分析，未改任何文件**
> 分析对象：用户下载的两个候选固件包
> 分析工具：`tools/probe_firmware.py`、`tools/aml_image.py`、debugfs 文件级 diff

---

## 一、结论（先看这里）

| 候选 | 判定 | 一句话 |
|------|------|--------|
| **A：E900V21E_S905L3B_ATV_SlimBOXTV_安卓9.0.img**（1.5GB） | ✅ **选用** | 探针 **14/14 全过**，真 ATV（Google TVLauncher + GMS），但**绝不能整包直刷**（其启动链与我们不同） |
| **B：通刷包.img**（1.1GB，S905L3A(B) 2+8G/2+16G 通刷） | ❌ **淘汰** | 探针 **11/14**，3 项致命：system 分区 1.5GB 超过我们 1280MiB 装不下、不是 ATV（无 leanback/无 TV 桌面）、面向 2GB 内存机型 |

**推荐方案（Plan C 精修版）：本机全套启动链 + 本机 vendor + A 包的 system/product。**
启动链一个 bit 都不动，驱动用本机原配，变砖概率压到最低；A 包的 ATV 系统层原样移植。

---

## 二、探针评分详情

### A 包：14/14 全过

```
内核大版本一致 PASS   ABI 32位 PASS   SDK28 PASS   Treble PASS
system≤1280MiB PASS   vendor≤320MiB PASS
UWE5621 WiFi PASS     sprdwl_ng PASS  sprdbt_tty蓝牙 PASS
UWE WiFi ini PASS     UWE 蓝牙 ini PASS  Mali GPU PASS  红外码表 PASS
真 ATV（leanback/TV 声明）PASS
```

实测关键属性：

| 项 | A 包值 | 本机值 | 判定 |
|----|--------|--------|------|
| system 分区 | **1,342,177,280 B（1280MiB）** | 1280MiB | 完全相等 ✅ |
| vendor 分区 | **335,544,320 B（320MiB）** | 320MiB | 完全相等 ✅ |
| product 分区 | 134,217,728 B（128MiB） | 128MiB | 完全相等 ✅ |
| 内核 | 4.9.113 (jenkins@R2200-V5) | 4.9.113 (liuxiao@dell-skyworth) | 大版本同 ✅ |
| system 指纹 | MECOOL/KM9PRO（ATV 底） | 创维 p291_iptv | 不同——这正是移植对象 |
| vendor 指纹 | **SKYWORTH/p291_iptv** | SKYWORTH/p291_iptv | 同族 ✅ |
| `ro.build.characteristics` | **tv,nosdcard** | mbx,nosdcard | 真 TV 形态 ✅ |

> 文件名写"1+8G"，但实测分区表与我们 4G NAND 机型**完全一致**——8G 顾虑排除。

### B 包：11/14，3 项 FAIL

| FAIL 项 | 实测 | 后果 |
|---------|------|------|
| system 分区 | **1,610,612,736 B（1.5GB）> 我们 1280MiB** | 根本写不进我们的分区 |
| 真 ATV | `mbx,nosdcard`，无 leanback、无 TVLauncher、无 GMS，桌面是普通 launcher_1.0.9 | 不是 ATV，违背目标 |
| 内核 | 4.9.113-g0c4e843d-dirty（另一棵源码树） | 模块 vermagic 体系不同 |

另外 B 的说明书自认面向 M401A/CM311-1a/UNT403A 等 **2+8G/2+16G** 机型，与我们 1+4G 不匹配。**淘汰。**

---

## 三、A 包系统层解剖（真 ATV 实锤）

### system（KM9PRO ATV 底，已改名 E900V21E）

- **TVLauncher**（Google ATV 原生桌面）、**Katniss**（ATV 语音助手）、AtvRemoteService（手机遥控）
- **GMS 全家桶（TV 版）**：PrebuiltGmsCorePano、GoogleServicesFramework、GooglePackageInstaller、SetupWizard、Tubesky（YouTube TV）
- TvSettings（TV 版设置）、TvProvider、TVRecommendations、Live TV 声明、HDMI CEC 声明
- 权限文件 25 个，含 `tv_core_hardware.xml`、`privapp-permissions-atv.xml`、`com.google.android.tv.installed.xml`
- `ro.build.characteristics=tv,nosdcard`
- 空间：占用约 92%，剩余约 85MB——可再删推广，但不宽裕

### product（slimBOXtv 定制件，128MiB）

AerialViews（屏保）、AutostartApp、Backdrop、ClockGoogle、CpuFloat、**DLNA**、KeyTest、MemoryClean、**Miracast**、NativeImagePlayer、Terminal——小而精，保留整包。

### vendor（与我们同族不同build）

- 63 个 .ko 文件名与本机完全一致（仅多 1 个 MT7961 PCIe 驱动），但 **MD5 全部不同**——它是 p291_iptv vendor 的另一棵源码树的重新编译，不是我们的原版
- 关键差异文件：`fstab.amlogic`、`init.amlogic.*.rc`、`remote.tab2`、`selinux/vendor_*`、`wifi_56630001_3ant.ini`、`video_ucode.bin`、全套 HAL 库
- A 包的 fstab 已带 256MB zram 条目（方向与我们 v18 一致），但缺 skparam 挂载
- **VINTF 决定性问题已验证**：A 的 vendor manifest 与本机**逐字节一致**；A 的 system 所需 HAL 被本机 vendor manifest **全覆盖，零缺口** ✅

---

## 四、为什么不能整包直刷 A（变砖风险点）

> 本节同时回答用户问题："两个包不移植、直接原样刷，会不会开不了机？"

**B 包直刷：大概率开不了机。** system 分区 1.5GB 超过本机 1280MiB，烧录到 system 即报错中断；内核/dtb 面向另一板型。**禁止直刷。**

**A 包直刷：大概率能开机，但赌的是启动件。** 实测证据：

- 支持开机的证据：`platform.conf` 烧录参数与本机内容完全一致（DDR 加载地址 `0xd9000000`、UbootLoad `0x200c000`、Control0/1 全同）；system/vendor/product 分区尺寸与本机逐字节相等；机型对口且作者实测过
- 无法静态排除的风险：A 的 **DDR.USB / UBOOT.USB / bootloader 与本机 MD5 全不同**（另一套构建）。DDR 初始化参数负责内存训练，若与本机内存颗粒批次不匹配 → 刷完黑屏，需短接强刷救回
- 附带发现：A 的 `aml_sdc_burn.ini` 里 `erase_bootloader=0`（本机原厂为 1），A 作者本来就倾向不动 bootloader

**结论：直刷 A 不是必砖，但属于赌启动件；本方案（保留本机启动链）把这个风险降为零。**

A 包条目与本机逐一对比：

| 条目 | A 包 | 本机 | 直刷风险 |
|------|------|------|----------|
| DDR.USB | 49,152 B | 49,152 B | 内容未比对，DDR 初始化参数若不符 = **黑屏砖** |
| UBOOT.USB | **999,424 B** | **492,032 B** | 完全不同的 UBOOT 构建 |
| bootloader | **557,056 B** | **541,184 B** | 同上 |
| boot | 内核 R2200-V5 + dtb 92,737B | 内核 dell-skyworth + dtb 91,317B | 换它没必要 |
| dtbo | **6,014,209 B** | **8,248 B（占位）** | 换它没必要 |
| skmac / skparam | **包内没有** ✅ | 有 | 刷 A 不会覆盖三码（好消息） |
| vbmeta | 包内没有 | 有（全零） | 不受影响 |

**结论：A 包的启动链（DDR/UBOOT/bootloader）是为它自己那套板卡批次构建的，刷错了直接黑屏。而这些东西我们的原厂的明明工作得好好的——一个都不换。**

---

## 五、推荐实施方案（待批准）

**Plan C 精修版：本机启动链 + 本机 vendor + A 的 system/product**

```
保留（原厂）：DDR.USB、UBOOT.USB、aml_sdc_burn.*、bootloader、boot、
             meson1.dtb、dtbo、recovery、logo、skmac、skparam、
             vbmeta、platform.conf、odm、vendor（+v18 调优）
替换（来自 A）：system.PARTITION、product.PARTITION
```

1. **vendor 用本机的**（内核模块与 boot 内核同build，天然匹配；驱动/fstab/SELinux/遥控/UWE ini 全部原位），重新套用 v18 内存参数（heapsize 192m、media.maxmem 200MB、zram 384MB lzo）
2. **system 用 A 的**：ATV 框架 + TVLauncher + GMS 原样进 1280MiB 分区（实测相等）；VINTF 已验证零缺口
3. **product 用 A 的**（DLNA/Miracast 等）
4. 重打包：以原厂 img 为底，只 `--set system=… product=…`，CRC/VERIFY 自动重算
5. 线刷（不勾双钩）→ 验收清单逐项过

### 风险与兜底

| 风险 | 概率 | 兜底 |
|------|------|------|
| ATV system 与本机 vendor HAL 运行时小毛病（设置页闪退等） | 中 | logcat 定位；v18 包随时可刷回 |
| GMS 在 1GB 内存上偏重 | 中 | 刷后进系统 `pm disable` 精简 Google 件，或换装轻量桌面 |
| A system 里 droidlogic 框架与本机 vendor 库版本小差 | 低 | 两侧 vendor manifest 逐字节一致，HAL 已验证覆盖 |
| 变砖 | **极低**（启动链未动） | 短接强刷原厂包 |

### 与原报告方案 B 的关系

原报告方案 B 计划"底包 system + 底包 vendor + 驱动回注"。本次实测发现 A 的 vendor 全部模块是另一 build（MD5 全不同），与我们的 boot 内核存在符号 CRC 不匹配的潜在风险；而 A 的 system 所需 HAL 被**本机 vendor** 完整覆盖。因此改用更稳的 Plan C：**驱动零移植**，只搬系统层。工作量更小、风险更低。

---

## 六、B 包存档说明

`atv_base/cand_B_6/通刷包.img` 已淘汰，但暂不删除（其中的 `BtAutoConn`、`SkySettingA9` 等 apk 如果将来需要可参考）。确认不需要后可删。

---

**分析完毕，等你批准 §五 方案后即开始改包。**
