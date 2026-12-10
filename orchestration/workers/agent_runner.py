#!/usr/bin/env python3
"""Shared loader for specialist-agent adapters.

Every agents/<id>/adapters/agent.py is loaded under a unique module name via
importlib (all files are named agent.py, so a plain ``import agent`` would
collide in one process). The agent class is instantiated with the worker
task + work_dir and its EvidenceBundle returned with orchestration metadata.
"""

import importlib.util
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]


def load_agent_result(agent_rel_dir, class_name, task, work_dir, worker_id):
    agent_path = _ROOT / agent_rel_dir / "adapters" / "agent.py"
    mod_name = "weft_agent_" + agent_rel_dir.replace("/", "_").replace("-", "_")
    spec = importlib.util.spec_from_file_location(mod_name, str(agent_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load agent module from {agent_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    agent_cls = getattr(mod, class_name)
    result = agent_cls(task, work_dir).run()
    result["orchestrated_by"] = "weft-supervisor"
    result["worker_id"] = worker_id
    return result
