"""Decode Supercell compressed CSV/TOML assets.
Usage: python -I decode_sc.py <src_root> <dst_root>
Walks src_root, decodes every .csv/.toml (and data_manifest etc.), writes to dst_root with same rel path.
"""
import os
import sys
import lzma
import struct

try:
    import zstandard
except ImportError:
    zstandard = None


def decode(data: bytes) -> tuple[bytes, str]:
    if data.startswith(b"Sig:"):
        data = data[68:]
        kind = "sig+"
    else:
        kind = ""
    if data[:2] == b"SC":
        # SC header: "SC" + version(4 BE) + hashlen(4 BE) + hash
        ver = struct.unpack(">I", data[2:6])[0]
        hlen = struct.unpack(">I", data[6:10])[0]
        data = data[10 + hlen:]
        kind += f"SCv{ver}+"
        if ver == 4:
            pass
    if data[:4] == b"\x28\xb5\x2f\xfd":
        if zstandard is None:
            raise RuntimeError("zstandard missing")
        d = zstandard.ZstdDecompressor()
        return d.decompress(data, max_output_size=200 * 1024 * 1024), kind + "zstd"
    if data[:3] == b"\x5d\x00\x00":
        # classic Supercell LZMA: 5 props + 4-byte size -> pad to 8-byte
        hdr = data[:9] + b"\x00\x00\x00\x00" + data[9:]
        try:
            return lzma.decompress(hdr, format=lzma.FORMAT_ALONE), kind + "lzma"
        except lzma.LZMAError:
            # size unknown variant
            hdr = data[:5] + b"\xff" * 8 + data[9:]
            dec = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE)
            return dec.decompress(hdr), kind + "lzma-unk"
    return data, kind + "plain"


def main():
    src, dst = sys.argv[1], sys.argv[2]
    stats = {}
    for root, _, files in os.walk(src):
        for fn in files:
            if not fn.lower().endswith((".csv", ".toml")):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, src)
            out = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(p, "rb") as f:
                raw = f.read()
            try:
                dec, kind = decode(raw)
            except Exception as e:  # noqa
                kind = f"ERR {e}"
                dec = raw
            stats[kind.split(" ")[0]] = stats.get(kind.split(" ")[0], 0) + 1
            if kind.startswith("ERR"):
                print("ERR", rel, kind)
            with open(out, "wb") as f:
                f.write(dec)
    print(stats)


if __name__ == "__main__":
    main()
