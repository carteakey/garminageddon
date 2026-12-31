#!/usr/bin/env python3
"""fw_index.py - string index for the base-0 GarminOS firmware image (rea10 / rea-infra).

Indexes every ASCII and UTF-16LE string of at least N printable characters in a
raw firmware blob and dumps a greppable TSV keyed by file offset and VA.

The nüvi 25x5 images are linked at base 0, so VA == file offset for every hit
(validated in findings/2026-10-30-F4-bootloader-re.md, section 4: vector @0 is
`ldr pc,[pc,#8]`/`ldr pc,[pc,#12]` and every literal in the image resolves to a
file offset).  Override with --base if another image in the corpus differs.

Design constraints (rea10 brief): stdlib only, no capstone, no Ghidra; a single
linear pass per encoding; deterministic output so the TSV can be diffed between
firmware versions.

Usage
-----
    # default image + default output (see DEFAULTS below)
    python3 refs/tools/fw_index.py

    # explicit
    python3 refs/tools/fw_index.py \
        --image refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin \
        --out   refs/analysis/fw_all_830.strings.tsv

    # then:
    grep -i 'GUPDATE' refs/analysis/fw_all_830.strings.tsv
    grep -P '^0x00a38b44\t' refs/analysis/fw_all_830.strings.tsv   # exact offset
    awk -F'\t' '!/^#/ && $3=="u"' refs/analysis/fw_all_830.strings.tsv | head

Output format
-------------
TSV, LF line endings, no quoting.  Two comment lines start with '#', then a
header row, then one row per string sorted by offset:

    # fw_index.py 1 <image name> size=<bytes> sha256=<hex> min_len=<n> base=<hex>
    # offset va enc nchars nbytes        (enc: a=ASCII u=UTF-16LE)
    offset  va  enc nchars  nbytes  text

`offset` and `va` are bare lowercase hex without a 0x prefix so `grep '^00a38b44'`
works; both columns are present because they are equal only while base==0.
`text` holds printable ASCII only (0x20-0x7e): a matched run cannot contain TAB,
CR, LF or NUL, so every row is exactly six tab-separated fields and nothing
needs escaping.  UTF-16LE rows have their NUL high bytes removed from `text`,
so `text` is the decoded UTF-16 string.

Note on adjacency: an ASCII run inside a UTF-16LE string is 1 byte long (the NUL
high byte breaks it), so it never reaches --min-len and is not double-reported.
The reverse is not true - an ASCII string at an even offset can also match the
UTF-16LE pattern - so both encodings are reported independently and callers
should prefer the longer match when the two overlap.

Exit status: 0 on success (including zero hits), 2 on a usage or I/O error.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import time

# Repo-relative defaults, resolved against the script location so the tool works
# from any cwd: <repo>/refs/tools/fw_index.py -> <repo>.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_SCRIPT_DIR))
DEFAULT_IMAGE = os.path.join(
    _REPO_ROOT,
    "refs/firmware/006-B1371-00_8.30/streams/fw_all.bin_0x02bd_deXORed.bin",
)
DEFAULT_OUT = os.path.join(_REPO_ROOT, "refs/analysis/fw_all_830.strings.tsv")

VERSION = "1"


def build_patterns(min_len: int) -> tuple[re.Pattern[bytes], re.Pattern[bytes]]:
    """Compile the two scanners.

    ASCII: a run of printable bytes 0x20-0x7e.

    UTF-16LE: printable ASCII low byte + NUL high byte, repeated.  Only the
    ASCII repertoire is indexed; non-Latin UTF-16 (e.g. the CJK/cyrillic
    translation tables) is out of scope for this index - use `strings -el` on a
    region of interest if that becomes necessary.
    """
    return (
        re.compile(rb"[\x20-\x7e]{%d,}" % min_len),
        re.compile(rb"(?:[\x20-\x7e]\x00){%d,}" % min_len),
    )


def scan_ascii(data: bytes, pattern: re.Pattern[bytes]):
    """Yield (offset, nchars, text) for every ASCII run."""
    for m in pattern.finditer(data):
        yield m.start(), m.end() - m.start(), m.group().decode("ascii")


def scan_utf16le(data: bytes, pattern: re.Pattern[bytes]):
    """Yield (offset, nchars, text) for every UTF-16LE run."""
    for m in pattern.finditer(data):
        raw = m.group()
        yield m.start(), len(raw) // 2, raw.decode("utf-16-le")


def file_digest(path: str, want_sha256: bool = True) -> tuple[int, str | None]:
    size = os.path.getsize(path)
    if not want_sha256:
        return size, None
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return size, h.hexdigest()


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="Index ASCII and UTF-16LE strings (>=N chars) in a base-0 ARM firmware image.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="See the module docstring for the TSV contract and grep recipes.",
    )
    ap.add_argument("--image", default=DEFAULT_IMAGE, help="raw firmware blob (default: %(default)s)")
    ap.add_argument("--out", default=DEFAULT_OUT, help="TSV to write (default: %(default)s)")
    ap.add_argument("--min-len", type=int, default=6, help="minimum string length in characters (default 6)")
    ap.add_argument(
        "--encoding",
        choices=("both", "ascii", "utf16"),
        default="both",
        help="which encodings to index (default both)",
    )
    ap.add_argument("--base", type=lambda s: int(s, 0), default=0, help="load base added to offsets for the VA column (default 0)")
    ap.add_argument("--no-sha256", action="store_true", help="skip the sha256 pass (faster on repeat runs)")
    ap.add_argument("--stdout", action="store_true", help="write the TSV to stdout instead of a file")
    ap.add_argument("--quiet", action="store_true", help="suppress the summary on stderr")
    args = ap.parse_args(argv)

    if args.min_len < 2:
        ap.error("--min-len must be >= 2")
    if not os.path.isfile(args.image):
        print(f"fw_index: image not found: {args.image}", file=sys.stderr)
        return 2

    t0 = time.time()
    with open(args.image, "rb") as fh:
        data = fh.read()
    t_read = time.time() - t0

    ascii_re, utf16_re = build_patterns(args.min_len)
    encodings = ("ascii", "utf16") if args.encoding == "both" else (args.encoding,)

    t_scan = time.time()
    rows: list[tuple[int, int, str, int, int, str]] = []
    counts = {"a": 0, "u": 0}
    if "ascii" in encodings:
        for off, nchars, text in scan_ascii(data, ascii_re):
            rows.append((off, args.base + off, "a", nchars, nchars, text))
            counts["a"] += 1
    if "utf16" in encodings:
        for off, nchars, text in scan_utf16le(data, utf16_re):
            rows.append((off, args.base + off, "u", nchars, nchars * 2, text))
            counts["u"] += 1
    rows.sort(key=lambda r: (r[0], r[2]))
    t_scan = time.time() - t_scan

    size = len(data)
    sha = None
    if not args.no_sha256:
        h = hashlib.sha256(data)
        sha = h.hexdigest()

    image_name = os.path.basename(args.image)
    meta = (
        f"# fw_index.py {VERSION} {image_name} size={size} "
        f"sha256={sha or 'skipped'} min_len={args.min_len} base=0x{args.base:x}"
    )
    header = "# offset\tva\tenc\tnchars\tnbytes\ttext"

    lines = [meta, header]
    for off, va, enc, nchars, nbytes, text in rows:
        lines.append(f"{off:08x}\t{va:08x}\t{enc}\t{nchars}\t{nbytes}\t{text}")
    payload = "\n".join(lines) + "\n"

    t_write = time.time()
    if args.stdout:
        sys.stdout.write(payload)
    else:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        os.makedirs(out_dir, exist_ok=True)
        tmp = args.out + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
        os.replace(tmp, args.out)
    t_write = time.time() - t_write

    if not args.quiet:
        covered = sum(r[4] for r in rows)
        span = (rows[-1][0] - rows[0][0]) if rows else 0
        print(
            f"fw_index: {image_name} {size:,} B sha256={sha or 'skipped'}\n"
            f"  ascii  >= {args.min_len} chars : {counts['a']:,} strings\n"
            f"  utf16  >= {args.min_len} chars : {counts['u']:,} strings\n"
            f"  total string bytes indexed    : {covered:,} ({100.0 * covered / size:.2f}% of image)\n"
            f"  first/last offset             : 0x{rows[0][0]:08x} / 0x{rows[-1][0]:08x} (span 0x{span:x})\n"
            f"  timing                        : read {t_read:.2f}s scan {t_scan:.2f}s write {t_write:.2f}s\n"
            f"  output                        : {'stdout' if args.stdout else args.out}"
            f" ({len(payload):,} B)",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
