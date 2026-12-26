# E900V21E 移植 ATV 可行性方案（完整调研）

> 机型：创维 E900V21E（移动 IPTV 集采）｜SoC：Amlogic S905L3-B
> 基线：原厂 `安卓9.img`（Android 9.0 / userdebug / test-keys）
> 日期：2026-11-16
> 方法：所有本机数据均由 `tools/probe_firmware.py` 与 `tools/aml_image.py` 从原厂镜像实测提取，非经验估计。凡标注“实测”的数值都能用这两条工具复现。

---

# 第一部分 结论

## 0.1 可行性分级

| 层面 | 结论 | 一句话依据 |
|------|------|-----------|
| 换 ATV 系统层（system/vendor） | **可行** | vbmeta 全零、无 AVB；打包链已通过逐字节一致性验证 |
| 保留本机启动件、只换系统层 | **可行且推荐** | DDR/dtb/内核不动，变砖面最小 |
| WiFi / 蓝牙 / 网口 / 红外遥控继续可用 | **大概率可行** | 底包带 UWE5621 驱动栈，或按 §4 清单回注 |
| 蓝牙语音遥控的语音键 | **不确定** | 依赖底包遥控栈，需实测 |
| 开箱就有 GMS / Play 商店 | **不可行** | 候选包均为“Magisk 装 Google 框架”，需刷后另装且首启联网 |
| Netflix / Disney+ 等 DRM 流媒体 | **不可行** | 无 Google 认证，Widevine 级别未知 |
| 直接整包通刷不核对 | **不可行** | 分区表与 DDR 风险不可控 |

**总评：技术上成立。工作量集中在“底包筛选 + 驱动回注 + 内存预算”，不在打包。**

## 0.2 一页看懂

- 要做的事：拿一个 S905L3(B) 的 ATV 底包，只换 `system/vendor/product/odm`，本机启动件（DDR/UBOOT/dtb/boot/recovery/三码）一个不动，再按 §4 把驱动和遥控回注。
- 不做的事：不换内核、不换 dtb、不改分区表、不动三码、不预置 GMS。
- 风险最小化：底包先跑探针，14 项硬指标不过就换包；刷机不勾 Erase；回滚包始终在手。

---

# 第二部分 本机参数基线（实测）

## 2.1 镜像封装（字段级）

镜像头 64 字节，条目表 30 项 × 576 字节，数据区 4 字节对齐。完整条目表：

| # | 条目 | 偏移 | 大小(B) | 类型 | 备份 |
|---|------|------|---------|------|------|
| 0 | DDR.USB | 0x00000043c0 | 49,152 | normal | 否 |
| 1 | UBOOT.USB | 0x00000103c0 | 492,032 | normal | 否 |
| 2 | aml_sdc_burn.UBOOT | 0x00000885c0 | 541,184 | normal | 否 |
| 3 | aml_sdc_burn.ini | 0x000010c7c0 | 394 | normal | 否 |
| 4 | boot.PARTITION | 0x000010c94c | 16,777,216 | normal | 否 |
| 5 | boot.VERIFY | 0x000110c94c | 48 | normal | 否 |
| 6 | bootloader.PARTITION | 0x00000885c0 | 541,184 | normal | **是（→条目 2）** |
| 7 | bootloader.VERIFY | 0x000110c97c | 48 | normal | 否 |
| 8 | dtbo.PARTITION | 0x000110c9ac | 8,248 | normal | 否 |
| 9 | dtbo.VERIFY | 0x000110e9e4 | 48 | normal | 否 |
| 10 | logo.PARTITION | 0x000110ea14 | 6,220,992 | normal | 否 |
| 11 | logo.VERIFY | 0x00016fd6d4 | 48 | normal | 否 |
| 12 | meson1.dtb | 0x00016fd704 | 91,317 | normal | 否 |
| 13 | odm.PARTITION | 0x0001713bbc | 762,052 | sparse | 否 |
| 14 | odm.VERIFY | 0x00017cdc80 | 48 | normal | 否 |
| 15 | platform.conf | 0x00017cdcb0 | 201 | normal | 否 |
| 16 | product.PARTITION | 0x00017cdd7c | 64,467,320 | sparse | 否 |
| 17 | product.VERIFY | 0x0005548ef4 | 48 | normal | 否 |
| 18 | recovery.PARTITION | 0x0005548f24 | 25,165,824 | normal | 否 |
| 19 | recovery.VERIFY | 0x0006d48f24 | 48 | normal | 否 |
| 20 | skmac.PARTITION | 0x0006d48f54 | 4,194,304 | normal | 否 |
| 21 | skmac.VERIFY | 0x0007148f54 | 48 | normal | 否 |
| 22 | skparam.PARTITION | 0x0007148f84 | 16,777,216 | normal | 否 |
| 23 | skparam.VERIFY | 0x0008148f84 | 48 | normal | 否 |
| 24 | system.PARTITION | 0x0008148fb4 | 665,071,316 | **sparse** | 否 |
| 25 | system.VERIFY | 0x002fb8be88 | 48 | normal | 否 |
| 26 | vbmeta.PARTITION | 0x002fb8beb8 | 4,152 | normal | 否 |
| 27 | vbmeta.VERIFY | 0x002fb8cef0 | 48 | normal | 否 |
| 28 | vendor.PARTITION | 0x002fb8cf20 | 219,100,008 | **sparse** | 否 |
| 29 | vendor.VERIFY | 0x003cc80288 | 48 | normal | 否 |

> 镜像末尾 = 0x3cc802b8 = 1,019,740,856 B，与文件大小一致。条目 6 与条目 2 共享数据（`bootloader` 就是 `aml_sdc_burn.UBOOT`）。

## 2.2 分区容量与稀疏统计

| 分区 | 逻辑容量 | sparse 块数 | 实际 raw | 实际 care（空块） |
|------|----------|-------------|----------|-------------------|
| system | 327,680 blk × 4096 = **1280 MiB** | 2,362 | 634 MiB | 645 MiB |
| vendor | 81,920 blk × 4096 = **320 MiB** | 753 | 208 MiB | 111 MiB |
| product | 128 MiB | — | — | — |
| odm | 16 MiB | — | — | — |
| boot / recovery | 16 MiB / 24 MiB（raw，非 sparse） | — | — | — |

> 结论：原厂 system 只用了约一半。**ATV 底包 system 只要不超 1280 MiB 逻辑容量就能装下**；真正要盯的是“底包 system 内容有没有超”。

## 2.3 boot 镜像全字段

