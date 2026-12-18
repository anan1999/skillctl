import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from skill_harness import check_dispatch
from skill_manage import main


class BudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'report.json'
        self.row = dict(schema='agentctl.dispatch.v1', id='c'*32, level='simple',
                        harness='openai-responses', source='api-grant', status='stopped',
                        reason='grant_unknown', reserved_cents=0, input_tokens=None, output_tokens=None)

    def save(self):
        self.file.write_text(json.dumps(self.row), encoding='utf-8')

    def test_stop_exit_and_no_invocation(self):
        self.save()
        with patch('subprocess.Popen', side_effect=AssertionError), redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(['budget', '--receipt', str(self.file)]), 1)
        result = json.loads(stream.getvalue())
        self.assertFalse(result['ok'])
        self.assertFalse(result['binding_checked'])
        self.assertIsNone(result['input_tokens'])
        self.assertEqual(result['reason'], 'grant_unknown')

    def test_binding_and_private_fields(self):
        self.row.update(status='completed', reason=None, input_tokens=51, output_tokens=2,
                        reserved_cents=3, remaining_cents=350, expires_at=1234567890)
        self.save()
        self.assertTrue(check_dispatch(self.file, 'openai-responses')['binding_checked'])
        with self.assertRaises(ValueError):
            check_dispatch(self.file, 'codex')
        self.row['secret'] = 'do not echo'
        self.save()
        with self.assertRaises(ValueError):
            check_dispatch(self.file)

    def test_cannot_claim_paid_route_or_forge_hold(self):
        for change in (dict(source='paid'), dict(reserved_cents=False), dict(harness='other'),
                       dict(reason='unknown'), dict(status='completed'), dict(output_tokens=0)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.file.write_text(json.dumps(dict(self.row, **change)), encoding='utf-8')
                check_dispatch(self.file)

    def test_protected_home_blocks_legacy_execution(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from budget_report import require_unprotected
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"AGENTCTL_HOME": home}):
            require_unprotected()
            for marker in ("protected-v1", "grant-v1.json", "dispatch.lock"):
                path = Path(home) / marker
                path.touch()
                with self.assertRaises(ValueError):
                    require_unprotected()
                path.unlink()
