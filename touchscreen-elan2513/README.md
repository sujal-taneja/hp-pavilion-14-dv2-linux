# touchscreen (`ELAN2513` / `04f3:2c80`)

gets the elan i2c-hid touchscreen (`ELAN2513`, `04f3:2c80` on `/dev/i2c-0` at `0x10`) working across cold boots and `s2idle` sleep/wake.

needs secure boot off (`mokutil --sb-state`), otherwise linux kernel lockdown ignores initrd acpi overrides.

## install

run this on a boot that doesn't already have an acpi override loaded:

```bash
sudo python3 build-acpi-override.py --output /boot/acpi_override.img
sudo cp grub/90-touchscreen-acpi.cfg /etc/default/grub.d/
sudo update-grub
sudo reboot
```

after rebooting, check that the override loaded and `hid-multitouch` bound:

```bash
journalctl -k -b | grep -iE 'ACPI:.*Override|ELAN2513|2C80'
```

you should see `ACPI: Table Upgrade: override [DSDT-HPQOEM-89F3]` and `hid-multitouch 0018:04F3:2C80`.

## how it works

the digitizer is alive at `/dev/i2c-0` `0x10` and answers raw hid descriptor reads fine when unbound. the problem is in hp's `SSDT5`: it attaches a power resource (`PTPL`) to `\_SB.PC00.I2C0.TPL1` with inverted polarity. when `i2c_hid_acpi` puts `TPL1` into `D0` to probe it, `PTPL._ON()` turns the chip off, the probe fails with `-121` (`nothing at this address`), and `PTPL._OFF()` turns it right back on.

we can't override `SSDT5` directly because all fifteen tables (`SSDT1`–`SSDT15`) share the exact same oem table id (`89F3    `), so an `SSDT5` override collides with `SSDT1`. `DSDT` is unique.

instead of decompiling and recompiling all 107k lines of `DSDT`, `build-acpi-override.py` patches 3 bytes straight in your factory `/sys/firmware/acpi/tables/DSDT`:

- renames `Device (TPL1)` to `Device (TPL2)` (1 byte). `TPL1` only appears once in `DSDT` and all internal aml references are relative, so `TPL2` keeps the exact same `_HID`, `_CID`, `_INI`, `_CRS`, `_DSM` and gpio irq while skipping `SSDT5`'s broken `PTPL` hook.
- bumps the `OEM Revision` header by `+1` so linux applies the override.
- fixes the 1-byte header checksum.

`90-touchscreen-acpi.cfg` sets `GRUB_EARLY_INITRD_LINUX_CUSTOM="acpi_override.img"`, so ubuntu's `update-grub` carries it across every future kernel update automatically.

## limits

- `dmesg` will log one harmless `Could not resolve symbol [\_SB.PC00.I2C0.TPL1], AE_NOT_FOUND` from `SSDT5` at boot (the same harmless error stock bios already logs for `TPD0`).
- if you update hp's bios later, roll back first and test stock in case hp fixed `PTPL`; otherwise re-run `build-acpi-override.py` against the new `DSDT`.

## rollback

```bash
sudo rm -f /etc/default/grub.d/90-touchscreen-acpi.cfg /boot/acpi_override.img
sudo update-grub
```
