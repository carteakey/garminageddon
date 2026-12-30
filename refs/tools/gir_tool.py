#!/usr/bin/env python3
"""gir_tool.py — parse / inspect / patch Garmin `gir` containers (nüvi dashboards, `.dshb`).

Format as mapped on the nüvi 2595 (SW 8.20) — see
findings/2026-12-29-F11-dashboard-page-path.md:

    0x00  "gir\\0"
    0x04  u32  0
    0x08  u32  0x14            header length
    0x0C  u32  0x09006C70      constant across every shipped dashboard
    0x10  u32  varies          *** unknown: checksum or id ***
    0x14  u32  file size       verified 8/8
    0x18  u32  offset of first chunk entry
    0x1C  u32  XML offset
    0x20..0x2C  u32 x4         chunk offsets (girimg, girclr, girfnt, girblob)
    0x30  u32  image count     verified 8/8
    0x34  u32  0
    0x38  u32  image-descriptor table offset
    0x3C  chunk entries, 28 B each: tag[8] + u32 hdr_len + u32 data_off + u32(x3)
    ...   XML (UTF-8 Garmin GUI XML, CRLF)
    ...   N x PNG (8-bit RGBA), 1-3 B alignment gaps, one trailing 0x00

Every edit here is **length-preserving**, so no offset, size or descriptor field has to be
recomputed and the file stays structurally identical. That is deliberate: the `0x10` word is
not yet understood, and the F11b device test decides whether the device checks it.

    gir_tool.py info      <file.dshb>
    gir_tool.py regions   <file.dshb>          # prove the layout map accounts for every byte
    gir_tool.py xml-out   <file.dshb> [out.xml]
    gir_tool.py png-out   <file.dshb> <dir>
    gir_tool.py verify    <file.dshb>...       # structural invariants, all files
    gir_tool.py patch-xml <src> <dst> old=new [old=new ...]
    gir_tool.py swap-png  <src> <dst> <index> <new.png>
    gir_tool.py probe-sum <file.dshb>...      # hunt for the algorithm behind 0x10

`swap-png` requires identical pixel dimensions and a re-encoded PNG no larger than the
original; it pads the remainder with a private ancillary chunk (`zzPd`), which every PNG
decoder skips, so the byte length and therefore every offset stays exact.
"""
import struct
import sys
import zlib
import hashlib
from pathlib import Path

PNG_SIG = b"\x89PNG\r\n\x1a\n"
CHUNK_TAGS = (b"girimg\0\0", b"girclr\0\0", b"girfnt\0\0", b"girblob\0")
CHUNK_SIZE = 28


def u32(d, off):
    return struct.unpack("<I", d[off:off + 4])[0]


def p32(d, off, val):
    d[off:off + 4] = struct.pack("<I", val)


def png_extent(d, off):
    """Return the exact byte length of the PNG starting at off, or None."""
    if d[off:off + 8] != PNG_SIG:
        return None
    p = off + 8
    while p + 8 <= len(d):
        ln, typ = struct.unpack(">I4s", d[p:p + 8])
        p += 8 + ln + 4
        if typ == b"IEND":
            return p - off
        if p > len(d):
            return None
    return None


def png_dims(d, off):
    w, h, depth, ctype = struct.unpack(">IIBB", d[off + 16:off + 26])
    return w, h, depth, ctype


