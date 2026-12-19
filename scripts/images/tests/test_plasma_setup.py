"""Ensure the upstream KDE user generator receives the actual new account."""
import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[3]
loader = SourceFileLoader('plasma_setup_complete', str(ROOT / 'image/postmarketos/rootfs/usr/local/libexec/s9plus-plasma-setup-complete'))
spec = importlib.util.spec_from_loader(loader.name, loader)
module = importlib.util.module_from_spec(spec)
loader.exec_module(module)


def account(name, uid, home, shell):
    return SimpleNamespace(pw_name=name, pw_uid=uid, pw_dir=home, pw_shell=shell)


class PlasmaSetup(unittest.TestCase):
    def test_selects_real_user_and_ignores_system_accounts(self):
        accounts = [account('gdm', 120, '/var/lib/gdm', '/sbin/nologin'),
                    account('alice', 1000, '/home/alice', '/bin/bash')]
        self.assertEqual(module.choose_account(accounts), 'alice')

    def test_refuses_missing_or_ambiguous_user(self):
        with self.assertRaises(ValueError):
            module.choose_account([])
        with self.assertRaises(ValueError):
            module.choose_account([account('a', 1000, '/home/a', '/bin/sh'),
                                   account('b', 1001, '/home/b', '/bin/sh')])


if __name__ == '__main__':
    unittest.main()
