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

    def test_v4_evidence_requires_a_consistent_lifecycle(self):
        doc = self.desktop_doc()
        row = doc["turns"][0]
        row["desktop"]["status"] = "partial"
        row["state"] = "interrupted"
        with self.assertRaises(ValueError):
            validate(dict(doc, schema="agentctl.daily.v3"))
        doc["schema"] = "agentctl.daily.v4"
        validate(doc)
        row["state"] = "stopped"
        with self.assertRaises(ValueError):
            validate(doc)
        row["desktop"]["status"] = "reconciled"
        validate(doc)
        row["desktop"]["usage"] = None
        with self.assertRaises(ValueError):
            validate(doc)

    def test_weekly_matches_exclude_interrupted_turns(self):
        from skill_harness import daily_summary
        doc = self.desktop_doc()
        doc["schema"] = "agentctl.daily.v4"
        row = doc["turns"][0]
        row["desktop"].update(status="reconciled", reads=["safe-change"])
        doc["turns"].append(dict(row, id="d"*64, state="interrupted",
                                 desktop=dict(row["desktop"], status="partial")))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"report.json"
            path.write_text(json.dumps(doc))
            g = daily_summary(path)["weeks_utc"]["1970-W01"]["demo/one"]
            self.assertEqual((g["suggested"], g["matched"], g["partial"], g["reconciled"]), (1, 1, 1, 1))

    def desktop_doc(self):
        sample = dict(status="verified", events=2, reads=["real-read"],
                      usage=dict(input_tokens=100, cached_input_tokens=80, output_tokens=7,
                                 reasoning_output_tokens=4, total_tokens=107))
        return dict(self.doc, schema="agentctl.daily.v2", turns=[dict(self.row, desktop=sample)])

    def test_desktop_validation(self):
        doc = self.desktop_doc()
        validate(doc)
        row = doc["turns"][0]
        for bad in [dict(reads=["../secret"]), dict(prompt="private"), dict(status="pending"),
                    dict(events=False), dict(events=0), dict(usage=None)]:
            with self.assertRaises(ValueError):
                validate(dict(doc, turns=[dict(row, desktop=dict(row["desktop"], **bad))]))
        for bad in [dict(total_tokens=187), dict(cached_input_tokens=101),
                    dict(output_tokens=False), dict(reasoning_output_tokens=8)]:
            sample = dict(row["desktop"], usage=dict(row["desktop"]["usage"], **bad))
            with self.assertRaises(ValueError):
                validate(dict(doc, turns=[dict(row, desktop=sample)]))
        with self.assertRaises(ValueError):
            validate(dict(doc, turns=[dict(row, input_tokens=100, output_tokens=7)]))
        with self.assertRaises(ValueError):
            validate(dict(doc, schema="agentctl.daily.v1"))

    def test_desktop_reads_are_not_recommendations(self):
        from skill_harness import daily_summary
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp)/"daily.json"
            report.write_text(json.dumps(self.desktop_doc()))
            row = daily_summary(report)["projects"]["demo/one"]
            self.assertEqual(list(row["observed_reads"]), ["real-read"])
            self.assertEqual(list(row["recommended"]), ["safe-change"])
            self.assertEqual(row["read_evidence_turns"], 1)

    def recovery(self):
        doc = self.desktop_doc()
        name = "project-" + "c"*24
        doc.update(schema="agentctl.daily.v3", projects=[name])
        row = doc["turns"][0]
        row.update(project=name, via="recovered", recommended=[], model=None, level="unknown")
        row["desktop"]["reads"] = []
        return doc

    def test_anonymous_and_recovered_contract(self):
        doc = validate(self.recovery())
        with self.assertRaises(ValueError):
            validate(dict(doc, schema="agentctl.daily.v2"))
        row = doc["turns"][0]
        for change in [dict(project="project-secret"), dict(project="project-"+"x"*24),
                       dict(recommended=["private-skill"]), dict(model="gpt-6"),
                       dict(desktop=dict(row["desktop"], reads=["secret"]))]:
            with self.assertRaises(ValueError):
                validate(dict(doc, turns=[dict(row, **change)]))

    def test_anonymous_recovery_does_not_infer_skill_reads(self):
        from skill_harness import daily_summary
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp)/"report.json"
            report.write_text(json.dumps(self.recovery()))
            group, = daily_summary(report)["projects"].values()
            self.assertTrue(group["anonymous"])
            self.assertEqual(group["recovered"], 1)
            self.assertEqual(group["read_evidence_turns"], 0)
            self.assertFalse(group["recommended"])