class Gir:
    def __init__(self, data, name="<mem>"):
        self.d = bytearray(data)
        self.name = name
        self.parse()

    def parse(self):
        d = self.d
        if d[:4] != b"gir\0":
            raise ValueError(f"{self.name}: not a gir container (magic {d[:8]!r})")
        self.hdr_len = u32(d, 0x08)
        self.const = u32(d, 0x0C)
        self.unknown = u32(d, 0x10)
        self.file_size = u32(d, 0x14)
        self.first_chunk = u32(d, 0x18)
        self.xml_off = u32(d, 0x1C)
        self.chunk_offs = [u32(d, 0x20), u32(d, 0x24), u32(d, 0x28), u32(d, 0x2C)]
        self.img_count = u32(d, 0x30)
        self.dir_off = u32(d, 0x38)
        self.chunks = []
        for i, want in enumerate(CHUNK_TAGS):
            o = self.chunk_offs[i]
            tag = bytes(d[o:o + 8])
            self.chunks.append({
                "tag": tag, "off": o,
                "hdr": u32(d, o + 8), "data": u32(d, o + 12),
                "a": u32(d, o + 16), "b": u32(d, o + 20), "c": u32(d, o + 24),
            })
        # PNG extents: walk from the first PNG signature after the XML start
        self.pngs = []
        p = self.xml_off
        while True:
            p = d.find(PNG_SIG, p)
            if p < 0:
                break
            L = png_extent(d, p)
            if L is None:
                break
            w, h, depth, ctype = png_dims(d, p)
            self.pngs.append({"off": p, "len": L, "w": w, "h": h,
                              "depth": depth, "ctype": ctype})
            p += L
        self.xml = bytes(d[self.xml_off:self.pngs[0]["off"]]) if self.pngs else b""
        self.trailing = (len(d) - (self.pngs[-1]["off"] + self.pngs[-1]["len"])) if self.pngs else 0

    def regions(self):
        """Named byte ranges, in order — must tile the whole file with no gaps."""
        fixed_hdr = 0x3C                      # declared hdr_len (0x14) is a struct version
        out = [("header", 0, fixed_hdr)]
        out.append(("chunk-table", fixed_hdr, self.chunks[0]["off"] + 4 * CHUNK_SIZE))
        # girimg payload runs to the first data offset of any other chunk
        img_end = min(c["data"] for c in self.chunks[1:])
        out.append(("girimg-payload", self.chunks[0]["data"], img_end))
        out.append(("dir+descriptors", img_end, self.xml_off))
        out.append(("xml", self.xml_off, self.pngs[0]["off"] if self.pngs else len(self.d)))
        for i, p in enumerate(self.pngs):
            out.append((f"png[{i}]", p["off"], p["off"] + p["len"]))
            nxt = self.pngs[i + 1]["off"] if i + 1 < len(self.pngs) else len(self.d)
            if nxt > p["off"] + p["len"]:
                out.append((f"pad[{i}]", p["off"] + p["len"], nxt))
        return out

    # ---- operations -------------------------------------------------------
    def patch_xml(self, pairs):
        """Length-preserving text substitutions inside the XML region."""
        new = bytearray(self.xml)
        for old, repl in pairs:
            o, r = old.encode(), repl.encode()
            if len(o) != len(r):
                raise ValueError(f"{old!r} -> {repl!r}: not length-preserving "
                                 f"({len(o)} vs {len(r)} bytes)")
            n = new.count(o)
            if not n:
                raise ValueError(f"{old!r} not found in XML")
            new = bytearray(bytes(new).replace(o, r))
        self.d[self.xml_off:self.xml_off + len(self.xml)] = new
        self.xml = bytes(new)
        return self

    def swap_png(self, index, new_png: bytes):
        """Replace one PNG, padding to the original length with a private chunk."""
        p = self.pngs[index]
        checker = bytearray(new_png)
        if png_extent(checker, 0) is None:
            raise ValueError("replacement is not a well-formed PNG")
        w, h, depth, ctype = png_dims(checker, 0)
        if (w, h) != (p["w"], p["h"]):
            raise ValueError(f"dimensions differ: original {p['w']}x{p['h']}, "
                             f"replacement {w}x{h} — length-preserving swap needs equality")
        if len(new_png) > p["len"]:
            raise ValueError(f"replacement is {len(new_png)} B, original slot is {p['len']} B; "
                             f"re-encode smaller (same dimensions) to fit")
        out = bytearray(new_png)
        pad = p["len"] - len(new_png)
        if pad:
            if pad < 12:
                raise ValueError(f"only {pad} B of slack; need >=12 for a padding chunk")
            data = b"\0" * (pad - 12)
            chunk = (struct.pack(">I", len(data)) + b"zzPd" + data
                     + struct.pack(">I", zlib.crc32(b"zzPd" + data) & 0xFFFFFFFF))
            out = bytearray(new_png[:-12]) + bytearray(chunk) + bytearray(new_png[-12:])
            assert len(out) == p["len"], (len(out), p["len"])
        self.d[p["off"]:p["off"] + p["len"]] = out
        self.parse()
        return self

    def bytes(self):
        return bytes(self.d)

    def verify(self):
        """Structural invariants. Returns list of problems (empty = good)."""
        bad = []
        d = self.d
        if self.file_size != len(d):
            bad.append(f"size field {self.file_size} != actual {len(d)}")
        if self.hdr_len not in (0x14, 0x3C, 20, 60):
            bad.append(f"unexpected declared header length {self.hdr_len}")
        if self.first_chunk != self.chunk_offs[0]:
            bad.append("first_chunk != girimg offset")
        for i, c in enumerate(self.chunks):
            if c["tag"] != CHUNK_TAGS[i]:
                bad.append(f"chunk {i} tag {c['tag']!r} != {CHUNK_TAGS[i]!r}")
            if c["hdr"] != CHUNK_SIZE:
                bad.append(f"chunk {i} header length {c['hdr']} != {CHUNK_SIZE}")
        if self.img_count != len(self.pngs):
            bad.append(f"image count field {self.img_count} != {len(self.pngs)} PNGs")
        if not self.pngs:
            bad.append("no PNG found")
        else:
            if not (0 <= self.trailing <= 4):
                bad.append(f"trailing bytes {self.trailing} outside 0..4")
            for i, p in enumerate(self.pngs):
                if png_extent(d, p["off"]) != p["len"]:
                    bad.append(f"png[{i}] extent mismatch")
                nxt = self.pngs[i + 1]["off"] if i + 1 < len(self.pngs) else len(d)
                gap = nxt - (p["off"] + p["len"])
                if not (0 <= gap <= 4):
                    bad.append(f"png[{i}] gap to next is {gap} B (expected 0..4)")
        if not self.xml.startswith(b"<?xml"):
            bad.append("XML region does not start with <?xml")
        if b"<Dashboard" not in self.xml:
            bad.append("XML region has no <Dashboard> root")
        # every named region must tile the file exactly
        pos = 0
        for name, a, b in self.regions():
            if a != pos:
                bad.append(f"region {name} starts at {a:#x}, expected {pos:#x}")
            pos = b
        if pos != len(d):
            bad.append(f"regions end at {pos:#x}, file is {len(d):#x}")
        return bad


