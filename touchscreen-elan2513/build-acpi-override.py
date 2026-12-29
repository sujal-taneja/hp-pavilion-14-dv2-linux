#!/usr/bin/env python3
"""
Build an uncompressed initrd cpio archive (/boot/acpi_override.img) containing
a minimal 3-byte binary patch to the HP Pavilion 14-dv2xxx factory DSDT:

  1. Device (TPL1) -> Device (TPL2)  (bypasses SSDT5's inverted PTPL power hook)
  2. OEM Revision  += 1              (triggers Linux CONFIG_ACPI_TABLE_UPGRADE)
  3. Header checksum updated         (keeps sum(DSDT) % 256 == 0)

Run on a boot WITHOUT an existing DSDT override active (or pass --input).
"""

import argparse
import os
import struct
import subprocess
import sys
import tempfile


def main() -> int:
    parser = argparse.ArgumentParser(description="Build HP Pavilion 14-dv2xxx DSDT override cpio")
    parser.add_argument("--input", default="/sys/firmware/acpi/tables/DSDT", help="Source factory DSDT binary")
    parser.add_argument("--output", default="/boot/acpi_override.img", help="Destination uncompressed cpio image")
    args = parser.parse_args()

    raw = bytearray(open(args.input, "rb").read())
    if raw[:4] != b"DSDT":
        sys.exit(f"Error: {args.input} does not start with DSDT signature")
    if sum(raw) % 256 != 0:
        sys.exit("Error: Input DSDT checksum is invalid")

    off = raw.find(b"TPL1")
    if off == -1:
        sys.exit("Error: Device (TPL1) not found (is an override already loaded?)")
    if raw.find(b"TPL1", off + 1) != -1:
        sys.exit("Error: Multiple occurrences of TPL1 found; refusing to binary-patch blindly")
    if b"TPL2" in raw:
        sys.exit("Error: TPL2 already exists in DSDT; refusing to collide")
    # Verify AML DeviceOp (0x5B 0x82) precedes TPL1 (2-byte PkgLength in between)
    if raw[off - 4 : off - 2] != b"\x5b\x82":
        sys.exit(f"Error: Expected AML DeviceOp (5b 82) before TPL1 at offset {hex(off)}, got {raw[off-4:off].hex()}")

    # 1. Rename TPL1 -> TPL2 (1 byte)
    raw[off + 3] = ord("2")

    # 2. Bump OEM Revision (4-byte little-endian uint32 at offset 24)
    old_rev = struct.unpack("<I", raw[24:28])[0]
    new_rev = old_rev + 1
    raw[24:28] = struct.pack("<I", new_rev)

    # 3. Recompute 1-byte ACPI checksum at offset 9
    raw[9] = 0
    raw[9] = (-sum(raw)) % 256
    assert sum(raw) % 256 == 0

    with tempfile.TemporaryDirectory() as tmpdir:
        acpi_dir = os.path.join(tmpdir, "kernel", "firmware", "acpi")
        os.makedirs(acpi_dir)
        dsdt_out = os.path.join(acpi_dir, "dsdt.aml")
        with open(dsdt_out, "wb") as f:
            f.write(raw)

        proc = subprocess.run(
            ["cpio", "-H", "newc", "--create", "--quiet"],
            input=b"kernel\nkernel/firmware\nkernel/firmware/acpi\nkernel/firmware/acpi/dsdt.aml\n",
            capture_output=True,
            cwd=tmpdir,
            check=True,
        )
        with open(args.output, "wb") as f:
            f.write(proc.stdout)
        os.chmod(args.output, 0o644)

    print(
        f"Built {args.output} ({os.path.getsize(args.output)} bytes): "
        f"TPL1->TPL2 at {hex(off)}, OEM Rev {hex(old_rev)}->{hex(new_rev)}, checksum {hex(raw[9])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
