#!/usr/bin/env python3
"""Use pmbootstrap itself to resolve the upstream UI package recommendations."""
import argparse
import json
from pathlib import Path
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--pmbootstrap', type=Path, required=True)
parser.add_argument('--pmaports', type=Path, required=True)
parser.add_argument('--ui', choices=('plasma-mobile', 'gnome-mobile'), required=True)
args = parser.parse_args()
sys.path.insert(0, str(args.pmbootstrap.resolve()))
from pmb.core.config import Config  # noqa: E402
from pmb.core.context import Context, set_context  # noqa: E402
from pmb.helpers.logging import add_verbose_log_level  # noqa: E402
import pmb.install._install as install  # noqa: E402

add_verbose_log_level()
config = Config()
config.aports = args.pmaports.resolve()
config.work = Path('/tmp')
config.ui = args.ui
set_context(Context(config))
base = {'postmarketos-base', 'postmarketos-base-nofde', f'postmarketos-ui-{args.ui}'}
providers = set(install.get_selected_providers(sorted(base)))
recommended = install.get_recommends(base | providers)
print(json.dumps({'base': sorted(base), 'providers': sorted(providers),
                  'recommended': sorted(recommended)}))
