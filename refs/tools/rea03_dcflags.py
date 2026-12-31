#!/usr/bin/env python3
# rea03_dcflags.py - helper for the DeviceConfig feature-flag matrix task (seat rea03).
#
# Subcommands:
#   ptrscan   <binary> <lo_hex> <hi_hex>   list dword locations whose value is in [lo,hi)
#   disasm    <binary> <start_hex> <end_hex> [thumb|arm]   linear-sweep disassembly
#   findrefs  <binary> <start_hex> <end_hex>  Thumb/ARM code refs (ADR/ADDW/LDR-lit) into range
#
# Binary is base-0: VA == file offset (nuvi 2595 / 006-B1371-00 8.30 image).
import struct, sys

try:
    from capstone import (Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN)
except ImportError:
    Cs = None


def rd(path):
    return open(path, 'rb').read()


def ptrscan(path, lo, hi):
    d = rd(path)
    n = len(d)
    hits = []
    for off in range(0, n - 4, 4):
        v = struct.unpack_from('<I', d, off)[0]
        if lo <= v < hi:
            hits.append((off, v))
    return hits


def disasm(path, start, end, mode='thumb'):
    if Cs is None:
        raise SystemExit('capstone not installed')
    d = rd(path)
    m = CS_MODE_THUMB if mode == 'thumb' else CS_MODE_ARM
    md = Cs(CS_ARCH_ARM, m | CS_MODE_LITTLE_ENDIAN)
    md.detail = False
    code = d[start:end]
    for ins in md.disasm(code, start):
        print('0x%08x  %-8s %-8s %s' % (ins.address, ins.mnemonic, ins.op_str, ''))


def findrefs(path, lo, hi):
    """Report ADR/ADDW/SUBW (Thumb) and LDR-literal targets landing in [lo,hi)."""
    d = rd(path)
    n = len(d)
    out = []
    for off in range(0, n - 4, 2):
        h = struct.unpack_from('<H', d, off)[0]
        eff = None
        kind = None
        if (h & 0xF800) == 0x4800:              # LDR T1
            eff = ((off + 4) & ~3) + (h & 0xFF) * 4
            kind = 'ldr.t1'
        elif (h & 0xFFF0) == 0xF8D0:            # LDR.W T3 (imm12)
            h2 = struct.unpack_from('<H', d, off + 2)[0]
            eff = ((off + 4) & ~3) + (h2 & 0xFFF)
            kind = 'ldr.w'
        elif (h & 0xF800) == 0xA000:            # ADR T1
            eff = ((off + 4) & ~3) + (h & 0xFF) * 4
            kind = 'adr.t1'
        elif (h & 0xFBFF) in (0xF200, 0xF2A0):  # ADDW/SUBW
            h2 = struct.unpack_from('<H', d, off + 2)[0]
            if (h2 & 0x8000) == 0:
                imm = (((h >> 10) & 1) << 11) | (((h >> 12) & 7) << 8) | (h2 & 0xFF)
                eff = off + 4 + imm if (h & 0xFBFF) == 0xF200 else off + 4 - imm
                kind = 'addw' if (h & 0xFBFF) == 0xF200 else 'subw'
        if eff is not None and lo <= eff < hi:
            out.append((off, kind, eff))
    # ARM literal loads
    for off in range(0, n - 4, 4):
        w = struct.unpack_from('<I', d, off)[0]
        if (w >> 28) == 0xF:
            continue
        if (w & 0x0F7F0000) == 0x051F0000:
            eff = off + 8 + (w & 0xFFF)
            if lo <= eff < hi:
                out.append((off, 'arm.ldr', eff))
    return out


def movw_movt_refs(path, lo, hi, window=0x40):
    """Find MOVW/MOVT (Thumb-2) pairs whose 32-bit constant lands in [lo,hi)."""
    d = rd(path)
    n = len(d)
    out = []
    for off in range(0, n - 4, 2):
        h = struct.unpack_from('<H', d, off)[0]
        if (h & 0xFBF0) != 0xF240:            # MOVW T3
            continue
        h2 = struct.unpack_from('<H', d, off + 2)[0]
        if h2 & 0x8000:
            continue
        rd_ = (h2 >> 8) & 0xF
        imm4 = h & 0xF
        i = (h >> 10) & 1
        imm3 = (h2 >> 12) & 7
        imm8 = h2 & 0xFF
        lo16 = (imm4 << 12) | (i << 11) | (imm3 << 8) | imm8
        for o2 in range(off + 4, min(n - 4, off + 4 + window), 2):
            g = struct.unpack_from('<H', d, o2)[0]
            if (g & 0xFBF0) != 0xF2C0:        # MOVT T1
                continue
            g2 = struct.unpack_from('<H', d, o2 + 2)[0]
            if g2 & 0x8000:
                continue
            if ((g2 >> 8) & 0xF) != rd_:
                continue
            imm4b = g & 0xF
            ib = (g >> 10) & 1
            imm3b = (g2 >> 12) & 7
            imm8b = g2 & 0xFF
            hi16 = (imm4b << 12) | (ib << 11) | (imm3b << 8) | imm8b
            v = (hi16 << 16) | lo16
            if lo <= v < hi:
                out.append((off, o2, v))
    return out


def main():
    cmd = sys.argv[1]
    path = sys.argv[2]
    if cmd == 'ptrscan':
        lo, hi = int(sys.argv[3], 16), int(sys.argv[4], 16)
        for off, v in ptrscan(path, lo, hi):
            print('dword@0x%08x -> 0x%08x' % (off, v))
    elif cmd == 'disasm':
        disasm(path, int(sys.argv[3], 16), int(sys.argv[4], 16),
               sys.argv[5] if len(sys.argv) > 5 else 'thumb')
    elif cmd == 'movwrefs':
        lo, hi = int(sys.argv[3], 16), int(sys.argv[4], 16)
        for a, b, v in movw_movt_refs(path, lo, hi):
            print('movw@0x%08x movt@0x%08x -> 0x%08x' % (a, b, v))
    elif cmd == 'findrefs':
        lo, hi = int(sys.argv[3], 16), int(sys.argv[4], 16)
        for off, kind, eff in findrefs(path, lo, hi):
            print('code@0x%08x %-8s -> 0x%08x' % (off, kind, eff))
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