# ---- checksum hunting for the unknown 0x10 word -----------------------------
def _sums(b):
    return {
        "crc32": zlib.crc32(b) & 0xFFFFFFFF,
        "adler32": zlib.adler32(b) & 0xFFFFFFFF,
        "sum_bytes": sum(b) & 0xFFFFFFFF,
        "sum_u32le": sum(struct.unpack(f"<{len(b)//4}I", b[:len(b)//4*4])) & 0xFFFFFFFF,
        "md5_4": int.from_bytes(hashlib.md5(b).digest()[:4], "little"),
        "sha1_4": int.from_bytes(hashlib.sha1(b).digest()[:4], "little"),
        "crc32_bswap": int.from_bytes(struct.pack("<I", zlib.crc32(b) & 0xFFFFFFFF), "big"),
    }


def probe_sum(paths):
    rows = []
    for path in paths:
        g = Gir(Path(path).read_bytes(), path)
        d = bytes(g.d)
        want = g.unknown
        cands = {"all(zero@0x10)": d[:0x10] + b"\0" * 4 + d[0x14:],
                 "all": d,
                 "xml+pngs": d[g.xml_off:],
                 "xml": g.xml,
                 "pngs": d[g.pngs[0]["off"]:],
                 "after-chunktable": d[0xAC:],
                 "whole-minus-header": d[0x3C:]}
        for rname, blob in cands.items():
            for sname, val in _sums(blob).items():
                if val == want:
                    rows.append(f"MATCH {Path(path).name}: {rname} / {sname}")
        rows.append(f"      {Path(path).name}: 0x10=0x{want:08x} (no match yet)"
                    if not any(r.startswith("MATCH") and Path(path).name in r for r in rows) else "")
    return [r for r in rows if r]


# ---- CLI -------------------------------------------------------------------
def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd, args = argv[1], argv[2:]

    if cmd == "info":
        g = Gir(Path(args[0]).read_bytes(), args[0])
        print(f"{args[0]}  {len(g.d)} B")
        print(f"  header: len={g.hdr_len} const=0x{g.const:08x} unknown(0x10)=0x{g.unknown:08x} "
              f"size={g.file_size} xml_off=0x{g.xml_off:x} imgs={g.img_count} dir=0x{g.dir_off:x}")
        for c in g.chunks:
            print(f"  chunk {c['tag'].rstrip(bytes(1))!r:12} off=0x{c['off']:04x} hdr={c['hdr']} "
                  f"data=0x{c['data']:04x} a={c['a']:#x} b={c['b']:#x} c={c['c']:#x}")
        print(f"  xml: {len(g.xml)} B at 0x{g.xml_off:x}")
        for i, p in enumerate(g.pngs):
            print(f"  png[{i}] 0x{p['off']:04x} {p['len']:6} B {p['w']}x{p['h']} "
                  f"depth={p['depth']} ctype={p['ctype']}")
        print(f"  trailing: {g.trailing} B")
        return 0

    if cmd == "regions":
        rc = 0
        for path in args:
            g = Gir(Path(path).read_bytes(), path)
            print(f"{path}  {len(g.d)} B")
            pos = 0
            for name, a, b in g.regions():
                flag = "" if a == pos else f"   <-- GAP/OVERLAP, expected {pos:#x}"
                print(f"  0x{a:05x}..0x{b:05x} {b-a:7} {name}{flag}")
                if a != pos:
                    rc = 1
                pos = b
            if pos != len(g.d):
                print(f"  UNACCOUNTED 0x{pos:x}..0x{len(g.d):x}")
                rc = 1
        return rc

    if cmd == "verify":
        rc = 0
        for path in args:
            g = Gir(Path(path).read_bytes(), path)
            bad = g.verify()
            status = "OK  " if not bad else "FAIL"
            print(f"{status} {path}  ({len(g.pngs)} png, xml {len(g.xml)} B)")
            for b in bad:
                print(f"       - {b}")
            rc |= bool(bad)
        return rc

    if cmd == "xml-out":
        g = Gir(Path(args[0]).read_bytes(), args[0])
        out = Path(args[1]) if len(args) > 1 else Path(args[0]).with_suffix(".xml")
        out.write_bytes(g.xml)
        print(f"wrote {out} ({len(g.xml)} B from 0x{g.xml_off:x})")
        return 0

    if cmd == "png-out":
        g = Gir(Path(args[0]).read_bytes(), args[0])
        outdir = Path(args[1]); outdir.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(g.pngs):
            f = outdir / f"{i:02d}_{p['w']}x{p['h']}.png"
            f.write_bytes(bytes(g.d[p["off"]:p["off"] + p["len"]]))
        print(f"wrote {len(g.pngs)} PNGs to {outdir}")
        return 0

    if cmd == "patch-xml":
        src, dst, pairs = args[0], args[1], args[2:]
        g = Gir(Path(src).read_bytes(), src)
        before = bytes(g.d)
        g.patch_xml([tuple(p.split("=", 1)) for p in pairs])
        after = g.bytes()
        assert len(before) == len(after), "length changed — refusing"
        diff = sum(1 for a, b in zip(before, after) if a != b)
        bad = g.verify()
        if bad:
            print("structural problems:", bad); return 1
        Path(dst).write_bytes(after)
        print(f"wrote {dst}: {diff} bytes changed, length {len(after)} preserved")
        return 0

    if cmd == "swap-png":
        src, dst, idx, newpng = args[0], args[1], int(args[2]), args[3]
        g = Gir(Path(src).read_bytes(), src)
        g.swap_png(idx, Path(newpng).read_bytes())
        bad = g.verify()
        if bad:
            print("structural problems:", bad); return 1
        Path(dst).write_bytes(g.bytes())
        print(f"wrote {dst}: png[{idx}] swapped, length {len(g.d)} preserved")
        return 0

    if cmd == "probe-sum":
        for line in probe_sum(args):
            print(line)
        return 0

    print(f"unknown command {cmd!r}")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
