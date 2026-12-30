import copy
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

import skill_choice as sc


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.name = "failure-triage"
        self.project = "anan1999/codex-token-lab"
        self.guide = self.root / self.name / "SKILL.md"
        self.guide.parent.mkdir()
        self.guide.write_bytes(b"demo\r\n")
        self.group = dict(project=self.project, skill=self.name, variant="skill", revision="e"*40,
                          skill_hash=sha256(b"demo\n").hexdigest(), pairs=2, quality="improved",
                          score=8, baseline_score=6, saved_tokens=-14, base_tokens=100, regressions=[])
        self.batch = dict(groups=[self.group], model="gpt-test", started_ms=100, runner="a"*64)

    def pick(self, task="測試失敗日誌", **kw):
        return sc.choose(kw.get("project", self.project), task, ["safe-change", self.name],
                         kw.get("batches", [self.batch]), self.root, kw.get("now", 101))

    def test_intent_and_local_version(self):
        self.assertEqual(self.pick()["recommended"], [self.name, "safe-change"])
        self.assertIsNone(self.pick("write a poem")["selected"])
        self.assertIsNone(self.pick(project="other/project")["selected"])
        self.group["skill_hash"] = sha256(b"demo\r\n").hexdigest()
        self.guide.write_bytes(b"demo\n")
        self.assertEqual(self.pick()["selected"], self.name)
        self.guide.write_text("custom")
        self.assertEqual(self.pick()["reasons"][self.name], "version_changed")
        self.guide.unlink()
        self.assertEqual(self.pick()["reasons"][self.name], "unavailable")

    def test_safe_abstention(self):
        for now in [99, sc.MAX_AGE_MS + 101]:
            self.assertIsNone(self.pick(now=now)["selected"])
        self.assertIsNone(self.pick(batches=[self.batch, self.batch])["selected"])
        self.group["pairs"] = 1
        self.assertIsNone(self.pick()["selected"])
        self.group.update(pairs=2, quality="inconclusive")
        self.assertIsNone(self.pick()["selected"])

    def test_no_cherry_picking(self):
        new = copy.deepcopy(self.batch)
        new.update(started_ms=101)
        new["groups"][0].update(quality="regressed", regressions=["example"])
        self.assertEqual(self.pick(batches=[new, self.batch])["reasons"][self.name], "regressed")

    def test_tied_quality_needs_full_checks_and_positive_saving(self):
        self.group.update(quality="unchanged", score=6, equal_quality_savings=None, saved_tokens=8)
        self.assertIsNone(self.pick()["selected"])
        self.group.update(score=8, baseline_score=8, equal_quality_savings=8)
        self.assertEqual(self.pick()["reasons"][self.name], "equal_quality_saving")

    def test_unknown_helper_cannot_inherit_a_result(self):
        self.batch["runner"] = sc.LOG_RUNNER
        self.batch["groups"].append(dict(self.group, variant="helper_vs_skill", equal_quality_savings=27))
        script = self.guide.parent / "scripts" / "first_error.py"
        script.parent.mkdir()
        script.write_text("raise AssertionError()")
        self.assertIsNone(self.pick()["helper"])
        self.assertEqual(self.pick()["selected"], self.name)
