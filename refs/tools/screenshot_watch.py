#!/usr/bin/env python3
"""screenshot_watch.py - watch a mounted Garmin nuvi volume for screenshots.

Why: the nüvi firmware writes screenshots to a FAT directory
(`0:/Screenshot/` on internal memory, `1:/Garmin/Screenshot/` on the card, see
findings/2026-12-30-screenshot-oracle.md).  This tool turns that directory into
a verification oracle: after any dashboard / page / custom-firmware change, take
a screenshot with the on-screen camera button, and this script reports the new
file with its exact name, size, sha256 and decoded pixel dimensions.  That
proves what was actually on the panel, with no owner photographing the screen.

Read-only on the device: nothing is written under --root.  Copies go to
--copy-to if requested.

Usage
  screenshot_watch.py --root /media/user/GARMIN --list
      show what is already in <root>/Screenshot and <root>/Garmin/Screenshot

  screenshot_watch.py --root /media/user/GARMIN --snapshot base.json
      record the current directory state (baseline)

  screenshot_watch.py --root /media/user/GARMIN --diff base.json
      one-shot: report files that are new/changed since the baseline

  screenshot_watch.py --root /media/user/GARMIN --watch --copy-to ./caps
      poll forever (default 2 s), print each new screenshot only once it is
      complete and its size has settled (so a half-written PNG is never
      reported), optionally copy

  add --json to any mode for one JSON object per line (machine readable).

Status: static-analysis-derived.  The firmware names files `<dir><n><ext>`
(`%s%d%s` + ".png", fw_all.bin @0x44c2e0/0x44c2a8) but the counter source is not
resolved in the image, so the first real capture is what pins down the actual
name.  Everything this script prints is measured from the device, never assumed.
"""

import argparse
import hashlib
import json
import os
import struct
import sys
import time

SUBDIRS = ("Screenshot", os.path.join("Garmin", "Screenshot"))


