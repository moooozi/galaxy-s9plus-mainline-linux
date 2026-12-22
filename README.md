# Linux on star2lte

This repository contains image and recovery tooling for Samsung star2lte
(SM-G965F). Current development focuses on a headless Debian image. Kernel and
uniLoader work lives in the separate [kernel repository](https://github.com/moooozi/galaxy-s9plus-kernel),
where the move to Debian kernel sources and arm64 configuration is in progress.
The Debian headless image consumes the published kernel packages and has a
manually dispatched signed release workflow.

[![checks](https://github.com/moooozi/galaxy-s9plus-mainline-linux/actions/workflows/build.yml/badge.svg)](https://github.com/moooozi/galaxy-s9plus-mainline-linux/actions/workflows/build.yml)

The [image pipeline notes](docs/08-image-pipelines.md) record Debian image
experiments. Previously documented Ubuntu mobile image workflows and their
upstream kernel builder have been retired; their documentation below is
historical. Building or flashing any image replaces data only when explicitly
requested and requires a matching BOOT, module set and working recovery.

## Verified hardware and remaining work

On the development SM-G965F, **Linux 7.3.1-s9plus booted successfully** with all
eight CPU cores, SSH, Plasma Wayland with Panfrost hardware compositing, FUSE
portals, automatic speaker-driver loading and Bluetooth controller startup.
Real panel sleep and corner-mask restoration are retained. The new standalone
image variants, SDDM configuration and GNOME Mobile session still need their own
physical-device tests; a successful build is not a hardware-validation result.

The port provides internal UFS storage, native display/touch, Wi-Fi, USB network
and serial console, battery/charging and CPU/GPU frequency control. The panel
is 1440x2960 at approximately 60 Hz; images initialize scale 3.

Experimental speaker playback and Bluetooth discovery were confirmed on the
installed system. Audio firmware and the Bluetooth address must come from the
owner's phone; see [provisioning](docs/03-installing.md#speaker-firmware-and-bluetooth-identity).
Microphones, headphones, call audio, cellular, cameras and suspend remain
unsupported or unverified. Bluetooth pairing/streaming, longer speaker testing,
sporadic Panfrost faults and warm-reboot reliability remain open.

## Source builds and reference

- [Image pipelines and local build entry points](docs/08-image-pipelines.md)
- [Single-shell image builder](image/mobile/README.md)
- [GNOME Mobile package sources](image/gnome-mobile/README.md)
- [Earlier kernel and Ubuntu 24.04 build procedure](docs/02-building.md)
- [Hardware](docs/01-hardware.md), [drivers](docs/04-drivers.md), [validation](docs/07-validation.md)
- [Panel sleep/wake repair](docs/panel-sleep-wake.md), [preserved fixes](docs/local-fixes.md)
- [Speaker support](experiments/audio/README.md), [Bluetooth support](experiments/bluetooth/README.md)

`src/` contains the port drivers and tested kernel configuration;
`bootloader/uniLoader/` wraps the kernel for Samsung's boot chain;
`device/` supplies phone configuration; `image/` builds root filesystems;
`scripts/flash/` contains verified TWRP/ADB flash helpers. `dist/` and `.build/`
are ignored local outputs. Optional tools remain under `extras/`.

Based on [SheroAbi's port](https://github.com/SheroAbi/galaxy-s9plus-mainline-linux)
and [uniLoader](https://github.com/ivoszbg/uniLoader), with the GNOME Mobile and
ztOS sources credited in their manifests. GPL-2.0-only for this port's kernel
code; third-party components retain their licenses. See [LICENSE](LICENSE) and
[THIRD-PARTY.md](THIRD-PARTY.md).
