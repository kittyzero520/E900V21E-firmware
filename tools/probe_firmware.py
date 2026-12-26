#!/usr/bin/env python3
"""Firmware probe: extract hardware/packaging facts from an aml_image_v2 image.

Used to (a) record this device's baseline and (b) score a candidate ATV base
image against it, so the porting decision rests on measurements, not on the
ROM's title.

  probe_firmware.py <img> [--save baseline.json] [--compare baseline.json]
"""
import argparse
import zlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aml_image import read_info  # noqa: E402

SIMG2IMG = "simg2img"
DEBUGFS = "/opt/homebrew/opt/e2fsprogs/sbin/debugfs"

PROP_KEYS = [
    "ro.build.fingerprint", "ro.build.version.sdk", "ro.build.version.release",
    "ro.build.version.security_patch", "ro.build.characteristics",
    "ro.product.name", "ro.product.device", "ro.product.model",
    "ro.product.cpu.abilist", "ro.product.cpu.abilist64",
    "ro.product.first_api_level", "ro.treble.enabled", "ro.vndk.version",
    "ro.board.platform", "ro.hardware", "ro.vendor.build.fingerprint",
    "dalvik.vm.heapsize", "ro.media.maxmem",
]


def item_map(info):
    return {it.name: it for it in info["items"] if it.main != "VERIFY"}


def sparse_total(path):
    with open(path, "rb") as f:
        h = f.read(28)
    if h[:4] != b"\x3a\xff\x26\xed":
        return None
    blk = struct.unpack("<I", h[12:16])[0]
    tot = struct.unpack("<I", h[16:20])[0]
    return tot * blk


def boot_facts(path):
    d = open(path, "rb").read(1 << 20)
    if d[:8] != b"ANDROID!":
        return {}
    (ks, ka, rs, ra, ss, sa, tags, page, dt) = struct.unpack("<9I", d[8:44])
    cmdline = d[64:576].split(b"\0")[0].decode(errors="replace")
    facts = dict(kernel_size=ks, ramdisk_size=rs, dtb_size=ss,
                 page_size=page, cmdline=cmdline)
    blob = open(path, "rb").read()
    start = blob.find(b"\x1f\x8b\x08", page)
    if start > 0:
        try:
            k = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(blob[start:])
            m = re.search(rb"Linux version [^\x00]{0,90}", k)
            if m:
                facts["kernel_version"] = m.group().decode()
            facts["zram_builtin"] = b"zram_drv" in k or b"zram-control" in k
        except Exception:
            pass
    return facts


def df(img, cmd):
    return subprocess.run([DEBUGFS, "-R", cmd, img], capture_output=True,
                          text=True).stdout


def read_props(img, path):
    with tempfile.NamedTemporaryFile(delete=False) as t:
        tmp = t.name
    df(img, f"dump {path} {tmp}")
    try:
        text = open(tmp, errors="replace").read()
    except FileNotFoundError:
        return {}
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    out = {}
    for line in text.splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            if k in PROP_KEYS:
                out[k] = v
    return out


def ls_names(img, path):
    out = df(img, f"ls -l {path}")
    names = []
    for line in out.splitlines():
        f = line.split()
        if len(f) >= 8 and f[-1] not in (".", ".."):
            names.append(f[-1])
    return names


def ext4_facts(img, part):
    facts = {}
    props = read_props(img, "/build.prop")
    facts["props"] = props
    if part == "system":
        perms = ls_names(img, "/etc/permissions")
        facts["permission_files"] = perms
        facts["leanback_declared"] = any("tv" in p for p in perms)
        apps = ls_names(img, "/app") + ls_names(img, "/priv-app")
        facts["app_dirs"] = apps
        facts["has_tv_launcher"] = any(re.search(r"tvlauncher|leanback|tungsten", a, re.I) for a in apps)
        facts["has_gms"] = any(re.search(r"gms|gsf|vending|playstore", a, re.I) for a in apps)
        facts["keylayout_count"] = len(ls_names(img, "/usr/keylayout"))
    else:
        mods = ls_names(img, "/lib/modules")
        facts["module_count"] = len([m for m in mods if m.endswith(".ko")])
        facts["has_uwe5621"] = "uwe5621_bsp_sdio.ko" in mods
        facts["has_sprdwl"] = "sprdwl_ng.ko" in mods
        facts["has_sprdbt"] = "sprdbt_tty.ko" in mods
        facts["has_mali"] = "mali.ko" in mods
        facts["remote_files"] = [f for f in ls_names(img, "/etc") if f.startswith("remote")]
        facts["has_uwe_wifi_cfg"] = bool(ls_names(img, "/etc/wifi/uwe5621"))
        facts["has_uwe_bt_cfg"] = bool(ls_names(img, "/etc/bluetooth/uwe562x"))
        facts["vendor_apps"] = ls_names(img, "/app")
    return facts