| 字段 | 值 |
|------|----|
| magic | `ANDROID!` |
| kernel_size | 9,998,792 B（0x9891c8） |
| kernel_addr | 0x01080000 |
| ramdisk_size | 1,510,362 B（0x170bda） |
| ramdisk_addr | 0x01000000 |
| second_size | **91,317 B（0x164b5）= meson1.dtb 同尺寸** |
| second_addr | 0x00f00000 |
| tags_addr | 0x00000100 |
| page_size | 2,048 |
| dt_size / hdr_ver | 1 |
| os_version | 0x12000128 |
| name | （空） |
| cmdline | `androidboot.dtbo_idx=0 buildvariant=userdebug` |
| id | `518c4141b5faa410aef73f3eb4de4321bccb4c85` |

> 关键含义：dtb 直接嵌在 boot 的 second 段。**单独换 dtb 而不同步 boot，设备树错乱，外设（IR/SDIO/网口）全挂。**

## 2.4 内核事实

- 版本：`Linux version 4.9.113 (liuxiao@dell-skyworth) (gcc version 6.3.1 20170109 (Linaro GCC 6.3-2017.02)) #1`
- zram：**builtin**（`zram_drv.c`、`zram-control`、`zram%d` 符号齐全）
- 压缩后端：有 `lzo`（`lzo1x_1_compress`/`lzo1x_decompress_safe`）；**只有 lz4 解压**（`lz4_decompress`），**没有 lz4 压缩后端** → zram 必须用 `comp_algorithm=lzo`
- 结论：zram 可用，且必须用 lzo。

## 2.5 系统属性（关键值）

| 属性 | 值 |
|------|----|
| ro.build.fingerprint | `E900V21E/E900V21E/E900V21E:9/PPR1.180610.011/20220825:userdebug/test-keys` |
| ro.build.version.sdk / release | 28 / 9.0 |
| ro.build.version.security_patch | 2018-08-05 |
| ro.product.model / brand | 创维E900V21E / Skyworth |
| ro.product.device | p291_iptv |
| ro.product.cpu.abilist | `armeabi-v7a,armeabi`（**abilist64 为空，纯 32 位**） |
| ro.product.first_api_level | 28 |
| ro.treble.enabled | true |
| ro.build.characteristics | `mbx,nosdcard`（Amlogic 盒子 UI，**非 TV**） |
| ro.board.platform | p291_iptv |
| ro.debuggable / ro.secure | 1 / 1 |
| ro.adb.secure / service.adb.root | 0 / 1（无鉴权、默认 root） |
| service.adb.tcp.port | 5555（在 vendor/build.prop） |
| persist.sys.usb.config | none |

> `ro.build.characteristics=mbx,nosdcard` 说明这套是**盒子 UI 而非 TV UI**。ATV 化的一个重要标志是改成含 `tv` 的 characteristics + 加 leanback 权限声明。

## 2.6 安全 / SELinux / AVB

- vbmeta：**全零**（无描述符），AVB 未启用 → 改 system/vendor 不触发验证失败
- SELinux 策略完整：`/system/etc/selinux/` 与 `/vendor/etc/selinux/` 均在（plat/vendor sepolicy、file_contexts、property_contexts、seapp_contexts、mac_permissions 等）
- 实测文件标签：`/build.prop`=`system_file`、`/vendor/build.prop`=`vendor_file`、`/vendor/etc/fstab.amlogic`=`vendor_configs_file`、`/app/.../dbzm2222.apk`=`system_file`

---

# 第三部分 驱动栈完整清单

## 3.1 内核模块（/vendor/lib/modules，共 63 项）

| 类别 | 模块 |
|------|------|
| **WiFi（本机 UWE5621DS）** | `uwe5621_bsp_sdio.ko`、`sprdwl_ng.ko` |
| WiFi（其他通刷型号） | 8188eu、8189es、8189fs、8723bs、8723bu、8723ds、8723du、8821au、8821cs、8821cu、8822bs、8822bu、8822cs、bcmdhd、dhd、dhdpci、mt7601usta、mt7603usta、ssv6051、ssv6x5x、ssv_hwif_ctrl、wlan_6174、wlan_9377、wlan_9379、wlan_mt7663_sdio、wlan_mt76x8_sdio、wlan_mt76x8_usb |
| **蓝牙（本机）** | `sprdbt_tty.ko` |
| 蓝牙（其他） | btusb、btmtk_usb、btmtksdio、rtk_btusb |
| **视频硬解** | amvdec_avs、amvdec_avs2、amvdec_h264、amvdec_h264mvc、amvdec_h265、amvdec_mavs、amvdec_mh264、amvdec_mjpeg、amvdec_mmjpeg、amvdec_mmpeg12、amvdec_mmpeg4、amvdec_mpeg12、amvdec_mpeg4、amvdec_real、amvdec_vc1、amvdec_vp9、decoder_common、encoder、firmware、media_clock、vpu、hdr10_tmo_alg |
| **GPU** | `mali.ko` |
| CI/DMX | ci、cimax-usb、aml_hardware_dmx |
| 其他 | mtprealloc、stream_input、tb_detect |
| 索引 | modules.alias、modules.dep |

> **本机是“通刷型 vendor”**：除了本机的 UWE5621DS，还预置了 RTL/MTK/BCM 一大票网卡驱动。这对移植是利好——底包如果也是通刷包，驱动重合度高。

## 3.2 WiFi（UWE5621DS）

| 组件 | 路径 | 说明 |
|------|------|------|
| SDIO 桥 | `/vendor/lib/modules/uwe5621_bsp_sdio.ko` | 挂在 SDIO 总线 |
| WLAN 驱动 | `/vendor/lib/modules/sprdwl_ng.ko` | 展锐新一代驱动 |
| 射频/校准配置 | `/vendor/etc/wifi/uwe5621/` | 8 个 ini（2ant/3ant × 4 个板型），含 TPC/LUT/校准参数 |
| WiFi 服务 | `/vendor/etc/init/android.hardware.wifi@1.0-service.rc`、`wifi_preload.rc` | HAL 与预加载 |
| AP 模式 | `/vendor/etc/init/hostapd.android.rc` | hostapd |

UWE WiFi ini 结构示例（`wifi_23550001_2ant.ini`）：

```
[Section 1: Version]   Major=2 Minor=0
[Section 2: Board Config]  Calib_Bypass=1518  TxChain_Mask=3  RxChain_Mask=3
[Section 3: Board Config TPC]  DPD_LUT_idx / TPC_Goal_Chain0/1 ...
[Section 4: TPC-LUT]  Chain0_LUT_0..7 / Chain1_LUT_0..7 ...
```

