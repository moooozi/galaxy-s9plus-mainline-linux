# Galaxy S9+ direction — updated 2026-12-19

User-approved direction, superseding the Ubuntu image roadmap:

- Use Debian headless and Nura mobile images.
- Maintain one shared kernel with full hardware support for all three images.
- Produce three images: Nura with Plasma Mobile, Nura with
  GNOME Mobile, and vanilla Debian without a desktop using the shared kernel and
  an enabled SSH server (clarified: no reverse SSH tunnel).
- Move kernel releases into a separate repository with GitHub Actions building
  the shared kernel and GitHub Pages hosting the package repository.
- Trigger kernel builds for new supported 7.3.x patches only. Stay on 7.3;
  do not switch to 7.4 or later. Stop automatic selection if 7.3 reaches EOL.
- Image builds consume released kernels from that repository rather than
  compiling them. Configure the package repository in each image so normal
  system updates deliver kernel patches.
- Headless behavior belongs to the Debian image: no desktop stack; optional
  audio, Bluetooth and sensor services stay masked. Keep graphics support so
  hardware can be managed; screen-off behavior and power savings need testing.
- Debian defaults to a configurable 65/63% charging limit, mobile images to no
  added limit. The shared kernel starts without an added cap; image policy is
  applied during userspace boot. No early-boot 65% guarantee is claimed.
- Consult the LineageOS 24 sources for charging-limit and fast-charging support
  as needed; fast charging is not enabled by this change.

Keep the installed phone available for hardware validation. New images and
first-boot setup require device testing before they can be considered validated.

Decisions confirmed during the split:

- Kernel repository: `moooozi/galaxy-s9plus-kernel`.
- Headless distribution: Debian 13 (trixie).
- Enable sshd, use DHCP, and allow offline username/public-key configuration.
  Unconfigured Debian images use `debian` / `debian`, with a required password
  change at first login. Generate SSH host keys per device; include no private
  SSH keys or reverse-tunnel credentials in public images.
- All images expose the same configurable preservation settings, persisted by
  userspace. Kernel packages never own the image policy file.
- Nura targets v26.12 (Alpine v3.25), with systemd for the existing
  guarded CPU/sensor runtime.

Implementation/build evidence and installation instructions are in
[new-images.md](new-images.md). Local build checks do not establish new-device
hardware validation. Keep the installed phone available.

## Possible future Fedora image

Consider a Fedora-based GUI image as a future release, alongside the existing
Debian and Nura plans. This is an idea for evaluation, not an approved image
build or a replacement for the current variants. Fedora Mobility provides
[Phosh and Plasma Mobile](https://fedoraproject.org/wiki/Mobility/PinePhone).
Phosh uses GNOME technologies but is a different shell from GNOME Mobile.
Fedora's [GNOME Mobile COPR](https://copr.fedorainfracloud.org/coprs/g/mobility/gnome-mobile/)
is unofficial; check its current ARM64 packages, Fedora release support and
maintenance before relying on it. Earlier local research found ARM64 GNOME
Mobile 51.1.mobile.22 packages, but availability and compatibility can change.

Evaluate integration of the shared S9+ kernel and BOOT format, firmware, USB
networking and serial access, hardware services and first-boot provisioning.
Validate the display, touch responsiveness, graphics, setup, network and power
on the phone before describing a Fedora image as working. A newer distribution
or shell version alone does not establish that touch or rendering will improve.
