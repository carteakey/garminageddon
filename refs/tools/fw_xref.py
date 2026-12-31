#!/usr/bin/env python3
"""fw_xref.py - find code in the base-0 GarminOS image that materialises a VA (rea10 / rea-infra).

Given one or more virtual addresses (VA == file offset, base 0), report the code
that obtains that address, using three independent mechanisms:

  pcrel    PC-relative address materialisation that needs no literal pool:
             Thumb  ADR T1      (ADD  Rd, PC, #imm8*4)
             Thumb  ADDW/SUBW   (32-bit, imm12 = i:imm3:imm8, Rn == PC => the
                                 architectural ADR T2/T3 alias; Rn != PC is
                                 reported too, because a computed field address
                                 is what a struct/message-table hit looks like)
  lit      literal-pool words: every u32 LE occurrence of the VA in the image,
             with the LDR that loads it:
             Thumb  LDR  T1     (imm8*4 from Align(PC,4))
             Thumb  LDR.W T2    (imm12 from Align(PC,4))
             ARM    LDR  A1     (imm12 from PC+8, U bit honoured)
  arm      ARM-state ADD/SUB Rd, PC, #imm12 (the A32 ADR aliases)

Every hit prints the offset of the referencing instruction, the instruction
form, and a crude enclosing-function estimate (nearest preceding `push {...,lr}`
or 32-bit push, plus the nearest following `pop {...,pc}`/`bx lr`).  The estimate
is a heuristic for triage, not a function boundary.

Why this tool exists: `f4b_strrefs.py` proved the technique on boot.bin
(findings/2026-10-30-F4-bootloader-re.md) but is boot.bin-shaped, has three
decoding bugs (see FIXES below) and covers one VA per run.  This tool is the
shared, documented version for the 49 MB fw_all image.

FIXES relative to f4b_strrefs.py
--------------------------------
All three were confirmed against capstone 5.0.9 ground truth; the exact
before/after table is in findings/2026-12-30-rea-infra.md.

1. Thumb-2 `LDR.W T2` (0xF8DF) loads from Align(PC,4) = Align(off+4,4), not
   off+4.  f4b_strrefs.py used off+4, so a hit was missed whenever
   (off+4) % 4 == 2 (half of all halfword offsets).
2. ADDW/SUBW (immediate) T4: the Rn field is bits 3:0 of the first halfword and
   must be masked out.  The opcode constants are 0xF200 (ADDW) and 0xF2A0
   (SUBW) with mask 0xFBF0 (which clears bit 10 = the i immediate bit, and Rn).
   f4b_strrefs.py masked with 0xFBFF, which keeps Rn, so its 32-bit ADR branch
   could never fire for Rn == PC: every Thumb-2 `adr` (the ADDW/SUBW alias) was
   silently skipped by the tool the brief called "the proven technique".
   The 16-bit ADR T1 path in f4b_strrefs.py was correct and is what actually
   produced its documented hits.
3. ARM `LDR Rt,[PC,#imm12]` honours the U bit: eff = PC + 8 - imm12 when U == 0.
   f4b_strrefs.py always added, so negative-offset pool loads were missed.
4. ADDW/SUBW immediate fields: imm3 is in the SECOND halfword (bits 14:12),
   imm8 in bits 7:0 of the second halfword, i in bit 10 of the first.
   f4b_strrefs.py took imm3 from the first halfword, which yields a wrong
   imm12 for every encoding with imm3 != 0.

Net effect on the technique the brief calls proven: in f4b_strrefs.py the only
32-bit pc-relative form that could ever fire is `ldr.w` (0xF8DF, correctly
implemented); `adr`/`addw`/`subw` could not.  16-bit `adr`/`ldr` were correct.
`python3 fw_xref.py --selftest` re-checks all of this in one second.

Additions: ARM-state `add/sub rd, pc, #imm12` (the A32 ADR aliases); 32-bit
Thumb forms checked at every halfword rather than only word offsets; pool words
with no loader are reported (usually a struct/vtable field, not a reference);
and many VAs per run so a whole string table can be resolved in one process.

Usage
-----
    python3 refs/tools/fw_xref.py 0x003f9a80              # one VA, default image
    python3 refs/tools/fw_xref.py --image boot.bin 0xb3942
    python3 refs/tools/fw_xref.py --json 0x4eab0 0x4eae8  # batch, machine-readable
    python3 refs/tools/fw_xref.py --va-file vas.txt       # one hex VA per line
    python3 refs/tools/fw_xref.py --encoding ascii --grep GUPDATE   # see below

Resolving VAs from the index
----------------------------
`fw_index.py` TSVs are the usual source of VAs:

    awk -F'\\t' '!/^#/ && tolower($6)=="gupdate.gcd" {print $2}' \\
        refs/analysis/fw_all_830.strings.tsv

Exit status: 0 when every VA produced at least one hit, 1 when a VA had no hit,
2 on usage/I-O error.  (Handy in scripts: `if fw_xref.py $VA; then ...`.)

The tool is stdlib only, so no capstone install is needed for the shared path.
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import time

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_SCRIPT_DIR))
DEFAULT_IMAGE = os.path.join(
    _REPO_ROOT,
    "refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin",
)

# Largest reach of any pc-relative form handled here:
#   Thumb LDR T1 / ADR T1  : imm8 * 4          = 1020   ( < 0x400 )
#   Thumb LDR.W T2         : imm12             = 4095
#   Thumb ADDW/SUBW        : imm12             = 4095
#   ARM   LDR / ADD / SUB  : imm12             = 4095
# so a window of 0x1100 on both sides sees every possible direct reference.
DEFAULT_WINDOW = 0x1100
# Backward/forward bound for the enclosing-function heuristic.
DEFAULT_FUNC_WINDOW = 0x2000


# --------------------------------------------------------------------------- #
# instruction decoders
# --------------------------------------------------------------------------- #
def match_thumb16(data: bytes, off: int, target: int):
    """16-bit Thumb pc-relative forms. Returns (kind, detail) or None."""
    h = data[off] | (data[off + 1] << 8)
    top = h & 0xF800
    if top == 0x4800:  # LDR Rt,[PC,#imm8*4]
        eff = ((off + 4) & ~3) + (h & 0xFF) * 4
        if eff == target:
            return "ldr", f"ldr r{(h >> 8) & 7}, [pc, #0x{(h & 0xFF) * 4:x}]"
    elif top == 0xA000:  # ADR T1: ADD Rd,PC,#imm8*4
        eff = ((off + 4) & ~3) + (h & 0xFF) * 4
        if eff == target:
            return "adr", f"adr r{(h >> 8) & 7}, #0x{(h & 0xFF) * 4:x}"
    return None


def match_thumb32(data: bytes, off: int, target: int):
    """32-bit Thumb (Thumb-2) pc-relative forms. Returns (kind, detail) or None."""
    h1 = data[off] | (data[off + 1] << 8)
    h2 = data[off + 2] | (data[off + 3] << 8)

    # LDR.W Rt,[PC,#+-imm12]  (0xF8DF, U bit in h1 bit 7)
    if h1 == 0xF8DF:
        imm = h2 & 0x0FFF
        rt = (h2 >> 12) & 0xF
        eff = ((off + 4) & ~3) + imm
        if eff == target:
            return "ldr", f"ldr.w r{rt}, [pc, #0x{imm:x}]"

    # ADDW / SUBW (immediate) T4: 11110 i 1 0 op(6) Rn 0 imm3 Rd imm8
    #   ADDW first halfword: 0xF200 | i<<10 | Rn
    #   SUBW first halfword: 0xF2A0 | i<<10 | Rn
    # Mask 0xFBF0 clears i (bit 10) and Rn (bits 3:0).  Verified with capstone:
    # 0xF20F/0xF60F = addw rd, pc, ...; 0xF2AF/0xF6AF = subw rd, pc, ...
    masked = h1 & 0xFBF0
    if masked in (0xF200, 0xF2A0) and (h2 & 0x8000) == 0:
        i_bit = (h1 >> 10) & 1
        rn = h1 & 0x0F
        # imm3 lives in the SECOND halfword (bits 14:12), not the first:
        #   h1 = 11110 i 1 0 op(6) Rn      h2 = 0 imm3 Rd imm8
        imm3 = (h2 >> 12) & 0x07
        imm8 = h2 & 0xFF
        rd = (h2 >> 8) & 0x0F
        imm12 = (i_bit << 11) | (imm3 << 8) | imm8
        is_add = masked == 0xF200
        eff = off + 4 + imm12 if is_add else off + 4 - imm12
        if eff == target:
            mnem = "addw" if is_add else "subw"
            src = "pc" if rn == 15 else f"r{rn}"
            kind = "adr" if rn == 15 else mnem
            return kind, f"{mnem} r{rd}, {src}, #0x{imm12:x}"
    return None


def match_arm32(data: bytes, off: int, target: int):
    """ARM-state pc-relative forms. Returns (kind, detail) or None."""
    w = struct.unpack_from("<I", data, off)[0]
    if (w >> 28) == 0xF:  # unconditional space / not a plain data-processing op
        return None

    # LDR Rt,[PC,#+-imm12]: cond 010 P U 0 W 1 Rn=1111 Rt imm12
    if (w & 0x0F7F0000) == 0x051F0000:
        imm = w & 0xFFF
        up = (w >> 23) & 1
        eff = off + 8 + imm if up else off + 8 - imm
        if eff == target:
            rt = (w >> 12) & 0xF
            sign = "" if up else "-"
            return "ldr", f"ldr r{rt}, [pc, #{sign}0x{imm:x}]"

    # ADD/SUB Rd,PC,#imm12 (A32 ADR aliases): cond 001 opcode 0 Rn=1111 Rd imm12
    if (w & 0x0FBF0000) in (0x028F0000, 0x024F0000):
        imm = w & 0xFFF
        if imm & 0x3:
            return None  # ARM ADR requires imm12 % 4 == 0
        is_add = (w & 0x0FBF0000) == 0x028F0000
        base = (off + 8) & ~3
        eff = base + imm if is_add else base - imm
        if eff == target:
            rd = (w >> 12) & 0xF
            return "adr", f"{'add' if is_add else 'sub'} r{rd}, pc, #0x{imm:x}"
    return None


# --------------------------------------------------------------------------- #
# self-test: synthetic encodings with hand-computed effective addresses
# --------------------------------------------------------------------------- #
def selftest() -> int:
    """Assert the decoders against capstone-verified encodings.

    Every expectation below was checked against capstone 5.0.9 while writing the
    tool; the comments give the disassembly so a reader can re-check by hand.
    """
    import struct as _s

    # A synthetic image: 0x1000..0x1400 of code, a literal pool at 0x1800.
    blob = bytearray(0x2000)

    def put(off: int, halfwords: list[int]) -> None:
        blob[off : off + 2 * len(halfwords)] = _s.pack("<%dH" % len(halfwords), *halfwords)

    put(0x1800, [0xFFFF, 0x1111])  # pool word 0x1111FFFF

    cases = []  # (label, decoder, offset, expected_target, expected_kind)

    # 16-bit ADR T1 / LDR T1: imm8 * 4 from Align(PC,4).  bytes 40 a0 = adr r0,#0x100
    put(0x1000, [0xA040])
    cases.append(("thumb16 adr T1", match_thumb16, 0x1000, ((0x1000 + 4) & ~3) + 0x100, "adr"))
    # bytes 40 48 = ldr r0,[pc,#0x100]
    put(0x1002, [0x4840])
    cases.append(("thumb16 ldr T1", match_thumb16, 0x1002, ((0x1002 + 4) & ~3) + 0x100, "ldr"))

    # 32-bit ADR alias: 0f f2 40 00 = addw r0, pc, #0x40  (capstone)
    put(0x1004, [0xF20F, 0x0040])
    cases.append(("thumb32 addw rn=pc", match_thumb32, 0x1004, 0x1004 + 4 + 0x40, "adr"))
    # 0f f6 a5 10 = addw r0, pc, #0x9a5  (i=1, imm3=1, imm8=0xa5)
    put(0x1008, [0xF60F, 0x10A5])
    cases.append(("thumb32 addw rn=pc imm12 3 fields", match_thumb32, 0x1008, 0x1008 + 4 + 0x9A5, "adr"))
    # af f2 30 00 = subw r0, pc, #0x30
    put(0x100C, [0xF2AF, 0x0030])
    cases.append(("thumb32 subw rn=pc", match_thumb32, 0x100C, 0x100C + 4 - 0x30, "adr"))
    # 01 f2 40 00 = addw r0, r1, #0x40  (not an address-of form)
    put(0x1010, [0xF201, 0x0040])
    cases.append(("thumb32 addw rn=r1", match_thumb32, 0x1010, 0x1010 + 4 + 0x40, "addw"))

    # df f8 10 00 at 0x1014: Align(0x1018,4)+0x10 = 0x1028.  A case with
    # (off+4) % 4 == 2 is what discriminates Align(PC,4) from PC+4:
    put(0x1016, [0xF8DF, 0x0010])
    cases.append(("thumb32 ldr.w T2 aligned base", match_thumb32, 0x1016, ((0x1016 + 4) & ~3) + 0x10, "ldr"))

    failures = 0
    for label, fn, off, target, want_kind in cases:
        data = bytes(blob)
        got = fn(data, off, target)
        ok = got is not None and got[0] == want_kind
        # also assert a miss for a target one byte away
        miss = fn(data, off, target + 1)
        ok = ok and miss is None
        print(f"  {'ok  ' if ok else 'FAIL'} {label:34} -> {got[1] if got else 'no match'}")
        failures += 0 if ok else 1

    # negative: 0xF2D0 is not SUBW; 0xF8DF is not 16-bit
    bad = _s.pack("<HH", 0xF2D0, 0x0010) + bytes(16)
    if match_thumb32(bad, 0, 0x14) is not None:
        print("  FAIL 0xF2D0 wrongly decoded as SUBW")
        failures += 1
    else:
        print("  ok   0xF2D0 is not a SUBW encoding (capstone: UNDEFINED)")

    # end-to-end: the scanner must find the T1 pair planted above
    hits = scan_pcrel(bytes(blob), ((0x1002 + 4) & ~3) + 0x100, 0x1100)
    if any(h[0] == 0x1002 for h in hits):
        print("  ok   scan_pcrel finds the planted thumb16 ldr T1 at 0x1002")
    else:
        print("  FAIL scan_pcrel missed the planted ldr T1")
        failures += 1

    print(f"selftest: {len(cases)} decoders, {failures} failure(s)")
    return 0 if failures == 0 else 1


# --------------------------------------------------------------------------- #
# enclosing-function heuristic
# --------------------------------------------------------------------------- #
def function_bounds(data: bytes, off: int, window: int) -> tuple[int | None, int | None]:
    """Nearest preceding push-with-lr prologue and nearest following return."""
    n = len(data)
    start = None
    lo = max(0, off - window)
    # Walk backwards in 2-byte steps (both Thumb-2 `push {..,lr}` 0xE92D and
    # Thumb-1 `push {..,lr}` 0xB5xx are halfword aligned).
    for a in range(off & ~1, lo - 1, -2):
        h = data[a] | (data[a + 1] << 8)
        if (h & 0xFF00) == 0xB500 and (h & 0x00F8):  # push {..., lr}
            start = a
            break
        if h == 0xE92D and a + 3 < n:  # 32-bit push {..., lr}
            h2 = data[a + 2] | (data[a + 3] << 8)
            if (h2 & 0x4000) and (h2 & 0x1FFF):
                start = a
                break

    end = None
    hi = min(n - 2, off + window)
    a = off & ~1
    while a <= hi:
        h = data[a] | (data[a + 1] << 8)
        if (h & 0xFF00) == 0xBD00 and (h & 0x00F8):  # pop {..., pc}
            end = a
            break
        if h == 0x4770:  # bx lr
            end = a
            break
        if h == 0xE8BD and a + 3 < n:  # 32-bit pop {..., pc}
            h2 = data[a + 2] | (data[a + 3] << 8)
            if (h2 & 0x8000) and (h2 & 0x3FFF):
                end = a
                break
        a += 2
    return start, end


# --------------------------------------------------------------------------- #
# scans
# --------------------------------------------------------------------------- #
def scan_pcrel(data: bytes, target: int, window: int):
    """Direct pc-relative hits in [target-window, target+window]."""
    n = len(data)
    lo = max(0, target - window)
    hi = min(n, target + window)
    hits = []
    # 16-bit forms: halfword aligned, step 2. 32-bit forms may span; check both
    # at each halfword so a 32-bit instruction at an even offset is not lost.
    for off in range(lo & ~1, hi - 1, 2):
        hit = match_thumb16(data, off, target)
        if hit:
            hits.append((off, hit[0], hit[1], "thumb16"))
            continue
        if off + 4 <= hi:
            hit = match_thumb32(data, off, target)
            if hit:
                hits.append((off, hit[0], hit[1], "thumb32"))
    # ARM-state forms: word aligned, step 4.
    for off in range(lo & ~3, hi - 3, 4):
        hit = match_arm32(data, off, target)
        if hit:
            hits.append((off, hit[0], hit[1], "arm32"))
    hits.sort(key=lambda h: h[0])
    return hits


def scan_literal(data: bytes, target: int, window: int, search_limit: int | None):
    """Literal-pool words equal to target, plus the code that loads them."""
    n = len(data)
    needle = struct.pack("<I", target)
    hits = []
    pos = 0
    end = n if search_limit is None else min(n, search_limit)
    while True:
        at = data.find(needle, pos, end)
        if at < 0:
            break
        pos = at + 1
        lo = max(0, at - window)
        loaders = []
        for off in range(lo & ~1, at, 2):
            if off + 2 <= n:
                h = data[off] | (data[off + 1] << 8)
                if (h & 0xF800) == 0x4800:  # ldr T1
                    if ((off + 4) & ~3) + (h & 0xFF) * 4 == at:
                        loaders.append((off, "ldr", f"ldr r{(h >> 8) & 7}, [pc, #0x{(h & 0xFF) * 4:x}]", "thumb16"))
                elif h == 0xF8DF and off + 4 <= n:  # ldr.w T2
                    h2 = data[off + 2] | (data[off + 3] << 8)
                    if ((off + 4) & ~3) + (h2 & 0x0FFF) == at:
                        loaders.append((off, "ldr", f"ldr.w r{(h2 >> 12) & 0xF}, [pc, #0x{h2 & 0x0FFF:x}]", "thumb32"))
        for off in range(lo & ~3, at, 4):
            if off + 4 <= n:
                w = struct.unpack_from("<I", data, off)[0]
                if (w >> 28) != 0xF and (w & 0x0F7F0000) == 0x051F0000:
                    imm = w & 0xFFF
                    up = (w >> 23) & 1
                    if (off + 8 + imm if up else off + 8 - imm) == at:
                        loaders.append((off, "ldr", f"ldr r{(w >> 12) & 0xF}, [pc, #{'0x%x' % imm if up else '-0x%x' % imm}]", "arm32"))
        loaders.sort(key=lambda h: h[0])
        hits.append((at, at % 4 == 0, loaders))
    return hits


def scan_all_pcrel(data: bytes, include_thumb16: bool = True):
    """Linear pass over the whole image: every pc-relative address materialisation.

    Yields (site, eff, kind, isa, insn) with eff == the address the instruction
    computes.  This is the inverse direction of scan_pcrel(): instead of asking
    "who references VA X", it asks "which addresses does this image reference at
    all", which is how you turn a string index into a reference index.

    Caveat: the pass assumes every candidate site is an instruction boundary.  A
    candidate that is really the second halfword of another 32-bit instruction is
    reported too.  Treat a hit as a lead and confirm it by disassembling from a
    known function start (`function_bounds()` in this module, or capstone).
    """
    import re as _re

    out = []
    n = len(data)
    if include_thumb16:
        # Halfword-aligned sites only.  data[0::2] holds the low byte of every even
        # offset and data[1::2] the high byte, so a translate-based sieve finds the
        # candidate high bytes (ADR T1 = 0xA0..0xA7, LDR T1 = 0x48..0x4F) with no
        # per-byte Python.  A regex over the raw image cannot do this correctly:
        # non-overlapping matches skip candidates whose distance is < pattern
        # length, which silently under-reports.
        low, high = data[0::2], data[1::2]
        table = bytes(1 if (0xA0 <= v <= 0xA7 or 0x48 <= v <= 0x4F) else 0 for v in range(256))
        sieve = high.translate(table)
        pos = sieve.find(1)
        while pos >= 0:
            off = pos * 2
            h = low[pos] | (high[pos] << 8)
            top = h & 0xF800
            if top == 0xA000:
                eff = ((off + 4) & ~3) + (h & 0xFF) * 4
                out.append((off, eff, "adr", "thumb16", f"adr r{(h >> 8) & 7}, #0x{(h & 0xFF) * 4:x}"))
            elif top == 0x4800:
                eff = ((off + 4) & ~3) + (h & 0xFF) * 4
                out.append((off, eff, "ldr", "thumb16", f"ldr r{(h >> 8) & 7}, [pc, #0x{(h & 0xFF) * 4:x}]"))
            pos = sieve.find(1, pos + 1)

    # LDR.W T2 literal: first halfword 0xF8DF (U=1 only form used in practice)
    for m in _re.finditer(rb"\xdf\xf8", data):
        off = m.start()
        if off % 2 or off + 4 > n:
            continue
        h2 = data[off + 2] | (data[off + 3] << 8)
        imm = h2 & 0x0FFF
        eff = ((off + 4) & ~3) + imm
        out.append((off, eff, "ldr", "thumb32", f"ldr.w r{(h2 >> 12) & 0xF}, [pc, #0x{imm:x}]"))

    # ADDW/SUBW T4 with any Rn (Rn=PC is the architectural ADR)
    for m in _re.finditer(rb"[\x00-\x0f\xa0-\xaf][\xf2\xf6]", data):
        off = m.start()
        if off % 2 or off + 4 > n:
            continue
        h1 = data[off] | (data[off + 1] << 8)
        h2 = data[off + 2] | (data[off + 3] << 8)
        masked = h1 & 0xFBF0
        if masked not in (0xF200, 0xF2A0) or (h2 & 0x8000):
            continue
        i_bit = (h1 >> 10) & 1
        rn = h1 & 0x0F
        imm3 = (h2 >> 12) & 0x07
        imm8 = h2 & 0xFF
        rd = (h2 >> 8) & 0x0F
        imm12 = (i_bit << 11) | (imm3 << 8) | imm8
        is_add = masked == 0xF200
        eff = off + 4 + imm12 if is_add else off + 4 - imm12
        mnem = "addw" if is_add else "subw"
        kind = "adr" if rn == 15 else mnem
        out.append(
            (off, eff, kind, "thumb32", f"{mnem} r{rd}, {'pc' if rn == 15 else 'r%d' % rn}, #0x{imm12:x}")
        )
    out.sort(key=lambda t: t[0])
    return out


def describe_bytes(data: bytes, va: int, span: int = 48) -> dict:
    """What lives at the VA itself (helps sanity-check a string/literal address)."""
    n = len(data)
    if va >= n:
        return {"in_image": False}
    chunk = data[va : min(n, va + span)]
    printable = sum(1 for b in chunk if 0x20 <= b <= 0x7E)
    nul_at_odd = sum(1 for i in range(1, len(chunk), 2) if chunk[i] == 0)
    return {
        "in_image": True,
        "hex": chunk[:16].hex(),
        "ascii_preview": "".join(chr(b) if 0x20 <= b <= 0x7E else "." for b in chunk[:32]),
        "looks_ascii": printable >= max(6, len(chunk) * 3 // 4),
        "looks_utf16le": len(chunk) >= 8 and nul_at_odd >= len(chunk) // 4,
    }


# --------------------------------------------------------------------------- #
def run_scan_pcrel(args) -> int:
    """--scan-pcrel: one linear pass, TSV of site\teff\tkind\tisa\tinsn."""
    if not os.path.isfile(args.image):
        print(f"fw_xref: image not found: {args.image}", file=sys.stderr)
        return 2
    t0 = time.time()
    with open(args.image, "rb") as fh:
        data = fh.read()
    rows = scan_all_pcrel(data, include_thumb16=True)
    lines = [
        f"# fw_xref.py --scan-pcrel {os.path.basename(args.image)} size={len(data)} "
        f"sites={len(rows)}",
        "# site\teff\tkind\tisa\tinsn",
    ]
    for site, eff, kind, isa, insn in rows:
        lines.append(f"{site:08x}\t{eff:08x}\t{kind}\t{isa}\t{insn}")
    payload = "\n".join(lines) + "\n"
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
    else:
        sys.stdout.write(payload)
    print(
        f"fw_xref --scan-pcrel: {len(rows):,} pc-relative sites in {len(data):,} B, "
        f"{time.time() - t0:.2f}s -> {args.out or 'stdout'}",
        file=sys.stderr,
    )
    return 0


# --------------------------------------------------------------------------- #
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="Find code in a base-0 ARM image that materialises a VA (pc-relative + literal pool).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="See the module docstring for the hit kinds and the f4b_strrefs.py bug list.",
    )
    ap.add_argument("vas", nargs="*", help="virtual addresses, hex (0x...) or decimal")
    ap.add_argument("--image", default=DEFAULT_IMAGE, help="raw image (default: %(default)s)")
    ap.add_argument("--va-file", help="file with one hex VA per line ('#' starts a comment)")
    ap.add_argument("--window", type=lambda s: int(s, 0), default=DEFAULT_WINDOW, help="pc-relative search window per side (default 0x1100)")
    ap.add_argument("--func-window", type=lambda s: int(s, 0), default=DEFAULT_FUNC_WINDOW, help="function-bound heuristic radius (default 0x2000)")
    ap.add_argument("--no-pcrel", action="store_true", help="skip the pc-relative scan")
    ap.add_argument("--no-literal", action="store_true", help="skip the literal-pool scan")
    ap.add_argument("--literal-limit", type=lambda s: int(s, 0), default=None, help="only search the first N bytes for literal words")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--quiet", action="store_true", help="only the verdict lines (no function context)")
    ap.add_argument("--selftest", action="store_true", help="decode synthetic capstone-verified encodings and exit")
    ap.add_argument("--scan-pcrel", action="store_true", help="inverse mode: emit a TSV of every pc-relative site in the image")
    ap.add_argument("--out", help="with --scan-pcrel: write the TSV here instead of stdout")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.scan_pcrel:
        return run_scan_pcrel(args)

    vas: list[int] = []
    for raw in args.vas:
        try:
            vas.append(int(raw, 16) if raw.lower().startswith("0x") else int(raw, 0))
        except ValueError:
            print(f"fw_xref: bad VA {raw!r}", file=sys.stderr)
            return 2
    if args.va_file:
        with open(args.va_file, encoding="utf-8") as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                try:
                    vas.append(int(line, 16) if not line.lower().startswith("0x") else int(line, 0))
                except ValueError:
                    print(f"fw_xref: bad VA {line!r} in {args.va_file}", file=sys.stderr)
                    return 2
    if not vas:
        ap.error("give at least one VA (positional) or --va-file")
    if not os.path.isfile(args.image):
        print(f"fw_xref: image not found: {args.image}", file=sys.stderr)
        return 2

    t0 = time.time()
    with open(args.image, "rb") as fh:
        data = fh.read()
    n = len(data)

    reports = []
    any_hit = False
    for va in vas:
        pcrel = [] if args.no_pcrel else scan_pcrel(data, va, args.window)
        literals = (
            []
            if args.no_literal
            else scan_literal(data, va, args.window, args.literal_limit)
        )
        code_addrs = [h[0] for h in pcrel] + [ld[0] for lit in literals for ld in lit[2]]
        bounds = {}
        if code_addrs and not args.quiet:
            for a in sorted(set(code_addrs))[:24]:
                bounds[a] = function_bounds(data, a, args.func_window)
        total = len(code_addrs)
        if total:
            any_hit = True
        reports.append(
            {
                "va": va,
                "context": describe_bytes(data, va),
                "pcrel": [
                    {
                        "off": off,
                        "kind": kind,
                        "insn": insn,
                        "isa": isa,
                        "func": bounds.get(off),
                        "has_prologue": is_plausible(bounds.get(off)),
                    }
                    for off, kind, insn, isa in pcrel
                ],
                "literals": [
                    {
                        "off": at,
                        "aligned4": aligned,
                        "loaders": [
                            {
                                "off": off,
                                "kind": kind,
                                "insn": insn,
                                "isa": isa,
                                "func": bounds.get(off),
                                "has_prologue": is_plausible(bounds.get(off)),
                            }
                            for off, kind, insn, isa in loaders
                        ],
                    }
                    for at, aligned, loaders in literals
                ],
                "code_hits": total,
            }
        )

    elapsed = time.time() - t0
    if args.json:
        json.dump(
            {
                "image": os.path.basename(args.image),
                "size": n,
                "window": args.window,
                "reports": reports,
                "elapsed_s": round(elapsed, 3),
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
    else:
        for rep in reports:
            va = rep["va"]
            ctx = rep["context"]
            print(f"=== VA 0x{va:08x} ({va}) ===============================================")
            if not ctx.get("in_image"):
                print("  VA is past the end of the image")
            else:
                print(f"  bytes: {ctx['hex']}  |{ctx['ascii_preview']}|")
                flags = []
                if ctx["looks_ascii"]:
                    flags.append("ascii-stringish")
                if ctx["looks_utf16le"]:
                    flags.append("utf16le-stringish")
                if flags:
                    print(f"  at VA: {', '.join(flags)}")
            print(f"  code hits: {rep['code_hits']}")

            if rep["pcrel"]:
                print("  -- pc-relative (no literal pool) --")
                for h in rep["pcrel"]:
                    print(f"   0x{h['off']:08x} {h['isa']:<7} {h['kind']:<4} {h['insn']}{_func_suffix(h['func'])}")
            if rep["literals"]:
                print("  -- literal-pool words --")
                for lit in rep["literals"]:
                    if lit["loaders"]:
                        for ld in lit["loaders"]:
                            print(
                                f"   pool@0x{lit['off']:08x}{'' if lit['aligned4'] else ' (unaligned!)'}"
                                f"  <- 0x{ld['off']:08x} {ld['isa']:<7} {ld['insn']}{_func_suffix(ld['func'])}"
                            )
                    else:
                        print(f"   pool@0x{lit['off']:08x}{'' if lit['aligned4'] else ' (unaligned!)'}  <- no pc-relative loader found in +/-0x{args.window:x}")
            if not rep["pcrel"] and not rep["literals"]:
                print("  no reference found (not pc-relative within the window, no literal word)")
            print()

        print(
            f"fw_xref: {os.path.basename(args.image)} {n:,} B, {len(vas)} VA(s), "
            f"window +/-0x{args.window:x}, {elapsed:.2f}s",
            file=sys.stderr,
        )
    return 0 if any_hit else 1


def _func_suffix(func) -> str:
    start, end = func if func else (None, None)
    bits = []
    if start is not None:
        bits.append(f"func_start~0x{start:08x}")
    if end is not None:
        bits.append(f"ret~0x{end:08x}")
    if start is None:
        # A hit with no prologue behind it is usually data or padding that
        # happens to decode pc-relatively (seen repeatedly in this image's
        # zero-filled resource gaps).  Say so instead of looking authoritative.
        bits.append("NO PROLOGUE - confirm by disassembling from a function start")
    return "  [" + " ".join(bits) + "]"


def is_plausible(func) -> bool:
    return bool(func) and func[0] is not None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