> 这些 ini 与具体射频走线绑定，**回注时必须整目录原样带走，不能混用其他板型的 ini**。

## 3.3 蓝牙

| 组件 | 路径 |
|------|------|
| TTY 驱动 | `/vendor/lib/modules/sprdbt_tty.ko` |
| vendor 库 | `/vendor/lib/libbt-vendor_uwe.so` |
| 射频/PSKey | `/vendor/etc/bluetooth/uwe562x/`（`bt_configure_pskey.ini` + `bt_configure_rf_marlin*.ini` 共 6 个） |
| HAL | `/vendor/lib/hw/android.hardware.bluetooth@1.0-impl.so`；服务 `android.hardware.bluetooth@1.0-service.rc` |
| 切换逻辑 | `init.amlogic.rc` 中 `on property:persist.vendor.bt_module=sprdbt_tty` 触发蓝牙栈启动 |

## 3.4 GPU / 视频 / 音频 / 显示

| 子系统 | 关键文件 |
|--------|----------|
| GPU | `/vendor/lib/egl/libGLES_mali.so`；`mali.ko` |
| 视频固件 | `/vendor/lib/firmware/video/video_ucode.bin` |
| 视频驱动 | `amvdec_*.ko` + `decoder_common.ko` + `firmware.ko` + `vpu.ko` + `media_clock.ko` |
| 音频 | `/vendor/lib/hw/audio.primary.amlogic.so`、`audio.r_submix.default.so`、`audio.usb.default.so` |
| HDMI CEC | `/vendor/lib/hw/android.hardware.tv.cec@1.0-impl.so`；`/system/etc/permissions/android.hardware.hdmi.cec.xml` |
| 显示/合成 | `android.hardware.graphics.composer@2.2-service.rc`、`allocator@2.0`、`mapper@2.0-impl-2.1` |
| DRM | `android.hardware.drm@1.1-service.widevine.rc` + `.clearkey.rc`；`libdrmclearkeyplugin.so` |

## 3.5 遥控子系统（红外 + 蓝牙语音）

| 组件 | 路径 | 说明 |
|------|------|------|
| 红外驱动配置 | `/vendor/etc/remote.cfg` | work_mode=0x1、repeat_enable=0、max_frame_time=1000 |
| 红外码表 | `/vendor/etc/remote.tab1`~`tab4` + `remote.txt` | 5 个文件，定义 scan code → Linux keycode |
| 配置工具 | `/vendor/bin/remotecfg`、`remotecfg.sh` | init 服务 `service remotecfg /vendor/bin/remotecfg /vendor/etc/remote.conf` |
| 红外 HAL | `/vendor/lib/hw/android.hardware.ir@1.0-impl.so` + `ir@1.0-service.rc` | |
| 键值映射 | `/system/usr/keylayout/*.kl`（38 个） | Generic.kl + qwerty.kl + AVRCP.kl + 各厂商遥控 |
| 蓝牙遥控 | `/vendor/app/BluetoothRemote/BluetoothRemote.apk` | |
| 语音输入法 | `/vendor/app/RemoteIME/RemoteIME.apk` | |

`remote.tab1` 实测片段（amlogic-remote-1, custom_code=0xfd01, release_delay=150）：

```
0xdc 116   ;POWER  WAKE
0x98 102   ;HOME
0xce 97    ;DPAD_CENTER
0xca 103   ;DPAD_UP
0xd2 108   ;DPAD_DOWN
0x99 105   ;DPAD_LEFT
0xc1 106   ;DPAD_RIGHT
0xc5 158   ;BACK
0x85 115   ;VOLUME_UP
0x86 114   ;VOLUME_DOWN
0x82 141   ;SETTINGS
0x95 125   ;MENU
0x9c 113   ;MUTE
0x87..0xc4 ;数字 0-9
...（含 CHANNEL/PAGE/MEDIA/PROG 等）
```

`remote.txt`（蓝牙/USB 遥控识别头）：

```
VENDOR_ID:0x1d5a
PRODUCT_ID:0xc081
AUDIOKEY_REPORTID:0x03
AUDIOKEY_VALUE:0x0221
DYNAMIC_BLE:1
START_RADIO:SNTK
STOP_RADIO:SNTK
DEBUG_LOG:1
FORMAT_AU:1
CMD_REPORTID:0x01
```

> **红外按键（方向/确认/返回/主页/音量/电源/数字/设置/菜单）移植后应当正常工作**——只要回注 remote.* 与 keylayout。**蓝牙语音键是最大不确定项**：ATV 上语音键通常被 Google 语音搜索接管，而本机语音走 RemoteIME + 讯飞/运营商链路，移植后大概率要单独适配或放弃。

## 3.6 网口与三码

- 以太网 MAC 驱动在内核 + dtb（Amlogic stmmac），**不在 vendor 模块中** → 换系统层一般不影响
- MAC 地址来自三码分区（`skmac`/`skparam`）→ **刷机不勾 Erase Flash，三码不丢**
- 底包若带写三码逻辑，要改成“仅在三码为空时写入”

---

# 第四部分 系统组成盘点

## 4.1 应用清单与体积

**system/app**（原厂，含待删项）：

| 应用 | 体积 | 性质 | v18 处置 |
|------|------|------|----------|
| Andlink | 18 MB | 移动 AndLink 互联 | 删 |
| xiri5.6.1.1146757 | 31 MB | 讯飞语音（含 43 个 so） | 删 |
| dfujd.apk | 12 MB | 乐播投屏（广告） | 删 |
| SkyworthAutoTest | 7 MB | 创维产测 | 删 |
| SystemXiri_release-2.0.4 | 小 | 讯飞组件 | 删 |
| SkyAutoLog / SqmLoader | 小 | 日志/质量上报 | 删 |
| MtkAutoPairDemo | 小 | 联发科配对残留 | 删 |
| SoftDetector（dbzm2222） | 6 MB | 当贝桌面 | 换去广告版 |
| Bluetooth / CertInstaller / CompanionDeviceManager / CtsShimPrebuilt / ExtShared / PacProcessor / SecureElement / UsbPlugInDialog | — | 系统组件 | 保留 |

**system/priv-app**：SystemUI(9MB)、SkySettings_new(9MB)、CtsShimPrivPrebuilt、PackageInstaller、DownloadProvider、ExternalStorageProvider、MediaProvider、SettingsProvider、Shell、StatementService、ManagedProvisioning、FusedLocation、ExtServices、DefaultContainerService、CalendarProvider、ProxyHandler —— 全是系统组件，保留。

**vendor/app**：AppInstaller、BluetoothRemote、RemoteIME、VideoPlayer —— 与遥控/安装相关，保留。

