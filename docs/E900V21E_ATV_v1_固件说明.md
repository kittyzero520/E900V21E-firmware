# E900V21E ATV v1 固件说明

> 构建日期：2026-11-16 ｜ 方案：Plan C（本机启动链 + 本机 vendor + ATV 系统层）
> 依据：`docs/E900V21E_ATV底包对比分析.md`（用户已批准方案）

## 1. 成品

| 项 | 值 |
|----|----|
| 文件 | `repack/E900V21E_ATV_v1.img` |
| 大小 | 1,543,290,484 B（1471.8 MiB） |
| 镜像 CRC | `c0bc4b65`（已校验一致） |
| 形态 | Amlogic aml_image_v2 线刷包，30 条目 |

## 2. 构成（每一分区来源已 MD5 实证）

| 分区 | 来源 | 说明 |
|------|------|------|
| DDR.USB / UBOOT.USB / aml_sdc_burn.* / bootloader | **原厂，逐字节一致** | 启动链零改动，不赌 DDR 训练参数 |
| boot / meson1.dtb / dtbo / recovery / logo | **原厂，逐字节一致** | 内核 4.9.113（dell-skyworth build） |
| **skmac / skparam** | **已从刷机包剔除** | 三码分区不进包 = 刷机物理上不可能触碰三码 |
| vbmeta / odm / platform.conf | **原厂，逐字节一致** | |
| **vendor** | **本机 v18 调优版** | 全部驱动/遥控/WiFi 原位；heapsize 192m、media.maxmem 200MB、zram 384MB lzo；网络+USB 双 ADB 自启 |
| **system** | **A 包（ATV SlimBOXTV），逐字节一致** | KM9PRO ATV 底：TVLauncher + Katniss + GMS-Pano + TvSettings |
| **product** | **A 包，逐字节一致** | DLNA / Miracast / AerialViews 等 slimBOXtv 定制件 |

校验结果：镜像 CRC OK + 12 个分区 SHA1 全 OK；15 个条目逐一 MD5 比对确认来源正确。

## 3. 为什么这样最安全

- 启动件（DDR/UBOOT/bootloader/boot/dtb）与原厂完全相同 → 不存在"刷完黑屏"的启动链风险
- vendor 用本机的 → WiFi（UWE5621DS）/蓝牙/红外遥控/网口驱动与内核同 build，天然匹配
- VINTF 已验证：ATV system 所需 HAL 被本机 vendor manifest 100% 覆盖
- system/product 分区尺寸与本机完全相等，无超写

## 4. 刷机步骤

1. **刷前备份三码**（见调研报告 §12.2）：`dd` 备份 skmac/skparam + 铭牌拍照
2. Windows 电脑装 Amlogic USB Burning Tool 2.x（候选 A 压缩包内自带 v2.2.0/v2.2.4）
3. 导入 `E900V21E_ATV_v1.img`，**取消勾选 Erase Flash / Erase Bootloader**
4. 盒子断电 → 按住 AV 孔复位键 → 插 USB 双公头线（靠近网口的口）→ 识别后松手
5. Start，等 100% 成功，**先 Stop 再拔线**，断电重启
6. 首次开机 1–3 分钟进 ATV 桌面

## 5. 验收清单

- 开机 ≤3 分钟进桌面（Google TV 桌面，非当贝）
- WiFi：设置内扫描连接，拿到 IP
- 蓝牙：配对蓝牙遥控/耳机；红外遥控方向/确认/返回/主页/音量/电源全有效
- 网口：DHCP 成功，**MAC 与铭牌一致**
- 硬解：播 1080p H.265 流畅有声
- `getprop dalvik.vm.heapsize` = 192m；`cat /proc/swaps` 有 zram0
- ADB：`adb connect <ip>:5555`

## 6. 已知事项与回退

- **GMS 在 1GB 内存上可能偏重**：若日常卡顿，可进系统后用 `adb shell pm disable-user com.google.android.gms` 等逐步精简 Google 件，或告诉我做"去 GMS 轻量版 v2"
- 原厂固件 `安卓9.img` 与非 ATV 精简版 `repack/E900V21E_Android9_slim_v18.img` 均可随时线刷回退
- 若出现功能性故障（某设置页闪退等），抓 `adb logcat -b all -d` 给我，按 logcat 二分定位修复
