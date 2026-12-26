#!/usr/bin/env bash
# Reproducible v6n firmware build from the exact flashed baseline E900V21E_v6j_final.img.
# Usage: firmware/v6n/build_v6n.sh /path/to/E900V21E_v6j_final.img [output.img]
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SRC="${1:?usage: build_v6n.sh <E900V21E_v6j_final.img> [output.img]}"
OUT="${2:-$ROOT/repack/E900V21E_v6n_final.img}"

DEBUGFS="${DEBUGFS:-/opt/homebrew/opt/e2fsprogs/sbin/debugfs}"
E2FSCK="${E2FSCK:-/opt/homebrew/opt/e2fsprogs/sbin/e2fsck}"
SIMG2IMG="${SIMG2IMG:-/opt/homebrew/bin/simg2img}"
IMG2SIMG="${IMG2SIMG:-/opt/homebrew/bin/img2simg}"
PY="${PY:-python3}"

WORK="$HERE/build_tmp"
rm -rf "$WORK"
mkdir -p "$WORK"

# Expected v6j baseline SHA-256 is not pinned; verify partition structure via check.
"$PY" "$ROOT/tools/aml_image.py" list "$SRC" >/dev/null

# 1. Extract system & vendor from the baseline image
"$PY" "$ROOT/tools/aml_image.py" extract "$SRC" system.PARTITION "$WORK/system.simg"
"$PY" "$ROOT/tools/aml_image.py" extract "$SRC" vendor.PARTITION "$WORK/vendor.simg"
"$SIMG2IMG" "$WORK/system.simg" "$WORK/system.raw"
"$SIMG2IMG" "$WORK/vendor.simg" "$WORK/vendor.raw"

# 2. Pre-repair baseline ext4 metadata issues (duplicate dirents are byte-identical copies)
"$E2FSCK" -fy "$WORK/system.raw" >/dev/null || true
"$E2FSCK" -fy "$WORK/vendor.raw" >/dev/null || true

# Drop only the redundant '~0' copies left by duplicate dirents (canonical *.apk kept)
rm_cmds="$(
  "$DEBUGFS" -R "ls -p /app/CtsShimPrebuilt" "$WORK/system.raw" 2>/dev/null | tr '/' '\n' | grep '~0$' | sed 's|^|rm /app/CtsShimPrebuilt/|' || true
)"
rm_cmds2="$(
  "$DEBUGFS" -R "ls -p /app/SecureElement" "$WORK/system.raw" 2>/dev/null | tr '/' '\n' | grep '~0$' | sed 's|^|rm /app/SecureElement/|' || true
)"

# 3. Apply targeted system changes: +shim APK, +watchdog script, rewrite zz_keepadb.rc
{
  [ -n "$rm_cmds" ] && printf '%s\n' "$rm_cmds"
  [ -n "$rm_cmds2" ] && printf '%s\n' "$rm_cmds2"
  cat <<EOF
mkdir /app/IcntvHomeShim
write $HERE/payload/system/app/IcntvHomeShim/IcntvHomeShim.apk /app/IcntvHomeShim/IcntvHomeShim.apk
sif /app/IcntvHomeShim mode 040755
sif /app/IcntvHomeShim uid 0
sif /app/IcntvHomeShim gid 0
sif /app/IcntvHomeShim/IcntvHomeShim.apk mode 0100644
sif /app/IcntvHomeShim/IcntvHomeShim.apk uid 0
sif /app/IcntvHomeShim/IcntvHomeShim.apk gid 0
rm /etc/init/zz_keepadb.rc
write $HERE/payload/system/etc/init/zz_keepadb.rc /etc/init/zz_keepadb.rc
sif /etc/init/zz_keepadb.rc mode 0100644
sif /etc/init/zz_keepadb.rc uid 0
sif /etc/init/zz_keepadb.rc gid 0
write $HERE/payload/system/bin/zz_adb_watchdog.sh /bin/zz_adb_watchdog.sh
sif /bin/zz_adb_watchdog.sh mode 0100755
sif /bin/zz_adb_watchdog.sh uid 0
sif /bin/zz_adb_watchdog.sh gid 2000
ea_set /bin/zz_adb_watchdog.sh security.selinux "u:object_r:system_file:s0"
EOF
} > "$WORK/sys_cmds.txt"
"$DEBUGFS" -w -f "$WORK/sys_cmds.txt" "$WORK/system.raw" >/dev/null 2>&1
"$E2FSCK" -fy "$WORK/system.raw" >/dev/null || true
"$E2FSCK" -fn "$WORK/system.raw"

# 4. Apply vendor build.prop change (only the 9 launcher props differ from baseline)
"$DEBUGFS" -R "dump /build.prop $WORK/build.prop.v6j" "$WORK/vendor.raw" >/dev/null 2>&1
diff -u "$WORK/build.prop.v6j" "$HERE/payload/vendor/build.prop" > "$WORK/vendor_build_prop.diff" || true
CHANGED="$(diff "$WORK/build.prop.v6j" "$HERE/payload/vendor/build.prop" | grep -c '^> ' || true)"
if [ "$CHANGED" != "9" ]; then
  echo "ERROR: expected exactly 9 build.prop line changes, got $CHANGED" >&2
  exit 1
fi
cat > "$WORK/vnd_cmds.txt" <<EOF
rm /build.prop
write $HERE/payload/vendor/build.prop /build.prop
sif /build.prop mode 0100600
sif /build.prop uid 0
sif /build.prop gid 0
ea_set /build.prop security.selinux "u:object_r:vendor_file:s0"
EOF
"$DEBUGFS" -w -f "$WORK/vnd_cmds.txt" "$WORK/vendor.raw" >/dev/null 2>&1
"$E2FSCK" -fy "$WORK/vendor.raw" >/dev/null || true
"$E2FSCK" -fn "$WORK/vendor.raw"

# 5. Convert back to Android sparse and repack aml_image_v2 container
"$IMG2SIMG" "$WORK/system.raw" "$WORK/system.PARTITION"
"$IMG2SIMG" "$WORK/vendor.raw" "$WORK/vendor.PARTITION"
mkdir -p "$(dirname "$OUT")"
"$PY" "$ROOT/tools/aml_image.py" repack "$SRC" "$OUT" \
  --set system="$WORK/system.PARTITION" vendor="$WORK/vendor.PARTITION"
"$PY" "$ROOT/tools/aml_image.py" check "$OUT"