## 4.2 权限声明（/system/etc/permissions，共 11 个）

```
android.hardware.bluetooth.xml        → android.hardware.bluetooth
android.hardware.bluetooth_le.xml     → android.hardware.bluetooth_le
android.hardware.hdmi.cec.xml         → android.hardware.hdmi.cec
android.hardware.usb.host.xml         → android.hardware.usb.host
android.software.webview.xml          → android.software.webview
com.android.location.provider.xml
com.android.media.remotedisplay.xml
com.android.mediadrm.signer.xml
platform.xml                          → 权限→uid 映射（BLUETOOTH/INTERNET/...）
privapp-permissions-platform.xml
system_app_runtime_permission_white_list.txt
```

> **没有** `android.software.leanback`、`android.hardware.type.television`、`android.software.live_tv`——这就是它不是 ATV 的直接证据。ATV 化至少要补一份 `tv_core_hardware.xml`。

## 4.3 init 服务清单（vendor/etc/init/hw/init.amlogic.rc 等）

| 触发点 | 内容 |
|--------|------|
| `on early-init` / `on init` / `on boot` | 基础挂载与属性 |
| `on aml-firstboot-init` | 首次开机初始化 |
| `on fs` | `mount_all /vendor/etc/fstab.amlogic` |
| `on post-fs-data` | data 挂载后 |
| `service fuse_sdcard1/udisk0/udisk1/sr0/loop` | sdcard 守护，外挂存储 |
| `service ssh_stop` / `ssh_start` | `/system/xbin/ssh_control 0/1`（v18 保留） |
| `service watchdogd` | 看门狗 |
| `service remotecfg` | `/vendor/bin/remotecfg /vendor/etc/remote.conf` |
| `service hdcp_tx22` / `hdcp_rx22` | HDCP |
| `service factoryreset` | 恢复出厂脚本 |
| `service preinstall` | `/vendor/bin/preinstall.sh`（强制 adb_enabled=1） |
| `service stbdetector` | **v18 已注释**（引用的 startstbagent.sh 不存在） |
| `on property:sys.boot_completed=1` | 开机完成钩子 |
| `on property:persist.vendor.bt_module=sprdbt_tty` | 蓝牙栈启动 |
| `on property:vendor.sys.mtkbtdriver=true/false` | MTK 蓝牙分支 |
| `on property:vendor.powerctl=shutdown` | 关机 |
| `on property:vendor.ledlightred=on/off` | LED 控制 |

---

# 第五部分 打包方式与可改性边界

## 5.1 封装格式规范

```
偏移 0    头部 64B：
          crc u32 | version u32(=2) | magic u32(0x27B51956)
          | imageSz u64 | itemAlginSize u32(=4) | itemNum u32 | reserve[36]

偏移 64   条目表 itemNum × 576B：
          id u32 | fileType u32 | curoffsetInItem u64 | offsetInImage u64
          | itemSz u64 | mainType[256] | subType[256] | verify u32
          | isBackUpItem u16 | backUpItemId u16 | reserve[24]

随后      各条目数据，4 字节对齐；PARTITION 条目后紧跟 48B VERIFY 条目
```

- **fileType**：`0x00` normal，`0xFE` sparse
- **VERIFY**：内容固定 48 字节文本 `sha1sum <40hex>`，对 PARTITION 数据计算
- **备份条目**：`bootloader.PARTITION`（id=6）与 `aml_sdc_burn.UBOOT`（id=2）共享数据（isBackUpItem=1, backUpItemId=2），重打包必须复用偏移
- **sparse 魔数** `0xED26FF3A`（LE 字节 `3a ff 26 ed`），block 4096，chunk header 12B，chunk 类型 RAW=0xCAC1 / FILL=0xCAC2 / DONT_CARE=0xCAC3

## 5.2 CRC 算法（实测反推 + 与 LineageOS 源码交叉验证）

```python
crc = zlib.crc32(image[4:]) ^ 0xFFFFFFFF   # poly 0xEDB88320, init 0xFFFFFFFF, xorout 0
# 即：从偏移 4 到文件尾的标准 CRC32，再取反，写回头部偏移 0
```

验证：原厂镜像 `crc32([4:]) ^ 0xFFFFFFFF` = `0xB8740258` = 头部存储值 ✓

## 5.3 可改性边界

| 级别 | 内容 | 依据 |
|------|------|------|
| **可自由改** | system/vendor 内 prop、APK、权限 XML、init rc、fstab、keylayout、预装应用 | vbmeta 全零、无 AVB；SELinux 标签/权限用 debugfs 显式还原 |
| **要成对改** | `boot.PARTITION` ↔ `meson1.dtb` | dtb 嵌在 boot second 段（91,317B），单换必挂外设 |
| **不要改** | `DDR.USB`、`UBOOT.USB`、`aml_sdc_burn.UBOOT` | 绑定本机 1GB DDR 时序与刷机协议，换错直接变砖 |
| **不要动** | `skmac`、`skparam` | 三码/MAC |
| **空间硬顶** | system ≤1280 MiB、vendor ≤320 MiB | 超了要改分区表，波及 data/cache，风险升级 |

## 5.4 已验证的改包动作（v18 实证）

- 改 `vendor/build.prop`、`build.prop`、`etc/prop.default`、`fstab.amlogic`、`init.amlogic.rc`
- 替换 `/app/SoftDetector/dbzm2222.apk`（当贝去广告版）
- 删 8 个预装目录（释放 68.5 MB）
- 启用 zram
- 重打包：CRC + 12 分区 SHA1 全过；回读 ext4 与源逐字节一致；boot/recovery/logo 与原厂逐字节一致

**结论：系统层修改在本机可重复、可验证，打包不是风险点。**

---

# 第六部分 ATV 兼容判定（可执行）

## 6.1 判定规则（14 项）

`tools/probe_firmware.py <候选img> --compare work/baseline.json` 输出：

