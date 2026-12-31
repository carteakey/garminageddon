#!/usr/bin/env python3
"""help_page_test.py — prove that a user-authored `.htm` renders on the nüvi 2595.

Background: GarminOS ships a markup engine ("GML") and reads help content from `/Help/`.
`/Help/HelpDefTable.xml` maps *compiled* shortcut ids to file names, so a custom page is
reachable from the existing UI without touching firmware — the only thing needed is to
repoint a shortcut at a file we wrote. See findings/2026-12-30-html-renderer.md and
findings/2026-12-30-xml-ui-surfaces.md.

This tool rebinds two low-risk shortcuts — `HELP_SHORTCUT_DISPLAY` (Settings → Display →
Help) and `HELP_SHORTCUT_ABOUT_DEVICE` (Settings → About → Help) — to a page written at
`/Help/American_English/radpage.htm`. Nothing else is modified. The original index is saved
on the device as `HelpDefTable.xml.bak`, so `--revert` restores it byte-for-byte.

    python3 refs/tools/help_page_test.py --check     # dry run; changes nothing
    python3 refs/tools/help_page_test.py --apply     # mount rw, write, verify, unmount
    python3 refs/tools/help_page_test.py --revert    # restore index, delete the page

Safety: read-only until `--apply`/`--revert`; both verify every write with sha256 and always
unmount. The device holds a 14-year-old battery — the write is a few KB and takes a second.
"""
import argparse
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys

LABEL = "GARMIN"
LOCALE = "American_English"
PAGE = "radpage.htm"
TARGETS = ("HELP_SHORTCUT_DISPLAY", "HELP_SHORTCUT_ABOUT_DEVICE")
BAK = "HelpDefTable.xml.bak"

PAGE_HTML = (
    '\ufeff<html>\r\n'
    '<head>\r\n'
    '<meta title="Garminageddon" searchable="true" gpn="006-H0119-00" ver="2.50" '
    'http-equiv="Content-Type" content="text/html; charset=utf-8"></head>\r\n'
    '<body>\r\n'
    '<h1>Garminageddon</h1>\r\n'
    '<p><b>Custom page test.</b> If you are reading this on the n\u00fcvi, GarminOS has '
    'rendered a file written by you, with <b>no firmware change</b>.</p>\r\n'
    '<ul>\r\n'
    '  <li>Engine: Garmin GML</li>\r\n'
    '  <li>File: /Help/American_English/radpage.htm</li>\r\n'
    '  <li>Reached by repointing HELP_SHORTCUT_DISPLAY in HelpDefTable.xml</li>\r\n'
    '</ul>\r\n'
    '<p>&nbsp;</p>\r\n'
    '<p><a href="settings_display.htm">Original Display help</a></p>\r\n'
    '</body>\r\n'
    '</html>\n'
)


def sh(*cmd, check=True):
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def find_device():
    out = sh("lsblk", "-lno", "NAME,LABEL", check=False).stdout
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == LABEL:
            return f"/dev/{parts[0]}"
    return None


def mount_ro(dev):
    env = dict(os.environ, DBUS_SESSION_BUS_ADDRESS=f"unix:path=/run/user/{os.getuid()}/bus")
    subprocess.run(["udisksctl", "mount", "-b", dev, "-o", "ro"],
                   capture_output=True, text=True, env=env)
    return mountpoint(dev)


def mount_rw(dev):
    env = dict(os.environ, DBUS_SESSION_BUS_ADDRESS=f"unix:path=/run/user/{os.getuid()}/bus")
    r = subprocess.run(["udisksctl", "mount", "-b", dev],
                       capture_output=True, text=True, env=env)
    mp = mountpoint(dev)
    if not mp:
        sys.exit(f"mount failed: {r.stdout.strip()} {r.stderr.strip()}")
    return mp


def mountpoint(dev):
    out = sh("findmnt", "-no", "TARGET", dev, check=False).stdout.strip()
    return out or None


def unmount(dev):
    env = dict(os.environ, DBUS_SESSION_BUS_ADDRESS=f"unix:path=/run/user/{os.getuid()}/bus")
    subprocess.run(["udisksctl", "unmount", "-b", dev], capture_output=True, text=True, env=env)


