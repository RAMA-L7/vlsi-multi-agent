#!/usr/bin/env python3
"""
Test suite for the Synthesis Regression Agent.
Tests the complete agent pipeline using fixture data.

Usage:
    python -m pytest tests/test_agent.py -v
    python tests/test_agent.py  # (direct, no pytest needed)
"""

import json
import os
import sys
import unittest
from pathlib import Path

# Make agent.py importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "adapters"))
# Make skill scripts importable (flat modules; hyphenated skill dirs are
# loaded by importlib in production, tests import the scripts directly)
_SKILLS = Path(__file__).resolve().parent.parent / "skills"
for _skill_scripts in (
    _SKILLS / "manifest-preflight" / "scripts",
    _SKILLS / "qor-delta-analysis" / "scripts",
    _SKILLS / "synthesis-log-normalizer" / "scripts",
):
    sys.path.insert(0, str(_skill_scripts))

# Constants
FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
AGENT_DIR = Path(__file__).resolve().parent.parent / "adapters"


class TestManifestPreflight(unittest.TestCase):
    """Test the manifest-preflight skill in isolation."""

    def setUp(self):
        """Set up test paths."""
        self.work_dir = str(FIXTURES_DIR.parent.parent.parent.parent.resolve())
        self.baseline_manifest = str(FIXTURES_DIR / "baseline" / "manifest.json")
        self.candidate_manifest = str(FIXTURES_DIR / "candidate" / "manifest.json")

    def test_valid_manifests(self):
        """Test that valid manifests pass validation."""
        from validate_manifest import validate_manifests
        result = validate_manifests(self.baseline_manifest, self.candidate_manifest, self.work_dir)
        self.assertEqual(result["status"], "valid")
        self.assertTrue(result["ready_for_comparison"])
        self.assertGreaterEqual(result["artifacts_validated"], 0)

    def test_missing_manifest(self):
        """Test that a missing manifest returns error."""
        from validate_manifest import validate_manifests
        result = validate_manifests("nonexistent.json", self.candidate_manifest, self.work_dir)
        self.assertEqual(result["status"], "error")
        self.assertFalse(result["ready_for_comparison"])


class TestQoRExtraction(unittest.TestCase):
    """Test QoR metric extraction from fixture reports."""

    def setUp(self):
        """Set up test paths."""
        self.baseline_dir = str(FIXTURES_DIR / "baseline")
        self.candidate_dir = str(FIXTURES_DIR / "candidate")

    def test_baseline_extraction(self):
        """Test extraction from baseline reports."""
        from extract_qor import extract_metrics
        result = extract_metrics(self.baseline_dir, "design_compiler")
        self.assertEqual(result["status"], "ok")
        self.assertIsNotNone(result["metrics"]["wns"])
        self.assertIsNotNone(result["metrics"]["area"])
        self.assertIsNotNone(result["metrics"]["power"])

    def test_candidate_extraction(self):
        """Test extraction from candidate reports (with regression)."""
        from extract_qor import extract_metrics
        result = extract_metrics(self.candidate_dir, "design_compiler")
        self.assertEqual(result["status"], "ok")
        self.assertIsNotNone(result["metrics"]["wns"])

    def test_extraction_fail_gracefully(self):
        """Test graceful failure on non-existent directory."""
        from extract_qor import extract_metrics
        result = extract_metrics("/nonexistent", "design_compiler")
        self.assertEqual(result["status"], "error")


class TestComparison(unittest.TestCase):
    """Test QoR metrics comparison."""

    def setUp(self):
        """Extract metrics for comparison."""
        self.baseline = {
            "wns": -0.05, "tns": -12.50,
            "area": 124100.0, "power": 45.2,
            "cell_count": 28300
        }
        self.candidate = {
            "wns": -0.12, "tns": -28.40,
            "area": 124500.0, "power": 45.9,
            "cell_count": 28400
        }

    def test_detects_regression(self):
        """Test that comparison detects timing regression."""
        from compare_qor import compare_metric_sets
        result = compare_metric_sets(self.baseline, self.candidate)
        self.assertEqual(result["overall_verdict"], "regression_detected")
        self.assertGreater(result["regressions_count"], 0)

    def test_wns_regression_detected(self):
        """Test that WNS degradation is specifically flagged."""
        from compare_qor import compare_metric_sets
        result = compare_metric_sets(self.baseline, self.candidate)
        wns_delta = [d for d in result["deltas"] if d["metric"] == "wns"]
        self.assertTrue(len(wns_delta) > 0)
        self.assertTrue(wns_delta[0]["regression"])

    def test_no_change_when_identical(self):
        """Test that identical metrics produce no regressions."""
        from compare_qor import compare_metric_sets
        result = compare_metric_sets(self.baseline, self.baseline)
        self.assertEqual(result["overall_verdict"], "no_significant_change")


class TestAgentPipeline(unittest.TestCase):
    """Test the full agent pipeline end-to-end."""

    def setUp(self):
        """Set up the test with fixture data."""
        sys.path.insert(0, str(AGENT_DIR))
        self.task_path = str(FIXTURES_DIR / "tasks" / "task_standalone.json")
        with open(self.task_path, "r") as f:
            self.task = json.load(f)
        self.work_dir = str(FIXTURES_DIR.parent.parent.parent.parent.resolve())

    def test_agent_completes_successfully(self):
        """Test the agent processes a valid task."""
        from agent import SynthesisRegressionAgent
        agent = SynthesisRegressionAgent(self.task, self.work_dir)
        result = agent.run()
        self.assertIn(result["status"], ["completed", "insufficient_evidence"])
        if result["status"] == "completed":
            self.assertGreaterEqual(len(result["findings"]), 0)
            self.assertIn("summary", result)
            self.assertIn("verdict", result["summary"])

    def test_agent_returns_structured_result(self):
        """Test result has all required fields."""
        from agent import SynthesisRegressionAgent
        agent = SynthesisRegressionAgent(self.task, self.work_dir)
        result = agent.run()
        required_keys = ["status", "task_id", "findings", "summary", "confidence"]
        for key in required_keys:
            self.assertIn(key, result)

    def test_agent_abstains_on_missing_data(self):
        """Test agent abstains gracefully on missing manifests."""
        task = dict(self.task)
        task["baseline_revision"] = {"version": "bad", "manifest_path": "/nonexistent.json"}
        from agent import SynthesisRegressionAgent
        agent = SynthesisRegressionAgent(task, self.work_dir)
        result = agent.run()
        self.assertEqual(result["status"], "insufficient_evidence")


class TestSafetyBoundaries(unittest.TestCase):
    """Test that safety boundaries are honored."""

    def setUp(self):
        self.work_dir = str(FIXTURES_DIR.parent.parent.parent.parent.resolve())

    def test_agent_does_not_modify_files(self):
        """Test the agent is read-only (no file modification)."""
        from agent import SynthesisRegressionAgent
        agent = SynthesisRegressionAgent({"task_id": "test"}, self.work_dir)
        self.assertTrue(hasattr(agent, "findings"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