| # | 检查项 | 性质 | 不满足的处置 |
|---|--------|------|--------------|
| 1 | 内核大版本一致（4.9.113） | **硬性** | 换包 |
| 2 | ABI 纯 32 位 | **硬性** | 换包 |
| 3 | SDK = 28 | **硬性** | 换包 |
| 4 | Treble = true | **硬性** | 换包 |
| 5 | system 分区 ≤ 1280 MiB | **硬性** | 精简底包或换包 |
| 6 | vendor 分区 ≤ 320 MiB | **硬性** | 精简底包或换包 |
| 7 | 带 `uwe5621_bsp_sdio.ko` | 硬性* | 回注 |
| 8 | 带 `sprdwl_ng.ko` | 硬性* | 回注 |
| 9 | 带 `sprdbt_tty.ko` | 可回注 | 回注 |
| 10 | 带 UWE WiFi ini 配置 | 可回注 | 回注 |
| 11 | 带 UWE 蓝牙 ini 配置 | 可回注 | 回注 |
| 12 | 带 `mali.ko` | **硬性** | 换包（GPU 不同源显示无望） |
| 13 | 带红外码表 ≥4 个 | 可回注 | 回注 |
| 14 | 有 leanback/TV 声明或 TV 桌面 | 判定真 ATV | 不达标说明只是换皮盒子包 |

**准入门槛：1–6、12 必须全过；7–11、13 缺失走回注；14 决定这个包值不值得做。**

## 6.2 自测（原厂包）

```
内核大版本必须一致                   PASS
ABI 必须都是 32 位                  PASS
SDK 必须都是 28                    PASS
Treble 状态一致                    PASS
system 不超过本机 1280MiB          PASS
vendor 不超过本机 320MiB           PASS
带 UWE5621 WiFi 驱动              PASS
带 sprdwl_ng                     PASS
带 sprdbt_tty 蓝牙                PASS
带 UWE WiFi ini 配置              PASS
带 UWE 蓝牙 ini 配置               PASS
带 Mali GPU 驱动                   PASS
带红外码表                         PASS
真是 ATV（有 leanback/TV 声明）      FAIL
通过 13/14
```

唯一 FAIL 正是“不是 ATV”——判据有效。

---

# 第七部分 候选底包

| 候选 | 来源 | 预期判定 |
|------|------|----------|
| **A：E900V21E 专用 ATV SlimBOXTV 包** | CSDN `fatiaozhang9527`（标题含 E900V21E/V21C/V21D/V22E，S905L3B，ATV） | 机型对口，硬指标预期全过；说明写“默认当贝桌面和当贝市场”，第 14 项可能不达标，需另换 ATV 桌面；**要求线刷去双钩** |
| **B：slimBOXtv 9.16 V2 S905L3/L3B Mod** | ZNDS `tid-1260419` | “贴近原生 ATV”、明确支持 UWE5621DS/MT766x/RTL8822CS，第 7–14 项预期最好；面向 2+8G/2+16G 且重排分区表，**第 5/6 项最可能挂** |
| **C：slimbox 9.20.1 汉化通刷** | 数码之家 `thread-623754` | 只提“支持外接 2.4G 网卡”，内置 UWE 支持存疑，预期第 7/8 项挂 |

下载渠道详见 §7.1。

**筛选顺序：A → B → C；每个包先跑探针，不达标不进入改包。**

## 7.1 底包哪里来（获取渠道与操作步骤）

三个候选均为爱好者社区发布的成品线刷包，没有官方渠道。获取路径：

| 候选 | 发布站 | 帖子 / 作者 | 网盘 | 提取码 |
|------|--------|-------------|------|--------|
| A：E900V21E 专用 ATV 包 | CSDN | `fatiaozhang9527`，标题含"E900V21E/V21C/V21D/V22E S905L3B ATV" | `pan.baidu.com/s/1EyYgLNZlxv-UvHpmTRxA_g` | `5v8w` |
| B：slimBOXtv 9.16 V2 | ZNDS（智能电视网） | `tid-1260419` | `123pan.com/s/Jbe8Vv-dTMN` | `0123` |
| C：slimbox 9.20.1 通刷 | 数码之家 | `thread-623754` | `wws.lanzoux.com/b021tgeng` | `ebbi` |

操作步骤：

1. 注册对应站点账号（CSDN 部分资源需登录或积分；ZNDS/数码之家回帖可见下载链接）
2. 从帖子里的网盘链接下载，文件应为单个 `.img`（700MB–1.2GB 量级）
3. 放进项目 `atv_base/` 目录
4. 跑探针打分：`python3 tools/probe_firmware.py atv_base/<底包>.img --compare work/baseline.json`

## 7.2 甄别要点（下载前/后各一遍）

下载前看帖子描述：

- **芯片必须是 S905L3 / S905L3B**。警惕"S905L3A"——那是另一颗芯片（安卓 9、驱动不通用），L3A 的包刷了必砖
- 明确写支持 **UWE5621DS** WiFi（或写明"支持新款 WiFi"）
- 写明**安卓 9**（Android 10+ 的包与本机 vendor HAL 代差不匹配）
- 优先**专用包**（标题带 E900V21E）> L3/L3B 通刷 > 泛 S905 通刷

下载后用工具验证（不依赖帖子宣传）：

```bash
# 看条目表：应是 aml_image_v2，含 system/vendor/boot 等条目
python3 tools/aml_image.py list atv_base/<底包>.img

# 探针 14 项打分：芯片/内核/SDK/ABI/驱动/leanback 逐项过
python3 tools/probe_firmware.py atv_base/<底包>.img --compare work/baseline.json
```

- `list` 报错（magic 不是 `0x27B51956`）→ 不是 Amlogic 线刷包，可能是压缩包没解压或卡刷包，丢弃
- 探针硬指标（芯片/内核/SDK/ABI/分区容量）任何一项 FAIL → 不进入改包
- 驱动项 FAIL → 可救，按 §3 清单从本机回注，但工作量上升，优先换候选

---

# 第八部分 资源预算

## 8.1 存储

- 原厂 system 实占约 654 MiB / 1280 MiB，余量约 626 MiB
- ATV system（TV 框架 + TV Provider + leanback 库 + ATV 桌面）通常比运营商 system 大
- **再加 GMS 极易顶到 1280 MiB**
- 结论：**GMS 不预置进 system**，走 Magisk 模块装到 data；若底包 system 已超，先删其自带推广/多余语言包

## 8.2 内存（沿用 v18 已验证参数）

| 参数 | 值 | 说明 |
|------|----|------|
| `dalvik.vm.heapsize` | 192m | 单应用堆上限 |
| `dalvik.vm.heapgrowthlimit` | 128m | 普通应用堆增长上限 |
| `dalvik.vm.heapstartsize` | 8m | 进程起始堆 |
| `dalvik.vm.heaptargetutilization` | 0.5 | 堆利用率目标 |
| `dalvik.vm.heapmaxfree` | 4m | 堆空闲上限 |
| `ro.media.maxmem` | 209715200（200MB） | 播放器内存上限 |
| `libplayer.cache.maxmem` | 20971520（20MB） | 播放缓存 |
| `dalvik.vm.dex2oat-Xmx` | 256m | dex 编译峰值 |
| zram | 384MB，lzo | `zramsize=402653184,max_comp_streams=2,comp_algorithm=lzo` |

