#!/usr/bin/env python3
"""Shared engine for deterministic specialist agents.

Every agent in agents/<id>/adapters/agent.py defines a DeterministicAgent
subclass with a run() that returns the common EvidenceBundle contract
(tool_adapters.canonical.build_result / abstain_result). This module gives
them task-artifact resolution (file path OR inline text), project threshold
lookup, and a uniform standalone CLI:

    python adapters/agent.py --task task.json --output result.json --work-dir .
"""

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tool_adapters.canonical import abstain_result, read_text_resolved  # noqa: E402


class DeterministicAgent:
    agent_id = "base-agent"
    agent_name = "Base Agent"

    def __init__(self, task, work_dir="."):
        self.task = task or {}
        self.work_dir = str(work_dir)
        self.task_id = self.task.get("task_id", "unknown")

    # -- helpers -------------------------------------------------------------
    def artifact_text(self, *keys):
        """Return (text, source_key) for the first task key that yields content.

        Values may be file paths (resolved against work_dir) or inline report
        text (used by tests/orchestration tasks carrying small reports).
        """
        for key in keys:
            value = self.task.get(key)
            if value is None:
                continue
            if isinstance(value, str) and ("\n" in value or len(value) > 400):
                return value, key
            text = read_text_resolved(self.work_dir, value)
            if text is not None:
                return text, key
        return None, None

    def artifact_path(self, *keys):
        for key in keys:
            value = self.task.get(key)
            if isinstance(value, str) and "\n" not in value:
                return value
        return None

    def abstain(self, reason, missing=None, recommendation=None):
        return abstain_result(self.task_id, reason, missing, recommendation)

    def threshold(self, section, key, default):
        cfg = self.task.get("project_thresholds") or {}
        try:
            return cfg[section][key]
        except Exception:
            return default

    def run(self):  # pragma: no cover - overridden
        raise NotImplementedError


def main_for(agent_cls, argv=None):
    parser = argparse.ArgumentParser(description=agent_cls.agent_name)
    parser.add_argument("--mode", default="standalone",
                        choices=["standalone", "orchestrated"],
                        help="execution mode (analysis is identical; orchestration adds metadata)")
    parser.add_argument("--task", required=True, help="task JSON file")
    parser.add_argument("--output", required=True, help="result JSON output file")
    parser.add_argument("--work-dir", default=".", help="base directory for relative artifact paths")
    args = parser.parse_args(argv)

    task = json.loads(Path(args.task).read_text(encoding="utf-8"))
    result = agent_cls(task, args.work_dir).run()
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    summary = result.get("summary", {})
    print(f"Agent completed. Results written to {args.output}")
    print(f"Status: {result.get('status')}")
    print(f"Findings: {summary.get('total_findings', 0)}")
    print(f"Verdict: {summary.get('overall_verdict', 'unknown')}")
    return 0 if result.get("status") == "completed" else 2
