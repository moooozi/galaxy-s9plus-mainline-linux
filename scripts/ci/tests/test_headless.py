"""Physical button timing and readiness policy for the headless image."""
import importlib.machinery
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

source = Path(__file__).resolve().parents[3] / 'image/debian/headless/usr/local/sbin/s9plus-headless'
loader = importlib.machinery.SourceFileLoader('headless', str(source))
spec = importlib.util.spec_from_loader(loader.name, loader)
headless = importlib.util.module_from_spec(spec)
loader.exec_module(headless)


class ButtonTests(unittest.TestCase):
    def test_short_tap_and_repeat(self):
        button = headless.Button()
        self.assertIsNone(button.event(1, 1))
        self.assertIsNone(button.event(2, 1.5))
        self.assertEqual(button.event(0, 2), 'tap')
        self.assertIsNone(button.tick(5))

    def test_hold_once_and_never_tap_after_shutdown(self):
        button = headless.Button()
        button.event(1, 1)
        self.assertIsNone(button.tick(2.99))
        self.assertEqual(button.tick(3), 'shutdown')
        self.assertIsNone(button.tick(4))
        self.assertIsNone(button.event(0, 4))

    def test_hold_recognized_even_if_release_arrives_before_tick(self):
        button = headless.Button()
        button.event(1, 1)
        self.assertEqual(button.event(0, 3.1), 'shutdown')
        self.assertIsNone(button.tick(4))

    def test_boot_held_button_ignored_until_release(self):
        button = headless.Button(False)
        button.event(1, 0)
        self.assertIsNone(button.tick(5))
        self.assertIsNone(button.event(0, 5))
        button.event(1, 6)
        self.assertEqual(button.event(0, 6.1), 'tap')

    def test_disconnected_cable_is_not_ready(self):
        with patch.object(headless.Path, 'read_text', return_value='0'):
            self.assertFalse(headless.ready())

    def test_requires_both_ssh_and_usb_gadget(self):
        sock = MagicMock()
        with patch.object(headless.Path, 'read_text', return_value='1'), \
             patch.object(headless.socket, 'socket', return_value=sock), \
             patch.object(headless.fcntl, 'ioctl'), \
             patch.object(headless.subprocess, 'run', side_effect=[
                 SimpleNamespace(returncode=0), SimpleNamespace(returncode=3)]):
            self.assertFalse(headless.ready())

if __name__ == '__main__':
    unittest.main()
