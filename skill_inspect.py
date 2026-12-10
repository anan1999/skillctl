"""Inspect project-local skills and compare them with available file evidence."""
from collections import Counter
from dataclasses import dataclass
import json
import os
from pathlib import Path

import skill_lock
from skill_init import path_value
from skillctl import AGENTS, fingerprint
from skillctl_content import MAX_TEXT_BYTES, is_link, text_diff


LOCATIONS = tuple(dict.fromkeys(['skills', *(agent['project'] for agent in AGENTS.values())]))


def add_parser(sub):
    parser = sub.add_parser('inspect', help='Inspect project skills without configuring or installing anything')
    parser.add_argument('project', nargs='?', type=Path, default=Path('.'))
    parser.add_argument('--source', type=Path, metavar='DIR',
                        help='Compare with DIR/<skill>/SKILL.md in a local upstream collection')
    parser.add_argument('--check', choices=('copies', 'pins'),
                        help='Require matching copies or matching project pins; incomplete checks also exit nonzero')
    parser.add_argument('--diff', action='store_true', help='Show changed lines from the reference to the project copy')
    parser.add_argument('--json', action='store_true', help='Print machine-readable results')


@dataclass
class Snapshot:
    """File hashes and their source for optional, on-demand line previews."""
    label: str
    hashes: dict
    folder: Path | None = None
    objects: dict | None = None

    def content(self, name):
        sha = self.hashes.get(name)
        if sha is None:
            return None
        if self.folder is None:
            return self.objects[sha]
        path = skill_lock.safe_path(self.folder / name)
        with path.open('rb') as stream:
            data = stream.read(MAX_TEXT_BYTES + 1)
        if len(data) <= MAX_TEXT_BYTES and skill_lock.digest(data) != sha:
            raise ValueError(f'{name} changed during inspection; rerun to see its diff')
        return data


def differences(current, reference, include_diff):
    changes = []
    for name in sorted(current.hashes.keys() | reference.hashes.keys()):
        if current.hashes.get(name) == reference.hashes.get(name):
            continue
        change = 'modified'
        if name not in reference.hashes:
            change = 'added'
        elif name not in current.hashes:
            change = 'removed'
        item = {'file': name, 'change': change}
        if include_diff:
            item.update(text_diff(reference.content(name), current.content(name),
                                  f'{reference.label}/{name}', f'{current.label}/{name}'))
        changes.append(item)
    return changes


def discover_project(project, issues):
    folders, links = [], {}
    for location in LOCATIONS:
        directory = project/location
        try:
            path_value(directory)
            if not directory.exists():
                continue
            children = sorted(directory.iterdir(), key=lambda p: p.name)
        except (ValueError, OSError) as error:
            issues.append({'path': location, 'reason': str(error)})
            continue
        for child in children:
            try:
                if is_link(child):
                    # Read the link itself. Only recognize destinations found independently below.
                    target = child.readlink()
                    # Windows readlink returns absolute targets in the verbatim path namespace.
                    if os.name == 'nt':
                        spelling = target.as_posix()
                        if spelling.startswith('//?/UNC/'):
                            target = Path('//' + spelling[8:])
                        elif spelling.startswith('//?/'):
                            target = Path(spelling[4:])
                    # Cancel only leading parent steps from the known project folder.
                    # A path like another-link/../skill may name a different directory.
                    parts = list(target.parts)
                    while parts and parts[0] == '..':
                        parts.pop(0)
                    if '..' in parts:
                        raise ValueError('Indirect link skipped')
                    links[child] = Path(os.path.normpath(child.parent/target))
                elif child.is_dir():
                    marker = child/'SKILL.md'
                    if is_link(marker):
                        raise ValueError('Linked SKILL.md skipped')
                    if marker.is_file():
                        folders.append(child)
            except (ValueError, OSError) as error:
                issues.append({'path': child.relative_to(project).as_posix(), 'reason': str(error)})
    return folders, links


def evaluate_check(mode, rows, issues, pins):
    field = 'copy_changes' if mode == 'copies' else 'pinned_changes'
    compared = [row for row in rows if row[field] is not None]
    changed = sum(len(row[field]) for row in compared)
    missing = sorted(pins.keys() - {row['name'] for row in rows}) if mode == 'pins' else []
    if changed or missing:
        status = 'failed'
    elif issues or not compared:
        status = 'incomplete'
    else:
        status = 'passed'
    return {'mode': mode, 'status': status, 'comparisons': len(compared),
            'changed_files': changed, 'missing_pins': missing}