> 若底包自带 `ro.config.low_ram=true`，要评估 ATV 桌面在低内存模式下的表现，不要盲目保留。

---

# 第九部分 开发环境（macOS 实测清单）

## 9.1 主机环境

- macOS（Apple Silicon, arm64），无 Docker、无 Linux 虚拟机
- 全部改包动作在 macOS 原生完成；**原厂工具链里的 `aml_image_v2_packer` 是 32 位 Linux ELF，本机跑不了**——这是自研 Python 工具替代的原因
- 刷机环节需要一台 Windows 机器（或虚拟机）跑 Amlogic USB Burning Tool，见 §12

## 9.2 依赖安装（Homebrew）

| 工具 | 安装命令 | 用途 | 本机状态 |
|------|----------|------|----------|
| Python 3 | `brew install python@3.13` | 三个自研工具的运行时 | ✅ 3.13.12 |
| e2fsprogs | `brew install e2fsprogs` | `debugfs`（原地改 ext4、保留 SELinux xattr）、`e2fsck`（校验）、`dumpe2fs`（读空闲块表） | ✅ 1.47.4，路径 `/opt/homebrew/opt/e2fsprogs/sbin/` |
| simg2img | `brew install simg2img` | sparse ↔ raw ext4 互转（`simg2img` / `img2simg`） | ✅ `/opt/homebrew/bin/` |
| android-platform-tools | `brew install --cask android-platform-tools` | `adb` / `fastboot`（联机验证、备份三码、抓 logcat） | ✅ |

注意：e2fsprogs 是 keg-only，命令不在默认 PATH，调用时写全路径 `/opt/homebrew/opt/e2fsprogs/sbin/debugfs`。

## 9.3 自研工具（项目内，替代不可用环节）

| 工具 | 替代的原厂工具 | 状态 |
|------|----------------|------|
| `tools/aml_image.py` | `aml_image_v2_packer`（32 位 Linux，不可用） | 已验证：空改动重打包与原厂镜像逐字节一致 |
| `tools/build_partitions.py` | Linux 挂载 ext4 + cp | 已用于 v18，保留权限/属主/SELinux 标签 |
| `tools/probe_firmware.py` | 人工开箱检查 | 14 项兼容判定自动化 |

## 9.4 为什么不能在本机挂载 ext4

macOS 没有 ext4 写支持（fuse-ext2 对 journal/xattr 支持不可靠，挂载写入会丢 SELinux 标签导致开机 selinux denial 连环炸）。所以全程用 `debugfs -w` 离线写文件系统，这是本方案的基石之一。

---

# 第十部分 怎么"编译"：镜像重组装流水线

## 10.1 先澄清：本项目不走源码编译

| 路线 | 可行性 | 原因 |
|------|--------|------|
| AOSP 源码编译 | **不可行** | S905L3-B 无公开 BSP；GPU（Mali-450）、视频解码（amports）、WiFi（UWE5621DS）全部是闭源 blob，没有源码；Amlogic 私有 SDK 需 NDA，且需 Ubuntu 主机 + 200GB 磁盘 + 数小时编译 |
| **镜像重组装**（本项目） | **已验证可行** | 底包本身就是编译好的成品，我们只做"器官移植"：解包 → 换系统层 → 回注驱动 → 重打包 → 校验 |

下文"编译"均指镜像重组装。

## 10.2 流水线总览

```
底包 img ──unpack──▶ sparse 分区 ──simg2img──▶ raw ext4 ──debugfs──▶ 改后 ext4
                                                            │
原厂 img ──unpack──▶ 本机启动件(boot/dtb/UBOOT/三码) 原样保留 │
                                                            ▼
成品 img ◀──aml_image.py repack── 合并 + 重算 CRC + 重写 VERIFY
     │
     ▼
aml_image.py check（CRC + 每分区 SHA1 全绿才允许刷机）
```

## 10.3 逐步命令（每步带验证）

```bash
# ① 探针打分（不达 14 项硬指标直接换底包，不进入后续）
python3 tools/probe_firmware.py atv_base/<底包>.img --compare work/baseline.json

# ② 解包底包系统层
python3 tools/aml_image.py extract atv_base/<底包>.img system.PARTITION work/atv_system.simg
python3 tools/aml_image.py extract atv_base/<底包>.img vendor.PARTITION work/atv_vendor.simg
simg2img work/atv_system.simg work/atv_system.ext4
simg2img work/atv_vendor.simg work/atv_vendor.ext4
# 验证：e2fsck -n 无错误
/opt/homebrew/opt/e2fsprogs/sbin/e2fsck -fn work/atv_system.ext4

# ③ 与本机分区做文件级 diff，输出驱动/遥控差异清单（对照 §3 清单）
#    缺失文件从本机 work/vendor.ext4 用 debugfs 抽取补回

# ④ 用 debugfs 在底包 ext4 上回注驱动/遥控/fstab/build.prop（§11.1 三步修补）
#    build_partitions.py 的模式可复用：replace 时显式恢复 mode/uid/gid/xattr

# ⑤ 套用 §8.2 内存参数（build.prop 修改）

# ⑥ ext4 → sparse
img2simg work/atv_system.ext4 work/system_new.PARTITION
img2simg work/atv_vendor.ext4 work/vendor_new.PARTITION

# ⑦ 重打包：以原厂 img 为底（启动件全保留），只覆盖 system/vendor
python3 tools/aml_image.py repack <原厂img> repack/E900V21E_ATV_v1.img \
  --set system=work/system_new.PARTITION vendor=work/vendor_new.PARTITION

# ⑧ 校验（CRC + 12 个分区 SHA1 必须全绿，缺一不许刷）
python3 tools/aml_image.py check repack/E900V21E_ATV_v1.img
```

## 10.4 质量门（哪步不过就停在哪步）

| 关卡 | 标准 | 不过的处理 |
|------|------|-----------|
| ① 探针 | 硬指标全 PASS | 换候选底包 |
| ② e2fsck | 无错误 | 底包损坏，重下或换源 |
| ③ diff 清单 | 驱动缺口可枚举 | 缺口过大（>10 项）转方案 C |
| ⑧ check | CRC/SHA1 全绿 | 重打包参数错误，排查 VERIFY |

---

# 第十一部分 实施方案

## 11.1 推荐路径：方案 B（本机启动件 + 底包系统层）

