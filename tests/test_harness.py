import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from skill_dashboard import Dashboard
from skill_harness import bindings, evidence, registry
from skill_manage import Management, load_config, main


class HarnessTests(unittest.TestCase):
    def test_binding_overrides_shared_path_in_cli_and_dashboard(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            root = Path(directory).resolve()
            cfg = root/'manager.json'
            args = ['--config', str(cfg), 'init', '--target', f'Test={root/".agents"/"skills"}',
                    '--harness', 'Test=custom', '--source', str(Path(__file__).resolve().parents[1]),
                    '--state', str(root/'state')]
            self.assertEqual(main(args + ['--dry-run']), 0)
            self.assertFalse(cfg.exists())
            self.assertEqual(main(args + ['--yes']), 0)
            config = load_config(cfg)
            app = Management(config)
            self.assertEqual(app.listing(catalog=True)['harness'], 'custom')
            self.assertEqual(app.usage()['skills']['*']['status'], 'unsupported')
            ui = Dashboard(config['source'], config['targets'].items(), config['state'],
                           harnesses=config['harnesses'])
            self.assertEqual(ui.configuration()['targets'][0]['agent'], 'custom')
            self.assertEqual(ui.usage('0', 'example-skill')['status'], 'unsupported')
            self.assertIsNone(ui.invocation(ui.manager('0'), 'example-skill', '0')['command'])

    def test_invalid_binding_and_read_only_capabilities(self):
        for bad in ({'Other': 'custom'}, {'Test': '../bad'}, {'Test': False}):
            with self.assertRaises(ValueError):
                bindings(bad, {'Test': 'unused'})
        with tempfile.TemporaryDirectory() as directory, patch('subprocess.Popen', side_effect=AssertionError):
            path = Path(directory)/'adapter.json'
            path.write_text(json.dumps(dict(schema='harness.adapter.v1', id='demo', synthetic=True,
                                            capabilities=['execute'], argv=[sys.executable])), encoding='utf8')
            self.assertNotIn('argv', registry(path)['adapter'])

    def test_reported_reads_are_separate_from_current_hash_and_unknown(self):
        skill = dict(name='example-skill', sha256='a'*64)
        claim = dict(schema='agentctl.result.v1', harness='demo', synthetic=True, status='completed',
                     job_id='a'*32, skills_read=['example-skill'])
        agent = dict(role='reviewer', execution=dict(status='succeeded', adapter_result=claim))
        plan = dict(id='b'*32, harness='demo', synthetic=True, skills=[skill], agents=[agent])
        catalog = dict(skills=[dict(skill, sha256='b'*64)])
        report = evidence(plan, catalog, 'demo')
        self.assertFalse(report['skills'][0]['installed_match'])
        self.assertTrue(report['synthetic'])
        self.assertEqual(report['roles'][0]['reported_reads'], ['example-skill'])
        with self.assertRaises(ValueError):
            evidence(plan, catalog, 'different')
        claim['skills_read'] = ['unknown']
        with self.assertRaises(ValueError):
            evidence(plan, catalog, 'demo')
        del claim['skills_read']
        self.assertIsNone(evidence(plan, catalog, 'demo')['roles'][0]['reported_reads'])
