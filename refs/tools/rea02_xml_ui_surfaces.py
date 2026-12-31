#!/usr/bin/env python3
"""rea02_xml_ui_surfaces.py - Task rea02 (xml-ui-surfaces).

Worksheets for the four XML-driven UI surfaces on the nuvi 24x5/25x5 (fw 8.30):
  Help/HelpDefTable.xml, Tutorials/<locale>.xml, .System/RoadsideAssist/RoadsideAssist.xml
  and the Garmin/DeviceConfig_*.xml presence flags.

The firmware stores its XML tag/attribute vocabulary as UTF-16LE, so a plain
`strings` on fw_all.bin finds none of it.  This tool does three things:

  vocab   extract the ASCII / UTF-16LE string tables from the image and report,
          for a list of names taken from a real device XML file, presence and
          file offset (VA == offset, image is linked at base 0).
  block   hexdump-ish listing of one contiguous UTF-16LE string-table window,
          so a vocabulary block can be read in full.
  xref    reuse refs/tools/f4b_strrefs.py logic to list the Thumb/ARM code that
          loads a given string VA (literal-pool and PC-relative forms).

Usage:
  rea02_xml_ui_surfaces.py vocab  <fw.bin> <names-file|--> [--utf16|--ascii]
  rea02_xml_ui_surfaces.py block  <fw.bin> <off_hex> <len_hex>
  rea02_xml_ui_surfaces.py xref   <fw.bin> <va_hex> [va_hex ...]
  rea02_xml_ui_surfaces.py names  <file.xml>      # crude element/attribute dump
"""
import re
import struct
import sys

# ---------------------------------------------------------------- string tables


def scan_utf16le(data, lo, hi, minlen=3):
    """Yield (offset, string) for runs of printable UTF-16LE code units."""
    seg = data[lo:hi]
    i = 0
    n = len(seg) - 1
    while i < n:
        if seg[i + 1] == 0 and 0x20 <= seg[i] < 0x7F:
            j = i
            while j < n and seg[j + 1] == 0 and 0x20 <= seg[j] < 0x7F:
                j += 2
            if (j - i) // 2 >= minlen:
                yield lo + i, seg[i:j].decode('latin1')
                i = j
                continue
        i += 2


def scan_ascii(data, lo, hi, minlen=4):
    pat = re.compile(rb'[\x20-\x7e]{%d,}' % minlen)
    for m in pat.finditer(data, lo, hi):
        yield m.start(), m.group().decode('latin1')


# ------------------------------------------------------------------- xml names

XML_TOKEN = re.compile(rb'</?([A-Za-z_][\w.:-]*)|\b([A-Za-z_][\w.:-]*)\s*=')


def xml_names(path):
    """Element names and attribute names that appear in an XML/XSD/HTM file."""
    data = open(path, 'rb').read()
    els, attrs = [], []
    for m in XML_TOKEN.finditer(data):
        if m.group(1):
            t = m.group(1).decode()
            # strip namespace prefix
            t = t.split(':')[-1]
            if t not in els:
                els.append(t)
        else:
            t = m.group(2).decode()
            if t not in attrs:
                attrs.append(t)
    return els, attrs


# ---------------------------------------------------------------- xref scanning
# (identical logic to refs/tools/f4b_strrefs.py, kept local so this tool is
#  self-contained and does not perturb F4b)

def find_all(blob, p):
    out, s = [], 0
    while True:
        i = blob.find(p, s)
        if i < 0:
            return out
        out.append(i)
        s = i + 1


def thumb_lit_targets(data, lo, hi, lit):
    res = []
    for off in range(lo & ~1, hi, 2):
        h = struct.unpack_from('<H', data, off)[0]
        if (h & 0xF800) == 0x4800:                       # LDR T1
            if ((off + 4) & ~3) + (h & 0xFF) * 4 == lit:
                res.append((off, 'ldrt1'))
        elif (h & 0xFFFF) == 0xF8DF:                     # LDR T2
            imm = struct.unpack_from('<H', data, off + 2)[0]
            if off + 4 + imm == lit:
                res.append((off, 'ldrt2'))
        elif (h & 0xF800) == 0xA000:                     # ADR T1
            if ((off + 4) & ~3) + (h & 0xFF) * 4 == lit:
                res.append((off, 'adrt1'))
        elif (h & 0xFBFF) in (0xF200, 0xF2A0):           # ADDW / SUBW
            h2 = struct.unpack_from('<H', data, off + 2)[0]
            if h2 & 0x8000:
                continue
            imm12 = (((h >> 10) & 1) << 11) | (((h >> 12) & 7) << 8) | (h2 & 0xFF)
            eff = off + 4 + imm12 if (h & 0xFBFF) == 0xF200 else off + 4 - imm12
            if eff == lit:
                res.append((off, 'addw' if (h & 0xFBFF) == 0xF200 else 'subw'))
    return res


