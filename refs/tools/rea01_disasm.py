#!/usr/bin/env python3
"""rea01_disasm.py - annotating Thumb disassembler for the nüvi 2595 fw image.

Slices a raw base-0 ARM image, hands it to llvm-objdump, and annotates PC-relative
ADR / LDR-literal operands with the ASCII/UTF-16 string or 32-bit word they resolve
to. Written for the FMI/ESLP seat (rea01); VA == file offset (image is linked at 0).

Usage: rea01_disasm.py <image> <start_va_hex> <len_hex> [--arm] [--raw]
"""
import re
import struct
import subprocess
import sys
import tempfile
import os

def read_string(data, va, maxlen=64):
    """Try UTF-16LE then ASCII string starting at va."""
    # UTF-16LE
    out = []
    i = va
    while i + 1 < len(data) and len(out) < maxlen:
        c = data[i] | (data[i + 1] << 8)
        if 32 <= c < 127:
            out.append(chr(c))
            i += 2
        else:
            break
    if len(out) >= 4:
        return "'%s' (utf16)" % ''.join(out)
    out = []
    i = va
    while i < len(data) and len(out) < maxlen:
        c = data[i]
        if 32 <= c < 127:
            out.append(chr(c))
            i += 1
        else:
            break
    if len(out) >= 4:
        return "'%s' (ascii)" % ''.join(out)
    return None

def main():
    img, start, length = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16)
    mode = 'arm' if '--arm' in sys.argv else 'thumb'
    data = open(img, 'rb').read()
    slice_ = data[start:start + length]
    tmp = tempfile.mkdtemp(prefix='rea01_')
    binf = os.path.join(tmp, 'slice.bin')
    objf = os.path.join(tmp, 'slice.o')
    open(binf, 'wb').write(slice_)
    subprocess.run(['llvm-objcopy', '-I', 'binary', '-O', 'elf32-littlearm',
                    '--rename-section', '.data=.text,code,readonly,contents',
                    binf, objf], check=True, capture_output=True)
    triple = 'thumbv7' if mode == 'thumb' else 'armv7'
    out = subprocess.run(['llvm-objdump', '-d', '--triple=' + triple,
                          '--no-show-raw-insn', objf],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        m = re.match(r'^\s*([0-9a-f]+):\s+(\S+)\s*(.*)$', line)
        if not m:
            print(line)
            continue
        off = int(m.group(1), 16)
        va = start + off
        ins, ops = m.group(2), m.group(3)
        full = ins + ' ' + ops
        note = ''
        am = re.search(r'adr\w*\s+r\d+,\s*#(-?0x[0-9a-f]+|-?\d+)', full)
        if am:
            imm = int(am.group(1), 0)
            eff = (((va + 4) & ~3) + imm) & 0xffffffff
            s = read_string(data, eff)
            note = '  ; 0x%08x %s' % (eff, s if s else '')
        lm = re.search(r'ldr\s+r\d+,\s*\[pc,\s*#(-?0x[0-9a-f]+|-?\d+)\]', full)
        if lm:
            imm = int(lm.group(1), 0)
            pool = (((va + 4) & ~3) + imm) & 0xffffffff
            if pool + 4 <= len(data):
                w = struct.unpack_from('<I', data, pool)[0]
                s = read_string(data, w)
                if s:
                    note = '  ; pool@0x%08x -> 0x%08x %s' % (pool, w, s)
                else:
                    note = '  ; pool@0x%08x -> 0x%08x' % (pool, w)
        print('%08x  %-8s %-40s%s' % (va, ins, ops, note))

if __name__ == '__main__':
    main()
