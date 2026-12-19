#!/bin/bash
# Native aarch64 container: assemble a rootfs from signed binary packages.
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
variant=${1:?postmarketos-plasma or postmarketos-gnome-mobile}
case "$variant" in
postmarketos-plasma) ui=plasma-mobile ;;
postmarketos-gnome-mobile) ui=gnome-mobile ;;
*) exit 1 ;;
esac
work=${WORK:-$repo/.build/$variant}
out=${OUT:-$repo/dist/$variant}
root=$work/rootfs
[ "$(id -u)" = 0 ] || { echo 'Run as container root' >&2; exit 1; }
[ "$(uname -m)" = aarch64 ] || { echo 'Use a native ARM64 build runner' >&2; exit 1; }
[ ! -e "$root" ] || { echo 'Use a fresh build directory' >&2; exit 1; }
mkdir -p "$root/etc/apk/keys" "$root/etc" "$root/dev" "$root/proc" "$root/sys" "$out"
cp /etc/apk/keys/* "$root/etc/apk/keys/"
cp "$repo/image/releases/keys/build.postmarketos.org.rsa.pub" "$repo/image/releases/keys/s9plus.rsa.pub" "$root/etc/apk/keys/"
cat > "$root/etc/apk/repositories" <<'REPOS'
https://mirror.nura.eco/postmarketos/extra-repos/systemd/v26.12
https://mirror.nura.eco/postmarketos/v26.12
https://dl-cdn.alpinelinux.org/alpine/v3.25/main
https://dl-cdn.alpinelinux.org/alpine/v3.25/community
https://moooozi.github.io/galaxy-s9plus-kernel/apk
REPOS
cp /etc/resolv.conf "$root/etc/resolv.conf"
mounts=()
cleanup() {
    local path
    local remaining=()
    for path in "${mounts[@]}"; do
        umount -R "$path" || remaining+=("$path")
    done
    mounts=("${remaining[@]}")
    (( ${#mounts[@]} == 0 ))
}
trap cleanup EXIT
mount --rbind /dev "$root/dev"; mounts=("$root/dev")
mount --make-rslave "$root/dev"
mount -t proc proc "$root/proc"; mounts=("$root/proc" "${mounts[@]}")
mount -t sysfs sysfs "$root/sys"; mounts=("$root/sys" "${mounts[@]}")
# Match pmbootstrap's v26.12 chroot setup. Package hooks rely on /lib resolving
# to /usr/lib, and alpine-baselayout must own /var/run before systemd uses it.
mkdir -p "$root/usr/"{bin,lib}
ln -s usr/bin "$root/bin"
ln -s usr/bin "$root/sbin"
ln -s usr/lib "$root/lib"
ln -s bin "$root/usr/sbin"
apk --root "$root" --arch aarch64 add --initdb alpine-baselayout apk-tools busybox musl-utils
# Delegate recursive UI recommendations and provider selection to pmbootstrap.
mkdir -p "$work"
pmbootstrap_commit=$(python3 -c 'import json; print(json.load(open("image/postmarketos/upstream.json"))["pmbootstrap"]["commit"])')
pmaports_commit=$(python3 -c 'import json; print(json.load(open("image/postmarketos/upstream.json"))["pmaports"]["commit"])')
python3 "$repo/scripts/images/nura-packages.py" \
    --pmbootstrap "$repo/.build/nura-upstream/pmbootstrap-$pmbootstrap_commit" \
    --pmaports "$repo/.build/nura-upstream/pmaports-$pmaports_commit" \
    --ui "$ui" > "$out/upstream-packages.json"
mapfile -t upstream_packages < <(python3 -c 'import json,sys; p=json.load(open(sys.argv[1])); print("\n".join(sorted(set(p["base"]+p["providers"]+p["recommended"]))))' "$out/upstream-packages.json")
if [ "$ui" = plasma-mobile ]; then upstream_packages+=(plasma-setup); fi
# apk trusts only the pinned distribution/repository keys above. Scripts run
# in the new root; preserve the build flag so the kernel hook only stages BOOT.
S9PLUS_IMAGE_BUILD=1 apk --preserve-env --root "$root" --arch aarch64 add postmarketos-base-systemd
S9PLUS_IMAGE_BUILD=1 apk --preserve-env --root "$root" --arch aarch64 add \
    "${upstream_packages[@]}" \
    postmarketos-base-ui-audio-backend-pipewire pipewire-pulse-systemd \
    alpine-appstream-downloader \
    linux-s9plus python3 bash shadow networkmanager networkmanager-wifi \
    avahi openssh-server-pam kmod util-linux alsa-utils bluez mesa-dri-gallium py3-pillow
# Embed the application catalog so each software center has packages to show
# on first launch.
chroot "$root" /usr/sbin/alpine-appstream-downloader
# Checkout ownership belongs to the build runner, not the target system.
cp -R "$repo/image/postmarketos/rootfs/." "$root/"
python3 "$repo/scripts/images/configure-rootfs.py" "$root" "$variant"
chroot "$root" apk info -v > "$out/package-manifest.txt"
cleanup
bash "$repo/scripts/images/finish-image.sh" "$root" "$out" "$variant"
