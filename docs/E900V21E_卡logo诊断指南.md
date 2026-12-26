# 卡 logo / 进不了系统：诊断与协助定位指南

> 适用：`E900V21E_ATV_v1.img` / `E900V21E_ATV_v2.img`（以及任何后续版本）
> 前提：这两个包的启动件（DDR/UBOOT/bootloader/boot/dtb）与原厂逐字节一致，
> 所以**能亮 logo 就说明启动链正常**，问题必然出在系统层，可修。

## 0. 先分清卡在哪个阶段（30 秒定位方向）

| 现象 | 故障层 | 严重度 |
|------|--------|--------|
| 通电完全无显示、无指示灯 | 启动链（极小概率，因为启动件没换过） | 高 → 走 §4 救砖 |
| 卡在静态 logo（创维或 ATV logo），无动画 | 内核起来了，Android 框架没起来 | 中 → §1/§2 抓日志 |
| 有开机动画但一直转/循环 | SurfaceFlinger/zygote 反复崩 | 中 → §1/§2 抓日志 |
| 进桌面但某功能坏 | 具体服务/HAL | 低 → logcat 定位 |

**耐心等满 5 分钟再判定卡死**（首开机 dex 优化可能慢）。

## 1. 首选诊断通道：网线 + ADB（v1/v2 已内置开机自启）

两个包的 vendor 都带 `service.adb.tcp.port=5555`，**adbd 在启动早期就运行，
不需要进桌面、不需要任何设置**。

操作步骤：

1. 盒子插**网线**（网口驱动在 vendor，与原厂一致，启动早期即可用）
2. 等 2–3 分钟，到路由器后台看有没有新设备拿到 IP（或电脑 `arp -a` 找新 MAC）
3. 电脑上执行：

```bash
adb connect <盒子IP>:5555
adb shell getprop sys.boot_completed     # 有输出 1 说明其实已启动完成
adb logcat -b all -d > /tmp/boot_fail.log   # 抓全量日志（kernel/main/system/crash）
```

4. 把 `boot_fail.log` 发给我即可。想自己先看的话，重点搜：

```bash
grep -iE "avc|denied|FATAL|VINTF|hwservicemanager|vold|mount|linker" /tmp/boot_fail.log | head -50
```

> 网线不通就走 §2 的 USB 线 ADB（也已默认开启）。

## 2. 备用通道：USB 线 ADB（就是刷机那根线，不用任何新设备）

**v1/v2 均已默认开启 USB ADB**（vendor 里 `persist.sys.usb.config=adb`）。
网线 ADB 连不上时这样抓日志：

1. 盒子通电（哪怕卡 logo）
2. 用**刷机那根 USB 双公头线**把盒子和电脑连起来（插刷机时那个 USB 口）
3. 电脑上执行：

```bash
adb devices                          # 能看到设备即可
adb logcat -b all -d > /tmp/boot_fail.log
```

4. 把 `boot_fail.log` 发我

macOS 上 adb 已装好；Windows 上装个"ADB 驱动 + adb 工具包"即可（和刷机工具同一台电脑就能用）。

## 2b. 终极通道：UART 串口（可选，不会弄就跳过）

需要一根 **USB 转 TTL 串口线（3.3V 电平，CH340/CP2102/FT232 均可，十几块钱）**：

1. 拆机，主板上找 4 针调试口（标 GND / RX / TX / 3V3 或类似）
2. **只接三根线：GND↔GND、TX↔RX、RX↔TX。VCC 坚决不接**
3. 电脑打开串口工具（macOS 用 `screen /dev/cu.usbserial-* 115200`，Windows 用 PuTTY），**115200 8N1**
4. 盒子通电，串口会打印从 UBOOT 到内核到 Android 的**全部启动日志**
5. 卡死时把**最后约 100 行**复制给我

串口日志不受 Android 状态影响，哪怕系统完全起不来也有输出。
**一般情况下通道 1 和 2 就够了，用不到这一步。**

## 3. 常见错误 → 病因对照表

| 日志关键词 | 病因 | 修法 |
|-----------|------|------|
| `avc: denied` 大量刷屏 | SELinux 标签/策略不匹配 | 我改对应分区的文件标签或 sepolicy |
| `hwservicemanager` / `VINTF` / `manifest` 报错 | HAL 声明不匹配 | 我改 vendor manifest（已提前验证过，概率低） |
| `vold` / `mount` / `fs_mgr` 失败 | fstab 分区挂载问题 | 我校对 vendor fstab |
| `SurfaceFlinger` 反复重启 | 显示 HAL 与系统层不匹配 | 换对应 HAL 库 |
| `zygote` 反复重启 / `dex2oat` 失败 | 系统框架问题 | 按日志定位具体 jar/库 |
| `linker ... cannot locate symbol` | 某个 so 库版本不匹配 | 从原厂/A 包补对应库 |

**你不需要看懂这些——把日志给我，我定位到具体文件，改完重新出包。**

## 4. 兜底：救砖（任何时候都可回退）

只要还能进烧录模式，就永远能救：

1. USB Burning Tool 导入**原厂 `安卓9.img`**（或 `E900V21E_Android9_slim_v18.img`）
2. 取消双钩，按住复位键插 USB 线刷回
3. 如果连烧录模式都进不去：拆机短接 NAND 第 5、6 引脚再上电，强制进烧录

**刷回原厂后盒子必然恢复正常**，然后我们把日志问题修好再刷新版。

## 5. 你需要准备/发我的东西（总结）

| 情况 | 发我什么 |
|------|----------|
| 能 adb connect | `adb logcat -b all -d` 的完整日志文件 |
| adb 连不上 | UART 串口最后 ~100 行日志 |
| 串口工具也没有 | 至少告诉我：卡的是哪个 logo、有没有动画、插网线后路由器有没有分配 IP |
| 任何情况 | 刷的是 v1 还是 v2、用的哪个 USB 口、是否勾了 Erase |
