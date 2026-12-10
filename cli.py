"""Installed console entry point for the same CLI used by a source checkout."""
from pathlib import Path
import subprocess
import sys


def main():
    # The scripts and bundled skills share one directory in both layouts.
    script = Path(__file__).with_name('skill_manage.py')
    try:
        return subprocess.call([sys.executable, '-B', '-X', 'utf8', str(script), *sys.argv[1:]])
    except KeyboardInterrupt:
        return 130
