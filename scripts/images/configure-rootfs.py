#!/usr/bin/env python3
"""Apply distribution-independent phone setup to an assembled rootfs."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

REPO = Path(__file__).resolve().parents[2]


def install_file(root, source, target=None, mode=None):
    target = root / (target or str(source.relative_to(REPO / 'device/base')))
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    target.chmod(mode if mode is not None else
                 (0o600 if target.suffix == ".nmconnection" else source.stat().st_mode & 0o777))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('variant', choices=('debian-headless','postmarketos-plasma','postmarketos-gnome-mobile'))
    args = parser.parse_args()
    root = args.root.resolve()
    desktop = args.variant != 'debian-headless'
    overlay = REPO / 'image/debian/rootfs'
    for source in overlay.rglob('*'):
        if source.is_file():
            install_file(root, source, str(source.relative_to(overlay)))
    if not desktop:
        overlay = REPO / 'image/debian/headless'
        for source in overlay.rglob('*'):
            if source.is_file() and '__pycache__' not in source.parts:
                install_file(root, source, str(source.relative_to(overlay)))
    base = REPO / 'device/base'
    for relative in ('usr/local/sbin/usb-gadget', 'etc/default/usb-gadget',
                     'etc/systemd/system/usb-gadget.service',
                     'etc/NetworkManager/conf.d/10-usb-gadget.conf',
                     'etc/NetworkManager/conf.d/usb0-managed.conf',
                     'etc/udev/rules.d/70-s9plus.rules'):
        install_file(root, base / relative)
    # Only firmware already redistributable in the existing port is copied.
    for source in (base / 'lib/firmware/brcm').iterdir():
        if source.is_file():
            install_file(root, source, 'usr/lib/firmware/brcm/' + source.name, 0o644)
    if desktop:
        for directory in ('usr/share/s9plus-charging',):
            shutil.copytree(base / directory, root / directory, dirs_exist_ok=True)
        for relative in ('usr/lib/systemd/system-generators/s9plus-charging-generator',
                         'usr/local/sbin/s9plus-offline-charging',
                         'etc/systemd/system/s9plus-offline-charging.service',
                         'etc/systemd/system/s9plus-offline-charging.target'):
            install_file(root, base / relative)
    # This image boots directly from the kernel's embedded initramfs into
    # USERDATA; no separate distro boot partition or generated boot.img.
    options = 'defaults,noatime' if desktop else 'defaults,noatime,x-systemd.growfs'
    (root / 'etc/fstab').write_text(f'/dev/disk/by-partlabel/USERDATA / ext4 {options} 0 1\n')
    (root / 'etc/hostname').write_text('s9plus\n')
    (root / 'etc/hosts').write_text('127.0.0.1 localhost\n127.0.1.1 s9plus\n::1 localhost ip6-localhost\n')
    (root / 'etc/machine-info').write_text('CHASSIS=' + ('handset' if desktop else 'embedded') + '\n')
    cfg = root / 'etc/s9plus'
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / 'battery-preservation.json').write_text(json.dumps(
        {'start': 98, 'stop': 100} if desktop else {'start': 63, 'stop': 65}) + '\n')
    if not desktop:
        # Keep the common package's optional hardware helpers inactive.
        for name in ('s9plus-audio', 's9plus-bluetooth', 's9plus-sensorhub', 's9plus-sensors'):
            path = root / f'etc/systemd/system/{name}.service'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)
            path.symlink_to('/dev/null')
        (root / 'etc/s9plus-sensors.disable').touch()
    if desktop:
        # Do not pre-create a user: the desktop's setup must create it.
        (cfg / 'first-boot.json').unlink(missing_ok=True)
        for name in ('usb-signaller.service', 'usb-signaller-developer-mode.service',
                     'usb-signaller-mtp-mode.service', 'usb-signaller-tethering-mode.service',
                     'usb-moded.service'):
            path = root / 'etc/systemd/system' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)
            path.symlink_to('/dev/null')
    # Sensor wakelock shim and deeper CPU/system sleep remain unvalidated.
    for target in ('sleep','suspend','hibernate','hybrid-sleep','suspend-then-hibernate'):
        path = root / f'etc/systemd/system/{target}.target'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        path.symlink_to('/dev/null')
    services = ['NetworkManager.service', 'usb-gadget.service',
                's9plus-battery-settings.service', 'avahi-daemon.service']
    # Older kernel packages still require the userspace guard. Newer packages
    # enable the validated idle state in the kernel and no longer ship it.
    if (root / 'usr/lib/systemd/system/s9plus-cpuidle.service').is_file():
        services.append('s9plus-cpuidle.service')
    ssh_service = 'ssh.service' if not desktop else 'sshd.service'
    if desktop:
        (root / 'etc/systemd/system/ssh.service.d/10-first-boot.conf').unlink(missing_ok=True)
        services += ['s9plus-audio.service','s9plus-bluetooth.service','s9plus-sensors.service']
        bt = root / 'etc/systemd/system/s9plus-bluetooth.service.d'
        bt.mkdir(parents=True, exist_ok=True)
        (bt / '10-own-address.conf').write_text('[Unit]\nConditionPathExists=/var/lib/s9plus-bluetooth/bt_addr\n')
        if args.variant == 'postmarketos-plasma':
            # Keep Plasma Mobile stopped if its account-creation setup fails.
            drop = root / 'etc/systemd/system/plasma-mobile.service.d'
            drop.mkdir(parents=True, exist_ok=True)
            (drop / '10-setup.conf').write_text('[Unit]\nRequires=plasma-setup.service\nAfter=plasma-setup.service\n')
            services += ['plasma-setup.service', 'plasma-mobile.service']
        else:
            services += ['gdm.service']
    else:
        services += ['s9plus-first-boot.service', 's9plus-headless.service',
                     's9plus-shutdown-display.service', 's9plus-gpu-override.service']
    subprocess.run(['chroot', str(root), 'systemctl', 'set-default', 'graphical.target' if desktop else 'multi-user.target'], check=True)
    services += [ssh_service]
    subprocess.run(['chroot', str(root), 'systemctl', 'enable', *services], check=True)
    subprocess.run(['chroot', str(root), 'systemctl', 'enable', 'serial-getty@ttyGS0.service'], check=True)
    # The initramfs uses /sbin/init on both distributions.
    if not (root / 'sbin/init').exists():
        init = root / 'sbin/init'
        if not init.is_symlink():
            init.symlink_to('/usr/lib/systemd/systemd')
    for path in (root / 'etc/ssh').glob('ssh_host_*'):
        path.unlink()
    (root / 'etc/machine-id').write_text('')
    (root / 'var/lib/dbus/machine-id').unlink(missing_ok=True)
    profile = root / 'usr/share/s9plus-image'
    profile.mkdir(parents=True, exist_ok=True)
    (profile / 'profile.json').write_text(json.dumps({'variant':args.variant,'kernel_repository':'moooozi/galaxy-s9plus-kernel'},indent=2)+'\n')


if __name__ == '__main__':
    main()
