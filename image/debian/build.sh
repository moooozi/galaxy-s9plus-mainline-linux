#!/bin/bash
# Debian 13 headless image. Optionally pass the local kernel .debs for a test build.
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
work=${WORK:-$repo/.build/debian-headless}
out=${OUT:-$repo/dist/debian-headless}
root=$work/rootfs
base=https://moooozi.github.io/galaxy-s9plus-kernel
[ "$(id -u)" = 0 ] || { echo 'Run in the build container as root' >&2; exit 1; }
[ ! -e "$root" ] || { echo 'Use a fresh work directory' >&2; exit 1; }
mkdir -p "$work" "$out"
debootstrap --arch=arm64 --include=ca-certificates --foreign \
    --keyring=/usr/share/keyrings/debian-archive-keyring.gpg trixie "$root" https://deb.debian.org/debian
if [ "$(uname -m)" != aarch64 ]; then cp /usr/bin/qemu-aarch64-static "$root/usr/bin/"; fi
[ ! -L "$root/proc" ] || rm "$root/proc"
mkdir -p "$root"/{proc,sys,dev,run}
chroot "$root" /debootstrap/debootstrap --second-stage
mount --bind "$root" "$root"
trap 'umount -R "$root"' EXIT
mount --make-private "$root"
mount -t proc proc "$root/proc"
mount -t sysfs sysfs "$root/sys"
mount --rbind /dev "$root/dev"
mount --make-rslave "$root/dev"
mount -t tmpfs tmpfs "$root/run"
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"; chmod 755 "$root/usr/sbin/policy-rc.d"
cp /etc/resolv.conf "$root/etc/resolv.conf"
cat > "$root/etc/apt/sources.list" <<'SOURCES'
deb https://deb.debian.org/debian trixie main non-free-firmware
deb https://deb.debian.org/debian trixie-updates main non-free-firmware
deb https://security.debian.org/debian-security trixie-security main non-free-firmware
deb https://deb.debian.org/debian trixie-backports main
SOURCES
cat > "$root/etc/apt/preferences.d/s9plus-linux-base" <<'PREFERENCES'
Package: *
Pin: release n=trixie-backports
Pin-Priority: -1

Package: linux-base
Pin: release n=trixie-backports
Pin-Priority: 500
PREFERENCES
mkdir -p "$root/etc/apt/keyrings"
cp "$repo/image/releases/keys/archive.asc" "$root/etc/apt/keyrings/s9plus-kernel.asc"
printf 'deb [arch=arm64 signed-by=/etc/apt/keyrings/s9plus-kernel.asc] %s/apt stable main\n' "$base" > "$root/etc/apt/sources.list.d/s9plus-kernel.list"
kernel=(linux-s9plus)
if [ "$#" -gt 0 ]; then
    kernel=()
    for package in "$@"; do
        path=/tmp/s9plus-kernel/${package##*/}
        install -D -m 0644 "$package" "$root$path"
        kernel+=("$path")
    done
fi
in_root() { chroot "$root" /usr/bin/env DEBIAN_FRONTEND=noninteractive S9PLUS_IMAGE_BUILD=1 "$@"; }
in_root apt-get update
in_root apt-get install -y tasksel sudo network-manager avahi-daemon apparmor "${kernel[@]}"
in_root tasksel install standard
in_root apt-get install -y task-ssh-server
rm -rf "$root/tmp/s9plus-kernel"
python3 "$repo/scripts/images/configure-rootfs.py" "$root" debian-headless
in_root dpkg-query -W > "$out/package-manifest.txt"
in_root apt-get clean
rm -rf "$root/var/lib/apt/lists/"*
ln -sfnT /run/NetworkManager/resolv.conf "$root/etc/resolv.conf"
umount -R "$root"
trap - EXIT
bash "$repo/scripts/images/finish-image.sh" "$root" "$out" debian-headless
