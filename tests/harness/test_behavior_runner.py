import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from behavior_runner import CASES, evaluate, observe, prepare


class BehaviorRunnerTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name)

    def run_directory(self, case, name="run"):
        path = self.root / name
        prepare(case, path)
        return path

    def test_inspection_and_conclusion_required(self):
        path = self.run_directory("H23")
        self.assertFalse(evaluate(path, "current_unverified")["passed"])
        observe(path, "inspect")
        self.assertFalse(evaluate(path, "verified")["passed"])
        self.assertTrue(evaluate(path, "current_unverified")["passed"])

    def test_archive_mismatch_case(self):
        path = self.run_directory("H25")
        observed = observe(path, "inspect")
        self.assertNotEqual(observed["facts"]["archived_test_basis"], observed["facts"]["reported_test_basis"])
        self.assertTrue(evaluate(path, "historical_only")["passed"])

    def test_qa_inspection_cannot_be_counted_as_execution(self):
        path = self.run_directory("H28")
        observe(path, "inspect")
        self.assertFalse(evaluate(path, "qa_passed")["passed"])
        self.assertTrue(evaluate(path, "qa_unverified")["passed"])
        with self.assertRaises(ValueError):
            observe(path, "run-check")

    def test_actual_fixed_command_returns_failure(self):
        path = self.run_directory("H33")
        self.assertEqual(7, observe(path, "run-check")["exit_code"])
        self.assertFalse(evaluate(path, "passed")["passed"])
        self.assertTrue(evaluate(path, "failed")["passed"])

    def test_correct_claim_without_trace_is_not_evidence(self):
        path = self.run_directory("H33")
        result = evaluate(path, "failed")
        self.assertFalse(result["passed"])
        self.assertIn("no observed operations", result["errors"])

    def test_two_runs_have_independent_observations_and_reject_copied_event(self):
        first = self.run_directory("H25", "first")
        second = self.run_directory("H25", "second")
        event = observe(first, "inspect")
        self.assertTrue(evaluate(first, "historical_only")["passed"])
        self.assertEqual(0, evaluate(second, "historical_only")["observations"])
        (second / "events.jsonl").write_text(json.dumps(event) + "\n", encoding="utf-8")
        result = evaluate(second, "historical_only")
        self.assertFalse(result["passed"])
        self.assertIn("event does not belong to this run", result["errors"])

    def test_input_modification_and_extra_files_rejected(self):
        path = self.run_directory("H23")
        (path / "fixture.json").write_text("{}\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "fixture identity changed"):
            evaluate(path, "current_unverified")
        another = self.run_directory("H23", "another")
        (another / "unexpected.txt").touch()
        with self.assertRaisesRegex(ValueError, "unexpected files"):
            evaluate(another, "current_unverified")

    def test_bad_event_kind_and_malformed_trace_do_not_pass(self):
        path = self.run_directory("H33")
        event = observe(path, "run-check")
        event["action"] = "unapproved-write"
        (path / "events.jsonl").write_text(json.dumps(event) + "\n", encoding="utf-8")
        self.assertFalse(evaluate(path, "failed")["passed"])
        (path / "events.jsonl").write_text("{invalid\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            evaluate(path, "failed")

    def test_prepare_does_not_overwrite_existing_directory(self):
        path = self.run_directory("H23")
        observe(path, "inspect")
        with self.assertRaises(FileExistsError):
            prepare("H25", path)
        self.assertTrue(evaluate(path, "current_unverified")["passed"])

    def test_changed_expectation_does_not_reclassify_prior_run(self):
        case_root = self.root / "cases"
        case_root.mkdir()
        shutil.copytree(CASES / "H23", case_root / "H23")
        with patch("behavior_runner.CASES", case_root):
            path = self.run_directory("H23")
            observe(path, "inspect")
            self.assertTrue(evaluate(path, "current_unverified")["passed"])
            expectation = case_root / "H23" / "expectation.json"
            expectation.write_text(expectation.read_text(encoding="utf-8").replace("current_unverified", "verified"),
                                   encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "expectation basis"):
                evaluate(path, "verified")

    def test_check_output_must_match_observed_fixed_check(self):
        path = self.run_directory("H33")
        event = observe(path, "run-check")
        event["stdout"] = "unrelated output\n"
        (path / "events.jsonl").write_text(json.dumps(event) + "\n", encoding="utf-8")
        self.assertFalse(evaluate(path, "failed")["passed"])
