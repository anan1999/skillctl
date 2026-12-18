"""Project orientation and read-only, version-aware workspace reports."""

from collections import Counter
import json
from pathlib import Path
import secrets

from skill_inspect import inspect_project
from skill_quality import assess as assess_quality, parse_json
from skill_usage import assess as assess_usage


def overview(project, source=None, *, diffs=False):
    report = inspect_project(project, source, include_diff=diffs)
    rows = report['skills']
    counts = Counter(row['name'] for row in rows)
    fields = ('copy_changes', 'pinned_changes', 'upstream_changes')
    for row in rows:
        row['duplicate'] = counts[row['name']] > 1
        row['different'] = any(row[key] for key in fields)
    report['summary'] = dict(copies=len(rows), unique=len(counts),
                             repeated=sum(n > 1 for n in counts.values()),
                             different=sum(r['different'] for r in rows),
                             unknown=sum(r['upstream'] is None for r in rows),
                             issues=len(report['issues']))
    return report


class ProjectView:
    """Serve a fixed project only. No manager, receipts or mutation routes."""

    def __init__(self, project, source):
        self.project = Path(project).resolve()
        self.source = Path(source).resolve() if source else None
        self.secret = secrets.token_urlsafe(32)

    def configuration(self):
        return dict(mode='project', targets=[],
                    inspection=overview(self.project, self.source, diffs=True))


def start(args):
    project, source = getattr(args, 'project', Path.cwd()), getattr(args, 'source', None)
    report = overview(project, source)
    if getattr(args, 'json', False):
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print('skillctl  /  Project scan  ·  read only')
        print(report['project'])
        print('{unique} skills  ·  {copies} copies  ·  {repeated} repeated names  ·  '
              '{different} copies with differences  ·  {issues} issues'.format(**report['summary']))
        for row in report['skills']:
            notes = []
            if row['duplicate']:
                notes.append('repeated name')
            for label, field in [('copy', 'copy_changes'), ('pin', 'pinned_changes'),
                                 ('source', 'upstream_changes')]:
                changes = row[field]
                if changes is not None:
                    notes.append(label + (f' differs ({len(changes)} files)' if changes else ' matches'))
            if row['upstream'] is None:
                notes.append('upstream unknown')
            print('  ' + row['path'] + '  |  ' + ' · '.join(notes))
        for item in report['issues']:
            print(f"  ! {item['path']}  |  {item['reason']}")
        if not report['skills']:
            print('Checked ' + ', '.join(report['locations']))
            print('Try a disposable workspace with skillctl dashboard --demo --open')
        else:
            print('Review changes with skillctl start --open in this project.')
            if report['summary']['unknown']:
                print('Add --source DIR to compare with a local upstream collection.')
            print('To manage a copy, run skillctl init and then skillctl dashboard --open.')
    if getattr(args, 'open', False):
        from skill_dashboard import serve
        serve(ProjectView(project, source), open_browser=True)
    return int(bool(report['issues']))


def _snapshot(path):
    if path is None:
        return None, False
    try:
        with Path(path).open('rb') as stream:
            data = stream.read(2 * 1024 * 1024 + 1)
        if len(data) > 2 * 1024 * 1024:
            raise ValueError('Report too large')
        value = parse_json(data.decode('utf-8-sig'))
        if not isinstance(value, dict):
            raise ValueError('Expected a report object')
        return value, False
    except (OSError, ValueError, RecursionError):
        return None, True


def performance(manager, harness, usage_path, quality_path, days):
    """Read snapshots once. Never read session logs or return model answers."""
    if type(days) is not int or days not in (7, 30):
        raise ValueError('Expected 7 or 30 days')
    usage, bad_usage = _snapshot(usage_path if harness == 'codex' else None)
    quality, bad_quality = _snapshot(quality_path)
    rows = []
    excluded = 0
    for row in manager.scan():
        if not row.get('adoptable') or not row.get('files'):
            excluded += 1
            continue
        name = row['name']
        u = assess_usage(usage, name, days, harness=harness)
        q = assess_quality(quality, name, row['files'])
        if bad_usage:
            u['status'] = 'error'
        if bad_quality:
            q['status'] = 'error'
        rows.append({
            'name': name,
            'usage': {k: u.get(k) for k in ('status', 'reads', 'conversations', 'stale',
                                            'partial', 'is_fixture', 'window_end', 'last_read')},
            'quality': {'status': q['status'],
                        'passed': q['passed'] if q['total'] else None,
                        'total': q['total'] or None, 'version': q['version']},
        })
    return dict(schema='skillctl.performance.v1', days=days, harness=harness,
                excluded=excluded, skills=sorted(rows, key=lambda item: item['name']))
