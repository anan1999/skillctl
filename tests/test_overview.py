import http.client
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from quality_demo import create_fixture
from skill_dashboard import make_server
from skill_manage import main
from skill_overview import overview, performance, ProjectView
from skillctl import fingerprint


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def serve(self, app):
        server = make_server(app)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def request(path, method='GET', token=app.secret):
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
            try:
                conn.request(method, path, '{}' if method == 'POST' else None,
                             {'X-Skillctl-Token': token, 'Content-Type': 'application/json'})
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()
        return request

    def test_start_no_setup_no_writes_and_no_unknown_as_match(self):
        for directory, content in [('skills', 'v1'), ('.agents/skills', 'v2')]:
            skill = self.root / directory / 'review'
            skill.mkdir(parents=True)
            (skill / 'SKILL.md').write_text(content, encoding='utf-8')
        before = fingerprint(self.root)
        buf = io.StringIO()
        with redirect_stdout(buf), patch('skill_manage.load_config', side_effect=AssertionError):
            self.assertEqual(main(['start', str(self.root), '--json']), 0)
        result = json.loads(buf.getvalue())
        self.assertEqual(result['summary'], dict(copies=2, unique=1, repeated=1, different=1,
                                                  unknown=2, issues=0))
        with patch('skill_overview.Path.cwd', return_value=self.root), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([]), 0)
        self.assertIn('repeated name', out.getvalue())
        request = self.serve(ProjectView(self.root, None))
        self.assertEqual(request('/api/config', token='bad')[0], 403)
        status, data = request('/api/config')
        self.assertEqual(status, 200)
        self.assertIn('diff', data['inspection']['skills'][1]['copy_changes'][0])
        self.assertEqual(request('/api/inventory')[0], 404)
        for route in ('preview', 'apply'):
            self.assertEqual(request('/api/'+route, 'POST')[0], 403)
        self.assertEqual(fingerprint(self.root), before)

    def test_demo_reports_never_uses_personal_configuration(self):
        with patch('skill_manage.load_config', side_effect=AssertionError), patch('skill_dashboard.serve') as serve:
            self.assertEqual(main(['dashboard', '--demo-reports', '--open']), 0)
        app, = serve.call_args.args
        self.assertTrue(app.demo)
        self.assertTrue(serve.call_args.kwargs['start_in_reports'])
        self.assertFalse(app.source.exists())

    def test_git_merge_is_noninteractive_and_times_out_safely(self):
        import subprocess
        from skillctl_content import merge_file
        with patch('skillctl_content.subprocess.run',
                   side_effect=subprocess.TimeoutExpired('git', 15)) as run:
            with self.assertRaisesRegex(ValueError, 'timed out'):
                merge_file(b'a', b'b', b'c')
        self.assertEqual(run.call_args.kwargs['stdin'], subprocess.DEVNULL)
        self.assertEqual(run.call_args.kwargs['timeout'], 15)

    def test_equal_copies_unknown_upstream_and_empty(self):
        self.assertEqual(overview(self.root)['summary']['copies'], 0)
        for parent in ('skills', '.agents/skills'):
            folder = self.root / parent / 'same'
            folder.mkdir(parents=True)
            (folder / 'SKILL.md').write_text('same')
        data = overview(self.root)
        self.assertEqual(data['summary']['different'], 0)
        self.assertEqual(data['summary']['unknown'], 2)
        self.assertEqual(data['summary']['repeated'], 1)

    def test_snapshot_scope_coverage_and_version(self):
        app = create_fixture(self.root)
        request = self.serve(app)
        before = fingerprint(self.root)
        path = '/api/report?target=0&days='
        self.assertEqual(request(path+'7', token='bad')[0], 403)
        self.assertEqual(request(path+'14')[0], 400)
        self.assertEqual(request('/api/report?target=unknown')[0], 400)
        for days, expected in ((7, 3), (30, 8)):
            status, result = request(path+str(days))
            self.assertEqual(status, 200)
            rows = {x['name']: x for x in result['skills']}
            row = rows['failure-triage']
            self.assertEqual(row['usage']['reads'], expected)
            self.assertTrue(row['usage']['is_fixture'])
            self.assertEqual(row['quality']['status'], 'passed')
            self.assertNotIn('cases', row['quality'])
            self.assertEqual(rows['untested-demo']['usage']['reads'], 0)
            self.assertIsNone(rows['untested-demo']['quality']['total'])
            self.assertNotIn(str(self.root), json.dumps(result, ensure_ascii=False))
        self.assertEqual(before, fingerprint(self.root))
        skill = app.manager('0').target / 'failure-triage' / 'SKILL.md'
        with skill.open('a', encoding='utf-8') as out:
            out.write('new revision')
        row = next(x for x in request(path+'7')[1]['skills'] if x['name']=='failure-triage')
        self.assertEqual(row['quality']['status'], 'stale')

    def test_cli_corrupt_missing_and_unsupported_are_distinct(self):
        app = create_fixture(self.root)
        manager = app.manager('0')
        config = self.root / 'manager.json'
        config.write_text(json.dumps(dict(schema_version=1, repo=str(Path(__file__).resolve().parents[1]),
            source=str(manager.source), state=str(app.state), targets={'Demo': str(manager.target)},
            quality_report=str(app.quality_report), usage_report=str(app.usage_report))))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['--config', str(config), 'report', '--days', '30']), 0)
        self.assertEqual(json.loads(out.getvalue())['days'], 30)
        for path in (app.usage_report, app.quality_report):
            path.write_bytes(b'{"x":1,"x":2}')
        for harness, report, expected in [('codex', app.usage_report, 'error'),
                                          ('pi', app.usage_report, 'unsupported'),
                                          ('codex', None, 'unavailable')]:
            result = performance(manager, harness, report, app.quality_report, 7)
            self.assertTrue(result['skills'])
            for row in result['skills']:
                self.assertEqual(row['usage']['status'], expected)
                self.assertIsNone(row['usage']['reads'])
                self.assertIsNone(row['quality']['passed'])
                self.assertEqual(row['quality']['status'], 'error')
