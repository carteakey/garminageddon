#!/usr/bin/env python3
"""rea07_utf16_scan.py — UTF-16LE + ASCII string scanner for base-0 Garmin
firmware images (fw_all.bin). REA wave 2026-12-30, seat rea07.

Why: the nüvi 8.30 image stores a large fraction of its strings as UTF-16LE
(paths, UI text, resource-handle names). `strings` and naive `grep -a` only see
the ASCII half, which is why strings such as
`0:/.System/SQLite/weather_zones.db` look absent until the UTF-16 form is read.

Usage:
  rea07_utf16_scan.py <image> --grep <regex> [--wide-only] [--ascii-only]
  rea07_utf16_scan.py <image> --dump <lo_hex> <hi_hex>

Output: one `VA<TAB>encoding<TAB>string` line per hit (VA == file offset for a
base-0 image). Read-only; never writes to the image.
"""
import argparse
import re
import sys

UTF16_RE = re.compile(rb'(?:[ -~]\x00){4,}')
ASCII_RE = re.compile(rb'[ -~]{4,}')


def scan(data, want_wide=True, want_ascii=True):
    """Yield (va, kind, text) for every printable run in the image."""
    if want_wide:
        for m in UTF16_RE.finditer(data):
            yield m.start(), 'utf16', m.group().decode('utf-16-le')
    if want_ascii:
        for m in ASCII_RE.finditer(data):
            yield m.start(), 'ascii', m.group().decode('ascii')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('image')
    ap.add_argument('--grep', metavar='REGEX',
                    help='case-insensitive regex to match inside strings')
    ap.add_argument('--wide-only', action='store_true')
    ap.add_argument('--ascii-only', action='store_true')
    ap.add_argument('--dump', nargs=2, metavar=('LO', 'HI'),
                    help='dump all printable runs in [LO,HI) (hex offsets)')
    ap.add_argument('--maxlen', type=int, default=120,
                    help='truncate printed strings (default 120)')
    args = ap.parse_args()

    data = open(args.image, 'rb').read()
    want_wide = not args.ascii_only
    want_ascii = not args.wide_only

    if args.dump:
        lo, hi = int(args.dump[0], 16), int(args.dump[1], 16)
        for va, kind, text in scan(data[lo:hi], want_wide, want_ascii):
            print('0x%08x\t%s\t%s' % (lo + va, kind, text[:args.maxlen]))
        return 0

    if not args.grep:
        ap.error('need --grep or --dump')
    rx = re.compile(args.grep, re.I)
    n = 0
    for va, kind, text in scan(data, want_wide, want_ascii):
        if rx.search(text):
            n += 1
            print('0x%08x\t%s\t%s' % (va, kind, text[:args.maxlen]))
    print('# %d hit(s)' % n, file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
