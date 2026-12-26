#!/usr/bin/env python3
"""Android sparse image -> raw ext4 converter (pure Python, 3.9+ compatible).

Usage: python3 simg2img.py input.sparse output.raw
"""
import struct
import sys

SPARSE_MAGIC = 0x26ED2681
CHUNK_TYPE_RAW = 0xCAC1
CHUNK_TYPE_FILL = 0xCAC2
CHUNK_TYPE_DONT_CARE = 0xCAC3
CHUNK_TYPE_CRC32 = 0xCAC4


def convert(src: str, dst: str) -> None:
    with open(src, "rb") as f, open(dst, "wb") as o:
        header = f.read(28)
        if len(header) < 28:
            raise SystemExit("input too small for sparse header")
        (magic, major, minor, file_hdr_sz, chunk_hdr_sz,
         blk_sz, total_blks, total_chunks, checksum) = struct.unpack(
            "<IHHHHIIII", header)
        # Amlogic variants reuse the standard sparse layout but mutate the
        # magic (observed 0xED26FF3A). Identify via the stable field tuple
        # instead of the magic value.
        if not (file_hdr_sz >= 28 and chunk_hdr_sz >= 12
                and blk_sz in (4096,) and total_chunks > 0):
            raise SystemExit(
                f"not a (sparse) image: magic=0x{magic:08X} "
                f"file_hdr_sz={file_hdr_sz} chunk_hdr_sz={chunk_hdr_sz} "
                f"blk_sz={blk_sz} total_chunks={total_chunks}")
        if file_hdr_sz > 28:
            f.read(file_hdr_sz - 28)
        written = 0
        for i in range(total_chunks):
            chdr = f.read(chunk_hdr_sz)
            (ctype, _resv, chunk_blks, total_sz) = struct.unpack("<HHII", chdr[:12])
            data_sz = total_sz - chunk_hdr_sz
            out_len = chunk_blks * blk_sz
            if ctype == CHUNK_TYPE_RAW:
                o.write(f.read(data_sz))
            elif ctype == CHUNK_TYPE_FILL:
                fill = f.read(4)
                o.write(fill * (out_len // 4))
            elif ctype == CHUNK_TYPE_DONT_CARE:
                o.write(b"\x00" * out_len)
            elif ctype == CHUNK_TYPE_CRC32:
                f.read(data_sz)
            else:
                raise SystemExit(f"unknown chunk type 0x{ctype:04X} at chunk {i}")
            written += out_len
        print(f"OK: {total_chunks} chunks, {written} bytes written to {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: simg2img.py <input.sparse> <output.raw>")
    convert(sys.argv[1], sys.argv[2])
