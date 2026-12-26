#!/usr/bin/env python3
"""Amlogic aml_image_v2 packer/unpacker (pure python, no 32-bit binary needed).

Format cross-checked against LineageOS/android_hardware_amlogic_tools_imagepacker:
  header 64B: crc u32 | version u32 | magic u32 | imageSz u64 |
              itemAlginSize u32 | itemNum u32 | reserve[36]
  item   576B: id u32 | fileType u32 | curoffsetInItem u64 |
              offsetInImage u64 | itemSz u64 | mainType[256] |
              subType[256] | verify u32 | isBackUpItem u16 |
              backUpItemId u16 | reserve[24]
  crc = CRC32(poly 0xEDB88320) with init 0xFFFFFFFF and xorout 0 over image[4:]
      == zlib.crc32(image[4:]) ^ 0xFFFFFFFF
"""
import argparse
import hashlib
import struct
import sys
import zlib

MAGIC = 0x27B51956
HDR = struct.Struct("<IIIQII36s")
ITEM = struct.Struct("<IIQQQ256s256sIHH24s")
ITEM_SZ = 576
CHUNK = 1 << 22


class Item:
    __slots__ = ("id", "file_type", "off", "size", "main", "sub",
                 "verify", "backup", "backup_id")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

    @property
    def name(self):
        return f"{self.sub}.{self.main}"


def read_info(fp):
    crc, version, magic, image_sz, align, count, _ = HDR.unpack(fp.read(HDR.size))
    if magic != MAGIC:
        raise SystemExit(f"bad magic {magic:#x}")
    raw = fp.read(ITEM_SZ * count)
    items = []
    for i in range(count):
        (iid, ftype, _cur, off, size, main, sub, verify, backup,
         backup_id, _r) = ITEM.unpack(raw[i * ITEM_SZ:(i + 1) * ITEM_SZ])
        items.append(Item(id=iid, file_type=ftype, off=off, size=size,
                          main=main.split(b"\0")[0].decode(),
                          sub=sub.split(b"\0")[0].decode(),
                          verify=verify, backup=backup, backup_id=backup_id))
    return dict(crc=crc, version=version, image_sz=image_sz, align=align,
                count=count, items=items)


def sha1_of(fp, off, size):
    fp.seek(off)
    h = hashlib.sha1()
    left = size
    while left:
        b = fp.read(min(left, CHUNK))
        if not b:
            raise SystemExit("truncated image")
        h.update(b)
        left -= len(b)
    return h.hexdigest()


def image_crc(path):
    h = 0
    with open(path, "rb") as f:
        f.seek(4)
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h = zlib.crc32(b, h)
    return h ^ 0xFFFFFFFF


def cmd_check(path):
    with open(path, "rb") as fp:
        info = read_info(fp)
        ok = True
        got = image_crc(path)
        print(f"crc in image : {info['crc']:08x}")
        print(f"crc computed : {got:08x}  -> {'OK' if got == info['crc'] else 'MISMATCH'}")
        ok &= got == info["crc"]
        for it in info["items"]:
            if it.main != "VERIFY":
                continue
            prev = next(x for x in info["items"]
                        if x.sub == it.sub and x.main == "PARTITION")
            fp.seek(it.off)
            want = fp.read(it.size).decode(errors="replace")
            good = want == "sha1sum " + sha1_of(fp, prev.off, prev.size)
            print(f"  {it.sub:<12} sha1 {'OK' if good else 'MISMATCH'}")
            ok &= good
    return 0 if ok else 1


def cmd_list(path):
    with open(path, "rb") as fp:
        info = read_info(fp)
    print(f"version={info['version']} items={info['count']} "
          f"size={info['image_sz']:,} crc={info['crc']:08x}")
    for it in info["items"]:
        print(f"{it.id:3d} {it.name:<24} off={it.off:#012x} "
              f"size={it.size:>12,} type={it.file_type:#04x} backup={it.backup}")
    return 0