# --------------------------------------------------------------------------- #
# file metadata
# --------------------------------------------------------------------------- #
def png_header(head):
    """Return (w, h, bitdepth, colortype, interlace) from the first 33 bytes."""
    if len(head) < 33 or head[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", head[16:24])
    return (w, h, head[24], head[25], head[28])


def bmp_header(head):
    """Return (w, h, bpp) from the first 30 bytes of a BMP."""
    if len(head) < 30:
        return None
    bpp = struct.unpack_from("<H", head, 28)[0]
    w, h = struct.unpack_from("<ii", head, 18)
    return (w, h, bpp)


def describe(path):
    st = os.stat(path)
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        head = fh.read(33)
        h.update(head)
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        kind, dims = "png", png_header(head)
    elif head[:2] == b"BM":
        kind, dims = "bmp", bmp_header(head)
    else:
        kind, dims = "other", None
    rec = {
        "path": path,
        "name": os.path.basename(path),
        "size": st.st_size,
        "mtime": int(st.st_mtime),
        "sha256": h.hexdigest(),
        "format": kind,
    }
    if dims:
        if kind == "png":
            rec.update(width=dims[0], height=dims[1], bitdepth=dims[2],
                       colortype=dims[3], interlace=dims[4])
        else:
            rec.update(width=dims[0], height=dims[1], bpp=dims[2])
    return rec


# --------------------------------------------------------------------------- #
# scanning
# --------------------------------------------------------------------------- #
def is_complete(path):
    """True when a screenshot file is fully on the volume, not half written.

    PNG: walk the chunk list to IEND.  BMP: trust bfSize/biSizeImage when the
    writer set them, otherwise only require a size past the pixel offset.  An
    unknown format passes (nothing to check against).
    """
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            head = fh.read(33)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                off = 8
                fh.seek(off)
                while off + 8 <= size:
                    hdr = fh.read(8)
                    if len(hdr) < 8:
                        return False
                    n = struct.unpack(">I", hdr[:4])[0]
                    kind = hdr[4:8]
                    off += 12 + n
                    if kind == b"IEND":
                        return True
                    if n > size or off > size:
                        return False
                    fh.seek(off)
                return False
            if head[:2] == b"BM":
                bf_size = struct.unpack_from("<I", head, 2)[0]
                off_bits = struct.unpack_from("<I", head, 10)[0]
                if bf_size:
                    return bf_size == size
                return size >= off_bits > 0
            return True
    except OSError:
        return False

def scan(roots):
    """Yield metadata records for every file in every Screenshot dir."""
    seen = set()
    for root in roots:
        for sub in SUBDIRS:
            d = os.path.join(root, sub)
            if not os.path.isdir(d):
                continue
            try:
                names = sorted(os.listdir(d))
            except OSError as exc:
                print("# cannot list %s: %s" % (d, exc), file=sys.stderr)
                continue
            for name in names:
                p = os.path.join(d, name)
                if not os.path.isfile(p):
                    continue
                key = os.path.realpath(p)
                if key in seen:
                    continue
                seen.add(key)
                try:
                    yield describe(p)
                except OSError as exc:
                    print("# cannot read %s: %s" % (p, exc), file=sys.stderr)


def emit(rec, as_json, label=""):
    if as_json:
        out = dict(rec)
        if label:
            out["event"] = label
        print(json.dumps(out, sort_keys=True), flush=True)
        return
    dims = "%dx%d" % (rec["width"], rec["height"]) if "width" in rec else "?"
    print("%s  %-28s %9d B  %s  %s  %s"
          % (label or "FILE", rec["name"], rec["size"], rec["format"], dims,
             rec["sha256"][:16]), flush=True)


def key_of(rec):
    """Identity of a file for diffing: name + size + mtime."""
    return "%s|%d|%d" % (rec["name"], rec["size"], rec["mtime"])


def load_baseline(path):
    with open(path) as fh:
        blob = json.load(fh)
    if isinstance(blob, dict):
        blob = blob.get("files", [])
    return {key_of(r): r for r in blob}


def save_baseline(path, records):
    blob = {"tool": "screenshot_watch.py", "taken": int(time.time()),
            "files": list(records)}
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(blob, fh, indent=2, sort_keys=True)
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# modes
# --------------------------------------------------------------------------- #
def mode_list(args):
    n = 0
    for rec in scan(args.root):
        emit(rec, args.json, "FILE")
        n += 1
    if not args.json:
        print("# %d file(s) in %s" % (n, ", ".join(
            os.path.join(r, s) for r in args.root for s in SUBDIRS)))


def mode_snapshot(args):
    recs = list(scan(args.root))
    save_baseline(args.snapshot, recs)
    if not args.json:
        print("# baseline written: %s (%d file(s))" % (args.snapshot, len(recs)))
    else:
        print(json.dumps({"event": "baseline", "path": args.snapshot,
                          "count": len(recs)}, sort_keys=True))


def mode_diff(args, base, quiet=False):
    new = []
    for rec in scan(args.root):
        if key_of(rec) in base:
            continue
        new.append(rec)
        if not quiet:
            emit(rec, args.json, "NEW")
        if args.copy_to:
            os.makedirs(args.copy_to, exist_ok=True)
            dst = os.path.join(args.copy_to, rec["name"])
            if not os.path.exists(dst):
                with open(rec["path"], "rb") as src, open(dst, "wb") as out:
                    out.write(src.read())
    return new


def mode_watch(args):
    base = {}
    if args.diff:
        base = load_baseline(args.diff)
        # seed with whatever exists now so the first poll only reports the new one
        for rec in scan(args.root):
            base.setdefault(key_of(rec), rec)
        if args.snapshot:
            save_baseline(args.snapshot, list(scan(args.root)))
    else:
        if args.snapshot:
            seed = list(scan(args.root))
            save_baseline(args.snapshot, seed)
        else:
            seed = []
        for rec in (seed or scan(args.root)):
            base[key_of(rec)] = rec

    if not args.json:
        print("# watching %s every %.1fs (Ctrl-C to stop)"
              % (", ".join(args.root), args.interval), flush=True)

    pending = {}      # path -> [size, size_first_seen, identical_polls]
    count = 0
    try:
        while True:
            live = {}
            for rec in scan(args.root):
                live[key_of(rec)] = rec
            for path in [p for p in pending if p not in
                         {r["path"] for r in live.values()}]:
                pending.pop(path, None)
            for k, rec in live.items():
                if k in base:
                    continue
                now = time.time()
                prev = pending.get(rec["path"])
                if prev is None or prev[0] != rec["size"]:
                    pending[rec["path"]] = [rec["size"], now, 1]
                    continue
                prev[2] += 1
                if prev[2] < 2 or now - prev[1] < args.settle:
                    continue
                if not is_complete(rec["path"]):
                    continue      # truncated PNG/BMP: keep waiting
                pending.pop(rec["path"], None)
                base[k] = rec
                count += 1
                emit(rec, args.json, "NEW")
                if args.copy_to:
                    os.makedirs(args.copy_to, exist_ok=True)
                    dst = os.path.join(args.copy_to, rec["name"])
                    if not os.path.exists(dst):
                        with open(rec["path"], "rb") as src, open(dst, "wb") as out:
                            out.write(src.read())
            time.sleep(args.interval)
    except KeyboardInterrupt:
        if not args.json:
            print("# stopped after %d new screenshot(s)" % count)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Report screenshots a Garmin device writes to its FAT "
                    "volume (verification oracle).",
        epilog="Firmware writer: fw_all.bin @0x44c1b0 formats "
               "'%s%d%s' with '0:/Screenshot/' (internal) or "
               "'1:/Garmin/Screenshot/' (card) and '.png'.")
    ap.add_argument("--root", action="append", required=True, metavar="DIR",
                    help="mount point of a Garmin volume (internal or card); "
                         "repeat for both")
    ap.add_argument("--list", action="store_true",
                    help="print what is already there and exit")
    ap.add_argument("--snapshot", metavar="JSON",
                    help="write a baseline of the current state")
    ap.add_argument("--diff", metavar="JSON",
                    help="one-shot: report files new since this baseline")
    ap.add_argument("--watch", action="store_true",
                    help="poll forever and report new screenshots")
    ap.add_argument("--once", action="store_true",
                    help="one scan, then exit (same output as --list)")
    ap.add_argument("--interval", type=float, default=2.0,
                    help="poll interval seconds (default 2.0)")
    ap.add_argument("--settle", type=float, default=1.0,
                    help="seconds a new file must be complete and its size stable (default 1.0)")
    ap.add_argument("--copy-to", metavar="DIR",
                    help="copy each new screenshot into DIR (evidence stash)")
    ap.add_argument("--json", action="store_true", help="one JSON object per line")
    args = ap.parse_args(argv)

    roots = [os.path.abspath(r) for r in args.root]
    missing = [r for r in roots if not os.path.isdir(r)]
    if missing:
        ap.error("not a directory: %s" % ", ".join(missing))
    found = [os.path.join(r, s) for r in roots for s in SUBDIRS
             if os.path.isdir(os.path.join(r, s))]
    if not found and not args.json:
        print("# warning: no Screenshot directory yet under %s "
              "(take one screenshot first; the firmware creates it)"
              % ", ".join(roots), file=sys.stderr)

    if args.list or args.once:
        mode_list(args)
    elif args.watch:
        mode_watch(args)          # honours --diff as the baseline
    elif args.diff:
        new = mode_diff(args, load_baseline(args.diff))
        if args.json:
            print(json.dumps({"event": "summary", "new": len(new)},
                             sort_keys=True))
        elif not new:
            print("# no new screenshots since %s" % args.diff)
    elif args.snapshot:
        mode_snapshot(args)
    else:
        ap.error("choose one of --list/--once, --snapshot, --diff or --watch")


if __name__ == "__main__":
    main()
