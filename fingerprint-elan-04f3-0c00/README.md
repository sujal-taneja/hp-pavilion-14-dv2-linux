# fingerprint (`04f3:0c00`)

gets the elan match-on-chip sensor (`04f3:0c00`, `ELAN:ARM-M4`) working with `fprintd`, login, lock screen and `sudo`.

stock ubuntu `libfprint` doesn't recognize `04f3:0c00`. davide depau's [`elanmoc2`](https://gitlab.freedesktop.org/depau/libfprint/-/tree/elanmoc2) branch does, but `fprintd` crashes whenever a finger doesn't match or retries. the patch here fixes those crashes.

## install

install the build deps:

```bash
sudo apt update
sudo apt install -y git meson ninja-build build-essential pkg-config \
  libglib2.0-dev libgusb-dev libnss3-dev libpixman-1-dev \
  libcairo2-dev libssl-dev libgudev-1.0-dev fprintd libpam-fprintd
```

clone `elanmoc2`, apply the patch, build and install to `/usr/local`:

```bash
mkdir -p ~/.local/src
git clone --depth 1 -b elanmoc2 https://gitlab.freedesktop.org/depau/libfprint.git ~/.local/src/libfprint-elanmoc2
git -C ~/.local/src/libfprint-elanmoc2 apply "$(pwd)/patches/elanmoc2-crash-fixes.patch"

cd ~/.local/src/libfprint-elanmoc2
meson setup builddir \
  -Ddrivers=elanmoc2 \
  -Ddoc=false \
  -Dinstalled-tests=false \
  -Dintrospection=false \
  -Dgtk-examples=false \
  -Dudev_rules=disabled \
  -Dudev_hwdb=disabled
ninja -C builddir
sudo ninja -C builddir install
sudo ldconfig
```

ubuntu loads `/usr/local/lib/x86_64-linux-gnu` before `/usr/lib/x86_64-linux-gnu`, so `fprintd` picks up the patched `libfprint-2.so.2` without touching apt packages.

add the udev rule (stops usb autosuspend from resetting the reader mid-scan) and the suspend hook:

```bash
sudo cp udev/60-elan-fprint-no-autosuspend.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger --attr-match=idVendor=04f3 --attr-match=idProduct=0c00

sudo cp systemd/restart-fprintd-after-suspend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable restart-fprintd-after-suspend.service
sudo systemctl restart fprintd
```

enroll a finger and make sure verify works before turning on pam:

```bash
fprintd-list "$USER"
fprintd-enroll
fprintd-verify

sudo pam-auth-update --enable fprintd
# optional: give yourself 3 tries instead of 1 before sudo asks for a password
sudo sed -i 's/pam_fprintd\.so max-tries=1/pam_fprintd.so max-tries=3/' /etc/pam.d/common-auth
```

## what the patch fixes

tested against `depau/libfprint` `elanmoc2` commit `11f0316d069cc90c154c8cb0e46478388c5e2a74`.

- passes `g_steal_pointer (error)` instead of `*error` to `fpi_device_identify_report()` and `fpi_device_verify_report()`, and sets `FPI_MATCH_ERROR` when `*error != NULL`. fixes `free(): invalid pointer` (`SIGABRT`).
- finishes the identify/verify state machine (`elanmoc2_identify_verify_complete()` + `fpi_ssm_mark_completed()`) on retryable errors instead of jumping back to `IDENTIFY_IDENTIFY`. fixes `assertion 'data->result_reported == FALSE' failed` (`SIGSEGV`).

## limits & quirks

- single-print delete isn't supported by this chip.
- **only enroll distinct physical fingers.** enrolling the same finger in a second slot triggers `ENROLL_WIPE_SENSOR`, which wipes chip flash while leaving old entries in `/var/lib/fprint/$USER` so nothing matches anymore.
- if you dual-boot windows, windows hello shares the same on-chip flash. changing prints there can overwrite ubuntu's slots.
- on a cold boot, unlocking with a fingerprint can't decrypt `login.keyring`, so gnome will ask for your password once. lock screen unlocks don't.

if prints ever get out of sync, wipe both sides and re-enroll:

```bash
sudo systemctl stop fprintd
sudo rm -rf "/var/lib/fprint/$USER"
sudo ~/.local/src/libfprint-elanmoc2/builddir/examples/clear-storage
sudo systemctl start fprintd
fprintd-enroll
```

## rollback

```bash
sudo ninja -C ~/.local/src/libfprint-elanmoc2/builddir uninstall
sudo ldconfig
sudo rm -f /etc/udev/rules.d/60-elan-fprint-no-autosuspend.rules
sudo systemctl disable --now restart-fprintd-after-suspend.service
sudo rm -f /etc/systemd/system/restart-fprintd-after-suspend.service
sudo systemctl daemon-reload
sudo systemctl restart fprintd
```
