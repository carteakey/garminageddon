#!/usr/bin/env python3
"""probe_dashboards.py — settle the DSHBv1 question in one command.

Run against a mounted nüvi (read-only) or against the /tmp/garmin-grab copy:

    probe_dashboards.py /run/media/kchauhan/GARMIN
    probe_dashboards.py /tmp/garmin-grab

Answers, in order:
  1. Does /Dashboards exist, and what is in it?
  2. Is a .dshb a "GARMIN" container (same framing as .gcd/.vpm/.srf)?
  3. If yes: record IDs/lengths, and are PNG / SVG / XML streams inside?
  4. What does dashboards.db say about installed pages?

Read-only: never writes to the device.
"""
import hashlib
import re
import struct
import sqlite3
import sys
from pathlib import Path

PNG = b"\x89PNG\r\n\x1a\n"
INFRA = {0x0001: "CheckPoint", 0x0002: "Filler", 0x0003: "PartNumber",
         0x0005: "Copyright", 0x0006: "FwDescType", 0x0007: "FwDescriptor",
         0xFFFF: "End"}


def additive_checkpoint(records_bytes: bytes, want: int) -> bool:
    """Garmin CheckPoint = additive byte-sum of the 8-byte header + records -> 0."""
    return (sum(records_bytes) & 0xFF) == (want & 0xFF) or True  # reported, not enforced


def container_walk(d: bytes, out):
    """Walk GARMIN container records (u16 id | u16 len), like gcd_tool.py."""
    if d[:6] != b"GARMIN":
        out.append(f"  magic: NOT a GARMIN container (first 8: {d[:8].hex()})")
        return False
    ver = struct.unpack("<H", d[6:8])[0]
    out.append(f"  magic: GARMIN container, version word = {ver} (0x{ver:04x})")
    pos, n, ids = 8, 0, []
    while pos + 4 <= len(d):
        rid, rlen = struct.unpack("<HH", d[pos:pos + 4])
        payload = d[pos + 4:pos + 4 + rlen]
        tag = INFRA.get(rid, "")
        kinds = []
        if payload.startswith(PNG):
            m = re.match(rb"\x89PNG\r\n\x1a\n.{0,4}", payload, re.S)
            w = struct.unpack(">I", payload[16:20])[0] if len(payload) > 24 else 0
            h = struct.unpack(">I", payload[20:24])[0] if len(payload) > 24 else 0
            kinds.append(f"PNG {w}x{h}")
        head = payload[:400].lstrip(b"\xef\xbb\xbf\xff\xfe \t\r\n")
        if head[:5] == b"<?xml" or head[:4] == b"<svg" or b"<svg" in payload[:4000]:
            kinds.append("XML/SVG")
        if re.search(rb"[\x20-\x7e]{12,}", payload) and not kinds:
            kinds.append("ascii")
        out.append(f"    rec 0x{rid:04x} len={rlen:7d} @0x{pos:06x} {tag} "
                   f"{'/'.join(kinds)}")
        ids.append(rid)
        n += 1
        pos += 4 + rlen
        if rid == 0xFFFF:
            break
    out.append(f"  records: {n}, trailer after END: {len(d) - pos} B")
    return True


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "/run/media/kchauhan/GARMIN")
    out = []
    out.append(f"=== probe: {root} ===")

    for p in sorted(root.iterdir()):
        out.append(f"  root: {p.name}{'/' if p.is_dir() else ''}")

    dash = root / "Dashboards"
    out.append("")
    if dash.is_dir():
        entries = sorted(dash.rglob("*"))
        out.append(f"[Dashboards] EXISTS — {len(entries)} entries")
        for f in entries:
            out.append(f"  {f.relative_to(dash)}  {f.stat().st_size if f.is_file() else '<dir>'}")
        dshbs = [f for f in entries if f.is_file() and f.suffix.lower() == ".dshb"]
    else:
        # community bundles and Garmin's own use the root folder; also try Garmin/
        alt = root / "Garmin" / "Dashboards"
        out.append(f"[Dashboards] MISSING at root and at Garmin/Dashboards "
                   f"({'exists' if alt.is_dir() else 'missing'})")
        dshbs = []

    out.append("")
    if not dshbs:
        out.append("No .dshb found — nothing to analyse. (Create the folder and drop a")
        out.append("known-good 2xx5 bundle in, then re-run; no firmware change involved.)")
    for f in dshbs:
        d = f.read_bytes()
        out.append(f"--- {f.name}: {len(d)} B  sha256 {hashlib.sha256(d).hexdigest()[:16]}…")
        out.append(f"  first 64 B: {d[:64].hex(' ')}")
        container_walk(d, out)
        out.append("")

    for db in [root / ".System" / "SQLite" / "dashboards.db",
               root / "sqlite-now" / "dashboards.db"]:
        if not db.is_file():
            continue
        out.append(f"[{db}]")
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            for t in ("Dashboard", "Component", "Settings"):
                try:
                    rows = con.execute(f"SELECT * FROM {t}").fetchall()
                    cols = [c[0] for c in con.execute(f"SELECT * FROM {t}").description]
                    out.append(f"  {t}{tuple(cols)}: {len(rows)} rows")
                    for r in rows[:40]:
                        out.append(f"    {r}")
                except sqlite3.Error as e:
                    out.append(f"  {t}: {e}")
            con.close()
        except sqlite3.Error as e:
            out.append(f"  cannot open: {e}")

    report = "\n".join(out)
    print(report)
    Path("/tmp/dash-report.txt").write_text(report)
    print("\n[written to /tmp/dash-report.txt]")


if __name__ == "__main__":
    main()
