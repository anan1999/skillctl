"""Serve the local skillctl management page; Python standard library only."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import parse_qs, urlsplit
import webbrowser

from skillctl import AGENTS, Manager, fingerprint
from skillctl_content import valid_name
from skill_overview import ProjectView, performance
from skill_quality import assess, parse_json
from skill_usage import assess as assess_usage


ROOT = Path(__file__).resolve().parent
MAX_REPORT_BYTES = 2 * 1024 * 1024


def target_agent(path):
    normalized = str(path).replace('\\', '/').rstrip('/').lower()
    for agent, endings in [('pi', ('.pi/skills', '.pi/agent/skills')),
                           ('codex', ('.agents/skills', '.codex/skills')),
                           ('claude-code', ('.claude/skills',)), ('cursor', ('.cursor/skills',))]:
        if any(normalized.endswith('/' + ending) for ending in endings):
            return agent
    return None


class Dashboard:
    def __init__(self, source, targets, state, quality_report=None, usage_report=None):
        self.quality_report = Path(quality_report) if quality_report is not None else None
        self.usage_report = Path(usage_report) if usage_report is not None else None
        self.source = Path(source).resolve()
        self.targets = {str(i): {'label': label, 'path': str(Path(path).expanduser().absolute())}
                        for i, (label, path) in enumerate(targets)}
        self.state = Path(state)
        self.demo = False
        self.secret = secrets.token_urlsafe(32)
        self.plans = {}
        self.lock = threading.RLock()
        for target in self.targets:
            self.manager(target)  # validate configuration before opening a port

    def manager(self, target):
        if target not in self.targets:
            raise ValueError('Unknown target; use a configured target from the page.')
        return Manager(self.source, self.targets[target]['path'], self.state)

    def configuration(self):
        # No filesystem scan: refresh can show the configured scope immediately.
        return {'source': str(self.source), 'demo': self.demo, 'targets': [
            {'id': target_id, **config, 'agent': target_agent(config['path'])} for target_id, config in self.targets.items()]}

    def inventory(self, target=None):
        if target is not None and target not in self.targets:
            raise ValueError('Unknown target; use a configured target from the page.')
        targets = []
        for target_id, config in self.targets.items():
            if target is not None and target != target_id:
                continue
            try:
                m = self.manager(target_id)
                rows = m.scan()
                db = m.db()
                found = {row['name'] for row in rows if Path(row['path']).parent == m.target}
                for name in m.names:
                    if name not in found:
                        try:
                            rows.append({**m.inspect(name, db), 'path': str(m.target / name), 'adoptable': False})
                        except (ValueError, OSError) as error:
                            rows.append({'name': name, 'path': str(m.target / name), 'status': 'invalid', 'error': str(error), 'adoptable': False})
                for row in rows:
                    folder = Path(row.get('path', ''))
                    row['description'] = ''
                    description_folder = folder if (folder / 'SKILL.md').is_file() else m.sources.get(row['name'], folder)
                    if row['status'] not in ('invalid', 'linked') and (description_folder / 'SKILL.md').is_file():
                        # Small description excerpt for local search, never rendered as HTML.
                        import re
                        text = (description_folder / 'SKILL.md').read_text(encoding='utf-8-sig')
                        match = re.search(r'^description:\s*(.+)$', text, re.M)
                        row['description'] = match[1] if match else ''
                    row['present'] = row['status'] != 'linked' and (folder / 'SKILL.md').is_file()
                    row['managed'] = row['name'] in db['installed'] and folder.parent == m.target
                    row['has_source'] = row['name'] in m.sources
                    row['rollback_depth'] = len(db['history'].get(row['name'], [])) if folder.parent == m.target else 0
                installed = sum(row['present'] for row in rows)
                managed = sum(row['present'] and row['managed'] for row in rows)
                counts = {'installed': installed, 'managed': managed, 'unmanaged': installed - managed,
                          'missing': sum(not row['present'] and row['has_source'] and row['status'] != 'linked' for row in rows),
                          'attention': sum(row['status'] in ('invalid', 'linked', 'nested') for row in rows)}
                targets.append({'id': target_id, **config, 'agent': target_agent(config['path']), 'skills': rows, 'counts': counts})
            except (ValueError, OSError) as error:
                targets.append({'id': target_id, **config, 'skills': [], 'error': str(error)})
        return {'source': str(self.source), 'targets': targets}

    def detail(self, target, name):
        if not valid_name(name):
            raise ValueError('Invalid skill name')
        m = self.manager(target)
        result = {'name': name, 'local_files': fingerprint(m.target / name),
                  'upstream_files': m.validate(name) if name in m.sources else None,
                  'receipt': m.db()['installed'].get(name)}
        result['comparison'] = m.diff(name, True) if name in m.sources else None
        result['invocation'] = self.invocation(m, name)
        return result

    def quality(self, target, name):
        """Assess the one configured local report; a bad report is data, not an HTTP error."""
        if not valid_name(name):
            raise ValueError('Invalid skill name')
        files = fingerprint(self.manager(target).target / name)
        report, problem = None, None
        if self.quality_report is not None:
            try:
                with self.quality_report.open('rb') as handle:
                    data = handle.read(MAX_REPORT_BYTES + 1)
                if len(data) > MAX_REPORT_BYTES:
                    raise ValueError('Quality report is larger than 2 MiB')
                report = parse_json(data.decode('utf-8-sig'))
            except (ValueError, OSError) as error:
                problem = 'Quality report cannot be read: ' + (
                    str(error) if isinstance(error, ValueError) else error.__class__.__name__)
        result = assess(report, name, files)
        if problem:
            result.update(status='error', error=problem)
        result['configured'] = self.quality_report is not None
        return result

    def usage(self, target, name, days=7):
        """Read a configured aggregate snapshot, never session logs on an HTTP request."""
        if not valid_name(name) or type(days) is not int or days not in (7, 30):
            raise ValueError('Expected a valid skill name and days=7 or 30')
        if target not in self.targets:
            raise ValueError('Unknown target')
        harness = target_agent(self.targets[target]['path'])
        if harness != 'codex':
            return assess_usage(None, name, days, harness=harness)
        report = None
        if self.usage_report is not None:
            try:
                with self.usage_report.open('rb') as handle:
                    data = handle.read(MAX_REPORT_BYTES + 1)
                if len(data) > MAX_REPORT_BYTES:
                    raise ValueError('Usage report is larger than 2 MiB')
                report = parse_json(data.decode('utf-8-sig'))
                if not isinstance(report, dict):
                    raise ValueError('Usage report must be an object')
            except (ValueError, OSError, RecursionError):
                return {'status': 'error', 'reads': None, 'conversations': None,
                        'days': days, 'error': 'Usage snapshot cannot be read; collect it again.'}
        return assess_usage(report, name, days, harness=harness)

    def invocation(self, manager, name):
        path = manager.target / name / 'SKILL.md'
        agent = target_agent(manager.target)
        present = False
        error = None
        try:
            manager.validate_folder(path.parent, name)
            present = True
        except (ValueError, OSError) as problem:
            error = str(problem)
        command = AGENTS[agent]['invoke'] + name if agent else None
        prompt = (f'{command}\n' if command else '') + (
            f'請使用 {name}。先讀取以下 SKILL.md：\n{path}\n'
            '先說明適用範圍與必要前置條件，這次只做唯讀檢查，不修改檔案、設備或設定。'
            '若無法讀取請明確告知，並回報實際讀取路徑與工具結果。')
        return {'agent': agent, 'installed': present, 'error': error, 'path': str(path),
                'command': command, 'prompt': prompt, 'runtime_verified': False}

    def diagnose(self, target, name=None):
        if name is not None and not valid_name(name):
            raise ValueError('Invalid skill name')
        m = self.manager(target)
        names = [name] if name else sorted(set(m.names) | {
            row['name'] for row in m.scan() if Path(row['path']).parent == m.target})
        roots = [Path(config['path']) for key, config in self.targets.items() if key != target]
        result = m.doctor(roots, names=names)
        result.update(target=self.targets[target], agent=target_agent(m.target), runtime_verified=False,
                      scope='僅檢查已配置的本機位置、檔案、收據與同名副本；未驗證 agent 載入或執行依賴。')
        return result

    def preview(self, target, name, action):
        if action not in ('adopt', 'keep', 'merge', 'install', 'rollback') or not valid_name(name):
            raise ValueError('Invalid action or skill name')
        with self.lock:
            m = self.manager(target)
            stamp = m.preview_stamp(name, action)
            if action == 'install':
                result = m.install(name, apply=False)
            elif action == 'rollback':
                result = m.rollback(name, apply=False)
            else:
                result = m.adopt(name) if action == 'adopt' else m.reconcile(name, action)
            m.verify_preview(name, stamp, action)
            now = time.monotonic()
            self.plans = {key: plan for key, plan in self.plans.items() if plan['expires'] > now}
            if len(self.plans) >= 128:
                self.plans.pop(next(iter(self.plans)))
            plan_id = None
            if result.get('ok', True) and result.get('action') != 'unchanged':
                plan_id = secrets.token_urlsafe(24)
                self.plans[plan_id] = {'target': target, 'name': name, 'action': action,
                                       'stamp': stamp, 'expires': now + 600}
            return {'plan_id': plan_id, 'expires_in_seconds': 600 if plan_id else 0,
                    'target': self.targets[target], 'target_id': target, 'name': name, 'action': action, 'result': result,
                    'comparison': m.diff(name, True) if name in m.sources and action != 'rollback' else None}

    def apply(self, plan_id):
        with self.lock:
            plan = self.plans.pop(plan_id, None)
            if not plan or plan['expires'] <= time.monotonic():
                raise ValueError('Preview expired or was already used. Preview again before applying.')
            m = self.manager(plan['target'])
            if plan['action'] == 'install':
                result = m.install(plan['name'], expected=plan['stamp'])
            elif plan['action'] == 'rollback':
                result = m.rollback(plan['name'], expected=plan['stamp'])
            elif plan['action'] == 'adopt':
                result = m.adopt(plan['name'], apply=True, expected=plan['stamp'])
            else:
                result = m.reconcile(plan['name'], plan['action'], apply=True, expected=plan['stamp'])
            if result.get('ok') is False:
                raise ValueError('Reconciliation blocked; preview again to inspect conflicts.')
            return {'ok': True, 'result': result}


def make_server(app, port=0):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # do not log skill paths or capability headers

        def reply(self, code, value, content_type='application/json; charset=utf-8'):
            data = json.dumps(value, ensure_ascii=False).encode() if isinstance(value, dict) else value
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(data)

        def authorized(self, api=False):
            expected_host = '127.0.0.1:' + str(self.server.server_port)
            origin = self.headers.get('Origin')
            if self.headers.get('Host') != expected_host or (origin is not None and origin != 'http://' + expected_host):
                self.reply(403, {'error': 'Only this local dashboard origin is allowed.'})
                return False
            if api and not hmac.compare_digest(self.headers.get('X-Skillctl-Token', ''), app.secret):
                self.reply(403, {'error': 'Reload the local dashboard before using its API.'})
                return False
            return True

        def do_GET(self):
            path = urlsplit(self.path)
            if not self.authorized(path.path.startswith('/api/')):
                return
            try:
                if path.path in ('/', '/dashboard.js', '/dashboard.css'):
                    filenames, mime = {'/': (('skill_dashboard.html',), 'text/html'),
                                       '/dashboard.js': (('skill_dashboard.js', 'skill_reports.js', 'skill_tasks.js'), 'text/javascript'),
                                       '/dashboard.css': (('skill_dashboard.css', 'skill_tasks.css', 'skill_workspace.css'), 'text/css')}[path.path]
                    data = b'\n'.join((ROOT / filename).read_bytes() for filename in filenames)
                    if path.path == '/':
                        from skill_feedback import environment, snippet
                        data = data.replace(b'__SESSION_TOKEN__', app.secret.encode())
                        data = data.replace(b'__FEEDBACK_ENV__', snippet(environment()).encode())
                    self.reply(200, data, mime + '; charset=utf-8')
                elif path.path == '/api/config':
                    self.reply(200, app.configuration())
                elif isinstance(app, ProjectView):
                    self.reply(404, {'error': 'Read-only project view'})
                elif path.path == '/api/report':
                    query = parse_qs(path.query)
                    with app.lock:
                        manager = app.manager(query['target'][0])
                        self.reply(200, performance(manager, target_agent(manager.target),
                                                    app.usage_report, app.quality_report,
                                                    int(query.get('days', ['7'])[0])))
                elif path.path == '/api/inventory':
                    query = parse_qs(path.query)
                    with app.lock:
                        self.reply(200, app.inventory(query.get('target', [None])[0]))
                elif path.path == '/api/detail':
                    query = parse_qs(path.query)
                    with app.lock:
                        self.reply(200, app.detail(query['target'][0], query['name'][0]))
                elif path.path == '/api/quality':
                    query = parse_qs(path.query)
                    with app.lock:
                        self.reply(200, app.quality(query['target'][0], query['name'][0]))
                elif path.path == '/api/usage':
                    query = parse_qs(path.query)
                    self.reply(200, app.usage(query['target'][0], query['name'][0],
                                              int(query.get('days', ['7'])[0])))
                elif path.path == '/api/doctor':
                    query = parse_qs(path.query)
                    with app.lock:
                        self.reply(200, app.diagnose(query['target'][0], query.get('name', [None])[0]))
                else:
                    self.reply(404, {'error': 'Not found'})
            except (ValueError, OSError, KeyError) as error:
                self.reply(400, {'error': str(error)})

        def do_POST(self):
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 16384:
                    raise ValueError('Expected a small JSON request.')
                # Drain bounded request bodies before rejecting credentials. Closing
                # with unread bytes can reset the connection before Windows clients
                # receive the explanatory 403 response.
                self.connection.settimeout(10)
                payload = self.rfile.read(size)
                if not self.authorized(True):
                    return
                if isinstance(app, ProjectView):
                    self.reply(403, {'error': 'Read-only project view'})
                    return
                if self.headers.get('Content-Type') != 'application/json' or len(payload) != size:
                    raise ValueError('Expected a complete JSON request.')
                body = json.loads(payload)
                if not isinstance(body, dict):
                    raise ValueError('Expected a JSON object.')
                if self.path == '/api/preview':
                    if set(body) != {'target', 'name', 'action'} or not all(isinstance(v, str) for v in body.values()):
                        raise ValueError('Expected target, name and action strings.')
                    result = app.preview(**body)
                elif self.path == '/api/apply':
                    if set(body) != {'plan_id'} or not isinstance(body['plan_id'], str):
                        raise ValueError('Expected a preview ID.')
                    result = app.apply(body['plan_id'])
                else:
                    self.reply(404, {'error': 'Not found'})
                    return
                self.reply(200, result)
            except (ValueError, OSError, KeyError) as error:
                self.reply(409, {'error': str(error)})

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def serve(app, *, open_browser=False, port=0, start_in_library=False, start_in_reports=False):
    with make_server(app, port) as server:
        url = 'http://127.0.0.1:' + str(server.server_port)
        if start_in_reports:
            url += '/#reports'
        elif start_in_library:
            url += '/#library'
        print(url, flush=True)
        try:
            if open_browser:
                webbrowser.open(url)
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--state', type=Path, default=Path.home() / '.codex/skill-manager-state')
    parser.add_argument('--project', type=Path, default=Path.cwd())
    parser.add_argument('--agent', choices=AGENTS, action='append')
    parser.add_argument('--target', action='append', help='Named custom target: LABEL=PATH; repeat for multiple directories')
    parser.add_argument('--port', type=int, default=0, help='Loopback port (default: choose a free port)')
    parser.add_argument('--quality-report', type=Path, help='Optional local text-simulation quality report to show per skill')
    parser.add_argument('--usage-report', type=Path, help='Optional aggregate snapshot from skill_usage.py collect')
    parser.add_argument('--open', action='store_true')
    args = parser.parse_args()
    if args.target and args.agent:
        parser.error('Choose --target or --agent')
    if not args.project.is_dir():
        parser.error('Project directory does not exist')
    if args.target:
        targets = [entry.split('=', 1) for entry in args.target]
        if any(len(entry) != 2 or not all(entry) for entry in targets):
            parser.error('Each --target must be LABEL=PATH')
    else:
        targets = [(agent, args.project / AGENTS[agent]['project']) for agent in (args.agent or AGENTS)]
    app = Dashboard(args.source, targets, args.state, args.quality_report, args.usage_report)
    serve(app, port=args.port, open_browser=args.open)


if __name__ == '__main__':
    main()
