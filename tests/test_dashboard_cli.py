import io
import json
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from skill_manage import main


class DashboardCommandTests(unittest.TestCase):
    def test_demo_ignores_configuration_and_cleans_up(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / 'manager.json'
            config.write_text('invalid configuration', encoding='utf-8')
            with patch('skill_dashboard.serve') as serve:
                self.assertEqual(main(['--config', str(config), 'dashboard', '--demo', '--open']), 0)
            app, = serve.call_args.args
            self.assertEqual([t['label'] for t in app.targets.values()], ['Pi demo', 'Codex demo'])
            self.assertEqual(serve.call_args.kwargs, {'open_browser': True, 'start_in_library': True})
            self.assertFalse(app.source.parent.exists())
            self.assertEqual(config.read_text(encoding='utf-8'), 'invalid configuration')

    def test_dashboard_uses_saved_locations_and_reports(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            config = root / 'config.json'
            settings = {key: str(root / key) for key in ('source', 'state', 'quality_report', 'usage_report')}
            Path(settings['source']).mkdir()
            settings.update(schema_version=1, targets={'Project': str(root / 'skills')})
            config.write_text(json.dumps(settings), encoding='utf-8')
            with patch('skill_dashboard.serve') as serve:
                self.assertEqual(main(['--config', str(config), 'dashboard']), 0)
            app, = serve.call_args.args
            self.assertEqual(app.targets['0']['path'], str(root / 'skills'))
            for key in ('source', 'state', 'quality_report', 'usage_report'):
                self.assertEqual(getattr(app, key), Path(settings[key]))
            self.assertFalse(serve.call_args.kwargs['open_browser'])

    def test_missing_configuration_explains_both_starting_points(self):
        with TemporaryDirectory() as directory, redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as raised:
                main(['--config', str(Path(directory) / 'missing'), 'dashboard'])
            self.assertEqual(raised.exception.code, 2)
            self.assertIn('skillctl init', error.getvalue())
            self.assertIn('skillctl dashboard --demo', error.getvalue())
