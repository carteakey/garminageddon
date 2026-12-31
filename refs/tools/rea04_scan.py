#!/usr/bin/env python3
"""rea04 helper — xref/disassembly toolkit for the base-0 GarminOS image (nüvi 25x5 8.30).

VA == file offset (image is linked at base 0).

Subcommands:
  str  <image> <needle>            find ASCII and UTF-16LE occurrences of needle
  dis  <image> <start> <stop> [thumb|arm] [n]
  xref <image> <va>                find code that materialises VA (literal pool word +
                                   ldr [pc,#imm], or direct ADR/ADDW/SUBW)
  lit  <image> <hexvalue>          find raw u32 occurrences (literal pools / vtables)
  imm  <image> <hexvalue>          find Thumb CMP/MOVS immediates equal to value
  callers <image> <va> [va...]     list BL/BLX(T1) call sites targeting each VA

Run with: uv run --with capstone python3 refs/tools/rea04_scan.py ...
"""
import re
import struct
import sys

import capstone

BASE = 0


def load(path):
    with open(path, 'rb') as f:
        return f.read()


def thumb_md():
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    return md


def arm_md():
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    md.detail = True
    return md


def cmd_str(data, needle):
    nb = needle.encode()
    print('ASCII hits for %r:' % needle)
    for m in re.finditer(re.escape(nb), data):
        print('  0x%08x' % m.start())
    n16 = needle.encode('utf-16-le')
    print('UTF-16LE hits for %r:' % needle)
    for m in re.finditer(re.escape(n16), data):
        print('  0x%08x' % m.start())


def cmd_dis(data, start, stop, mode, n=0):
    md = thumb_md() if mode == 'thumb' else arm_md()
    blob = data[start:stop]
    cnt = 0
    for insn in md.disasm(blob, start):
        print('0x%08x: %-8s %s' % (insn.address, insn.mnemonic, insn.op_str))
        cnt += 1
        if n and cnt >= n:
            break


def _ldr_pc_target(insn):
    """For a Thumb/ARM LDR (literal) return the effective address, else None."""
    for op in insn.operands:
        if op.type == capstone.arm.ARM_OP_MEM and op.mem.base == capstone.arm.ARM_REG_PC:
            # capstone resolves PC-relative for ARM/Thumb ldr with immediate
            return op.mem.disp
    return None


def cmd_xref(data, va):
    print('=== xrefs to VA 0x%08x ===' % va)
    packed = struct.pack('<I', va)
    off = 0
    seen = []
    while True:
        i = data.find(packed, off)
        if i < 0:
            break
        seen.append(i)
        off = i + 1
    print('raw u32 occurrences (%d): %s' % (len(seen), [hex(x) for x in seen[:40]]))
    md = thumb_md()
    mda = arm_md()
    for lit in seen[:40]:
        lo = max(0, lit - 0x800)
        blob = data[lo:lit]
        hits = []
        for insn in md.disasm(blob, lo):
            if insn.mnemonic.startswith('ldr') and len(insn.operands) == 2:
                tgt = _ldr_pc_target(insn)
                if tgt == lit:
                    hits.append((insn.address, 'thumb'))
        lo4 = lo & ~3
        blob4 = data[lo4:lit]
        for insn in mda.disasm(blob4, lo4):
            if insn.mnemonic.startswith('ldr') and len(insn.operands) == 2:
                tgt = _ldr_pc_target(insn)
                if tgt == lit:
                    hits.append((insn.address, 'arm'))
        if not hits:
            # scan halfword-aligned window too (thumb ldr literal can be 2-byte aligned)
            for base in range(lit - 0x800, lit, 2):
                if base < 0:
                    continue
                for insn in md.disasm(data[base:base + 4], base):
                    if insn.mnemonic.startswith('ldr') and len(insn.operands) == 2:
                        if _ldr_pc_target(insn) == lit:
                            hits.append((insn.address, 'thumb?'))
                    break
        stub = ', '.join('0x%08x(%s)' % h for h in sorted(set(hits))[:6])
        print('  lit@0x%08x -> %s' % (lit, stub or 'no ldr found'))
    # direct PC-relative materialisation
    print('-- direct ADR/ADDW sweep in +-0x2000 window --')
    direct = []
    for off2 in range(max(0, va - 0x2000), min(len(data), va + 0x2000)):
        pass
    for insn in md.disasm(data[max(0, va - 0x2000):va + 4], max(0, va - 0x2000)):
        if insn.mnemonic in ('adr', 'addw', 'subw') and insn.operands:
            last = insn.operands[-1]
            if last.type == capstone.arm.ARM_OP_IMM and last.imm == va:
                direct.append((insn.address, insn.mnemonic))
    for insn in mda.disasm(data[max(0, va - 0x2000) & ~3:va + 4], max(0, va - 0x2000) & ~3):
        if insn.mnemonic in ('adr', 'add', 'sub') and insn.operands:
            last = insn.operands[-1]
            if last.type == capstone.arm.ARM_OP_IMM and last.imm == va:
                direct.append((insn.address, 'arm ' + insn.mnemonic))
    print('  %s' % ([('0x%08x' % a, m) for a, m in direct[:20]] or 'none'))


