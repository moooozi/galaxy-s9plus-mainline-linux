#!/usr/bin/env python3
"""Reject mismatched image/kernel bundles and shared first-boot identities."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
variant = sys.argv[2]
flavor = 'unified'
manifest = json.loads((root / f'usr/share/s9plus-kernel/{flavor}/kernel-manifest.json').read_text())
release = manifest['version'] + '-s9plus'
if manifest['variant'] != flavor or manifest['release'] not in (
    release, f"{release}-r{manifest.get('revision')}",
    f"{manifest['version']}-r{manifest.get('revision')}",
):
    raise ValueError('image/kernel variant mismatch')
boot = root / f'usr/share/s9plus-kernel/{flavor}/boot-s9plus.img'
if hashlib.file_digest(boot.open('rb'), 'sha256').hexdigest() != manifest['boot_sha256']:
    raise ValueError('BOOT checksum mismatch')
for item in manifest['modules']:
    path = root / item['path']
    if not path.exists() and item['path'].startswith('usr/lib/modules/'):
        path = root / item['path'][4:]
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != item['sha256']:
            raise ValueError('module checksum mismatch: ' + item['path'])
if list((root / 'etc/ssh').glob('ssh_host_*')):
    raise ValueError('SSH host keys must be generated per device')
if (root / 'etc/machine-id').read_text().strip():
    raise ValueError('machine-id must be generated per device')
if (root / 'var/lib/s9plus/first-boot-complete').exists():
    raise ValueError('first boot already ran in build environment')
subprocess.run(['chroot', str(root), 'test', '-x', '/sbin/init'], check=True)
subprocess.run(['chroot', str(root), 'test', '-x', '/usr/local/sbin/s9plus-first-boot'], check=True)
for name in ('usb-gadget.service','s9plus-battery-settings.service'):
    path = root / 'etc/systemd/system/multi-user.target.wants' / name
    if not path.is_symlink():
        raise ValueError('required service not enabled: ' + name)
if (root / 'usr/lib/systemd/system/s9plus-cpuidle.service').is_file():
    if not (root / 'etc/systemd/system/multi-user.target.wants/s9plus-cpuidle.service').is_symlink():
        raise ValueError('legacy CPU idle service not enabled')
desktop = variant != 'debian-headless'
expected = {'start': 98, 'stop': 100} if desktop else {'start': 63, 'stop': 65}
if json.loads((root / 'etc/s9plus/battery-preservation.json').read_text()) != expected:
    raise ValueError('incorrect image charging defaults')
if not desktop:
    if not (root / 'etc/systemd/system/multi-user.target.wants/s9plus-first-boot.service').is_symlink():
        raise ValueError('Debian first-boot service not enabled')
    for service in ('s9plus-headless.service', 's9plus-shutdown-display.service'):
        if not (root / 'etc/systemd/system/multi-user.target.wants' / service).is_symlink():
            raise ValueError('headless service not enabled: ' + service)
    if not (root / 'usr/lib/systemd/systemd-growfs').is_file():
        raise ValueError('missing systemd filesystem grow helper')
    fstab = (root / 'etc/fstab').read_text().splitlines()
    if not any(len(fields := line.split()) >= 4 and fields[1] == '/' and
               'x-systemd.growfs' in fields[3].split(',') for line in fstab):
        raise ValueError('Debian root must request systemd filesystem growth')
    for program in ('s9plus-headless', 's9plus-shutdown-display'):
        subprocess.run(['chroot', str(root), 'test', '-x', '/usr/local/sbin/' + program], check=True)
    if not (root / 'etc/systemd/logind.conf.d/20-s9plus-headless.conf').is_file():
        raise ValueError('missing headless power-button policy')
    gpu_policy = root / 'etc/modprobe.d/s9plus-headless-gpu.conf'
    if not gpu_policy.is_file():
        raise ValueError('missing headless GPU module policy')
    policy = gpu_policy.read_text()
    for module in ('panfrost', 's9p_g3d_pd', 's9p_g3d'):
        if f'blacklist {module}\n' not in policy:
            raise ValueError('headless GPU module policy is incomplete: ' + module)
    override = root / 'usr/lib/systemd/system/s9plus-gpu-override.service'
    if not override.is_file() or 'ConditionKernelCommandLine=s9plus.gpu=1' not in override.read_text():
        raise ValueError('missing headless GPU command-line override service')
    if not (root / 'etc/systemd/system/sysinit.target.wants/s9plus-gpu-override.service').is_symlink():
        raise ValueError('headless GPU command-line override service must be enabled')
    for name in ('s9plus-audio', 's9plus-bluetooth', 's9plus-sensorhub', 's9plus-sensors'):
        path = root / f'etc/systemd/system/{name}.service'
        if not path.is_symlink() or path.readlink() != Path('/dev/null'):
            raise ValueError('headless hardware helper must remain masked: ' + name)
    status = subprocess.check_output(
        ['chroot', str(root), 'dpkg-query', '-W', '-f=${Package}\t${db:Status-Status}\n'], text=True)
    packages = {name for name, state in (line.split('\t') for line in status.splitlines())
                if state == 'installed'}
    required = {'apparmor', 'udev', 'network-manager', 'openssh-server', 'linux-s9plus'}
    if missing := required - packages:
        raise ValueError(f'headless image is missing required packages: {sorted(missing)}')
    for service in ('apparmor.service', 'NetworkManager.service', 'ssh.service', 'serial-getty@ttyGS0.service'):
        subprocess.run(['chroot', str(root), 'systemctl', 'is-enabled', service], check=True)
    forbidden = {'gnome-shell', 'plasma-mobile', 'phosh', 'gdm3', 'sddm', 'bluez', 'pipewire',
                 'cloud-init', 'cloud-initramfs-growroot', 'netplan.io', 'netplan-generator', 'systemd-resolved'}
    unwanted = (packages & forbidden) | {name for name in packages
                                         if name.startswith(('linux-image-', 'grub', 'shim-'))
                                         and name != 'linux-image-' + manifest['release']}
    if unwanted:
        raise ValueError(f'headless image contains unwanted packages: {sorted(unwanted)}')
else:
    (root / 'etc/apk/repositories').read_text().index('https://moooozi.github.io/galaxy-s9plus-kernel/apk')
    subprocess.run(['chroot', str(root), 'apk', 'info', '-e',
                    'postmarketos-base-ui-audio-backend-pipewire', 'pipewire-pulse-systemd'], check=True)
    if not (root / 'etc/systemd/system/s9plus-audio.service.d/10-firmware.conf').is_file():
        raise ValueError('missing audio firmware staging dependency')
    if (root / 'etc/s9plus/first-boot.json').exists():
        raise ValueError('Nura GUI must not pre-create a user')
    for line in (root / 'etc/passwd').read_text().splitlines():
        fields = line.split(':')
        if len(fields) >= 7 and fields[2].isdigit() and 1000 <= int(fields[2]) < 60000 and fields[5].startswith('/home/'):
            raise ValueError('Nura GUI unexpectedly contains a pre-created user')
    if variant == 'postmarketos-plasma':
        subprocess.run(['chroot', str(root), 'apk', 'info', '-e', 'plasma-setup'], check=True)
        if not (root / 'etc/systemd/system/multi-user.target.wants/plasma-setup.service').is_symlink():
            raise ValueError('Plasma Setup not enabled')
    elif variant == 'postmarketos-gnome-mobile':
        subprocess.run(['chroot', str(root), 'apk', 'info', '-e', 'gnome-initial-setup', 'gdm'], check=True)
    else:
        raise ValueError('unsupported Nura image variant')
print('Validated ' + variant + ' with ' + manifest['release'])