保留：DDR.USB、UBOOT.USB、aml_sdc_burn.UBOOT、aml_sdc_burn.ini、meson1.dtb、platform.conf、boot、recovery、skmac、skparam、vbmeta
替换：system、vendor、product、odm（后两者按 diff 结果决定）

三步修补：

1. **驱动回注**：按 §3.1–3.5 清单逐项 diff，缺失的从本机 vendor 补回；同文件不同版本时优先保留本机件
2. **init/fstab 对齐**：模块加载顺序、`mount_all`/`swapon_all` 引用的 fstab 用本机版本（含已启用 zram）；确认分区名与本机一致
3. **遥控回注**：`remote.cfg`、`remote.tab*`、`remotecfg*`、`BluetoothRemote`、`RemoteIME`、必要 keylayout

## 11.2 回退路径：方案 C（ATV system + 本机 vendor）

只从底包 vendor 取 ATV 必需件（tv provider、leanback 权限声明、ATV settings）。WiFi/蓝牙/GPU/遥控几乎零风险，代价是可能 HAL 接口不匹配（设置闪退、无声、无图）。**方案 B 出现无法定位的功能性故障时，用 C 二分定位。**

## 11.3 执行步骤（每步带验证）

```
1. probe_firmware.py <底包> --compare work/baseline.json
   → 硬指标不过：换候选，不进入下一步

2. aml_image.py extract 底包 system/vendor/product/odm → simg2img → ext4
   → 与本机 ext4 做文件级 diff，输出差异清单

3. 组装：本机启动件 + 底包系统层；执行 §11.1 三步修补
   → 用 debugfs 改 ext4，保留权限与 SELinux 标签

4. 套用 §8.2 内存参数

5. aml_image.py repack + check（CRC、12 分区 SHA1）
   → 回读 ext4 与源比对，必须逐字节一致

6. 线刷（不勾 Erase Flash / Erase BootLoader；底包若要求去双钩则照做）

7. 按 §13 清单验收；失败抓 logcat 二分定位
```

---

# 第十二部分 如何刷机（线刷流程 + 备份 + 救砖）

## 12.1 刷机前必备

| 项 | 说明 |
|----|------|
| Windows 电脑 | 跑 Amlogic USB Burning Tool 2.x（macOS 无官方刷机工具；虚拟机需能直通 USB） |
| USB 双公头线 | 连电脑与盒子（E900V21E 用靠近网口的 USB 口，不行就换另一个试） |
| 成品 img | 必须通过 §10.4 关卡⑧（CRC + 全分区 SHA1 绿） |
| 原厂 img 留档 | `安卓9.img` 不要动，它是最后的救命包 |
| **三码备份** | 见 §12.2，刷机前必做 |

## 12.2 三码与关键分区备份（刷机前必做）

盒子当前系统已开 ADB root（userdebug），在刷机前执行：

```bash
adb connect <盒子IP>:5555
# 三码在 skmac / skparam 分区，按 /proc/partitions 实际设备名 dd 出来
adb shell cat /proc/partitions          # 确认 skmac/skparam 对应的 block 设备
adb shell dd if=/dev/block/skmac of=/sdcard/skmac.bin
adb shell dd if=/dev/block/skparam of=/sdcard/skparam.bin
adb pull /sdcard/skmac.bin backups/
adb pull /sdcard/skparam.bin backups/
# 记录铭牌 MAC/SN 拍照留档，与 skmac.bin 内容互证
```

刷完后核对 MAC 与铭牌一致（§13 验收含此项）。若不一致，用 `dd` 写回备份再重启。

## 12.3 USB Burning Tool 线刷步骤

1. Windows 上安装 **Amlogic USB Burning Tool 2.x**（装完会提示装 WorldCup 驱动，必须装）
2. 打开工具 → `File → Import image` 选成品 img → 等待校验条走完
3. 右侧选项：**取消勾选 `Erase Flash` 和 `Erase Bootloader`**（保留三码与 bootloader；个别底包说明要求"去双钩"全擦的，先确认三码已备份再照做）
4. 盒子断电。用取卡针**按住 AV 孔内的复位键**不松 → 插 USB 双公头线 → 工具识别出设备（显示 connect success）后松手
   - 若复位键无效：拆机短接 NAND 闪存第 5、6 引脚（或板载短接点）再上电，强制进烧录模式
5. 点 `Start`，进度条走完（约 2–4 分钟），显示 100% 绿色成功
6. **先点 `Stop` 再拔线**，断电重启

## 12.4 首次开机

- 首次开机优化应用需 1–3 分钟，卡 logo 超过 5 分钟才算异常
- 进桌面后立即按 §13 清单逐项验收
- 抓日志：`adb logcat -b all -d > boot_fail.log`（进不了桌面则用 TTL 串口）

## 12.5 救砖预案

| 症状 | 判定 | 处理 |
|------|------|------|
| 卡 logo / 无限重启 | 系统层故障，bootloader 正常 | 重新线刷：先刷回原厂 `安卓9.img` 确认硬件无恙，再排查成品包 |
| 通电完全黑屏、工具不识别 | 深度砖（bootloader 损坏） | 拆机短接 NAND 5/6 脚强刷原厂包；UBOOT 是我们原样保留的本机件，走到这步概率极低 |
| MAC 丢失/全零 | 三码被擦 | `dd` 写回 §12.2 的备份 |
| 刷机工具报错停在固定百分比 | 分区布局不匹配（底包重排过分区表） | 换候选底包；这正是探针第 5/6 项要拦的情况 |

兜底原则：**只要 bootloader 不死，原厂包永远刷得回来**，所以方案 B 里启动件一个都不动。

---

# 第十三部分 验收清单

| 项目 | 命令/操作 | 通过标准 |
|------|-----------|----------|
| 开机 | 首次上电 | ≤3 分钟进桌面，不卡 logo |
| ATV 属性 | `pm list features \| grep -E "leanback\|television"` | 有输出 |
| WiFi 驱动 | `lsmod \| grep -E "uwe5621\|sprdwl"` | 有输出 |
| WiFi 功能 | 设置内扫描并连接 | 拿到 IP |
| 蓝牙驱动 | `lsmod \| grep sprdbt` | 有输出 |
| 蓝牙配对 | 设置内配对蓝牙遥控/耳机 | 能配对 |
| 网口 | 插网线 | DHCP 成功，MAC 与铭牌一致 |
| 红外遥控 | 方向/确认/返回/主页/音量/电源/数字/设置/菜单 | 全部有效 |
| 蓝牙语音键 | 长按说话 | 记录结果（允许单独适配） |
| 硬解 | 播 1080p H.265 | 流畅有声 |
| 内存参数 | `getprop dalvik.vm.heapsize` | 192m |
| zram | `cat /proc/swaps` | 有 `/dev/zram0` |
| 设置 | 进系统设置各页 | 不闪退 |
| ADB | `adb connect <ip>:5555` | 免密 root |

