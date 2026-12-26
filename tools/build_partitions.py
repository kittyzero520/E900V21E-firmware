#!/usr/bin/env python3
"""Apply the E900V21E Android 9 slimming/tuning changes to raw ext4 partitions.

Works with debugfs (no root, no mount): edits happen in place, file modes,
ownership and SELinux xattrs are restored explicitly so the system still
boots with SELinux enforcing.
"""
import os
import shutil
import subprocess
import sys

DEBUGFS = "/opt/homebrew/opt/e2fsprogs/sbin/debugfs"
E2FSCK = "/opt/homebrew/opt/e2fsprogs/sbin/e2fsck"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "work")
NEW = os.path.join(WORK, "new")

BLOAT = [
    "/app/Andlink",
    "/app/MtkAutoPairDemo",
    "/app/SkyAutoLog",
    "/app/SkyworthAutoTest",
    "/app/SqmLoader",
    "/app/SystemXiri_release-2.0.4",
    "/app/xiri5.6.1.1146757",
    "/app/dfujd.apk",
]

# (image path, source file, mode, xattr)
REPLACE = {
    "system": [
        ("/build.prop", "build.prop", "0100600", "u:object_r:system_file:s0"),
        ("/etc/prop.default", "prop.default", "0100600", "u:object_r:system_file:s0"),
        ("/etc/authorized_keys", "authorized_keys", "0100755", "u:object_r:system_file:s0"),
        ("/app/SoftDetector/dbzm2222.apk", "dbzm2222.apk", "0100644", "u:object_r:system_file:s0"),
    ],
    "vendor": [
        ("/build.prop", "vendor_build.prop", "0100600", "u:object_r:vendor_file:s0"),
        ("/etc/fstab.amlogic", "fstab.amlogic", "0100644", "u:object_r:vendor_configs_file:s0"),
        ("/etc/init/hw/init.amlogic.rc", "init.amlogic.rc", "0100644", "u:object_r:vendor_file:s0"),
    ],
}


def ls(img, path):
    out = subprocess.run([DEBUGFS, "-R", f"ls -l {path}", img],
                         capture_output=True, text=True).stdout
    entries = []
    for line in out.splitlines():
        f = line.split()
        if len(f) < 8:
            continue
        name = f[-1]
        if name in (".", ".."):
            continue
        is_dir = f[1].startswith("4")
        entries.append((name, is_dir))
    return entries


def walk_delete(img, path, cmds):
    for name, is_dir in ls(img, path):
        child = f"{path}/{name}"
        if is_dir:
            walk_delete(img, child, cmds)
            cmds.append(f"rmdir {child}")
        else:
            cmds.append(f"rm {child}")


def is_dir(img, path):
    out = subprocess.run([DEBUGFS, "-R", f"stat {path}", img],
                         capture_output=True, text=True).stdout
    return "Type: directory" in out


def run(img, cmds, label):
    cmd_file = img + ".debugfs"
    with open(cmd_file, "w") as f:
        f.write("\n".join(cmds) + "\n")
    p = subprocess.run([DEBUGFS, "-w", "-f", cmd_file, img],
                       capture_output=True, text=True)
    out = p.stdout + p.stderr
    bad = [l for l in out.splitlines()
           if "File not found" in l or "No such file" in l or "not a directory" in l]
    print(f"[{label}] {len(cmds)} commands, errors={len(bad)}")
    for l in bad[:10]:
        print("   ", l.strip())
    return not bad


def main():
    for part in ("system", "vendor"):
        src = os.path.join(WORK, f"{part}.ext4")
        dst = os.path.join(WORK, f"{part}_new.ext4")
        if not os.path.exists(dst):
            print(f"copying {part}.ext4 -> {part}_new.ext4")
            shutil.copyfile(src, dst)
        cmds = []
        if part == "system":
            for path in BLOAT:
                if ls(dst, path):  # non-empty dir or file exists
                    walk_delete(dst, path, cmds)
        for target, srcname, mode, xattr in REPLACE[part]:
            local = os.path.join(NEW, srcname)
            cmds += [f"rm {target}", f"write {local} {target}",
                     f"sif {target} mode {mode}",
                     f"sif {target} uid 0", f"sif {target} gid 0",
                     f'ea_set {target} security.selinux "{xattr}"']
        ok = run(dst, cmds, part)
        if part == "system":
            # debugfs can leave an emptied top dir behind in a busy session;
            # a second pass removes those reliably
            for attempt in (1, 2):
                left = [p for p in BLOAT if is_dir(dst, p)]
                if not left:
                    break
                cleanup = []
                for p in left:
                    if ls(dst, p):
                        walk_delete(dst, p, cleanup)
                    cleanup.append(f"rmdir {p}")
                ok &= run(dst, cleanup, f"system-cleanup{attempt}")
            print(f"[system] bloat left: {[p for p in BLOAT if ls(dst, p) or is_dir(dst, p)]}")
        subprocess.run([E2FSCK, "-fy", dst], capture_output=True)
        st = subprocess.run([E2FSCK, "-fn", dst], capture_output=True, text=True)
        print(f"[{part}] fsck clean: {st.returncode == 0}")
        print(f"[{part}] ok={ok} size={os.path.getsize(dst):,}")


if __name__ == "__main__":
    sys.exit(main())