def probe(img_path):
    result = {"image": os.path.basename(img_path), "size": os.path.getsize(img_path)}
    with open(img_path, "rb") as fp:
        info = read_info(fp)
    items = item_map(info)
    result["item_count"] = info["count"]
    result["format"] = f"aml_image_v{info['version']}"
    result["items"] = list(items)
    with tempfile.TemporaryDirectory() as td:
        for name, part in (("boot.PARTITION", "boot"), ("system.PARTITION", "system"),
                           ("vendor.PARTITION", "vendor")):
            if name not in items:
                result[part] = {"present": False}
                continue
            it = items[name]
            raw = os.path.join(td, name)
            with open(img_path, "rb") as src, open(raw, "wb") as dst:
                src.seek(it.off)
                left = it.size
                while left:
                    b = src.read(min(left, 1 << 22))
                    dst.write(b)
                    left -= len(b)
            entry = {"present": True, "stored_bytes": it.size,
                     "sparse": it.file_type == 0xFE}
            st = sparse_total(raw)
            if st:
                entry["partition_bytes"] = st
            if part == "boot":
                entry.update(boot_facts(raw))
            else:
                ext4 = os.path.join(td, part + ".ext4")
                subprocess.run([SIMG2IMG, raw, ext4], capture_output=True, check=True)
                entry.update(ext4_facts(ext4, part))
            result[part] = entry
    return result


DIFF_RULES = [
    ("内核大版本必须一致", lambda b, c: b.get("boot", {}).get("kernel_version", "")[:22]
     == c.get("boot", {}).get("kernel_version", "")[:22]),
    ("ABI 必须都是 32 位", lambda b, c: not c.get("system", {}).get("props", {}).get("ro.product.cpu.abilist64")),
    ("SDK 必须都是 28", lambda b, c: c.get("system", {}).get("props", {}).get("ro.build.version.sdk") == "28"),
    ("Treble 状态一致", lambda b, c: c.get("system", {}).get("props", {}).get("ro.treble.enabled") == "true"),
    ("system 不超过本机 1280MiB", lambda b, c: c.get("system", {}).get("partition_bytes", 0)
     <= b.get("system", {}).get("partition_bytes", 0)),
    ("vendor 不超过本机 320MiB", lambda b, c: c.get("vendor", {}).get("partition_bytes", 0)
     <= b.get("vendor", {}).get("partition_bytes", 0)),
    ("带 UWE5621 WiFi 驱动", lambda b, c: c.get("vendor", {}).get("has_uwe5621", False)),
    ("带 sprdwl_ng", lambda b, c: c.get("vendor", {}).get("has_sprdwl", False)),
    ("带 sprdbt_tty 蓝牙", lambda b, c: c.get("vendor", {}).get("has_sprdbt", False)),
    ("带 UWE WiFi ini 配置", lambda b, c: c.get("vendor", {}).get("has_uwe_wifi_cfg", False)),
    ("带 UWE 蓝牙 ini 配置", lambda b, c: c.get("vendor", {}).get("has_uwe_bt_cfg", False)),
    ("带 Mali GPU 驱动", lambda b, c: c.get("vendor", {}).get("has_mali", False)),
    ("带红外码表", lambda b, c: len(c.get("vendor", {}).get("remote_files", [])) >= 4),
    ("真是 ATV（有 leanback/TV 声明）", lambda b, c: c.get("system", {}).get("leanback_declared", False)
     or c.get("system", {}).get("has_tv_launcher", False)),
]


def compare(base, cand):
    print(f"\n{'检查项':<28}结果")
    print("-" * 46)
    score = 0
    for label, fn in DIFF_RULES:
        try:
            ok = bool(fn(base, cand))
        except Exception:
            ok = False
        score += ok
        print(f"{label:<28}{'PASS' if ok else 'FAIL'}")
    print("-" * 46)
    print(f"通过 {score}/{len(DIFF_RULES)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--save")
    ap.add_argument("--compare")
    a = ap.parse_args()
    data = probe(a.image)
    if a.save:
        with open(a.save, "w") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"saved {a.save}")
    print(json.dumps(data, ensure_ascii=False, indent=2)[:6000])
    if a.compare:
        compare(json.load(open(a.compare)), data)


if __name__ == "__main__":
    main()
