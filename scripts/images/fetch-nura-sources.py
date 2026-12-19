#!/usr/bin/env python3
"""Fetch pinned upstream pmbootstrap and pmaports for the image build."""
import json
from pathlib import Path
import subprocess
import tempfile

repo = Path(__file__).resolve().parents[2]
config = json.loads((repo / 'image/postmarketos/upstream.json').read_text())
base = repo / '.build' / 'nura-upstream'
base.mkdir(parents=True, exist_ok=True)
for name in ('pmbootstrap', 'pmaports'):
    source = config[name]
    destination = base / (name + '-' + source['commit'])
    if destination.exists():
        commit = subprocess.check_output(['git', '-C', str(destination), 'rev-parse', 'HEAD'], text=True).strip()
        if commit != source['commit']:
            raise ValueError(f'Unexpected revision in {destination}')
    else:
        with tempfile.TemporaryDirectory(dir=base, prefix=name + '-') as temp:
            subprocess.run(['git', 'init', '-q', temp], check=True)
            subprocess.run(['git', '-C', temp, 'fetch', '-q', '--depth=1', source['url'], source['commit']], check=True)
            subprocess.run(['git', '-C', temp, 'checkout', '-q', '--detach', 'FETCH_HEAD'], check=True)
            commit = subprocess.check_output(['git', '-C', temp, 'rev-parse', 'HEAD'], text=True).strip()
            if commit != source['commit']:
                raise ValueError(f'Unexpected upstream revision for {name}')
            Path(temp).rename(destination)
    print(name, commit)