def inspect_project(project, source=None, *, check=None, include_diff=False):
    project = path_value(project)
    if not project.is_dir():
        raise ValueError('Project directory does not exist: ' + str(project))
    if source is not None:
        source = path_value(source)
        if not source.is_dir():
            raise ValueError('Upstream skill collection does not exist: ' + str(source))

    rows, issues = [], []
    pins, objects = {}, {}
    lock = project/'skillctl.lock.json'
    if is_link(lock) or lock.exists():
        try:
            value, objects, _ = skill_lock.load(lock)
            pins = {entry['name']: entry for entry in value['skills']}
        except (OSError, ValueError, KeyError, TypeError) as error:
            issues.append({'path': lock.name, 'reason': str(error)})

    folders, links = discover_project(project, issues)
    aliases = []
    for link, destination in links.items():
        relative = link.relative_to(project).as_posix()
        if destination in folders:
            aliases.append({'path': relative, 'target': destination.relative_to(project).as_posix()})
        else:
            issues.append({'path': relative, 'reason': 'Link is outside the discovered skill copies; skipped'})

    counts = Counter(folder.name for folder in folders)
    peers = {}
    for folder in folders:
        name = folder.name
        path = folder.relative_to(project).as_posix()
        row = {'path': path, 'name': name, 'upstream': None, 'upstream_changes': None,
               'pinned_changes': None, 'compared_copy': None, 'copy_changes': None}
        rows.append(row)
        pin = pins.get(name, {})
        upstream = pin.get('upstream_files')
        evidence = 'lockfile upstream snapshot' if upstream is not None else None
        try:
            other = source/name if source is not None else None
            linked_source = other is not None and (is_link(other) or is_link(other/'SKILL.md'))
            has_source = other is not None and not linked_source and (other/'SKILL.md').is_file()
            if linked_source:
                issues.append({'path': path, 'reason': 'Linked upstream skill skipped'})
            if not (pin or has_source or counts[name] > 1):
                continue
            hashes = fingerprint(folder)
            if hashes is None:
                raise ValueError('Skill disappeared during inspection')
            current = Snapshot(path, hashes, folder=folder)
            if counts[name] > 1:
                if name in peers:
                    first = peers[name]
                    row['copy_changes'] = differences(current, first, include_diff and check != 'pins')
                    row['compared_copy'] = first.label
                else:
                    peers[name] = current
            if pin:
                reference = Snapshot(f'skillctl.lock.json/pinned/{name}', pin['files'], objects=objects)
                row['pinned_changes'] = differences(current, reference, include_diff and check != 'copies')
            if has_source:
                if other.samefile(folder):
                    raise ValueError('Selected upstream is the inspected copy')
                upstream = fingerprint(other)
                if upstream is None:
                    raise ValueError('Upstream skill disappeared during inspection')
                evidence = 'local upstream folder'
            if upstream is not None:
                if has_source:
                    reference = Snapshot(f'upstream/{name}', upstream, folder=other)
                else:
                    reference = Snapshot(f'skillctl.lock.json/upstream/{name}', upstream, objects=objects)
                row['upstream_changes'] = differences(current, reference, include_diff and check is None)
                row['upstream'] = evidence
        except (ValueError, OSError) as error:
            issues.append({'path': path, 'reason': str(error)})
    report = {'project': str(project), 'locations': LOCATIONS, 'skills': rows, 'aliases': aliases, 'issues': issues}
    if check is not None:
        report['check'] = evaluate_check(check, rows, issues, pins)
    return report


def print_changes(changes, indent):
    for item in changes:
        print(f"{indent}{item['change']}: {item['file']}")
        if 'diff' in item:
            patch = item['diff'] or 'Binary, non-UTF-8 or large file; line diff unavailable.'
            for line in patch.rstrip('\n').split('\n'):
                # File text can contain terminal control characters.
                line = ''.join(c if c.isprintable() or c == '\t' else ascii(c)[1:-1] for c in line)
                print(indent + '  ' + line)


def print_check(report):
    check = report['check']
    mode = check['mode']
    print(f"Skill check ({mode}): {check['status'].upper()} | comparisons: {check['comparisons']} | "
          f"file differences: {check['changed_files']}")
    for row in report['skills']:
        changes = row['copy_changes'] if mode == 'copies' else row['pinned_changes']
        if changes:
            reference = row['compared_copy'] if mode == 'copies' else 'skillctl.lock.json'
            print(f"  {row['path']} compared with {reference}")
            print_changes(changes, '    ')
    for name in check['missing_pins']:
        print(f"  Missing pinned skill in inspected locations: {name}")
    for issue in report['issues']:
        print(f"  Could not inspect {issue['path']}: {issue['reason']}")
    if not check['comparisons']:
        if mode == 'copies':
            print('No same-name skill copies to compare. Shared links refer to one copy.')
        else:
            print('No installed copies were compared with a validated project skillctl.lock.json.')


def run(args):
    report = inspect_project(args.project, args.source, check=args.check, include_diff=args.diff)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.check:
        print_check(report)
    else:
        print('Project:', report['project'])
        print(f"Found {len(report['skills'])} skill copies.")
        for row in report['skills']:
            changes = row['upstream_changes']
            if changes is None:
                status = 'upstream unknown'
            elif not changes:
                status = 'matches ' + row['upstream']
            else:
                status = f"{len(changes)} file(s) differ from {row['upstream']}"
            print(f"  {row['path']}  |  {status}")
            print_changes(changes or [], '    ')
            if row['pinned_changes'] is not None:
                count = len(row['pinned_changes'])
                print('    Project pin: ' + (f'{count} file(s) differ' if count else 'matches'))
                print_changes(row['pinned_changes'], '      ')
            if row['compared_copy'] is not None:
                count = len(row['copy_changes'])
                print(f"    Compared with {row['compared_copy']}: " + (f'{count} file(s) differ' if count else 'matches'))
                print_changes(row['copy_changes'], '      ')
        for alias in report['aliases']:
            print(f"  {alias['path']} -> {alias['target']} (shared copy)")
        for issue in report['issues']:
            print(f"  Could not inspect {issue['path']}: {issue['reason']}")
        if not report['skills']:
            print('Checked project folders: ' + ', '.join(LOCATIONS))
            print('Try skillctl demo to see an example project.')
        elif any(row['upstream'] is None for row in report['skills']):
            print('To compare unknown skills, rerun with --source DIR, where DIR contains the upstream skill folders.')
        elif any(row['upstream_changes'] for row in report['skills']):
            print('Review the listed files before applying an upstream update.')
    if not args.diff and not args.json:
        fields = {'pins': ('pinned_changes',), 'copies': ('copy_changes',),
                  None: ('pinned_changes', 'copy_changes', 'upstream_changes')}
        if any(row[field] for row in report['skills'] for field in fields[args.check]):
            print('Add --diff to see which lines changed.')
    if args.check:
        return 0 if report['check']['status'] == 'passed' else 1
    return 1 if report['issues'] else 0
