#!/usr/bin/env python3
"""Build E900V21E ATV v2 (lite): strip GMS/YouTube/voice from A's ATV system.

Keeps TVLauncher (ATV desktop), TvSettings, TvProvider, leanback framework.
Disables first-boot setup wizard (ro.setupwizard.mode=DISABLED).
Zeroes free blocks before img2simg so the sparse image actually shrinks.
"""
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_partitions import ls, is_dir, run, DEBUGFS, E2FSCK

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "work")

SRC = os.path.join(WORK, "atv_system.ext4")
DST = os.path.join(WORK, "atv_system_v2.ext4")

# GMS 全家桶 + YouTube + 语音助手 + 首次开机向导 + 日历/通讯录（TV 无用）
REMOVE = [
    "/priv-app/Tubesky",                 # YouTube TV 54MB
    "/priv-app/PrebuiltGmsCorePano",     # GMS 核心 51MB
    "/priv-app/Katniss",                 # ATV 语音助手 22MB
    "/priv-app/SetupWizard",             # Google 开机向导 8MB
    "/priv-app/GoogleServicesFramework", # 5MB
    "/priv-app/GooglePartnerSetup",      # 2MB
    "/priv-app/GoogleOneTimeInitializer",
    "/priv-app/GoogleBackupTransport",
    "/priv-app/OneTimeInitializer",
    "/priv-app/SssAuthbridgePrebuilt",   # Google 登录桥
    "/app/GoogleCalendarSyncAdapter",    # 4MB
    "/app/GoogleContactsSyncAdapter",    # 5MB
    "/priv-app/CalendarProvider",        # 修正：这两个在 priv-app，不是 app
    "/priv-app/ContactsProvider",
    "/app/Gallery2",                     # 6MB，TV 无相册需求
]
# 保留：TVLauncher、TvSettings、TvProvider、TVRecommendations、AtvRemoteService、
#       GooglePackageInstaller（装 APK 要用）、LeanKeyboard、LatinIME、webview、
#       GoogleExtServices/ExtShared（系统组件，别的功能依赖）、StatementService 等


def edit_build_prop(img):
    local = "/tmp/atv_v2_build.prop"
    subprocess.run([DEBUGFS, "-R", f"dump /build.prop {local}", img],
                   capture_output=True)
    with open(local) as f:
        text = f.read()
    text = text.replace("ro.setupwizard.mode=OPTIONAL",
                        "ro.setupwizard.mode=DISABLED")
    text += "\n# v2 lite: GMS/YouTube/Katniss removed by build_atv_v2.py\n"
    with open(local, "w") as f:
        f.write(text)
    cmds = ["rm /build.prop", f"write {local} /build.prop",
            "sif /build.prop mode 0100600",
            "sif /build.prop uid 0", "sif /build.prop gid 0",
            'ea_set /build.prop security.selinux "u:object_r:system_file:s0"']
    run(img, cmds, "build.prop")


def zero_free_blocks(img):
    """直接解析 ext4 块位图，把空闲块写零，让 img2simg 真正缩小。"""
    import struct
    with open(img, "r+b") as f:
        f.seek(1024)
        sb = f.read(1024)
        log_bs = struct.unpack("<I", sb[24:28])[0]
        bs = 1024 << log_bs
        blocks = struct.unpack("<I", sb[4:8])[0]
        bpg = struct.unpack("<I", sb[32:36])[0]
        first_data = struct.unpack("<I", sb[20:24])[0]
        desc_size = struct.unpack("<H", sb[254:256])[0] or 32
        if desc_size < 32:
            desc_size = 32
        ngroups = (blocks - first_data + bpg - 1) // bpg
        gdt_off = (first_data + 1) * bs
        f.seek(gdt_off)
        gdt = f.read(ngroups * desc_size)
        zero = bytes(min(4 * 1024 * 1024, bpg * bs))
        total = 0
        nranges = 0
        for g in range(ngroups):
            bm_block = struct.unpack("<I", gdt[g * desc_size:g * desc_size + 4])[0]
            f.seek(bm_block * bs)
            bitmap = f.read(bs)
            first = first_data + g * bpg
            last = min(first + bpg, blocks)
            run_start = None
            for blk in range(first, last):
                bit = blk - first
                used = (bitmap[bit >> 3] >> (bit & 7)) & 1
                if not used and run_start is None:
                    run_start = blk
                elif used and run_start is not None:
                    f.seek(run_start * bs)
                    n = (blk - run_start) * bs
                    while n > 0:
                        w = min(n, len(zero))
                        f.write(zero[:w])
                        n -= w
                    total += (blk - run_start) * bs
                    nranges += 1
                    run_start = None
            if run_start is not None:
                f.seek(run_start * bs)
                n = (last - run_start) * bs
                while n > 0:
                    w = min(n, len(zero))
                    f.write(zero[:w])
                    n -= w
                total += (last - run_start) * bs
                nranges += 1
    print(f"zeroed free blocks: {nranges} ranges, {total/1048576:.0f} MiB")


def main():
    if not os.path.exists(DST):
        shutil.copyfile(SRC, DST)
    cmds = []
    for path in REMOVE:
        if is_dir(DST, path):
            cmds.append(f"# {path}")
            from build_partitions import walk_delete
            walk_delete(DST, path, cmds)
            cmds.append(f"rmdir {path}")
        elif ls(DST, os.path.dirname(path)):
            cmds.append(f"rm {path}")
    run(DST, cmds, "remove-gms")
    # 两遍兜底（debugfs 偶发空目录残留）
    for attempt in (1, 2):
        left = [p for p in REMOVE if is_dir(DST, p)]
        if not left:
            break
        cleanup = []
        from build_partitions import walk_delete
        for p in left:
            walk_delete(DST, p, cleanup)
            cleanup.append(f"rmdir {p}")
        run(DST, cleanup, f"cleanup{attempt}")
    left = [p for p in REMOVE if is_dir(DST, p)]
    print("残留:", left or "无")

    edit_build_prop(DST)
    subprocess.run([E2FSCK, "-fy", DST], capture_output=True)
    st = subprocess.run([E2FSCK, "-fn", DST], capture_output=True, text=True)
    print("fsck clean:", st.returncode == 0)

    zero_free_blocks(DST)
    out = subprocess.run(["/opt/homebrew/opt/e2fsprogs/sbin/dumpe2fs", "-h", DST],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        if "Free blocks" in line or "Block count" in line:
            print(line.strip())
    simg = os.path.join(WORK, "atv_system_v2.PARTITION")
    subprocess.run(["/opt/homebrew/bin/img2simg", DST, simg], check=True)
    print(f"sparse: {os.path.getsize(simg):,} B (原 {os.path.getsize(os.path.join(WORK,'atv_system.simg')):,} B)")


if __name__ == "__main__":
    main()
