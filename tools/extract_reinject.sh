#!/bin/bash
# 从本机原厂 ext4 提取 ATV 移植所需的"回注物料"到 work/reinject/
# 用法: bash tools/extract_reinject.sh
# 产物: work/reinject/<类别>/<文件或目录> + work/reinject/MANIFEST.md
# 说明: rdump 语义为 "rdump <源> <已存在的目标目录>"，产物落在 目标目录/<basename(源)>
#       "changing ownership" 警告无害（macOS 无 root，权限在回注时由 debugfs 显式恢复）
set -u
cd "$(dirname "$0")/.."
DBG=/opt/homebrew/opt/e2fsprogs/sbin/debugfs
V=work/vendor.ext4
S=work/system.ext4
OUT=work/reinject
rm -rf "$OUT"
mkdir -p "$OUT"

# rd <img> <镜像内路径> <类别目录>
rd() {
  local img="$1" src="$2" cat="$3"
  mkdir -p "$OUT/$cat"
  "$DBG" -R "rdump $src $OUT/$cat" "$img" 2>/dev/null | grep -v "^debugfs" >/dev/null
  if [ -e "$OUT/$cat/$(basename "$src")" ]; then echo "OK   $src"; else echo "FAIL $src"; fi
}

echo "== WiFi (UWE5621DS) =="
rd $V /lib/modules/uwe5621_bsp_sdio.ko   wifi_uwe5621
rd $V /lib/modules/sprdwl_ng.ko          wifi_uwe5621
rd $V /etc/wifi/uwe5621                  wifi_uwe5621
rd $V /etc/wifi/wpa_supplicant.conf      wifi_uwe5621
rd $V /etc/wifi/wpa_supplicant_overlay.conf wifi_uwe5621
rd $V /etc/init/wifi_preload.rc          wifi_uwe5621
rd $V /etc/init/android.hardware.wifi@1.0-service.rc wifi_uwe5621

echo "== 蓝牙 (UWE5621) =="
rd $V /lib/modules/sprdbt_tty.ko         bt_uwe5621
rd $V /lib/libbt-vendor_uwe.so           bt_uwe5621
rd $V /etc/bt_configure_pskey.ini        bt_uwe5621
rd $V /etc/bt_configure_rf.ini           bt_uwe5621
rd $V /etc/bluetooth/uwe562x             bt_uwe5621
rd $V /etc/bluetooth/bt_vendor.conf      bt_uwe5621
rd $V /etc/init/android.hardware.bluetooth@1.0-service.rc bt_uwe5621

echo "== 红外遥控 =="
for f in remote.cfg remote.tab1 remote.tab2 remote.tab3 remote.tab4 remote.txt; do
  rd $V /etc/$f                          ir_remote
done
rd $V /bin/remotecfg                     ir_remote
rd $V /bin/remotecfg.sh                  ir_remote
rd $V /etc/init/init.hbg.remote.rc       ir_remote
rd $V /etc/init/android.hardware.ir@1.0-service.rc ir_remote
rd $V /usr/keylayout                     ir_remote
rd $S /usr/keylayout                     ir_remote_system

echo "== fstab / init 参考全套 =="
rd $V /etc/fstab.amlogic                 fstab_init
rd $V /etc/init                          fstab_init
rd $S /build.prop                        fstab_init_system
rd $V /build.prop                        fstab_init_vendor

echo "== GPU / CEC（兜底，优先用底包自带） =="
rd $V /lib/modules/mali.ko               gpu_cec
rd $V /etc/init/android.hardware.tv.cec@1.0-service.rc gpu_cec
rd $V /etc/init/hdmicecd.rc              gpu_cec

echo
echo "== 生成 MANIFEST.md =="
{
  echo "# 回注物料清单（提取自本机原厂 ext4）"
  echo
  echo "提取时间: $(date '+%Y-%m-%d %H:%M')"
  echo "来源: work/vendor.ext4 / work/system.ext4（原厂镜像解出）"
  echo
  echo '| 类别 | 文件 | 大小(B) | MD5 |'
  echo '|------|------|---------|-----|'
  find "$OUT" -type f ! -name MANIFEST.md | sort | while read -r f; do
    rel="${f#$OUT/}"
    cat="${rel%%/*}"
    sz=$(stat -f %z "$f")
    md=$(md5 -q "$f")
    echo "| $cat | $rel | $sz | $md |"
  done
} > "$OUT/MANIFEST.md"

echo
echo "完成。文件数: $(find "$OUT" -type f ! -name MANIFEST.md | wc -l)"
du -sh "$OUT"