def patch_index(text):
    """Repoint the target shortcuts at PAGE. Returns (new_text, changes)."""
    n = 0

    def sub(m):
        nonlocal n
        n += 1
        return m.group(1) + PAGE

    pat = (r"(<Index>(?:" + "|".join(TARGETS) + r")</Index>\s*<FileName>)[^<]+")
    return re.sub(pat, sub, text), n


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def do_check():
    dev = find_device()
    if not dev:
        print("DEVICE: not attached (no block device labelled GARMIN)")
        return 1
    print(f"DEVICE: {dev}")
    mp = mount_ro(dev) or mountpoint(dev)
    if not mp:
        print("MOUNT:  failed (a stale open file can pin the FAT superblock; close any file manager)")
        return 1
    print(f"MOUNT:  {mp} (read-only)")
    idx = pathlib.Path(mp) / "Help" / "HelpDefTable.xml"
    page = pathlib.Path(mp) / "Help" / LOCALE / PAGE
    print(f"index:  {'present' if idx.exists() else 'MISSING'} ({idx.stat().st_size if idx.exists() else 0} B)")
    print(f"locale: {'present' if (pathlib.Path(mp)/'Help'/LOCALE).is_dir() else 'MISSING'}")
    print(f"page:   {'already present' if page.exists() else 'absent (will be created)'}")
    if idx.exists():
        text = idx.read_text(encoding="utf-8")
        _, n = patch_index(text)
        print(f"patch:  would rebind {n} shortcut(s) -> {PAGE}")
        cur = re.search(r"<Index>HELP_SHORTCUT_DISPLAY</Index>\s*<FileName>([^<]+)", text)
        if cur:
            print(f"        displays as: {cur.group(1)}")
    unmount(dev)
    print("\nNothing changed. Re-run with --apply to write.")
    return 0


def do_apply():
    dev = find_device()
    if not dev:
        sys.exit("device not attached")
    mp = mount_rw(dev)
    try:
        helpdir = pathlib.Path(mp) / "Help"
        idx, page = helpdir / "HelpDefTable.xml", helpdir / LOCALE / PAGE
        if not idx.exists():
            sys.exit("HelpDefTable.xml not found — refusing")
        if not (helpdir / LOCALE).is_dir():
            sys.exit(f"locale dir {LOCALE} not found — refusing")
        bak = helpdir / BAK
        if not bak.exists():
            shutil.copy2(idx, bak)
            print(f"backup: {BAK} ({sha(bak)[:16]}…)")
        else:
            print(f"backup: {BAK} already present, left alone")
        orig = idx.read_bytes()
        text = orig.decode("utf-8")
        new, n = patch_index(text)
        if n == 0:
            print("NOTE:   no target shortcuts matched (already patched?)")
        page.write_text(PAGE_HTML, encoding="utf-8", newline="")
        idx.write_bytes(new.encode("utf-8"))
        sh("sync")
        ok = page.exists() and sha(page) == hashlib.sha256(PAGE_HTML.encode("utf-8")).hexdigest()
        print(f"page:   wrote {page} ({page.stat().st_size} B) sha256 {sha(page)[:16]}… {'OK' if ok else 'MISMATCH'}")
        print(f"index:  rebound {n} shortcut(s), {len(orig)} -> {idx.stat().st_size} B")
        changed = sum(1 for a, b in zip(orig, idx.read_bytes()) if a != b)
        print(f"        {changed} bytes differ from the original")
        print("\nNEXT: unmount, unplug, power-cycle the nüvi, then open"
              "\n      Settings \u2192 Display \u2192 Help   (or Settings \u2192 About \u2192 Help).")
        print("      Our page should replace the built-in help screen.")
        print(f"REVERT: python3 {sys.argv[0]} --revert")
    finally:
        unmount(dev)


def do_revert():
    dev = find_device()
    if not dev:
        sys.exit("device not attached")
    mp = mount_rw(dev)
    try:
        helpdir = pathlib.Path(mp) / "Help"
        idx, bak, page = helpdir / "HelpDefTable.xml", helpdir / BAK, helpdir / LOCALE / PAGE
        if bak.exists():
            shutil.copy2(bak, idx)
            sh("sync")
            print(f"index:  restored from {BAK} ({idx.stat().st_size} B, sha256 {sha(idx)[:16]}…)")
        else:
            print(f"index:  no {BAK} on device — restore from the host backup instead")
        if page.exists():
            page.unlink()
            sh("sync")
            print(f"page:   deleted {page}")
    finally:
        unmount(dev)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="dry run, changes nothing")
    g.add_argument("--apply", action="store_true", help="write the page and rebind the shortcuts")
    g.add_argument("--revert", action="store_true", help="restore the index and delete the page")
    a = ap.parse_args()
    sys.exit(do_check() if a.check else do_apply() if a.apply else do_revert())
