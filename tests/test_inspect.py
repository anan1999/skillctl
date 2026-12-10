import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from skill_inspect import inspect_project
import skill_lock
from skillctl import Manager


REPO = Path(__file__).resolve().parents[1]


class InspectTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root/'project with spaces'
        self.project.mkdir()
        self.source = self.root/'source'
        self.skill = self.source/'demo'
        self.skill.mkdir(parents=True)
        (self.skill/'SKILL.md').write_text('---\nname: demo\ndescription: Demo.\n---\nOriginal\n')

    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', '-X', 'utf8', str(REPO/'skill_manage.py'),
                               '--config', str(self.root/'absent-config'), 'inspect', *args],
                              cwd=self.project, capture_output=True, encoding='utf-8')

    def test_empty_then_unknown_project_without_configuration(self):
        result = self.cli('--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['skills'], [])
        self.assertEqual(list(self.project.iterdir()), [])
        folder = self.project/'.agents/skills/demo'
        folder.mkdir(parents=True)
        (folder/'SKILL.md').write_text('local only')
        unrelated = self.project/'vendor/deep/skills/demo'
        unrelated.mkdir(parents=True)
        (unrelated/'SKILL.md').write_text('outside scope')
        result = self.cli('--json')
        row, = json.loads(result.stdout)['skills']
        self.assertEqual(row['path'], '.agents/skills/demo')
        self.assertIsNone(row['upstream_changes'])
        self.assertIsNone(row['pinned_changes'])
        self.assertFalse((self.root/'absent-config').exists())
        self.assertIn('upstream unknown', self.cli().stdout)

    def test_lock_and_explicit_upstream_are_independent_and_read_only(self):
        target = self.project/'.claude/skills'
        manager = Manager(self.source, target, self.root/'state')
        manager.install('demo')
        local = target/'demo'
        with (local/'SKILL.md').open('a') as stream:
            stream.write('customized\n')
        lock = self.project/'skillctl.lock.json'
        snapshot, _ = skill_lock.capture(manager, ['demo'])
        lock.write_bytes(skill_lock.encode(snapshot))
        before = {p: p.read_bytes() for p in self.project.rglob('*') if p.is_file()}
        row, = inspect_project(self.project)['skills']
        self.assertEqual(row['upstream'], 'lockfile upstream snapshot')
        self.assertEqual(row['pinned_changes'], [])
        self.assertEqual(row['upstream_changes'], [{'change': 'modified', 'file': 'SKILL.md'}])
        (self.skill/'extra.txt').write_text('upstream')
        row, = inspect_project(self.project, self.source)['skills']
        self.assertEqual(row['upstream'], 'local upstream folder')
        self.assertEqual(row['upstream_changes'][1], {'change':'removed','file':'extra.txt'})
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob('*') if p.is_file()})

    def test_same_name_copies_report_byte_differences_without_claiming_upstream(self):
        first = self.project/'.agents/skills/demo'
        second = self.project/'.claude/skills/demo'
        for folder in (first, second):
            folder.mkdir(parents=True)
            (folder/'SKILL.md').write_bytes(b'same')
        row = inspect_project(self.project)['skills'][1]
        self.assertEqual(row['copy_changes'], [])
        (second/'helper.py').write_bytes(b'# New local helper')
        row = inspect_project(self.project)['skills'][1]
        self.assertEqual(row['compared_copy'], '.agents/skills/demo')
        self.assertEqual(row['copy_changes'], [{'file':'helper.py','change':'added'}])
        self.assertIsNone(row['upstream_changes'])
        result = self.cli('--source', str(second.parent), '--json')
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(len(report['skills']), 2)
        self.assertEqual(report['issues'][0]['path'], '.claude/skills/demo')

    def test_opt_in_patch_explains_copy_drift_without_changing_files(self):
        first = self.project/'.agents/skills/handoff'
        second = self.project/'.claude/skills/handoff'
        for folder, rule in ((first, 'Ask the reviewer.'), (second, 'Ask the release lead.')):
            folder.mkdir(parents=True)
            (folder/'SKILL.md').write_bytes((rule + '\n').encode())
        (first/'removed.txt').write_bytes(b'old\n')
        (second/'added.txt').write_bytes(b'new\n')
        (second/'binary').write_bytes(b'\x00private')
        (second/'large').write_bytes(b'x' * (1024 * 1024 + 1))
        (second/'controls').write_bytes(b'\x1b[31muntrusted\n')
        def contents():
            return {p: p.read_bytes() for p in self.project.rglob('*') if p.is_file()}
        before = contents()
        summary = self.cli('--check', 'copies')
        self.assertNotIn('Ask the reviewer.', summary.stdout)
        self.assertIn('--diff', summary.stdout)
        result = self.cli('--diff', '--check', 'copies')
        self.assertEqual(result.returncode, 1, result.stdout)
        for line in ('--- .agents/skills/handoff/SKILL.md', '+++ .claude/skills/handoff/SKILL.md',
                     '-Ask the reviewer.', '+Ask the release lead.', '-old', '+new'):
            self.assertIn(line, result.stdout)
        self.assertNotIn('private', result.stdout)
        self.assertNotIn('\x1b', result.stdout)
        report = self.cli('--diff', '--json')
        self.assertEqual(report.returncode, 0, report.stdout)
        changes = {c['file']: c for c in json.loads(report.stdout)['skills'][1]['copy_changes']}
        for name in ('binary', 'large'):
            self.assertEqual(changes[name]['kind'], 'binary-or-large')
            self.assertIsNone(changes[name]['diff'])
        self.assertEqual(before, contents())
        self.assertFalse((self.root/'absent-config').exists())

    def test_patches_keep_pins_upstream_and_local_edits_distinct(self):
        manager = Manager(self.source, self.project/'skills', self.root/'state')
        manager.install('demo')
        local = manager.target/'demo/SKILL.md'
        original = local.read_text(encoding='utf-8')
        local.write_text(original.replace('Original', 'approved project rule'), encoding='utf-8')
        snapshot, _ = skill_lock.capture(manager, ['demo'])
        (self.project/'skillctl.lock.json').write_bytes(skill_lock.encode(snapshot))
        local.write_text(original.replace('Original', 'current project rule'), encoding='utf-8')
        (self.skill/'SKILL.md').write_text(original.replace('Original', 'explicit upstream rule'), encoding='utf-8')
        row, = inspect_project(self.project, include_diff=True)['skills']
        self.assertIn('-Original', row['upstream_changes'][0]['diff'])
        self.assertIn('-approved project rule', row['pinned_changes'][0]['diff'])
        row, = inspect_project(self.project, self.source, include_diff=True)['skills']
        self.assertIn('-explicit upstream rule', row['upstream_changes'][0]['diff'])
        result = self.cli('--check', 'pins', '--source', str(self.source), '--diff')
        self.assertEqual(result.returncode, 1)
        self.assertIn('+current project rule', result.stdout)
        self.assertNotIn('explicit upstream rule', result.stdout)

    def test_copy_check_blocks_drift_and_passes_after_repair(self):
        first = self.project/'.agents/skills/demo'
        second = self.project/'.claude/skills/demo'
        for folder in (first, second):
            folder.mkdir(parents=True)
            (folder/'SKILL.md').write_bytes(b'original')
        (second/'SKILL.md').write_bytes(b'changed')

        self.assertEqual(self.cli().returncode, 0)
        result = self.cli('--check', 'copies')
        self.assertEqual(result.returncode, 1)
        self.assertIn('FAILED', result.stdout)
        self.assertIn('modified: SKILL.md', result.stdout)
        self.assertEqual((second/'SKILL.md').read_bytes(), b'changed')

        (second/'SKILL.md').write_bytes(b'original')
        result = self.cli('--check', 'copies', '--json')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(json.loads(result.stdout)['check'], {
            'mode':'copies', 'status':'passed', 'comparisons':1,
            'changed_files':0, 'missing_pins':[],
        })

    def test_no_evidence_or_partial_inspection_cannot_pass(self):
        for mode in ('copies', 'pins'):
            result = self.cli('--check', mode, '--json')
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)['check']['status'], 'incomplete')
        for location in ('.agents', '.claude'):
            folder = self.project/location/'skills/demo'
            folder.mkdir(parents=True)
            (folder/'SKILL.md').write_bytes(b'original')
        (self.project/'skillctl.lock.json').write_text('{}')
        result = self.cli('--check', 'copies', '--json')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['check']['status'], 'incomplete')

    def test_pin_check_accepts_customization_then_detects_changed_or_missing_skill(self):
        manager = Manager(self.source, self.project/'skills', self.root/'state')
        manager.install('demo')
        marker = manager.target/'demo/SKILL.md'
        with marker.open('a') as stream:
            stream.write('Keep the reviewer rule.')
        snapshot, _ = skill_lock.capture(manager, ['demo'])
        (self.project/'skillctl.lock.json').write_bytes(skill_lock.encode(snapshot))
        result = self.cli('--check', 'pins')
        self.assertEqual(result.returncode, 0, result.stdout)
        with marker.open('a') as stream:
            stream.write('Unexpected edit.')
        result = self.cli('--check', 'pins')
        self.assertEqual(result.returncode, 1)
        self.assertIn('modified: SKILL.md', result.stdout)
        marker.unlink()
        result = self.cli('--check', 'pins', '--json')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['check']['missing_pins'], ['demo'])

    def test_shared_internal_link_and_external_link(self):
        folder = self.project/'.agents/skills/demo'
        folder.mkdir(parents=True)
        (folder/'SKILL.md').write_bytes(b'fixture')
        aliases = self.project/'.claude/skills'
        aliases.mkdir(parents=True)
        try:
            (aliases/'demo').symlink_to('../../.agents/skills/demo', target_is_directory=True)
            (aliases/'absolute').symlink_to(folder, target_is_directory=True)
            (aliases/'other').symlink_to(self.skill, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        report = inspect_project(self.project)
        self.assertEqual(len(report['skills']), 1)
        self.assertEqual(report['aliases'], [
            {'path':'.claude/skills/absolute','target':'.agents/skills/demo'},
            {'path':'.claude/skills/demo','target':'.agents/skills/demo'},
        ])
        self.assertEqual([issue['path'] for issue in report['issues']], ['.claude/skills/other'])

    def test_invalid_lock_reports_partial_inventory_and_nonzero_exit(self):
        folder = self.project/'skills/demo'
        folder.mkdir(parents=True)
        (folder/'SKILL.md').write_bytes(b'local')
        (self.project/'skillctl.lock.json').write_text('{}')
        result = self.cli('--json')
        self.assertEqual(result.returncode, 1)
        value = json.loads(result.stdout)
        self.assertEqual(value['skills'][0]['name'], 'demo')
        self.assertEqual(value['issues'][0]['path'], 'skillctl.lock.json')
