# Debian and Nura images

The `distribution-images.yml` workflow builds three images with the shared
`linux-s9plus` kernel:

| Image | System | Interface |
| --- | --- | --- |
| `debian-headless` | Debian 13 | None |
| `postmarketos-plasma` | Nura v26.12 / Alpine v3.25 | Plasma Mobile |
| `postmarketos-gnome-mobile` | Nura v26.12 / Alpine v3.25 | GNOME Mobile |

The Debian image is bootstrapped directly with debootstrap's default base and
installs the Debian installer’s Standard system utilities and SSH server tasks.
APT follows its normal recommendations, including AppArmor from the S9+ kernel
package. NetworkManager and the S9+ headless services provide handset
networking and setup.

Nura was previously called postmarketOS; the existing image IDs retain that name.
There is no Phosh image. `image/postmarketos/upstream.json` pins upstream
pmbootstrap and pmaports commits; the build delegates recursive UI recommendations
and provider selection to pmbootstrap and records both the inputs and installed
packages. A small S9+ integration layer is still necessary for this kernel,
firmware, BOOT format, USB gadget, charging and hardware services. The rootfs
assembly and packaging remain our S9+ builder; this does not run the complete
pmbootstrap install process. The build selects the PipeWire audio provider. It
masks Nura's USB mode service because the S9+ gadget provides the console and
networking. The pinned upstream commits make this build repeatable, and require
an intentional update when adopting a later Nura release.

## First boot and access

Nura GUI images contain no pre-created login account or shared password. GNOME
Mobile uses GDM and GNOME Initial Setup; Plasma Mobile uses Plasma Setup, followed
by its normal welcome experience. Complete the graphical setup to create an
account and select the available regional settings. The graphical setup and
subsequent login still require testing on the S9+; no hardware validation is
implied by a successful image build.

The USB gadget offers a serial console and USB networking at 172.16.42.2; the
existing host profile uses 172.16.42.1. SSH host keys are generated on the
phone. SSH login requires the account created by graphical setup; TWRP remains
available for recovery if the display or networking fails. The offline
`configure-image.py` account preconfiguration is for Debian headless images,
not the Nura GUI images.

Debian starts `sshd`, uses DHCP on LAN and advertises `s9plus.local` via mDNS.
Debian uses systemd's `x-systemd.growfs` mount option to grow the root
filesystem to fill the existing USERDATA partition. Systemd checks at boot
and does nothing when the filesystem already fills the partition.
An unconfigured image uses `debian` / `debian` and requires a password change
on first login. Public-key account configuration is available before flashing:

```sh
zstd -d s9plus-rootfs.img.zst
python3 scripts/images/configure-image.py s9plus-rootfs.img \\
  --user alice --ssh-public-key ~/.ssh/id_ed25519.pub
```

Preconfiguration changes the image checksum; regenerate SHA256SUMS before using
it. Account password data, if configured, is removed after successful setup.

## Headless controls

Debian blanks the panel after userspace starts and leaves the GPU driver bound;
runtime power management can power down the idle GPU. Its
status service lights the notification LED red while waiting for USB Ethernet
and SSH; once both are available it changes to green for five seconds and then
turns off. A short power-button press shows green for five seconds when USB and
SSH are ready. Holding the button for two seconds requests an orderly poweroff.
During poweroff a framebuffer message can use the display without the GPU.
This does not change the ordinary boot path when power is connected.

The RGB LED requires a kernel with the MAX77705 LED driver and S9+ LED device
tree entries. The display, LED and button behavior should be validated on the
phone; connector state alone is not a measurement of display power.

The headless image blacklists the 3D GPU modules (`panfrost`, `s9p_g3d_pd`,
`s9p_g3d`) by default through `/etc/modprobe.d/s9plus-headless-gpu.conf`, which
stops udev modalias autoloading. The display controller (DECON) and bootloader
framebuffer driver are built into the kernel, so panel blanking and shutdown
feedback remain available. Removing or editing that file re-enables the GPU
persistently. Boot with the kernel command line argument `s9plus.gpu=1` to run
`s9plus-gpu-override.service`, which loads the three modules explicitly, where
the boot command line permits extra arguments; the current kernel forces its
built-in command line. Explicit `modprobe` of the modules also bypasses the
blacklist.

## Battery policy

Headless Debian defaults to stop 65% / resume 63%; mobile images default to
stop 100% / resume 98%. All use the same kernel and expose
`s9plus-battery-preservation` to change the persistent thresholds. The kernel
starts without an added limit and the image policy is applied during userspace
boot. Sleep targets remain masked: deeper suspend and its sensor interactions
have not been validated. Whole-device battery savings need measurement.

## Build and installation

The kernel package repository must be available before image builds. Each
artifact contains a compressed ext4 USERDATA image, a matching BOOT image,
package/kernel manifests and checksums. Flashing replaces the installed system;
follow [installation and recovery instructions](03-installing.md) and retain
backups. A build does not flash a connected phone. New image variants must be
validated for first boot, setup, touch, display, networking, battery and services.

`distribution-images.yml` builds test artifacts for all three variants on
manual dispatch. The separate `Debian headless image release` workflow is also
manual only for now: dispatch it with `publish` enabled to build the Debian
image from the current published kernel, sign its checksums and git tag, and
publish a GitHub Release. Release tags are `vYYMMDD.N` using the UTC date and an
image revision starting at `0` (for example `v261222.0`). An empty `revision`
input selects the next unused revision for that date; an explicit non-negative
integer can be supplied. Existing tags are never replaced. Release assets are
the same verified bundle (`boot-s9plus.img`, `s9plus-rootfs.img.zst`, manifests,
`INSTALL.md`, checksums, signature and signing key). It has no schedule yet.
