"""Disposable first run and opt-in feedback. Never read the user's configuration."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import webbrowser

import demo
from skillctl import Manager, fingerprint

VERSION = '0.11.0'
ISSUES = 'https://github.com/anan1999/skillctl/issues/new?template='
FORMS = {'trial': '01-trial.yml', 'bug': '02-bug.yml', 'idea': '03-idea.yml'}


def add_parsers(sub):
    run = sub.add_parser('try', help='Test update, merge and rollback on disposable copies')
    run.add_argument('--json', action='store_true')
    report = sub.add_parser('feedback', help='Preview a GitHub form link and optional environment details')
    report.add_argument('kind', nargs='?', choices=FORMS, default='trial')
    mode = report.add_mutually_exclusive_group()
    mode.add_argument('--json', action='store_true')
    mode.add_argument('--open', action='store_true', help='Open the empty form in your browser')


def environment():
    # Allowlist only. Do not derive text from config, Git output, paths or exceptions.
    os_name = {'win32': 'Windows', 'darwin': 'macOS', 'linux': 'Linux'}.get(sys.platform, 'Other')
    return {'skillctl': VERSION, 'OS': os_name,
            'Python': f'{sys.version_info.major}.{sys.version_info.minor}',
            'Git': 'on PATH' if shutil.which('git') else 'not on PATH'}


def snippet(info):
    return ' | '.join(f'{key}: {value}' for key, value in info.items())


def feedback(args):
    url = ISSUES + FORMS[args.kind]
    info = environment()
    if args.json:
        print(json.dumps({'form': url, 'environment': info}))
        return 0
    print('Optional environment line (review before copying):')
    print(snippet(info))
    print('Public GitHub form. Omit paths, secrets, skill content and conversations.')
    print(url)
    if args.open:
        try:
            if webbrowser.open(url):
                return 0
        except (OSError, webbrowser.Error):
            pass
        print('Could not open a browser. Use the link above.')
        return 1
    return 0


def verify_rollback(root, result):
    server = Manager(root/'source', root/'server'/'skills', root/'server'/'state')
    laptop = root/'laptop'/'skills'/demo.SKILL
    other = fingerprint(laptop)
    expected = {**other, 'SKILL.md': result['hashes']['local']}
    target = server.target/demo.SKILL
    merged = fingerprint(target)
    preview = server.rollback(demo.SKILL, apply=False)
    if preview['after_files'] != expected or fingerprint(target) != merged:
        raise RuntimeError('Incorrect rollback preview')
    server.rollback(demo.SKILL, apply=True)
    if fingerprint(target) != expected or fingerprint(laptop) != other:
        raise RuntimeError('Incorrect rollback result')


def trial(args):
    checks = []
    stage = 'Git'
    info = environment()
    ok = False
    hint = 'Install Git and check that git --version works in this terminal.'
    if info['Git'] == 'on PATH':
        hint = 'Check temporary folder permissions and retry with a fresh install.'
        try:
            stage = 'setup'
            with TemporaryDirectory(prefix='skillctl-try-') as directory:
                root = Path(directory)
                stage = 'update and merge'
                result = demo.run_demo(root)
                checks.extend(result['checks'])
                stage = 'rollback'
                verify_rollback(root, result)
                checks.append('Rollback restored the local edit and removed the update')
                stage = 'cleanup'
            ok = True
        except Exception:
            # A filesystem or Git error can contain private paths and file contents.
            if stage in ('update and merge', 'rollback'):
                hint = 'Replace "try" with "demo" to inspect the merge or report this step.'
    url = ISSUES + FORMS['trial']
    if args.json:
        print(json.dumps({'ok': ok, 'checks': checks, 'failed_step': None if ok else stage,
                          'hint': None if ok else hint, 'environment': info, 'form': url}))
    else:
        print('skillctl | Two temporary copies of a sample skill')
        for check in checks:
            print(f'  [ok] {check}')
        if ok:
            print('Trial passed. Temporary copies removed.')
            print('Next: replace "try" with "start --open" for a read-only project view.')
        else:
            print(f'Trial stopped at: {stage}. {hint}')
        print(snippet(info))
        print('Share your experience voluntarily on GitHub (public):')
        print(url)
    return 0 if ok else 1