def arm_lit_targets(data, lo, hi, lit):
    res = []
    for off in range(lo & ~3, hi, 4):
        w = struct.unpack_from('<I', data, off)[0]
        if w >> 28 == 0xF:
            continue
        if (w & 0x0F7F0000) == 0x051F0000:               # LDR Rt,[PC,#imm]
            if off + 8 + (w & 0xFFF) == lit:
                res.append((off, 'arm'))
    return res


def func_start(data, addr, maxback=0x2000):
    a = addr & ~1
    for off in range(a, max(0, a - maxback), -2):
        h = struct.unpack_from('<H', data, off)[0]
        if (h & 0xFF00) == 0xB500:                       # push {..,lr}
            return off
    return None


# ----------------------------------------------------------------------- verbs

def cmd_vocab(args):
    fw, names_file = args[0], args[1]
    want_ascii = '--utf16' not in args
    want_utf16 = '--ascii' not in args
    data = open(fw, 'rb').read()
    if names_file == '-':
        names = [l.strip() for l in sys.stdin if l.strip()]
    else:
        el, at = xml_names(names_file)
        names = el + ['@' + a for a in at]
    print("# %s : %d names" % (fw, len(names)))
    hit = miss = 0
    for nm in names:
        label = nm.lstrip('@')
        kind = 'attr' if nm.startswith('@') else 'elem'
        found = []
        if want_utf16:
            u = label.encode('utf-16-le')
            found += [('u16', o) for o in find_all(data, u)]
        if want_ascii:
            a = label.encode()
            # whole-token match: neighbouring byte must not be a name char
            for o in find_all(data, a):
                if o and (chr(data[o - 1]).isalnum() or data[o - 1] in b'_'):
                    continue
                j = o + len(a)
                if j < len(data) and (chr(data[j]).isalnum() or data[j] in b'_'):
                    continue
                found.append(('asc', o))
        if found:
            hit += 1
            print("%-26s %-5s %s" % (label, kind,
                  ' '.join('%s@0x%08x' % (k, o) for k, o in found[:6])))
        else:
            miss += 1
            print("%-26s %-5s ABSENT" % (label, kind))
    print("# present=%d absent=%d" % (hit, miss))


def cmd_block(args):
    fw, off, ln = args[0], int(args[1], 16), int(args[2], 16)
    data = open(fw, 'rb').read()
    for o, s in scan_utf16le(data, off, off + ln, minlen=2):
        print("0x%08x  %s" % (o, s))
    for o, s in scan_ascii(data, off, off + ln, minlen=4):
        print("0x%08x  (asc) %s" % (o, s))


def cmd_xref(args):
    fw = args[0]
    data = open(fw, 'rb').read()
    n = len(data)
    for va in (int(a, 16) for a in args[1:]):
        print("=== VA 0x%08x ===" % va)
        lo, hi = max(0, va - 0x1100), min(n, va + 0x1100)
        for off, kind in thumb_lit_targets(data, lo, hi, va):
            if kind in ('adrt1', 'addw', 'subw'):
                fs = func_start(data, off)
                print("  pcrel@0x%08x (%s) func~%s" % (off, kind, hex(fs) if fs else '?'))
        for L in find_all(data, struct.pack('<I', va)):
            lo2 = max(0, L - 0x1100)
            t = thumb_lit_targets(data, lo2, min(n, L + 4), L)
            a = arm_lit_targets(data, lo2, min(n, L + 4), L)
            if t or a:
                for off, kind in t + a:
                    fs = func_start(data, off)
                    print("  lit@0x%08x code@0x%08x (%s) func~%s"
                          % (L, off, kind, hex(fs) if fs else '?'))
            else:
                print("  lit@0x%08x (no LDR in preceding 4KB)" % L)


def cmd_names(args):
    el, at = xml_names(args[0])
    print("# elements: %s" % ' '.join(el))
    print("# attributes: %s" % ' '.join(at))


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    verb, rest = sys.argv[1], sys.argv[2:]
    {'vocab': cmd_vocab, 'block': cmd_block,
     'xref': cmd_xref, 'names': cmd_names}[verb](rest)
    return 0


if __name__ == '__main__':
    sys.exit(main())