---

# 第十四部分 风险矩阵与决策树

## 14.1 风险矩阵

| 风险 | 概率 | 影响 | 对策 |
|------|------|------|------|
| 底包分区表与本机不符 | 高 | 卡 logo / data 挂不上 | 一律用本机分区布局（方案 B 已排除） |
| DDR/dtb 被替换导致不开机 | 中 | 变砖 | 启动件全部保留本机 |
| UWE 驱动缺失或版本不匹配 | 中 | 无 WiFi/蓝牙 | 回注 + `lsmod` 验证 |
| ATV system 超 1280 MiB | 中 | 无法打包 | 精简底包自带应用；GMS 放 data |
| HAL 接口不匹配 | 中 | 设置闪退/无声/无图 | 切方案 C 二分定位 |
| 蓝牙语音键失效 | 高 | 语音不可用 | 单独适配或明确放弃 |
| 1G 内存下 ATV+GMS 更卡 | 高 | 体验倒退 | GMS 可选装；沿用内存参数与 zram |
| 三码被改写 | 低 | MAC/SN 错乱 | 不勾 Erase；底包写三码逻辑改“仅空时写” |

## 14.2 决策树

```
底包到位
  → 探针硬指标全过？
    ├─ 否（内核/SDK/ABI/平台不符）→ 放弃该包，换下一候选
    ├─ 否（仅分区超限）→ 精简底包 system；仍超则放弃改分区表，换候选
    └─ 是 → 方案 B 组装 → 校验通过 → 刷机
             ├─ 功能正常 → 验收，补内存调优
             └─ 功能性故障 → 方案 C 二分定位 → 修复或回滚

回滚始终可用：原厂 安卓9.img / 本项目 slim_v18.img
```

---

# 第十五部分 需要的输入（到齐即开工）

1. **ATV 底包 img**，放 `atv_base/`（优先 A：E900V21E 专用 ATV SlimBOXTV 包；其次 B）
2. **铭牌三码**（MAC、SN），用于核对有没有被改写
3. **遥控类型**：红外 / 蓝牙语音，最好带型号
4. **NAND 实测容量**（`adb shell cat /proc/partitions` 或设置里的存储总量），用于最终确认 system 预算

---

# 附录 A 工具用法

## A.1 `tools/aml_image.py`（aml_image_v2 解包/重打包/校验）

```bash
# 看条目表
python3 tools/aml_image.py list <img>

# 校验 CRC + 每分区 SHA1
python3 tools/aml_image.py check <img>

# 提取分区
python3 tools/aml_image.py extract <img> system.PARTITION out.bin

# 重打包（只换指定分区，其余原样保留）
python3 tools/aml_image.py repack <原厂img> out.img \
  --set system=system.PARTITION vendor=vendor.PARTITION
```

已验证：空改动重打包与原厂镜像逐字节一致。

## A.2 `tools/probe_firmware.py`（探针）

```bash
# 提取本机基线
python3 tools/probe_firmware.py <原厂img> --save work/baseline.json

# 给候选底包打分
python3 tools/probe_firmware.py <候选img> --compare work/baseline.json
```

输出：内核版本/cmdline/dtb 大小、SDK/ABI/fingerprint/first_api_level/Treble、分区容量、UWE/Mali/红外驱动有无、leanback 与 GMS/TV 桌面有无，以及 14 项 PASS/FAIL。

## A.3 `tools/build_partitions.py`（ext4 原地修改）

用 debugfs 改 ext4，保留权限与 SELinux 标签；含递归删除预装目录。

## A.4 `tools/extract_reinject.sh`（回注物料提取）

```bash
bash tools/extract_reinject.sh
```

从本机原厂 `work/vendor.ext4` / `work/system.ext4` 把 §3 清单中的关键物料分类提取到 `work/reinject/`：

| 类别目录 | 内容 |
|----------|------|
| `wifi_uwe5621/` | uwe5621_bsp_sdio.ko、sprdwl_ng.ko、10 个天线 ini、wpa_supplicant 配置、wifi 相关 rc |
| `bt_uwe5621/` | sprdbt_tty.ko、libbt-vendor_uwe.so、pskey/rf ini、uwe562x 固件 ini、bt_vendor.conf |
| `ir_remote/` | remote.cfg/tab1-4/txt、remotecfg、ir/remote 相关 rc、vendor keylayout 全套 |
| `ir_remote_system/` | system 侧 keylayout 全套 |
| `fstab_init/` | fstab.amlogic、vendor init rc 全套（init_rc_all）、system/vendor build.prop |
| `gpu_cec/` | mali.ko、CEC/hdmicecd rc（兜底，优先用底包自带） |

已执行，共 **135 个文件 / 14MB**，每个文件的大小与 MD5 见 `work/reinject/MANIFEST.md`。
底包到位后按 `MANIFEST.md` 逐项 diff：底包缺的直接从这里补，同文件不同版本的优先保留本机件。

# 附录 B v18 改动回放（本次 ATV 移植可复用）

- heap 384m→192m / growth 256m→128m / start 50m→8m / target 0.75→0.5 / maxfree 8m→4m
- `ro.media.maxmem` 600MB→200MB；`libplayer.cache.maxmem` 80MB→20MB；`dex2oat-Xmx` 512m→256m
- zram 384MB lzo
- 删 8 个预装（Andlink/xiri/dfujd/SkyworthAutoTest/SystemXiri/SkyAutoLog/SqmLoader/MtkAutoPairDemo）
- 当贝桌面去广告 + WiFi 开关修复；stbdetector 关闭；logd 2m→512k
- 成品：`repack/E900V21E_Android9_slim_v18.img`（949 MiB，MD5 `54ea06f9e1691f9b34885b213ae022af`），可作非 ATV 回退

# 附录 C 术语

- **ATV**：Android TV，Google 电视形态（leanback 桌面 + TV 框架 + 可选 GMS）
- **SlimBOXtv**：基于 Amlogic 固件修改的 ATV 风格固件家族
- **BSP**：芯片厂提供的板级支持包（内核 + 驱动 + HAL），决定能跑哪个 Android 版本
- **sparse**：Android 稀疏镜像格式，只存非空块
- **aml_image_v2**：Amlogic USB 线刷封装格式
- **VERIFY 条目**：每个分区后跟的 48B sha1 校验
- **三码**：MAC 地址、序列号等设备标识，存 skmac/skparam
