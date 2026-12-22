"""Exercise image policy independently of a kernel build or attached phone."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('configure_rootfs', REPO / 'scripts/images/configure-rootfs.py')
configure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(configure)


class ImageProfiles(unittest.TestCase):
    def test_common_kernel_has_distinct_image_policies(self):
        for variant in ('debian-headless', 'postmarketos-plasma', 'postmarketos-gnome-mobile'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / 'sbin').mkdir()
                (root / 'etc/ssh').mkdir(parents=True)
                (root / 'etc/ssh/ssh_host_ed25519_key').write_text('must be removed')
                desktop = variant != 'debian-headless'
                if desktop:
                    display = 'plasma-mobile.service' if variant == 'postmarketos-plasma' else 'gdm.service'
                    system = root / 'etc/systemd/system'
                    system.mkdir(parents=True)
                    (system / 'display-manager.service').symlink_to('/usr/lib/systemd/system/' + display)
                with patch.object(sys, 'argv', ['configure', str(root), variant]), patch.object(configure.subprocess, 'run') as run:
                    configure.main()
                self.assertEqual(json.loads((root / 'etc/s9plus/battery-preservation.json').read_text()),
                                 {'start': 98, 'stop': 100} if desktop else {'start': 63, 'stop': 65})
                commands = [call.args[0] for call in run.call_args_list]
                enabled = [name for cmd in commands if 'enable' in cmd for name in cmd[cmd.index('enable') + 1:]]
                self.assertIn('s9plus-battery-settings.service', enabled)
                for name in ('s9plus-headless.service', 's9plus-shutdown-display.service'):
                    self.assertEqual(name in enabled, not desktop)
                    self.assertEqual((root / 'usr/lib/systemd/system' / name).is_file(), not desktop)
                self.assertEqual((root / 'etc/systemd/logind.conf.d/20-s9plus-headless.conf').is_file(), not desktop)
                gpu_policy = root / 'etc/modprobe.d/s9plus-headless-gpu.conf'
                self.assertEqual(gpu_policy.is_file(), not desktop)
                self.assertEqual((root / 'usr/lib/systemd/system/s9plus-gpu-override.service').is_file(),
                                 not desktop)
                self.assertEqual('s9plus-gpu-override.service' in enabled, not desktop)
                if not desktop:
                    content = gpu_policy.read_text()
                    for module in ('panfrost', 's9p_g3d_pd', 's9p_g3d'):
                        self.assertIn(f'blacklist {module}\n', content)
                    self.assertIn('ConditionKernelCommandLine=s9plus.gpu=1',
                                  (root / 'usr/lib/systemd/system/s9plus-gpu-override.service').read_text())
                self.assertEqual('x-systemd.growfs' in (root / 'etc/fstab').read_text(), not desktop)
                self.assertNotIn('s9plus-cpuidle.service', enabled)
                self.assertIn('graphical.target' if desktop else 'multi-user.target', commands[0])
                for name in ('s9plus-audio', 's9plus-bluetooth', 's9plus-sensors'):
                    self.assertEqual(name + '.service' in enabled, desktop)
                if desktop:
                    self.assertFalse((root / 'etc/s9plus/first-boot.json').exists())
                    self.assertNotIn('s9plus-first-boot.service', enabled)
                    self.assertIn(display, enabled)
                    if variant == 'postmarketos-plasma':
                        self.assertIn('plasma-setup.service', enabled)
                        self.assertIn('Requires=plasma-setup.service',
                                      (system / 'plasma-mobile.service.d/10-setup.conf').read_text())
                    self.assertEqual((system / 'usb-signaller.service').readlink(), Path('/dev/null'))
                else:
                    self.assertIn('s9plus-first-boot.service', enabled)
                if not desktop:
                    for name in ('s9plus-audio', 's9plus-bluetooth', 's9plus-sensorhub', 's9plus-sensors'):
                        self.assertEqual((root / f'etc/systemd/system/{name}.service').readlink(), Path('/dev/null'))
                self.assertEqual((root / 'etc/systemd/system/suspend.target').readlink(), Path('/dev/null'))
                self.assertFalse(list((root / 'etc/ssh').glob('ssh_host_*')))
                self.assertEqual((root / 'etc/machine-id').read_text(), '')

    def test_legacy_kernel_keeps_its_cpu_idle_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'sbin').mkdir()
            (root / 'etc/ssh').mkdir(parents=True)
            unit = root / 'usr/lib/systemd/system/s9plus-cpuidle.service'
            unit.parent.mkdir(parents=True)
            unit.touch()
            with patch.object(sys, 'argv', ['configure', str(root), 'debian-headless']), patch.object(configure.subprocess, 'run') as run:
                configure.main()
            enabled = [name for call in run.call_args_list for cmd in [call.args[0]]
                       if 'enable' in cmd for name in cmd[cmd.index('enable') + 1:]]
            self.assertIn('s9plus-cpuidle.service', enabled)
