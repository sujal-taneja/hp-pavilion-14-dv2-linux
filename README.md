# hp-pavilion-14-dv2-linux

fixes for the elan fingerprint reader and touchscreen on an hp pavilion 14-dv2xxx running ubuntu 26.04 (kernel 7.0, bios `F.12`, sku `6K9C5PA#ACJ`).

neither worked out of the box. both do now, across reboots and sleep.

| hardware | id | what was wrong | fix |
| --- | --- | --- | --- |
| fingerprint reader | `04f3:0c00` (`ELAN:ARM-M4`) | missing from stock `libfprint`; community `elanmoc2` branch crashes `fprintd` on retries | [fingerprint-elan-04f3-0c00](fingerprint-elan-04f3-0c00/) |
| touchscreen | `ELAN2513` / `04f3:2c80` | bios `SSDT5` flips its power rail backwards during `i2c_hid_acpi` probe | [touchscreen-elan2513](touchscreen-elan2513/) |

## files

| path | what's in it |
| --- | --- |
| `fingerprint-elan-04f3-0c00/patches/elanmoc2-crash-fixes.patch` | fixes the `GError` double-free and double-report segfault in `elanmoc2.c` |
| `fingerprint-elan-04f3-0c00/udev/60-elan-fprint-no-autosuspend.rules` | keeps usb autosuspend off so the reader doesn't reset mid-scan |
| `fingerprint-elan-04f3-0c00/systemd/restart-fprintd-after-suspend.service` | restarts `fprintd` after sleep or hibernate |
| `touchscreen-elan2513/build-acpi-override.py` | applies a 3-byte patch to your live `DSDT` and packs `/boot/acpi_override.img` |
| `touchscreen-elan2513/grub/90-touchscreen-acpi.cfg` | tells grub to load `acpi_override.img` on every kernel update |

no binaries or bios dumps are checked in here. both fixes live outside apt-managed files (`/usr/local/lib`, `/etc/default/grub.d`, `/boot/acpi_override.img`) so normal system updates don't overwrite them, and both are easy to undo.

## limits

- tested on one laptop (`6K9C5PA#ACJ`, bios `F.12`, ubuntu 26.04). other 14-dv2xxx boards are likely similar, but check your own `lsusb` and `DSDT` before running anything.
- the touchscreen override needs secure boot off (`mokutil --sb-state`), since linux kernel lockdown blocks initrd acpi overrides.
- if hp releases a newer bios, test stock first before rebuilding the acpi override.

## credits

fingerprint driver work is based on davide depau's [`elanmoc2`](https://gitlab.freedesktop.org/depau/libfprint/-/tree/elanmoc2) branch of `libfprint`.