def cmd_lit(data, val):
    packed = struct.pack('<I', val)
    off = 0
    out = []
    while True:
        i = data.find(packed, off)
        if i < 0:
            break
        out.append(i)
        off = i + 1
    print('u32 0x%08x occurrences (%d): %s' % (val, len(out), [hex(x) for x in out[:60]]))


def cmd_imm(data, val):
    """Find Thumb CMP/MOVS #imm encodings for small values."""
    out = []
    if val < 256:
        # cmp rX,#imm8 : 0x28xx ; movs rX,#imm8 : 0x20xx
        pat = struct.pack('<H', 0x2800 | val)
        off = 0
        while True:
            i = data.find(pat, off)
            if i < 0:
                break
            out.append(i)
            off = i + 1
    print('cmp #0x%02x hits (%d): %s' % (val, len(out), [hex(x) for x in out[:40]]))


def find_bl_callers(data, target):
    """Return offsets of BL/BLX(T1, same-ISA) instructions whose target == target."""
    out = []
    n = len(data) - 4
    for off in range(0, n, 2):
        hw1 = data[off] | (data[off + 1] << 8)
        if (hw1 & 0xF800) != 0xF000:
            continue
        hw2 = data[off + 2] | (data[off + 3] << 8)
        if (hw2 & 0xD000) != 0xD000:
            continue
        s = (hw1 >> 10) & 1
        imm10 = hw1 & 0x3FF
        j1 = (hw2 >> 13) & 1
        j2 = (hw2 >> 11) & 1
        imm11 = hw2 & 0x7FF
        i1 = 1 - (j1 ^ s)
        i2 = 1 - (j2 ^ s)
        imm = (s << 24) | (i1 << 23) | (i2 << 22) | (imm10 << 12) | (imm11 << 1)
        if s:
            imm -= (1 << 25)
        if off + 4 + imm == target:
            out.append(off)
    return out


def main():
    cmd = sys.argv[1]
    image = sys.argv[2]
    data = load(image)
    if cmd == 'str':
        cmd_str(data, sys.argv[3])
    elif cmd == 'dis':
        start, stop = int(sys.argv[3], 16), int(sys.argv[4], 16)
        mode = sys.argv[5] if len(sys.argv) > 5 else 'thumb'
        n = int(sys.argv[6]) if len(sys.argv) > 6 else 0
        cmd_dis(data, start, stop, mode, n)
    elif cmd == 'xref':
        cmd_xref(data, int(sys.argv[3], 16))
    elif cmd == 'lit':
        cmd_lit(data, int(sys.argv[3], 16))
    elif cmd == 'imm':
        cmd_imm(data, int(sys.argv[3], 16))
    elif cmd == 'callers':
        for arg in sys.argv[3:]:
            target = int(arg, 16)
            hits = find_bl_callers(data, target)
            print('callers of 0x%08x (%d): %s'
                  % (target, len(hits), [hex(x) for x in hits[:20]]))
    else:
        sys.exit('unknown command')


if __name__ == '__main__':
    main()
