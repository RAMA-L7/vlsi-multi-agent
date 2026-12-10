#!/usr/bin/env python3
"""Tool Gateway base: ToolAdapter contract, project config, SandboxRunner.

Autonomy envelope (FORWARD_DEPLOYED_BLUEPRINT.md §6) is enforced here in code:
  * commands must be on the per-project allowlist (argv lists, never a shell);
  * every run executes in a fresh copy of the source tree under
    ``<workspace_root>/<mission_id>/workspace`` — originals are never written;
  * args containing ``..`` path segments or shell metacharacters are rejected;
  * a STOP file at the workspace root (written by ``weft stop``) refuses runs;
  * timeouts are hard; stdout/stderr are captured to log files as evidence.
"""

import json
import re
import shutil
import subprocess
import time
from abc import ABC, abstractmethod
from pathlib import Path


_SHELL_META = re.compile(r"[;|&`$<>]\n?|\n|\r")


def load_project_config(path=None):
    """Load project.yaml (preferred) or project.json. Returns {} if absent."""
    candidates = []
    if path:
        candidates.append(Path(path))
    candidates += [Path.cwd() / "project.yaml", Path.cwd() / "project.json"]
    for p in candidates:
        if p.exists():
            text = p.read_text(encoding="utf-8", errors="replace")
            if p.suffix == ".json":
                return json.loads(text)
            try:
                import yaml
                return yaml.safe_load(text) or {}
            except ImportError:
                raise RuntimeError("PyYAML required for project.yaml: pip install pyyaml")
    return {}


class ToolAdapter(ABC):
    """One EDA tool family. Subclasses implement probe() and parse()."""

    name = "base"
    maturity = "site_verified"  # or "sample_verified" (parser-only, unvalidated on license)

    @abstractmethod
    def probe(self) -> dict:
        """Return {"found": bool, "path": str|None, "version": str|None}."""

    @abstractmethod
    def parse(self, *args, **kwargs):
        """Translate native tool output into canonical structures."""

    def run_sandbox(self, runner: "SandboxRunner", command_name, args, **kwargs):
        return runner.run(command_name, args, **kwargs)


def _which_any(names):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def probe_binary(names, version_args=("--version",)):
    path = _which_any(names)
    if not path:
        return {"found": False, "path": None, "version": None}
    version = None
    for va in version_args:
        try:
            out = subprocess.run([path, va], capture_output=True, text=True, timeout=10)
            txt = (out.stdout or out.stderr or "").strip().splitlines()
            if txt:
                version = txt[0][:120]
                break
        except Exception:
            continue
    return {"found": True, "path": path, "version": version}


class SandboxRunner:
    """Allowlisted, sandboxed, budgeted tool execution (blueprint §6, L1)."""

    def __init__(self, allowed_commands, workspace_root="runs", default_timeout=300):
        self.allowed = {k: list(v) for k, v in (allowed_commands or {}).items()}
        self.workspace_root = Path(workspace_root)
        self.default_timeout = default_timeout

    # -- safety helpers ------------------------------------------------------
    def _stop_requested(self):
        return (self.workspace_root / "STOP").exists()

    @staticmethod
    def _validate_args(args):
        for a in args:
            s = str(a)
            if ".." in Path(s).parts:
                return f"argument escapes workspace: {s}"
            if _SHELL_META.search(s):
                return f"argument contains shell metacharacters: {s}"
        return None

    def run(self, command_name, args=(), source_dir=None, mission_id="mission",
            timeout=None):
        started = time.time()
        base = {
            "command": command_name,
            "mission_id": mission_id,
            "status": "blocked",
            "exit_code": None,
            "duration_s": None,
            "workspace": None,
            "stdout_log": None,
            "stderr_log": None,
            "reason": None,
        }
        if self._stop_requested():
            base["reason"] = "STOP file present (weft stop) — refusing to run"
            base["duration_s"] = round(time.time() - started, 3)
            return base
        if command_name not in self.allowed:
            base["reason"] = f"command '{command_name}' is not on the project allowlist"
            base["duration_s"] = round(time.time() - started, 3)
            return base
        err = self._validate_args(args)
        if err:
            base["reason"] = err
            base["duration_s"] = round(time.time() - started, 3)
            return base

        workspace = self.workspace_root / mission_id / "workspace"
        if source_dir:
            src = Path(source_dir)
            if src.exists() and src.is_dir():
                shutil.copytree(
                    src, workspace, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(
                        ".git", "node_modules", "__pycache__", "runs", ".next", "*.pyc"),
                )
            else:
                workspace.mkdir(parents=True, exist_ok=True)
        else:
            workspace.mkdir(parents=True, exist_ok=True)
        base["workspace"] = str(workspace)

        logs = workspace / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        argv = list(self.allowed[command_name]) + [str(a) for a in args]
        effective_timeout = timeout or self.default_timeout
        try:
            proc = subprocess.run(argv, cwd=str(workspace), capture_output=True,
                                  text=True, timeout=effective_timeout)
            (logs / "stdout.log").write_text(proc.stdout or "", encoding="utf-8", errors="replace")
            (logs / "stderr.log").write_text(proc.stderr or "", encoding="utf-8", errors="replace")
            base.update({
                "status": "completed" if proc.returncode == 0 else "failed",
                "exit_code": proc.returncode,
                "stdout_log": str(logs / "stdout.log"),
                "stderr_log": str(logs / "stderr.log"),
                "argv": argv,
            })
        except subprocess.TimeoutExpired as exc:
            (logs / "stdout.log").write_text(exc.stdout or "" if isinstance(exc.stdout, str) else "",
                                             encoding="utf-8", errors="replace")
            base.update({"status": "blocked", "reason": f"timeout after {effective_timeout}s",
                         "stdout_log": str(logs / "stdout.log"), "argv": argv})
        except OSError as exc:
            base.update({"status": "blocked", "reason": f"failed to launch {argv[0]}: {exc}",
                         "argv": argv})
        base["duration_s"] = round(time.time() - started, 3)
        return base

    def request_stop(self):
        self.workspace_root.mkdir(parents=True, exist_ok=True)
        (self.workspace_root / "STOP").write_text("stop requested via weft stop\n", encoding="utf-8")

    def clear_stop(self):
        stop = self.workspace_root / "STOP"
        if stop.exists():
            stop.unlink()
