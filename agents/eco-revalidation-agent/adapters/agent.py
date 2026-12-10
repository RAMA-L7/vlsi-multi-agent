#!/usr/bin/env python3
"""ECO Revalidation Agent — blast radius + minimum rerun planning.

Compares baseline vs candidate run manifests (artifact hashes/paths) and
SDC contents. Each changed artifact kind maps deterministically to the
agents whose evidence it invalidates; the result is a finding per change
plus a ``rerun_plan``: the minimum set of worker tasks (with reasons) the
orchestrator should execute — instead of re-running the whole flow.

Task keys: baseline_manifest, candidate_manifest (required, JSON/YAML).
Manifest artifact paths are resolved against work_dir, then the manifest's
own directory, matching synthesis-agent conventions.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import build_result, make_finding, parse_sdc, resolve_path  # noqa: E402

# artifact kind -> affected workers (in rerun order)
AFFECTED = {
    "rtl": ["synthesis-regression-agent", "lec-triage-agent", "sta-closure-agent",
            "physical-verification-agent", "dft-handoff-agent"],
    "sdc": ["constraint-intent-agent", "sta-closure-agent", "synthesis-regression-agent"],
    "library": ["synthesis-regression-agent", "sta-closure-agent", "power-integrity-agent"],
    "upf": ["synthesis-regression-agent", "power-integrity-agent"],
}


def _load_manifest(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    if str(path).endswith((".yaml", ".yml")):
        import yaml
        return yaml.safe_load(text)
    return json.loads(text)


def _resolve_artifact(manifest_path, work_dir, rel):
    if not rel:
        return None
    p = Path(rel)
    candidates = []
    if p.is_absolute():
        candidates.append(p)
    candidates += [Path(work_dir) / p,
                   Path(manifest_path).resolve().parent / p,
                   Path(manifest_path).resolve().parent / p.name]
    # walk up from work_dir (fixture manifests use project-root-relative paths)
    wd = Path(work_dir).resolve()
    for parent in [wd, *wd.parents]:
        candidates.append(parent / p)
    for c in candidates:
        if c.exists():
            return c
    return candidates[0] if candidates else None


class ECORevalidationAgent(DeterministicAgent):
    agent_id = "eco-revalidation-agent"
    agent_name = "ECO Revalidation Agent"

    def run(self):
        bl_raw = self.artifact_path("baseline_manifest")
        ca_raw = self.artifact_path("candidate_manifest")
        bl_resolved = resolve_path(self.work_dir, bl_raw) if bl_raw else None
        ca_resolved = resolve_path(self.work_dir, ca_raw) if ca_raw else None
        bl_path = str(bl_resolved) if bl_resolved and bl_resolved.exists() else bl_raw
        ca_path = str(ca_resolved) if ca_resolved and ca_resolved.exists() else ca_raw
        if not bl_path or not ca_path:
            return self.abstain(
                "Baseline and candidate manifests are both required",
                missing=["baseline_manifest", "candidate_manifest"],
                recommendation="Provide both run manifests to compute the ECO blast radius",
            )
        if not (bl_resolved and bl_resolved.exists() and ca_resolved and ca_resolved.exists()):
            return self.abstain(
                "Manifest file(s) not found after resolving against work_dir",
                missing=["baseline_manifest", "candidate_manifest"],
                recommendation="Check manifest paths relative to work_dir",
            )
        try:
            bl = _load_manifest(bl_path)
            ca = _load_manifest(ca_path)
        except Exception as exc:
            return self.abstain(f"Manifest parse failed: {exc}",
                                 recommendation="Fix manifest JSON/YAML syntax")

        findings = []
        rerun = {}  # worker_id -> reasons

        def _changed(kind, bl_art, ca_art):
            if bl_art is None and ca_art is None:
                return False
            bpath = (bl_art or {}).get("path") or ((bl_art or {}).get("paths") or [None])[0]
            cpath = (ca_art or {}).get("path") or ((ca_art or {}).get("paths") or [None])[0]
            bhash = (bl_art or {}).get("content_hash")
            chash = (ca_art or {}).get("content_hash")
            if bpath != cpath:
                return True
            if bhash and chash and bhash != chash:
                return True
            # fall back to actual file content comparison when hashes absent
            if cpath and bpath:
                bf = _resolve_artifact(bl_path, self.work_dir, bpath)
                cf = _resolve_artifact(ca_path, self.work_dir, cpath)
                if bf and cf and bf.exists() and cf.exists():
                    return bf.read_bytes() != cf.read_bytes()
            return False

        bl_arts = bl.get("artifacts") or {}
        ca_arts = ca.get("artifacts") or {}
        for kind in AFFECTED:
            if _changed(kind, bl_arts.get(kind), ca_arts.get(kind)):
                findings.append(make_finding(
                    "artifact_changed", "high",
                    f"{kind.upper()} changed between baseline and candidate — downstream evidence is stale",
                    evidence={"artifact": kind,
                              "baseline_hash": str((bl_arts.get(kind) or {}).get("content_hash"))[:23],
                              "candidate_hash": str((ca_arts.get(kind) or {}).get("content_hash"))[:23]},
                    confidence=0.95))
                for wid in AFFECTED[kind]:
                    rerun.setdefault(wid, []).append(f"{kind} changed")

        # SDC semantic diff: clock period changes specifically hit STA.
        if "sdc" in {f["evidence"].get("artifact") for f in findings}:
            bl_sdc_rel = (bl_arts.get("sdc") or {}).get("path")
            ca_sdc_rel = (ca_arts.get("sdc") or {}).get("path")
            bf = _resolve_artifact(bl_path, self.work_dir, bl_sdc_rel) if bl_sdc_rel else None
            cf = _resolve_artifact(ca_path, self.work_dir, ca_sdc_rel) if ca_sdc_rel else None
            if bf and cf and bf.exists() and cf.exists():
                bp = {c["name"]: c["period"] for c in parse_sdc(bf.read_text(errors="replace"))["clocks"] if c["name"]}
                cp = {c["name"]: c["period"] for c in parse_sdc(cf.read_text(errors="replace"))["clocks"] if c["name"]}
                for name in sorted(set(bp) & set(cp)):
                    if bp[name] != cp[name]:
                        findings.append(make_finding(
                            "clock_period_changed", "high",
                            f"Clock '{name}' period changed {bp[name]} -> {cp[name]} ns — STA rerun required on affected corners",
                            evidence={"clock": name, "baseline_period": bp[name],
                                      "candidate_period": cp[name]},
                            confidence=0.95))
                        rerun.setdefault("sta-closure-agent", []).append(
                            f"clock {name} period changed")

        if not findings:
            findings.append(make_finding(
                "no_changes", "info",
                "No artifact changes detected vs baseline — no ECO rerun needed",
                evidence={}, confidence=0.9))
            verdict = "no_eco_needed"
            rerun_plan = []
        else:
            verdict = "eco_plan_ready"
            rerun_plan = [
                {"worker_id": wid, "reason": "; ".join(sorted(set(reasons))), "depends_on": []}
                for wid, reasons in rerun.items()
            ]

        return build_result(
            self.task_id, verdict, findings,
            actions=[{"action": f"Re-run {t['worker_id']}: {t['reason']}",
                      "owner": "design_engineer", "priority": "high"} for t in rerun_plan],
            confidence_value=0.9,
            confidence_basis=f"Manifest diff: {len(findings)} change finding(s), {len(rerun_plan)} rerun task(s)",
            extra={"rerun_plan": rerun_plan},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(ECORevalidationAgent))
