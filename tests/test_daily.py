import json
from pathlib import Path
import tempfile
import unittest

from daily_report import load_report, validate


class TestDaily(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="a"*64, via="hook", model="gpt-6-luna", level="standard",
                        project="demo/one", recommended=["safe-change"], state="stopped",
                        started_ms=100, elapsed_ms=10, input_tokens=None, output_tokens=None)
        self.doc = dict(schema="agentctl.daily.v1", harness="codex", projects=["demo/one"], turns=[self.row])

    def test_invalid_private_and_duplicate_evidence(self):
        for extra in [dict(prompt="private"), dict(elapsed_ms=True), dict(input_tokens=0),
                      dict(project="../evil"), dict(output_tokens=2), dict(state="passed"),
                      dict(recommended=["../../skill"]), dict(via="exec"), dict(model="arbitrary value")]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                validate(dict(self.doc, turns=[dict(self.row, **extra)]))
        with self.assertRaises(ValueError):
            validate(dict(self.doc, turns=[self.row, self.row]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"report.json"
            path.write_text('{"schema":"agentctl.daily.v1",' + json.dumps(self.doc)[1:])
            with self.assertRaises(ValueError):
                load_report(path)

    def test_recommendations_not_reads(self):
        from skill_harness import daily_summary
        from unittest.mock import Mock
        app = Mock()
        app.harness.return_value = "codex"
        app.listing.return_value = {"skills":[{"name":"safe-change"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"report.json"
            path.write_text(json.dumps(self.doc))
            result = daily_summary(path)
            self.assertIsNone(result["projects"]["demo/one"]["recommended"]["safe-change"]["in_current_catalog"])
            checked = daily_summary(path, app, "Test")
            self.assertTrue(checked["projects"]["demo/one"]["recommended"]["safe-change"]["in_current_catalog"])
            app.harness.return_value = "pi"
            with self.assertRaises(ValueError):
                daily_summary(path, app, "Test")
