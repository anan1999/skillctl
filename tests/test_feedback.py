"""Public trial, feedback privacy and form routing."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import skill_feedback as feedback
import skill_manage

ROOT = Path(__file__).resolve().parents[1]


class FeedbackTests(unittest.TestCase):
    def cli(self, *args):
        out = StringIO()
        with redirect_stdout(out), patch('socket.socket', side_effect=AssertionError('Offline only')):
            code = skill_manage.main(['--config', 'nonexistent-config.json', *args])
        return code, out.getvalue()

    def test_trial_runs_offline_without_config_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as root, patch('tempfile.tempdir', root):
            with patch('webbrowser.open') as browser:
                code, output = self.cli('try', '--json')
                browser.assert_not_called()
            self.assertEqual(list(Path(root).iterdir()), [])
        self.assertEqual(code, 0, output)
        data = json.loads(output)
        self.assertTrue(data['ok'])
        self.assertIsNone(data['failed_step'])
        self.assertEqual(len(data['checks']), 6)
        self.assertIn('Rollback', data['checks'][-1])
        self.assertNotIn('skillctl-try-', output)
        self.assertNotIn(feedback.demo.LOCAL, output)

    def test_git_missing_is_actionable_and_not_a_pass(self):
        with patch('shutil.which', return_value=None), patch('demo.run_demo') as run:
            code, output = self.cli('try', '--json')
            run.assert_not_called()
        self.assertEqual(code, 1)
        data = json.loads(output)
        self.assertFalse(data['ok'])
        self.assertIn('git --version', data['hint'])
        self.assertEqual(data['checks'], [])
        self.assertEqual(data['failed_step'], 'Git')

    def test_failure_hides_private_details_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as root, patch('tempfile.tempdir', root):
            with patch('demo.run_demo', side_effect=OSError('private-name/input')):
                code, output = self.cli('try')
            self.assertEqual(list(Path(root).iterdir()), [])
        self.assertEqual(code, 1)
        self.assertIn('update and merge', output)
        self.assertNotIn('private-name', output)
        self.assertNotIn('Trial passed', output)

    def test_rollback_must_restore_files(self):
        rollback = feedback.Manager.rollback

        def broken(manager, skill, apply=True):
            if not apply:
                return rollback(manager, skill, apply=False)
            return {'action': 'rolled-back'}

        with patch.object(feedback.Manager, 'rollback', broken):
            code, output = self.cli('try', '--json')
        data = json.loads(output)
        self.assertEqual(code, 1)
        self.assertFalse(data['ok'])
        self.assertEqual(data['failed_step'], 'rollback')
        self.assertEqual(len(data['checks']), 5)

    def test_minimal_environment_and_dry_run_by_default(self):
        with patch('webbrowser.open') as browser, patch('shutil.which', return_value='/private-name/git'):
            code, output = self.cli('feedback', '--json')
            browser.assert_not_called()
        self.assertEqual(code, 0)
        data = json.loads(output)
        self.assertEqual(set(data), {'form', 'environment'})
        self.assertEqual(set(data['environment']), {'skillctl', 'OS', 'Python', 'Git'})
        self.assertEqual(data['form'], feedback.ISSUES + '01-trial.yml')
        self.assertNotIn('private-name', output)
        self.assertIn(f'version = "{feedback.VERSION}"', (ROOT/'pyproject.toml').read_text(encoding='utf8'))

    def test_open_only_passes_static_url(self):
        for kind, filename in feedback.FORMS.items():
            self.assertTrue((ROOT/'.github'/'ISSUE_TEMPLATE'/filename).is_file())
            with patch('webbrowser.open', return_value=True) as browser:
                code, output = self.cli('feedback', kind, '--open')
                self.assertEqual(code, 0)
                browser.assert_called_once_with(feedback.ISSUES + filename)
                self.assertIn(feedback.ISSUES + filename, output)

    def test_browser_unavailable_keeps_manual_link(self):
        with patch('webbrowser.open', side_effect=OSError('private-name')):
            code, output = self.cli('feedback', 'bug', '--open')
        self.assertEqual(code, 1)
        self.assertNotIn('private-name', output)
        self.assertIn(feedback.ISSUES + '02-bug.yml', output)


if __name__ == '__main__':
    unittest.main()