def cmd_extract(path, name, out):
    with open(path, "rb") as fp:
        info = read_info(fp)
        it = next((x for x in info["items"] if x.name == name), None)
        if not it:
            raise SystemExit(f"no item {name}")
        fp.seek(it.off)
        left = it.size
        with open(out, "wb") as f:
            while left:
                b = fp.read(min(left, CHUNK))
                f.write(b)
                left -= len(b)
    print(f"extracted {name} -> {out} ({it.size:,} bytes)")


def cmd_repack(path, out, sets, drops=()):
    overrides = dict(s.split("=", 1) for s in sets)
    with open(path, "rb") as fp:
        info = read_info(fp)
        # --drop 按 sub 名剔除条目（含其 VERIFY），用于 skmac/skparam 等
        # 每设备私有分区：不进刷机包 = 刷机绝不触碰
        items = [it for it in info["items"] if it.sub not in drops]
        align = info["align"] or 4  # real images use 8; keep original alignment
        pos = HDR.size + ITEM_SZ * len(items)
        sha_by_sub = {}
        off_by_id = {}
        table = bytearray()

        with open(out, "wb") as f:
            f.write(b"\0" * pos)
            for it in items:
                if it.main == "VERIFY":
                    if it.sub in overrides:
                        prev = next(x for x in items
                                    if x.sub == it.sub and x.main == "PARTITION")
                        blob = b"sha1sum " + sha_by_sub[prev.sub].encode()
                    else:
                        # untouched partitions keep their original verify blob:
                        # bootloader's hash refers to a source file that is not
                        # byte-identical to the deduped payload, so never guess it
                        fp.seek(it.off)
                        blob = fp.read(it.size)
                elif it.backup and it.backup_id in off_by_id:
                    src = next(x for x in items if x.id == it.backup_id)
                    it.off = off_by_id[it.backup_id]
                    it.size = src.size
                    it.file_type = src.file_type
                    sha_by_sub[it.sub] = sha_by_sub[src.sub]
                    table += _pack_item(it)
                    continue
                elif it.sub in overrides:
                    with open(overrides[it.sub], "rb") as g:
                        blob = g.read()
                else:
                    fp.seek(it.off)
                    blob = fp.read(it.size)

                # aml packer behaviour (verified on stock image):
                # VERIFY items sit right after their partition with 4-byte
                # alignment only; every other item is aligned to image align (8).
                a = 4 if it.main == "VERIFY" else align
                if pos % a:
                    pos += a - pos % a
                it.off = pos
                it.size = len(blob)
                sha_by_sub[it.sub] = hashlib.sha1(blob).hexdigest()
                off_by_id[it.id] = pos
                f.seek(pos)
                f.write(blob)
                pos += len(blob)
                table += _pack_item(it)

            image_sz = pos
            hdr = HDR.pack(0, info["version"], MAGIC, image_sz, align,
                           len(items), b"\0" * 36)
            f.seek(0)
            f.write(hdr)
            f.write(table)
            f.truncate(image_sz)

    crc = image_crc(out)
    with open(out, "r+b") as f:
        f.write(struct.pack("<I", crc))
    print(f"packed {out} size={image_sz:,} ({image_sz/1048576:.1f} MiB) crc={crc:08x}")
    return 0


def _pack_item(it):
    return ITEM.pack(it.id, it.file_type, 0, it.off, it.size,
                     it.main.encode(), it.sub.encode(), it.verify,
                     it.backup, it.backup_id, b"\0" * 24)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "check"):
        p = sub.add_parser(name)
        p.add_argument("image")
    p = sub.add_parser("extract")
    p.add_argument("image")
    p.add_argument("name")
    p.add_argument("out")
    p = sub.add_parser("repack")
    p.add_argument("image")
    p.add_argument("out")
    p.add_argument("--set", nargs="*", default=[], metavar="PART=FILE")
    p.add_argument("--drop", nargs="*", default=[], metavar="PART",
                   help="从包中剔除分区及其 VERIFY（如 skmac skparam），刷机绝不触碰")
    a = ap.parse_args()
    if a.cmd == "list":
        return cmd_list(a.image)
    if a.cmd == "check":
        return cmd_check(a.image)
    if a.cmd == "extract":
        return cmd_extract(a.image, a.name, a.out)
    return cmd_repack(a.image, a.out, a.set, a.drop)


if __name__ == "__main__":
    sys.exit(main() or 0)
